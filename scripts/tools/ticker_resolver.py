"""
scripts/ticker_resolver.py

Find the most recent `us_equities_tickers_*` directory, read per-sector ticker lists,
validate each ticker against the most recent fallback cache directory under
`data/raw/` and write an aggregated `missing_all_{DATE}.txt` file to the outputs
directory for the run.

Usage: run from repo root: python scripts/ticker_resolver.py

CLI flags:
    --date             Use this run date (YYYYMMDD) for outputs instead of today.
    --outputs-dir      Write outputs to this directory instead of the default
                                         `data/outputs/fetcher_outputs_{DATE}`.
    --write-csv        Write a CSV summary to the outputs directory. The CSV
                                         is named `summary_{DATE}.csv` and contains one row per
                                         universe with columns: universe, found, missing, sample_missing.

Outputs:
    - prints a short summary (tickers found / missing per universe)
    - writes `missing_all_{DATE}.txt` in the outputs folder
    - optionally writes `summary_{DATE}.csv` when `--write-csv` is passed

"""

import argparse
import csv
import glob
import json
import sys
from datetime import datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_RAW = REPO_ROOT / "data" / "raw"

US_TICKERS_GLOB = REPO_ROOT / "data" / "processed" / "us_equities_tickers_*"
ETFS_TICKERS_GLOB = REPO_ROOT / "data" / "raw" / "asset_universe.json"
CRYPTO_TICKERS_GLOB = REPO_ROOT / "data" / "raw" / "crypto_list.json"
FALLBACK_GLOB = DATA_RAW / "fallback_cache*"


def find_latest(path_glob_pattern):
    matches = sorted(glob.glob(str(path_glob_pattern)))
    if not matches:
        return None
    return Path(matches[-1])


def load_tickers_from_txt(path):
    with open(path) as f:
        return [line.strip() for line in f if line.strip()]


def extract_etf_tickers(obj):
    """Return a flat list of ETF tickers from various possible JSON shapes.

    Handles:
    - top-level list of tickers
    - dict with a 'tickers' key
    - nested asset_universe.json shape with 'asset_classes' -> class -> 'assets' -> {.. 'ticker': 'SPY'}
    - dict of simple universes mapping to lists
    """
    tickers = []
    if obj is None:
        return tickers
    if isinstance(obj, list):
        return [t for t in obj if isinstance(t, str)]
    if isinstance(obj, dict):
        # common pattern: {'tickers': [...]} used by some files
        if "tickers" in obj and isinstance(obj["tickers"], list):
            return [t for t in obj["tickers"] if isinstance(t, str)]

        # asset_universe.json style
        if "asset_classes" in obj:
            for _cls, cls_def in obj.get("asset_classes", {}).items():
                assets = cls_def.get("assets", {}) if isinstance(cls_def, dict) else {}
                for _asset_name, asset_def in assets.items():
                    if isinstance(asset_def, dict) and "ticker" in asset_def:
                        tick = asset_def.get("ticker")
                        if isinstance(tick, str):
                            tickers.append(tick)

        # indices at top-level
        if "indices" in obj:
            for _idx, idx_def in obj.get("indices", {}).items():
                if isinstance(idx_def, dict) and "ticker" in idx_def:
                    tick = idx_def.get("ticker")
                    if isinstance(tick, str):
                        tickers.append(tick)

        # fallback: if dict maps universe->list
        for _k, v in obj.items():
            if isinstance(v, (list, tuple)):
                tickers.extend([t for t in v if isinstance(t, str)])

    # return unique-preserving order
    seen = set()
    out = []
    for t in tickers:
        if t not in seen:
            seen.add(t)
            out.append(t)
    return out


def main():
    parser = argparse.ArgumentParser(
        description="Resolve tickers against fallback cache and report missing symbols"
    )
    parser.add_argument(
        "--date", dest="run_date", help="Use this run date (YYYYMMDD) for outputs instead of today"
    )
    parser.add_argument(
        "--outputs-dir",
        dest="outputs_dir",
        help="Write outputs to this directory instead of data/outputs/fetcher_outputs_{date}",
    )
    parser.add_argument(
        "--write-csv",
        dest="write_csv",
        action="store_true",
        help="Write a CSV summary to the outputs directory",
    )
    parser.add_argument(
        "--write-per-universe",
        dest="write_per_universe",
        action="store_true",
        help="Write per-universe missing files into outputs_root/missing_by_universe",
    )
    args = parser.parse_args()

    # locate latest tickers dir
    latest_tickers_dir = find_latest(US_TICKERS_GLOB)
    if latest_tickers_dir is None:
        print("No us_equities_tickers_* directory found under data/processed. Exiting.")
        sys.exit(1)

    print(f"Using tickers directory: {latest_tickers_dir}")

    # locate most recent fallback cache (fallback_cache or fallback_cache_YYYYMMDD)
    latest_fallback = find_latest(FALLBACK_GLOB)
    if latest_fallback is None:
        print("No fallback_cache found under data/raw. Exiting.")
        sys.exit(1)
    print(f"Using fallback cache directory: {latest_fallback}")

    # prepare outputs directory (do not modify fallback cache)
    run_date = args.run_date if args.run_date else datetime.now().strftime("%Y%m%d")
    if args.outputs_dir:
        outputs_root = Path(args.outputs_dir).expanduser().resolve()
    else:
        outputs_root = REPO_ROOT / "data" / "outputs" / f"fetcher_outputs_{run_date}"
    outputs_root.mkdir(parents=True, exist_ok=True)

    # for each file in tickers dir, read tickers and validate against fallback cache
    summary = {}
    missing_all = set()
    for txt in sorted(latest_tickers_dir.glob("*.txt")):
        # derive a clean sector name from file stem
        parts = txt.stem.split("_")
        if parts and parts[-1].lower() == "tickers" and len(parts) >= 2:
            sector = parts[-2]
        elif parts and parts[0].lower().startswith("us") and parts[-1].lower() != "tickers":
            # e.g. files like 'us_20250710_XLK'
            sector = parts[-1]
        else:
            sector = txt.stem
        tickers = load_tickers_from_txt(txt)
        found = []
        missing = []
        for t in tickers:
            # look for common cache filename patterns under fallback cache
            patterns = [f"{t}_*_cache.pkl", f"{t}_*_cache_metadata.json", f"{t}_*_cache.parquet"]
            exists = False
            for p in patterns:
                if any(latest_fallback.glob(p)):
                    exists = True
                    break
            # also check core_assets for crypto (BTC-USD etc)
            if not exists:
                core_candidate = DATA_RAW / "core_assets"
                if core_candidate.exists() and any(core_candidate.glob(f"{t}_*_cache*")):
                    exists = True
            if exists:
                found.append(t)
            else:
                missing.append(t)

        # record sector results and aggregate
        summary[sector] = {"found": len(found), "missing": len(missing), "missing_list": missing}
        missing_all.update(missing)
        sample = ",".join(missing[:10]) if missing else ""
        print(
            f"Sector {sector}: {len(found)} found, {len(missing)} missing"
            + (f" (sample: {sample})" if sample else "")
        )

    # ---- process ETFs from asset_universe.json if present ----
    etf_path = ETFS_TICKERS_GLOB
    if etf_path.exists():
        try:
            with open(etf_path) as f:
                etf_json = json.load(f)
        except Exception as e:
            print(f"Could not read ETFs file {etf_path}: {e}")
            etf_json = None

        if etf_json:
            etf_tickers = extract_etf_tickers(etf_json)
            found, missing = [], []
            for t in etf_tickers:
                patterns = [
                    f"{t}_*_cache.pkl",
                    f"{t}_*_cache_metadata.json",
                    f"{t}_*_cache.parquet",
                ]
                exists = False
                for p in patterns:
                    if any(latest_fallback.glob(p)):
                        exists = True
                        break
                if not exists:
                    core_candidate = DATA_RAW / "core_assets"
                    if core_candidate.exists() and any(core_candidate.glob(f"{t}_*_cache*")):
                        exists = True
                if exists:
                    found.append(t)
                else:
                    missing.append(t)
            key = "etf"
            summary[key] = {"found": len(found), "missing": len(missing), "missing_list": missing}
            missing_all.update(missing)
            sample = ",".join(missing[:10]) if missing else ""
            print(
                f"ETF list: {len(found)} found, {len(missing)} missing"
                + (f" (sample: {sample})" if sample else "")
            )

    # ---- process crypto list if present ----
    crypto_path = CRYPTO_TICKERS_GLOB
    if crypto_path.exists():
        try:
            with open(crypto_path) as f:
                crypto_json = json.load(f)
        except Exception as e:
            print(f"Could not read crypto list {crypto_path}: {e}")
            crypto_json = None

        if crypto_json:
            # crypto_json may be a dict with 'tickers' or a plain list
            if (
                isinstance(crypto_json, dict)
                and "tickers" in crypto_json
                and isinstance(crypto_json["tickers"], list)
            ):
                crypto_list = [t for t in crypto_json["tickers"] if isinstance(t, str)]
            elif isinstance(crypto_json, list):
                crypto_list = [t for t in crypto_json if isinstance(t, str)]
            else:
                crypto_list = []

            found, missing = [], []
            for t in crypto_list:
                print("Crypto:", t)
                # Only check the fallback cache for crypto tickers (no core_assets lookup)
                patterns = [
                    f"{t}_*_cache.pkl",
                    f"{t}_*_cache_metadata.json",
                    f"{t}_*_cache.parquet",
                ]
                exists = False
                for p in patterns:
                    if any(latest_fallback.glob(p)):
                        exists = True
                        break
                if exists:
                    found.append(t)
                else:
                    missing.append(t)
            key = "crypto"
            summary[key] = {"found": len(found), "missing": len(missing), "missing_list": missing}
            missing_all.update(missing)
            sample = ",".join(missing[:10]) if missing else ""
            print(
                f"Crypto: {len(found)} found, {len(missing)} missing"
                + (f" (sample: {sample})" if sample else "")
            )

    # print compact summary
    print("\nSummary:")
    for s, v in summary.items():
        print(f" - {s}: found={v['found']} missing={v['missing']}")

    # write aggregated missing file (unique, sorted)
    agg_path = outputs_root / f"missing_all_{run_date}.txt"
    with open(agg_path, "w") as f:
        for m in sorted(missing_all):
            f.write(m + "\n")

    # optional: write CSV summary
    if args.write_csv:
        csv_path = outputs_root / f"summary_{run_date}.csv"
        with open(csv_path, "w", newline="") as csvfile:
            writer = csv.writer(csvfile)
            writer.writerow(["universe", "found", "missing", "sample_missing"])
            for s, v in summary.items():
                sample = ",".join(v.get("missing_list", [])[:10]) if v.get("missing_list") else ""
                writer.writerow([s, v["found"], v["missing"], sample])
        print(f"CSV summary written to: {csv_path}")

    # optional: write per-universe missing files (hybrid mode)
    if args.write_per_universe:
        per_dir = outputs_root / "missing_by_universe"
        per_dir.mkdir(parents=True, exist_ok=True)
        written = []
        for s, v in summary.items():
            missing_list = v.get("missing_list", [])
            # choose filename pattern
            if s == "etf" or s.lower().startswith("etf"):
                fname = f"missing_etfs_{run_date}.txt"
            elif s == "crypto" or s.lower().startswith("crypto"):
                fname = f"missing_crypto_{run_date}.txt"
            else:
                # equities/universe sectors
                # normalize universe name
                uni = s.replace(" ", "_")
                fname = f"missing_us_equities_{uni}_{run_date}.txt"
            out_path = per_dir / fname
            with open(out_path, "w") as pf:
                for t in missing_list:
                    pf.write(t + "\n")
            written.append(str(out_path))
        if written:
            print(f"Wrote per-universe missing files to: {per_dir}")

    print(f"\nAggregated missing tickers written to: {agg_path}")
    print("\nDone.")


if __name__ == "__main__":
    main()
