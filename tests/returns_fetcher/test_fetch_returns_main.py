"""
Tests passed as of 2025-09-22
"""

import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace


def load_module_from_path(path):
    spec = importlib.util.spec_from_file_location("fetch_returns", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["fetch_returns"] = mod
    spec.loader.exec_module(mod)
    return mod


class DummyFetcher:
    def __init__(self):
        self.calls = []

    def fetch_yahoo_universal(self, **kwargs):
        # record the call and return a small fake dataframe-like list
        self.calls.append(kwargs)
        return [{"ticker": "DUMMY", "close": 1.0}]


def test_main_dry_run(tmp_path, monkeypatch):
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

    # Prepare args: asset_class etf, dry-run True
    args = SimpleNamespace(
        missing_file=None,
        missing_dir=None,
        tickers=None,
        output_root=str(tmp_path / "out"),
        date=None,
        asset_class=["etf"],
        universe=None,
        start_date="1995-01-01",
        end_date=None,
        frequency=["daily"],
        workers=1,
        retries=1,
        force=False,
        dry_run=True,
        write_provenance=False,
    )

    # Monkeypatch parse_args to return our args and resolver to return a fake path
    monkeypatch.setattr(mod, "parse_args", lambda: args)
    monkeypatch.setattr(
        mod,
        "resolve_asset_class_to_tickers",
        lambda ac, u: {"etf": {"ticker_json_file": "/tmp/fake_etf.json"}},
    )

    # Run main (should not raise)
    mod.main()


def test_main_fetch_calls_fetcher(tmp_path, monkeypatch):
    # Load module from repository scripts/ path
    repo_script = Path(__file__).resolve().parents[2] / "scripts" / "fetch_returns.py"
    mod = load_module_from_path(str(repo_script))

    # Prepare args: asset_class etf, dry-run False
    args = SimpleNamespace(
        missing_file=None,
        missing_dir=None,
        tickers=None,
        output_root=str(tmp_path / "out"),
        date=None,
        asset_class=["etf"],
        universe=None,
        start_date="1995-01-01",
        end_date=None,
        frequency=["daily"],
        workers=1,
        retries=1,
        force=False,
        dry_run=False,
        write_provenance=False,
    )

    monkeypatch.setattr(mod, "parse_args", lambda: args)
    monkeypatch.setattr(
        mod,
        "resolve_asset_class_to_tickers",
        lambda ac, u: {"etf": {"ticker_json_file": "/tmp/fake_etf.json"}},
    )

    dummy = DummyFetcher()
    monkeypatch.setattr(mod, "UniversalYahooFetcher", lambda *args, **kwargs: dummy)

    # Run main (should call the dummy fetcher without raising)
    mod.main()

    # Ensure a fetch call was recorded
    assert len(dummy.calls) >= 1
