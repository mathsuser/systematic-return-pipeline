"""Pipeline orchestration."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from return_pipeline.contracts import PipelineRequest, PipelineRunSummary
from return_pipeline.fetcher import YahooFinanceFetcher
from return_pipeline.io import (
    build_metadata,
    write_metadata_and_provenance,
    write_return_panels,
)
from return_pipeline.returns import compute_return_panels
from return_pipeline.universe import flatten_universe, load_universe


def run_pipeline(request: PipelineRequest) -> PipelineRunSummary:
    """Run the public-data return pipeline."""
    tickers = list(request.tickers)
    universe_name = "default"

    if request.universe_path is not None:
        universe = load_universe(request.universe_path)
        tickers = flatten_universe(universe)
        universe_name = Path(request.universe_path).stem

    if not tickers:
        raise ValueError("Provide either --tickers or --universe.")

    if request.dry_run:
        return PipelineRunSummary(
            requested_tickers=tickers,
            successful_tickers=[],
            failed_tickers=[],
            generated_files=[],
            source_mode="dry-run",
        )

    fetcher = YahooFinanceFetcher()
    fetched = fetcher.fetch(
        tickers=tickers,
        start_date=request.start_date,
        end_date=request.end_date,
    )

    successful = [ticker for ticker in tickers if ticker not in fetched.failed_tickers]
    if not successful:
        raise ValueError("No valid ticker data returned.")

    panels = compute_return_panels(
        close=fetched.close[successful],
        adj_close=fetched.adj_close[successful],
        dividends=fetched.dividends[successful],
        frequency=request.frequency.value,
    )

    run_label = datetime.now().strftime("%Y%m%d")
    manifest = write_return_panels(
        panels=panels,
        output_root=request.output_root,
        universe_name=universe_name,
        frequency=request.frequency.value,
        run_label=run_label,
    )

    metadata = build_metadata(
        panels=panels,
        tickers=successful,
        frequency=request.frequency.value,
        source="Yahoo Finance",
    )
    provenance = {
        "input_universe": str(request.universe_path) if request.universe_path else None,
        "requested_tickers": tickers,
        "successful_tickers": successful,
        "failed_tickers": fetched.failed_tickers,
        "frequency": request.frequency.value,
        "start_date": request.start_date,
        "end_date": request.end_date,
        "source_mode": fetched.source_mode,
    }
    if request.write_provenance:
        write_metadata_and_provenance(manifest, metadata, provenance)

    return PipelineRunSummary(
        requested_tickers=tickers,
        successful_tickers=successful,
        failed_tickers=fetched.failed_tickers,
        generated_files=manifest.generated_files,
        source_mode=fetched.source_mode,
    )
