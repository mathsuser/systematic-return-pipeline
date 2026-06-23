"""Ticker-resolution CLI."""

from __future__ import annotations

import argparse

from return_pipeline.universe import flatten_universe, load_universe


def main() -> None:
    parser = argparse.ArgumentParser(description="Resolve tickers from a universe file.")
    parser.add_argument("--universe", required=True)
    args = parser.parse_args()

    for ticker in flatten_universe(load_universe(args.universe)):
        print(ticker)


if __name__ == "__main__":
    main()
