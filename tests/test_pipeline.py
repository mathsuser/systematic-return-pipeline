import pandas as pd

from return_pipeline.contracts import Frequency, PipelineRequest
from return_pipeline.fetcher import FetchResult
from return_pipeline.pipeline import run_pipeline


def test_pipeline_dry_run():
    summary = run_pipeline(
        PipelineRequest(tickers=["LQD", "HYG"], frequency=Frequency.monthly, dry_run=True)
    )

    assert summary.requested_tickers == ["LQD", "HYG"]
    assert summary.source_mode == "dry-run"


def test_pipeline_writes_outputs(monkeypatch, tmp_path):
    idx = pd.to_datetime(["2024-01-31", "2024-02-29", "2024-03-31"])

    def fake_fetch(self, tickers, start_date=None, end_date=None):
        close = pd.DataFrame({"LQD": [100.0, 101.0, 102.0]}, index=idx)
        adj = pd.DataFrame({"LQD": [100.0, 102.0, 104.0]}, index=idx)
        div = pd.DataFrame({"LQD": [0.0, 1.0, 1.0]}, index=idx)
        return FetchResult(
            close=close, adj_close=adj, dividends=div, source_mode="mock", failed_tickers=[]
        )

    monkeypatch.setattr("return_pipeline.fetcher.YahooFinanceFetcher.fetch", fake_fetch)

    summary = run_pipeline(
        PipelineRequest(
            tickers=["LQD"],
            frequency=Frequency.monthly,
            output_root=tmp_path,
            write_provenance=True,
        )
    )

    assert len(summary.generated_files) == 3
    assert (tmp_path / "default").exists()
