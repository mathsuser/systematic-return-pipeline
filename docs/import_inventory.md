# Imported QuantInsightLab Areas

This repo now carries the five requested QIL areas.

## 1. Universal Fetcher

Imported from:

- `QuantInsightLab/src/shared/universal_yahoo_fetcher.py`

Destination:

- `src/return_pipeline/universal_yahoo_fetcher.py`

Includes the original multi-format JSON parsing, Yahoo fetch flow, frequency
resampling, and fallback cache machinery.

## 2. Universal Return Calculator

Imported from:

- `QuantInsightLab/src/performance/compute_returns_universal.py`
- `QuantInsightLab/src/shared/standardize_data.py`
- `QuantInsightLab/src/shared/data_loader.py`
- `QuantInsightLab/src/performance/return_types/`

Destination:

- `src/return_pipeline/compute_returns_universal.py`
- `src/return_pipeline/standardize_data.py`
- `src/return_pipeline/data_loader.py`
- `src/return_pipeline/return_types/`

Imports were adapted from `src.shared.*` to `return_pipeline.*`.

## 3. Fetch CLI, Resolver, and Ops

Imported from:

- `QuantInsightLab/scripts/fetch_returns.py`
- `QuantInsightLab/scripts/tools/ticker_resolver.py`
- `QuantInsightLab/scripts/tools/inspect_pickle.py`
- `QuantInsightLab/ops/run_all_fetches.sh`

Destination:

- `scripts/fetch_returns.py`
- `scripts/tools/ticker_resolver.py`
- `scripts/tools/inspect_pickle.py`
- `ops/run_all_fetches.sh`

The main fetch script now imports `return_pipeline.universal_yahoo_fetcher` and
`return_pipeline.compute_returns_universal`.

## 4. Tests and Fixtures

Imported from:

- `QuantInsightLab/tests/returns_fetcher/`
- `QuantInsightLab/tests/compute_returns_universal/`
- `QuantInsightLab/tests/universal_yahoo_fetcher/`

Destination:

- `tests/returns_fetcher/`
- `tests/compute_returns_universal/`
- `tests/universal_yahoo_fetcher/`

Small public-safe fixtures were also copied under `data/raw/` and
`data/processed/`.

## 5. Documentation

Imported from:

- `docs/universal_fetcher_guide.md`
- `docs/universal_fetcher_walkthrough.md`
- `docs/compute_returns_universal_guide.md`
- `docs/data_schema.md`
- `docs/return_calculation_strategies.md`
- `scripts/README.md`
- `ops/README.md`
- relevant test READMEs

Destination:

- `docs/qil_original/`

These are original QIL docs and should be progressively rewritten for the
standalone public repository.
