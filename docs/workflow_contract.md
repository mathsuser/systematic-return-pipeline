# Workflow Contract

## Business Problem

Convert public ETF and asset price data into clean, auditable return panels for
systematic investment research.

## Input Contract

The pipeline accepts one of:

1. A JSON universe file containing named groups of tickers.
2. A direct list of tickers from the CLI.
3. A named built-in universe.

Required run parameters:

- `universe` or `tickers`
- `frequency`: `daily`, `weekly`, or `monthly`
- `output-root`
- `start-date`, recommended
- `end-date`, optional

## Data Contract

Fetched market data should contain, where available:

- `Date`
- `Ticker`
- `Close`
- `Adj Close`
- `Dividends`
- `Volume`, optional

Missing dividends are treated as zero when calculating return panels that can
validly proceed without explicit cashflow records.

## Return Contract

The pipeline writes aligned panels:

- `basic_returns`: price-only returns
- `total_returns`: returns including dividends or adjusted-close effects
- `dividends`: dividend cashflow or dividend return panel, depending on source

All output panels must:

- use dates as the index
- use tickers as columns
- store decimal returns, not percentages
- be sorted ascending by date
- contain no duplicate dates
- include metadata with source, frequency, universe, date range, and dropped tickers

## Provenance Contract

Every successful run writes a provenance document containing:

- run timestamp
- input universe path or ticker list
- requested frequency
- start and end dates
- generated files
- failed or dropped tickers
- data source mode: live, cache, or mixed
- package version and git commit when available

## Failure Contract

The pipeline fails clearly when:

- no tickers are provided
- no valid data is returned
- output path is not writable
- requested frequency is unsupported
- return calculation cannot be performed

The pipeline should continue when:

- one ticker fails but others succeed
- dividends are missing
- live fetch fails but fallback cache is available

## Testing Contract

Tests cover:

- universe parsing
- mocked fetcher flows
- return calculation correctness
- metadata and provenance creation
- missing ticker handling
- dry-run behavior
