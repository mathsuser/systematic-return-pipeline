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


class FakeDF:
    def __init__(self, payload):
        self.payload = payload

    def to_pickle(self, path):
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(str(self.payload))

    def __len__(self):
        return len(self.payload)


def test_etf_flow_writes_outputs_and_provenance(tmp_path, monkeypatch):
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

    args = SimpleNamespace(
        missing_file=None,
        missing_dir=None,
        tickers=None,
        output_root=str(tmp_path / "out"),
        date="20250101",
        asset_class=["etf"],
        universe=None,
        start_date="1995-01-01",
        end_date=None,
        frequency=["daily"],
        workers=1,
        retries=1,
        force=False,
        dry_run=False,
        write_provenance=True,
    )

    monkeypatch.setattr(mod, "parse_args", lambda: args)
    monkeypatch.setattr(
        mod,
        "resolve_asset_class_to_tickers",
        lambda ac, u: {"etf": {"ticker_json_file": "/tmp/fake_etf.json"}},
    )

    class DummyFetcher:
        def fetch_yahoo_universal(self, **kwargs):
            return {"AAPL": [1, 2], "MSFT": [1, 2]}

    monkeypatch.setattr(mod, "UniversalYahooFetcher", lambda *args, **kwargs: DummyFetcher())

    def fake_compute(data, **kwargs):
        rt = kwargs.get("return_type")
        if rt == "total_return":
            return (FakeDF([1, 2]), FakeDF([1]), {"note": "meta"})
        else:
            return (FakeDF([1, 2]), {"note": "meta_basic"})

    monkeypatch.setattr(mod, "compute_returns_universal", fake_compute)

    mod.main()

    prov_path = Path(args.output_root) / f"provenance_{args.date}.json"
    assert prov_path.exists()
    prov = mod.json.loads(prov_path.read_text())
    assert "generated_files" in prov
