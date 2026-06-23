# Pipeline Design

```text
Universe JSON / CLI tickers
        |
        v
Ticker resolution and validation
        |
        v
Market data fetcher
  - live public data
  - local fallback cache
        |
        v
Schema standardization
        |
        v
Return calculation
  - basic returns
  - total returns
  - dividends
        |
        v
Output writer
  - parquet/pickle/csv panels
  - metadata
  - provenance
        |
        v
Portfolio research / factor models / backtests
```

This repository intentionally stops at portfolio-ready return panels. Downstream
portfolio optimization and attribution workflows should consume these outputs as
inputs.
