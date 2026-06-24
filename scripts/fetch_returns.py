"""
scripts/fetch_returns.py

Minimal skeleton for the fetcher MVP. This script intentionally DOES NOT write or
modify `data/raw/fallback_cache*`. Cache maintenance is out-of-scope and will be
handled by a separate cache-management script.

Usage examples (dry-run):

  python scripts/fetch_returns.py --missing-file data/outputs/fetcher_outputs_20250920/missing_all_20250920.txt --dry-run

Flags (minimal):
  --missing-file PATH
  --missing-dir PATH
  --tickers T1 T2 ...
  --output-root PATH
  --date YYYYMMDD
  --asset-class {equities,etf,crypto}
  --universe NAME
  --workers N
  --force
  --dry-run
  --write-provenance

This skeleton implements argument parsing, basic logging, loading of missing
inputs and a `should_fetch()` helper that checks fallback cache presence without
writing to it.

Author: Fatima-Ezzahra Jabiri
Created: 2025-09-21

"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from pathlib import Path
from typing import Any

# Path Setup

# Add src directory to sys.path for module imports
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

PROJECT_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))

# Make the standalone package importable when running this script directly.
sys.path.insert(0, os.path.join(PROJECT_ROOT, "src"))
sys.path.append(os.getcwd())


# real fetcher + returns
from return_pipeline.compute_returns_universal import compute_returns_universal  # noqa: E402
from return_pipeline.universal_yahoo_fetcher import UniversalYahooFetcher  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[1]
DATA_RAW = REPO_ROOT / "data" / "raw"
FALLBACK_GLOB_PREFIX = DATA_RAW / "fallback_cache"

LOG = logging.getLogger("fetch_asset_data")
MAIN_ARGS: argparse.Namespace | None = None

DEFAULT_SECTORS = [
    "XLB",
    "XLC",
    "XLE",
    "XLF",
    "XLI",
    "XLK",
    "XLP",
    "XLRE",
    "XLSR",
    "XLU",
    "XLV",
    "XLY",
]

# compute returns for each requested frequency and save
FREQUENCY_MAP = {"daily": "D", "weekly": "W", "monthly": "M"}


# --- Resolver helpers (resolve asset_class -> tickers or json file) ---
def find_latest_file(root: Path, pattern: str) -> Path | None:
    """Return the latest file matching glob pattern under root or None.

    Uses lexicographic sort which matches YYYYMMDD-style filenames. If no
    matches found returns None.
    """
    matches = sorted(root.glob(pattern))
    return matches[-1] if matches else None


def load_tickers_from_txt(file_path: Path) -> list:
    """Load tickers from a newline-delimited text file."""
    # Read the file contents safely and return non-empty, stripped lines.
    # Return an empty list on any read error to allow callers to handle missing
    # files without raising here (caller may prefer to raise or fallback).
    try:
        text = file_path.read_text()
    except Exception:
        # Could not read the file (missing, permission, etc.) – signal no
        # tickers available by returning an empty list.
        return []
    # Split into lines, strip whitespace and filter-out empty lines.
    return [line.strip() for line in text.splitlines() if line.strip()]


def resolve_asset_class_to_tickers(
    asset_class: str | list[str], universe: str | list[str] | None = None
) -> dict:
    """Resolve an asset class + optional universe/sector to either a list of
    tickers or a JSON/CSV file path that the fetcher can ingest.

    Contract: <asset_class> + <universe> -> { 'us_equities': {'sector1': '/abs/path/to/sector1_tickers.txt', 'sector2': ...}, 'etf': {'ticker_json_file': '/abs/path/to/etf_list.json'}} }

        Returns a dict with one of the keys:
        - {'us_equities': {'sector1': '/abs/path/to/sector1_tickers.txt', 'sector2': ...}} (for equities multiple sectors)
        - {'us_equities': {'sector1': '/abs/path/to/sector1_tickers.txt'}} (for equities single sector)
        - {{'us_equities': {'sector1': '/abs/path/to/sector1_tickers.txt', 'sector2': ...}, 'etf': {'ticker_json_file': '/abs/path/to/etf_list.json'}}} (for multiple asset classes)
        - {'etf': {'ticker_json_file': '/abs/path/to/etf_list.json'}}
        - {'crypto': {'ticker_json_file': '/abs/path/to/crypto_list.json'}}

    Raises FileNotFoundError if no suitable files are found.
    """
    repo_root = Path(__file__).resolve().parents[1]
    processed = repo_root / "data" / "processed"
    raw = repo_root / "data" / "raw"

    results = {}

    for ac in asset_class if isinstance(asset_class, (list, tuple)) else [asset_class]:
        if ac not in ["us_equities", "equities", "etf", "crypto"]:
            raise ValueError(
                f"Unsupported asset_class '{ac}'. Supported: us_equities, equities, etf, crypto"
            )
        else:
            if ac == "equities" or ac == "us_equities":
                # Get the requested sectors
                if universe is None:
                    #  use all default sectors
                    requested = DEFAULT_SECTORS
                    explicit_request = False
                elif isinstance(universe, (list, tuple)):
                    requested = [str(u).strip() for u in universe if str(u).strip()]
                    explicit_request = True
                else:
                    requested = [s.strip() for s in str(universe).split(",") if s.strip()]
                    explicit_request = True

                # First check of the requested sectors
                # Check if universe list items belong to DEFAULT_SECTORS
                # Raise warning and default to DEFAULT_SECTORS if none belong
                # Get the existing ones only and return warnings for the non-existent

                if explicit_request:
                    # Filter requested sectors to those in DEFAULT_SECTORS
                    valid_sectors = [s for s in requested if s in DEFAULT_SECTORS]
                    invalid_sectors = [s for s in requested if s not in DEFAULT_SECTORS]
                    if not valid_sectors:
                        LOG.warning(
                            f"No valid sectors found in universe: {requested}. Defaulting to all sectors: {DEFAULT_SECTORS}"
                        )
                        requested = DEFAULT_SECTORS
                        explicit_request = False
                    else:
                        if invalid_sectors:
                            LOG.warning(
                                f"Some sectors not recognized and will be ignored: {invalid_sectors}"
                            )
                        requested = valid_sectors
                out = {}
                missing = []

                # For each requested sector, find the latest file anywhere under processed
                for sector in requested:
                    pattern = f"**/*_{sector}_tickers.txt"
                    candidate = find_latest_file(processed, pattern)
                    if candidate:
                        out[sector] = str(candidate)

                    else:
                        missing.append(sector)

                if missing and explicit_request:
                    # If the user explicitly asked for sectors that don't exist, raise
                    raise FileNotFoundError(f"Requested sector(s) not found: {missing}")

                # If default was used, quietly return the subset that exists (no raise)
                if not out:
                    raise FileNotFoundError(
                        f"No sector ticker files found for asset_class 'equities' under {processed}"
                    )
                results[ac] = out

            # etf and crypto: prefer canonical files and extract tickers; otherwise fallback to JSON/CSV search
            elif ac == "etf":
                # Prefer canonical asset_universe.json-like files in data/raw (same
                # approach as fetch_index_etf_asset_universe.py which directly passes a
                # JSON path to the fetcher). If present, return the path so the
                # fetcher can ingest the full universe in one call.
                # Check for common canonical names first.
                candidates = []
                au_raw = raw / "index_etfs.json"
                if au_raw.exists():
                    candidates.append(au_raw)

                # Also consider index_etfs.json and other asset_universe variants in raw
                candidates += list(raw.glob("**/*asset_universe*.json"))
                candidates += list(raw.glob("**/*index_etf*.json"))

                # If no raw canonical found, look in processed for a recent asset_universe file
                if not candidates:
                    candidates += list(processed.glob("**/*asset_universe*.json"))

                # If a canonical raw file was found earlier, use the latest one.
                if candidates:
                    # choose latest path lexicographically and return path only
                    path = sorted(candidates)[-1]
                    results[ac] = {"ticker_json_file": str(path)}
                    # We found a canonical ETF universe file; continue to next
                    # asset class without raising.
                    continue

                # Fallback search: older pattern-based JSON/CSV ETF lists under
                # raw/processed. If any match is found, use the latest.
                patterns = [
                    "**/*etf*.json",
                    "**/*etf*.csv",
                    "**/*index_etf*.json",
                    "**/*index_etf*.csv",
                ]
                for pat in patterns:
                    candidate = find_latest_file(raw, pat) or find_latest_file(processed, pat)
                    if candidate:
                        results[ac] = {"ticker_json_file": str(candidate)}
                        # Found a fallback candidate; continue to next asset class
                        break

                # After attempting canonical + fallback searches, if nothing was
                # found raise a FileNotFoundError to match the documented
                # contract that a missing universe is an error.
                if ac not in results:
                    raise FileNotFoundError(
                        f"No ETF universe file (JSON/CSV) found under {raw} or {processed}. Searched patterns: {patterns}"
                    )

            elif ac == "crypto":
                # Prefer canonical crypto_list.json in data/raw and return the path so
                # the fetcher can ingest it directly (consistent with ETF behavior).
                crypto_raw = raw / "crypto_list.json"
                if crypto_raw.exists():
                    results[ac] = {"ticker_json_file": str(crypto_raw)}
                # If canonical crypto file exists, we can continue immediately.
                if ac in results:
                    continue

                # Fallback: search for crypto JSON/CSV files under raw/processed
                patterns = ["**/*crypto*.json", "**/*crypto*.csv"]
                for pat in patterns:
                    candidate = find_latest_file(raw, pat) or find_latest_file(processed, pat)
                    if candidate:
                        results[ac] = {"ticker_json_file": str(candidate)}
                        break

                # If still not found, raise to indicate missing crypto universe
                # files (caller should handle this error).
                if ac not in results:
                    raise FileNotFoundError(
                        f"No crypto universe file (JSON/CSV) found under {raw} or {processed}. Searched patterns: {patterns}"
                    )

    return results


def parse_args():
    p = argparse.ArgumentParser(prog="fetch_asset_data")
    p.add_argument("--missing-file", help="Aggregated missing tickers file")
    p.add_argument("--missing-dir", help="Per-universe missing files directory")
    p.add_argument(
        "--tickers", nargs="+", help="Explicit list of tickers to fetch, example: AAPL MSFT ..."
    )
    p.add_argument(
        "--output-root",
        default=str(REPO_ROOT / "data" / "processed" / "returns"),
        help="Base path for processed outputs",
    )
    p.add_argument("--date", help="Run date YYYYMMDD (defaults to today)")
    p.add_argument(
        "--asset-class",
        nargs="+",
        choices=["us_equities", "etf", "crypto"],
        help="Optional asset class (one or more), example: us_equities etf crypto",
    )
    p.add_argument(
        "--universe",
        nargs="+",
        choices=DEFAULT_SECTORS,
        help='Optional universe(s) or sector(s) (one or more). Only valid when --asset-class includes "us_equities"',
    )
    p.add_argument("--start-date", help="Fetch start date YYYY-MM-DD", default="1995-01-01")
    p.add_argument("--end-date", help="Fetch end date YYYY-MM-DD", default=None)
    p.add_argument(
        "--frequency",
        nargs="+",
        choices=["daily", "weekly", "monthly"],
        default=["daily"],
        help="Requested returns frequency(s). Pass one or more of: daily weekly monthly",
    )
    p.add_argument("--workers", type=int, default=8)
    p.add_argument("--retries", type=int, default=3)
    p.add_argument(
        "--force",
        action="store_true",
        help="Re-generate processed outputs even if cache exists (does NOT write cache)",
    )
    p.add_argument("--dry-run", action="store_true", help="Show what would be fetched/skipped")
    p.add_argument(
        "--write-provenance", action="store_true", help="Write provenance_{DATE}.json to outputs"
    )
    return p.parse_args()


def setup_logging():
    h = logging.StreamHandler()
    fmt = "%(asctime)s %(levelname)s %(message)s"
    h.setFormatter(logging.Formatter(fmt))
    LOG.addHandler(h)
    LOG.setLevel(logging.INFO)


def find_latest_fallback() -> Path | None:
    # choose the most recent fallback_cache* directory if present
    candidates = sorted(p for p in DATA_RAW.glob("fallback_cache*") if p.is_dir())
    return candidates[-1] if candidates else None


def load_missing_input(missing_file: str | None, missing_dir: str | None) -> dict[str, list[str]]:
    """Return a mapping universe -> list[tickers]. If aggregated missing_file is
    provided it is returned under key 'all'."""
    out: dict[str, list[str]] = {}
    if missing_file:
        p = Path(missing_file)
        if not p.exists():
            raise FileNotFoundError(p)
        out["all"] = [line.strip() for line in p.read_text().splitlines() if line.strip()]
    if missing_dir:
        d = Path(missing_dir)
        if not d.exists():
            raise FileNotFoundError(d)
        for f in sorted(d.glob("*.txt")):
            key = f.stem
            out[key] = [line.strip() for line in f.read_text().splitlines() if line.strip()]
    return out


def should_fetch(ticker: str, fallback_dir: Path | None) -> bool:
    """Return True if we should fetch this ticker (i.e., no cache files exist).

    IMPORTANT: this function does NOT write or modify fallback cache. It only
    inspects the fallback cache directories to decide whether to fetch.
    """
    if fallback_dir is None:
        return True
    patterns = [
        f"{ticker}_*_cache.pkl",
        f"{ticker}_*_cache_metadata.json",
        f"{ticker}_*_cache.parquet",
    ]
    for p in patterns:
        if any(fallback_dir.glob(p)):
            return False

    return True


def datetime_now_iso():
    from datetime import datetime

    return datetime.utcnow().isoformat() + "Z"


def save_metadata(metadata, out_path):
    """
    Save metadata dictionary as a JSON file.
    """
    with open(out_path, "w") as f:
        json.dump(metadata, f, indent=2)


def _sanitize_meta_for_json(meta: Any) -> Any:
    # Keep simple types, otherwise convert to str or extract keys you need
    if isinstance(meta, (str, int, float, bool, type(None))):
        return meta
    if isinstance(meta, dict):
        out = {}
        for k, v in meta.items():
            try:
                json.dumps({k: v})  # quick test for serializability
                out[k] = v
            except Exception:
                out[k] = str(v)
        return out
    # fallback
    return str(meta)


def build_provenance_entry(
    asset_class: str,
    sector: str | None,
    frequency: str,
    file_type: str,
    path: str,
    rows: int | None,
    meta: Any | None = None,
) -> dict[str, Any]:
    """Return a JSON-safe provenance dict for one generated file."""
    return {
        "asset_class": asset_class,
        "sector": sector,
        "frequency": frequency,
        "file_type": file_type,
        "path": path,
        "rows": rows,
        "meta": _sanitize_meta_for_json(meta),
    }


def write_provenance_file(provenance_root: Path, run_date: str, provenance: dict[str, Any]) -> Path:
    """Atomically write provenance_{run_date}.json and return its path."""
    prov_path = provenance_root / f"provenance_{run_date}.json"
    tmp = prov_path.with_suffix(".json.tmp")
    with tmp.open("w") as fh:
        json.dump(provenance, fh, indent=2, default=str)
    tmp.replace(prov_path)
    return prov_path


def main():
    """Entry point for the fetcher script.

    Minimal behavior:
    - Parse args, prepare outputs and fallback cache discovery.
    - Resolve requested asset classes -> ticker files or universe JSONs via
      resolve_asset_class_to_tickers().
    - For ETF/crypto canonical JSON results: log bulk flow (dry-run will log and exit).
    - For equities: load per-sector ticker files into `inputs` mapping.

    Note: this function does not perform actual fetching here; it only prepares
    inputs and logs the resolved universes (consistent with a dry-run skeleton).
    """
    # Parse CLI args and set module-global MAIN_ARGS for downstream helpers.
    args = parse_args()
    global MAIN_ARGS
    MAIN_ARGS = args

    # Configure logging handler/level.
    setup_logging()

    # Compute run date (YYYYMMDD) defaulting to today.
    run_date = args.date if args.date else datetime_now_iso()[:10].replace("-", "")

    # Ensure outputs directory exists (safe, minimal side-effect).
    outputs_root = Path(args.output_root)
    outputs_root.mkdir(parents=True, exist_ok=True)

    # Find latest fallback cache directory (may be None).
    fallback = find_latest_fallback()
    LOG.info("Using fallback cache: %s", fallback)

    # Load missing inputs from aggregated file / per-universe dir.
    inputs = load_missing_input(args.missing_file, args.missing_dir)
    if args.tickers:
        # If explicit tickers provided on CLI, add under 'manual' key.
        inputs["manual"] = list(args.tickers)

    # Resolve asset classes -> universe files / sector files.
    resolved = None
    if args.asset_class:
        try:
            # args.asset_class may be a list (parse_args uses nargs='+')
            resolved = resolve_asset_class_to_tickers(args.asset_class, args.universe)
        except Exception as e:
            LOG.error("Resolver failed for %s %s: %s", args.asset_class, args.universe, e)
            resolved = None

    # Print resolver output for visibility in dry-run / debugging.
    print(resolved)

    # If resolver returned mappings, iterate each resolved asset class entry.
    # Contract: resolved is { asset_class: {...} } (e.g., {'etf': {'ticker_json_file': path}, 'us_equities': {sector: path}})

    # Get frequencies as a list
    frequencies = args.frequency if isinstance(args.frequency, (list, tuple)) else [args.frequency]

    # Initialize the dictionary to hold price data
    price_data = {}
    # Collect provenance information for produced files (populated when --write-provenance)
    provenance: dict[str, object] = {"run_date": run_date, "generated_files": []}

    if resolved:
        fetcher = UniversalYahooFetcher(str(FALLBACK_GLOB_PREFIX))
        for frequency in frequencies:
            LOG.info("Processing frequency: %s", frequency)
            for ac, info in resolved.items():
                # ETF / crypto canonical universe flow -> info contains 'ticker_json_file'
                # Use `if` here to detect the JSON/CSV universe path; when found
                # we'll handle both dry-run and real fetch flows. Ensure
                # price_data dictionaries are initialized before assignment to
                # avoid KeyError.
                if isinstance(info, dict) and "ticker_json_file" in info:
                    json_path = info["ticker_json_file"]
                    LOG.info("Resolved %s -> ticker_json_file: %s", ac, json_path)
                    # Dry-run: report what would be invoked and continue to next asset class.
                    if args.dry_run:
                        LOG.info(
                            "Dry-run: would call fetcher.fetch_yahoo_universal(ticker_json_file=%s)",
                            json_path,
                        )
                        continue

                    else:  # Implement non-dry-run behavior here.
                        try:
                            data = fetcher.fetch_yahoo_universal(
                                ticker_json_file=json_path,
                                start_date=args.start_date,
                                end_date=args.end_date,
                                frequency=frequency,
                                data_types=["close", "adj_close", "dividends"],
                                use_fallback=True,
                                save_fallback=False,
                            )
                            # Ensure nested dicts exist before assignment.
                            if ac not in price_data:
                                price_data[ac] = {}
                            if frequency not in price_data[ac]:
                                price_data[ac][frequency] = None
                            price_data[ac][frequency] = data
                            LOG.info(
                                "Fetched %s data for %s from %s with %d entries",
                                frequency,
                                ac,
                                json_path,
                                len(data),
                            )
                        except Exception as e:
                            LOG.error(
                                "Error fetching %s data for %s from %s: %s",
                                frequency,
                                ac,
                                json_path,
                                e,
                            )
                            # Ensure nested dicts exist even on error so downstream
                            # code can inspect price_data safely.
                            if ac not in price_data:
                                price_data[ac] = {}
                            price_data[ac][frequency] = None

                        # Implement the returns computation here
                        try:
                            freq = FREQUENCY_MAP.get(
                                frequency, "D"
                            )  # Default to 'D' if frequency not found

                            # Use string asset_label (ac) rather than args.asset_class
                            # which can be a list from argparse.
                            rets_df, div_df, meta = compute_returns_universal(
                                data,
                                method="arithmetic",
                                include_dividends=True,
                                asset_label=ac,
                                return_type="total_return",
                                freq=freq,
                                return_meta=True,
                            )
                            rets_basic_df, _, meta_basic = compute_returns_universal(
                                data,
                                method="arithmetic",
                                include_dividends=False,
                                asset_label=ac,
                                return_type="basic",
                                allow_adj_for_basic=True,
                                freq=freq,
                                return_meta=True,
                            )
                            LOG.info(
                                "Computed %s total returns for %s with %d entries",
                                frequency,
                                ac,
                                len(rets_df),
                            )
                            LOG.info(
                                "Computed %s basic returns for %s with %d entries",
                                frequency,
                                ac,
                                len(rets_basic_df),
                            )
                            LOG.info(
                                "Computed %s dividends for %s with %d entries",
                                frequency,
                                ac,
                                len(div_df),
                            )

                            # Save returns to output directory

                            # create the repo at asset class level if it doesn't exist
                            ac_dir = outputs_root / ac / run_date
                            ac_dir.mkdir(parents=True, exist_ok=True)

                            # create the file names and paths
                            returns_total_filename = f"{ac}_{freq}_total_returns.pkl"
                            returns_basic_filename = f"{ac}_{freq}_basic_returns.pkl"
                            dividends_filename = f"{ac}_{freq}_dividends.pkl"
                            returns_total_path = ac_dir / returns_total_filename
                            returns_basic_path = ac_dir / returns_basic_filename
                            dividends_path = ac_dir / dividends_filename

                            # Save the dataframes to pickle files
                            rets_df.to_pickle(returns_total_path)
                            rets_basic_df.to_pickle(returns_basic_path)
                            div_df.to_pickle(dividends_path)

                            LOG.info("Saved total returns to %s", returns_total_path)
                            LOG.info("Saved basic returns to %s", returns_basic_path)
                            LOG.info("Saved dividends to %s", dividends_path)

                            # Save the metadata to a JSON file and append provenance
                            try:
                                provenance["generated_files"].append(
                                    build_provenance_entry(
                                        asset_class=ac,
                                        sector=None,
                                        frequency=frequency,
                                        file_type="total_returns",
                                        path=str(returns_total_path),
                                        rows=(
                                            len(rets_df) if hasattr(rets_df, "__len__") else None
                                        ),
                                        meta=meta,
                                    )
                                )
                                provenance["generated_files"].append(
                                    build_provenance_entry(
                                        asset_class=ac,
                                        sector=None,
                                        frequency=frequency,
                                        file_type="basic_returns",
                                        path=str(returns_basic_path),
                                        rows=(
                                            len(rets_basic_df)
                                            if hasattr(rets_basic_df, "__len__")
                                            else None
                                        ),
                                        meta=meta_basic,
                                    )
                                )
                                provenance["generated_files"].append(
                                    build_provenance_entry(
                                        asset_class=ac,
                                        sector=None,
                                        frequency=frequency,
                                        file_type="dividends",
                                        path=str(dividends_path),
                                        rows=(len(div_df) if hasattr(div_df, "__len__") else None),
                                        meta=None,
                                    )
                                )
                            except Exception:
                                # Don't fail the run on provenance collection problems; log and continue.
                                LOG.debug("Could not append provenance for %s %s", ac, frequency)

                        except Exception as e:
                            LOG.error("Error computing %s returns for %s: %s", frequency, ac, e)

                # Equities flow -> info is a mapping sector -> path to tickers text file.
                # Use `elif` so equities processing is skipped when the JSON/CSV
                # branch above already handled this asset class.
                elif ac in ("equities", "us_equities"):
                    # Defensive: ensure info is a dict mapping sectors -> file paths.
                    if not isinstance(info, dict):
                        LOG.error("Unexpected equities resolver shape for %s: %r", ac, info)
                        continue
                    for sector, path in info.items():
                        # Load tickers from the resolved sector file.
                        tickers = load_tickers_from_txt(Path(path))
                        if not tickers:
                            # Warn but continue processing other sectors.
                            LOG.warning("No tickers found in %s for sector %s", path, sector)
                            continue
                        if args.dry_run:
                            LOG.info(
                                "Dry-run: would process sector %s -> %d tickers from %s",
                                sector,
                                len(tickers),
                                path,
                            )
                            continue
                        else:
                            try:
                                data = fetcher.fetch_yahoo_universal(
                                    tickers=tickers,
                                    start_date=args.start_date,
                                    end_date=args.end_date,
                                    frequency=frequency,
                                    data_types=["close", "adj_close", "dividends"],
                                    use_fallback=True,
                                    save_fallback=False,
                                )
                                if ac not in price_data:
                                    price_data[ac] = {}
                                if frequency not in price_data[ac]:
                                    price_data[ac][frequency] = {}
                                price_data[ac][frequency][sector] = data
                                LOG.info(
                                    "Fetched %s data for sector %s with %d entries",
                                    frequency,
                                    sector,
                                    len(data),
                                )
                            except Exception as e:
                                LOG.error(
                                    "Error fetching %s data for sector %s: %s", frequency, sector, e
                                )
                                if ac not in price_data:
                                    price_data[ac] = {}
                                if frequency not in price_data[ac]:
                                    price_data[ac][frequency] = {}
                                price_data[ac][frequency][sector] = None
                            LOG.info(
                                "Resolved sector %s -> %d tickers from %s",
                                sector,
                                len(tickers),
                                path,
                            )

                        # Implement the returns computation here
                        try:
                            freq = FREQUENCY_MAP.get(
                                frequency, "D"
                            )  # Default to 'D' if frequency not found

                            # Use string asset_label (ac) rather than args.asset_class
                            # which can be a list from argparse.
                            rets_df, div_df, meta = compute_returns_universal(
                                data,
                                method="arithmetic",
                                include_dividends=True,
                                asset_label=ac,
                                return_type="total_return",
                                freq=freq,
                                return_meta=True,
                            )
                            rets_basic_df, _, meta_basic = compute_returns_universal(
                                data,
                                method="arithmetic",
                                include_dividends=False,
                                asset_label=ac,
                                return_type="basic",
                                allow_adj_for_basic=True,
                                freq=freq,
                                return_meta=True,
                            )
                            LOG.info(
                                "Computed %s total returns for %s with %d entries",
                                frequency,
                                ac,
                                len(rets_df),
                            )
                            LOG.info(
                                "Computed %s basic returns for %s with %d entries",
                                frequency,
                                ac,
                                len(rets_basic_df),
                            )
                            LOG.info(
                                "Computed %s dividends for %s with %d entries",
                                frequency,
                                ac,
                                len(div_df),
                            )

                            # Populate inputs mapping so downstream fetch logic can use it.
                            # Save returns to output directory

                            # create the repo at asset class level if it doesn't exist
                            ac_dir = outputs_root / ac / sector / run_date
                            ac_dir.mkdir(parents=True, exist_ok=True)

                            # create the file names and paths
                            # Normalize filenames to include the asset class prefix
                            # so sector files are clearly associated with the
                            # asset class (matches asset-level naming above).
                            returns_total_filename = f"{ac}_{sector}_{freq}_total_returns.pkl"
                            returns_basic_filename = f"{ac}_{sector}_{freq}_basic_returns.pkl"
                            dividends_filename = f"{ac}_{sector}_{freq}_dividends.pkl"
                            returns_total_path = ac_dir / returns_total_filename
                            returns_basic_path = ac_dir / returns_basic_filename
                            dividends_path = ac_dir / dividends_filename

                            # Save the dataframes to pickle files
                            rets_df.to_pickle(returns_total_path)
                            rets_basic_df.to_pickle(returns_basic_path)
                            div_df.to_pickle(dividends_path)

                            LOG.info("Saved total returns to %s", returns_total_path)
                            LOG.info("Saved basic returns to %s", returns_basic_path)
                            LOG.info("Saved dividends to %s", dividends_path)

                            # Save the metadata to a JSON file
                            # Append provenance entries for these saved files (sector-level).
                            try:
                                provenance["generated_files"].append(
                                    build_provenance_entry(
                                        asset_class=ac,
                                        sector=sector,
                                        frequency=frequency,
                                        file_type="total_returns",
                                        path=str(returns_total_path),
                                        rows=(
                                            len(rets_df) if hasattr(rets_df, "__len__") else None
                                        ),
                                        meta=meta,
                                    )
                                )
                                provenance["generated_files"].append(
                                    build_provenance_entry(
                                        asset_class=ac,
                                        sector=sector,
                                        frequency=frequency,
                                        file_type="basic_returns",
                                        path=str(returns_basic_path),
                                        rows=(
                                            len(rets_basic_df)
                                            if hasattr(rets_basic_df, "__len__")
                                            else None
                                        ),
                                        meta=meta_basic,
                                    )
                                )
                                provenance["generated_files"].append(
                                    build_provenance_entry(
                                        asset_class=ac,
                                        sector=sector,
                                        frequency=frequency,
                                        file_type="dividends",
                                        path=str(dividends_path),
                                        rows=(len(div_df) if hasattr(div_df, "__len__") else None),
                                        meta=None,
                                    )
                                )
                            except Exception:
                                LOG.debug(
                                    "Could not append provenance for %s %s %s",
                                    ac,
                                    sector,
                                    frequency,
                                )

                        except Exception as e:
                            LOG.error(
                                "Error computing %s returns for sector %s: %s", frequency, sector, e
                            )

        # This skeleton stops here for dry-run/preparation. Actual fetch invocation
        # would follow (kept out-of-scope per repository conventions).

        # If requested, write provenance summary JSON containing generated files
        if args.write_provenance:
            try:
                prov_path = write_provenance_file(outputs_root, run_date, provenance)
                LOG.info("Wrote provenance to %s", prov_path)
            except Exception as e:
                LOG.error("Failed to write provenance file: %s", e)


if __name__ == "__main__":
    main()
