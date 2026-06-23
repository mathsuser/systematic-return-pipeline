# Demo Fallback Cache

This directory contains a tiny public-demo fallback cache copied from the
original QuantInsightLab workspace.

Included ticker:

- `IEF` at daily, weekly, and monthly frequencies

Purpose:

- demonstrate the fallback-cache file contract
- allow cache-loading examples without committing a large local cache
- keep the public repository small

The cache loader reads files named:

```text
{TICKER}_{frequency}_cache.pkl
{TICKER}_{frequency}_cache_metadata.json
```

For a larger local research run, populate this directory with additional ticker
files, but do not commit bulk cache data. The `.gitignore` only allows the small
`IEF` demo files.
