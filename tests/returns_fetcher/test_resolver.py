import importlib.util
import sys
from pathlib import Path


def load_module_from_path(path):
    spec = importlib.util.spec_from_file_location("fetch_returns", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["fetch_returns"] = mod
    spec.loader.exec_module(mod)
    return mod


def test_resolve_equities_and_etf(tmp_path):
    # Find scripts/fetch_returns.py by walking parents from the test file location
    def find_repo_script():
        p = Path(__file__).resolve()
        for parent in p.parents:
            candidate = parent / "scripts" / "fetch_returns.py"
            if candidate.exists():
                return candidate
        raise FileNotFoundError("Could not find scripts/fetch_returns.py in parents")

    repo_script = find_repo_script()
    mod = load_module_from_path(str(repo_script))

    # Copy fixtures into a temporary test workspace (tmp_path) and monkeypatch
    # the fetcher module's find_latest_file helper so the resolver reads the
    # test fixtures rather than repo files.
    base = Path(__file__).resolve().parent
    fixtures_dir = base / "fixtures" / "inputs"

    test_root = tmp_path / "test_env"
    processed = test_root / "data" / "processed"
    raw = test_root / "data" / "raw"
    processed.mkdir(parents=True, exist_ok=True)
    raw.mkdir(parents=True, exist_ok=True)

    # copy the XLK tickers fixture into the test processed folder
    src_sector = fixtures_dir / "20250101_XLK_tickers.txt"
    dst_sector = processed / "20250101_XLK_tickers.txt"
    dst_sector.write_text(src_sector.read_text())

    # copy ETF and crypto fixtures into raw
    (raw / "index_etfs.json").write_text((fixtures_dir / "index_etfs.json").read_text())
    (raw / "crypto_list.json").write_text((fixtures_dir / "crypto_list.json").read_text())

    # monkeypatch the module's find_latest_file to search our test_root instead
    def fake_find_latest(root: Path, pattern: str):
        # Search under our test processed/raw directories regardless of passed root
        if "etf" in pattern or "asset_universe" in pattern or "index_etf" in pattern:
            search_root = raw
        else:
            search_root = processed
        matches = sorted(search_root.glob(pattern))
        return matches[-1] if matches else None

    # Replace find_latest_file in the module with our fake implementation
    mod.find_latest_file = fake_find_latest

    # Now call resolver pointing to our test fixtures
    res = mod.resolve_asset_class_to_tickers("us_equities", ["XLK"])
    assert "us_equities" in res
    assert "XLK" in res["us_equities"]

    # ETF resolution should return the JSON path (from our raw fixture)
    res_etf = mod.resolve_asset_class_to_tickers("etf")
    assert "etf" in res_etf and "ticker_json_file" in res_etf["etf"]
