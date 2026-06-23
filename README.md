# Systematic Return Pipeline

Production-style return data pipeline for systematic investment research.

This mini-project is extracted from a larger research lab and focuses on one
business problem: converting public market price/dividend data into clean,
auditable return panels that can feed portfolio construction, factor research,
backtesting, and performance attribution workflows.

## What This Demonstrates

- Financial data engineering in Python
- Robust universe parsing and ticker resolution
- Market data fetching with cache-aware design
- Standardized basic, total-return, and dividend panels
- Metadata and provenance for research reproducibility
- CLI-driven research-to-production workflow
- Testable pipeline design with network-free fixtures

## Planned CLI Surface

```bash
python scripts/fetch_returns.py \
  --universe data/universe/multi_asset_etfs.json \
  --frequency monthly \
  --start-date 2010-01-01 \
  --output-root data/processed \
  --write-provenance
```

Additional utilities:

```bash
python scripts/resolve_tickers.py --universe data/universe/multi_asset_etfs.json
python scripts/inspect_returns.py data/processed/example/monthly_total_returns.pkl
```

## Quick Start

Install in editable mode:

```bash
python3 -m pip install -e ".[dev]"
```

Run a dry run:

```bash
python scripts/fetch_returns.py \
  --universe data/universe/multi_asset_etfs.json \
  --frequency monthly \
  --dry-run
```

Run a small live fetch:

```bash
python scripts/fetch_returns.py \
  --tickers SPY EFA IEF GLD BIL \
  --frequency monthly \
  --start-date 2020-01-01 \
  --output-root data/processed \
  --write-provenance
```

Inspect an output:

```bash
python scripts/inspect_returns.py data/processed/default/monthly/latest/monthly_total_returns.pkl
```

## Notebook Use Cases

The first guided pipeline use case is:

```text
notebooks/01_return_pipeline_market_data_demo.ipynb
```

It demonstrates the core market-data workflow using the bundled `IEF`
fallback cache:

1. load a small ETF universe,
2. inspect fallback-cache market data,
3. compute monthly basic and total returns,
4. save outputs with metadata and provenance,
5. inspect generated files,
6. optionally run a live Yahoo fetch.

The second guided application use case is:

```text
notebooks/02_multi_asset_allocation_demo.ipynb
```

It uses live Yahoo data for a broad ETF allocation, writes successful live data
back into the local fallback cache, then demonstrates a simple fixed-weight
monthly rebalanced portfolio workflow:

1. load `data/universe/multi_asset_allocation.json`,
2. fetch monthly prices/dividends from Yahoo Finance,
3. cache the successful live fetch under `data/raw/fallback_cache/`,
4. compute monthly total returns,
5. form fixed-weight portfolio returns,
6. compare wealth, CAGR, volatility, and max drawdown against benchmarks.

To use notebooks, install the optional notebook dependencies:

```bash
python3 -m pip install -e ".[dev,notebooks]"
.venv/bin/jupyter notebook notebooks/02_multi_asset_allocation_demo.ipynb
```

If Jupyter asks for a kernel, choose:

```text
systematic-return-pipeline (.venv)
```

Launching Jupyter from the repo `.venv` matters because the workflow depends on
packages installed there, including `yfinance`.

## Current Status

Functional first slice: universe parsing, Yahoo Finance fetching, frequency
normalization, basic/total/dividend return panels, metadata/provenance output,
and CLI entry points.

The repository also imports the richer QuantInsightLab return-pipeline surface:

- `src/return_pipeline/universal_yahoo_fetcher.py`
- `src/return_pipeline/compute_returns_universal.py`
- `src/return_pipeline/standardize_data.py`
- `src/return_pipeline/data_loader.py`
- `scripts/fetch_returns.py`
- `scripts/tools/ticker_resolver.py`
- `scripts/tools/inspect_pickle.py`
- `ops/run_all_fetches.sh`
- QIL return/fetcher tests and fixtures under `tests/`
- QIL source documentation under `docs/qil_original/`

The imported QIL code preserves the original behavior where possible, with
imports adapted from `src.*` to `return_pipeline.*`.

## Demo Fallback Cache

The repo includes a tiny fallback cache for `IEF` only:

```text
data/raw/fallback_cache/IEF_daily_cache.pkl
data/raw/fallback_cache/IEF_weekly_cache.pkl
data/raw/fallback_cache/IEF_monthly_cache.pkl
```

This demonstrates the cache contract without committing QIL's large local cache.
Additional cache files can be generated locally or copied into
`data/raw/fallback_cache/`, but bulk cache data should stay untracked.
