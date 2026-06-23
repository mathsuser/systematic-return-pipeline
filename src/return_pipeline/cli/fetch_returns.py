"""Fetch-return CLI."""

from __future__ import annotations

import argparse
from pathlib import Path

from return_pipeline.contracts import Frequency, PipelineRequest
from return_pipeline.pipeline import run_pipeline


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch and compute systematic return panels.")
    parser.add_argument("--universe", type=Path, help="Path to a universe JSON file.")
    parser.add_argument("--tickers", nargs="+", help="Explicit tickers to fetch.")
    parser.add_argument("--frequency", choices=[f.value for f in Frequency], default="monthly")
    parser.add_argument("--start-date")
    parser.add_argument("--end-date")
    parser.add_argument("--output-root", type=Path, default=Path("data/processed"))
    parser.add_argument("--write-provenance", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    summary = run_pipeline(
        PipelineRequest(
            tickers=args.tickers or [],
            universe_path=args.universe,
            frequency=Frequency(args.frequency),
            start_date=args.start_date,
            end_date=args.end_date,
            output_root=args.output_root,
            write_provenance=args.write_provenance,
            dry_run=args.dry_run,
        )
    )
    print(summary.model_dump_json(indent=2))


if __name__ == "__main__":
    main()
