
# Scripts Directory Documentation

This README provides an overview of each script in the `scripts/` directory, describing its purpose, data sources, and usage for users and contributors. It also documents references for replication and links to further details in the `docs/` directory.

---

## Script List, Purpose, and Data Sources

### 1. `download_fama_french_data.py`
**Purpose:** Fetches Fama-French factor data from online sources for use in asset pricing and factor analysis. Outputs standardized data files for downstream analysis.
**Data Source:** [Kenneth French Data Library](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html)
**Replication:** See `docs/data_schema.md` and `docs/compute_returns_analysis.md` for details on factor data structure and usage.

### 2. `fetch_asset_class_data.py` (DECOMMISSIONED)
**Purpose:** Previously batch fetched price data and calculated returns for US equities sectors using sector ticker lists. This script is now decommissioned and replaced by the unified `scripts/fetch_returns.py` pipeline.
**Note:** For current workflows use `scripts/fetch_returns.py` and `ops/run_all_fetches.sh` for orchestration and provenance.

### 3. `fetch_index_etf_asset_universe.py` (DECOMMISSIONED)
**Purpose:** Previously batch fetched price data and calculated returns for index ETF tickers from `data/raw/asset_universe.json`. This script is decommissioned; index ETF returns are now produced by `scripts/fetch_returns.py`.
**Note:** Use `scripts/fetch_returns.py` for index ETF runs; `ops/run_all_fetches.sh` orchestrates a full-run.

### 4. `fetch_ssga_holdings.py`
**Purpose:** Fetches holdings data for SSGA (State Street Global Advisors) ETFs. Used for portfolio construction, holdings analysis, or ETF research.
**Data Source:** SSGA ETF holdings (see `data/README.md` for location and update status).
**Replication:** Refer to `docs/data_schema.md` for holdings data format.


### 5. `prepare_core_assets.py`
**Purpose:** Prepares and processes core asset data for use in analysis and reporting. May include data cleaning, formatting, or aggregation steps.
**Data Source:** Core asset files in `data/raw/core_assets/` and processed outputs in `data/processed/core_assets/`.
**Replication:** Refer to `data/README.md` and `docs/data_schema.md` for asset definitions and processing steps.

### 6. `sector_metrics.py`

**Purpose:** Calculates and reports key fundamental ratios for AI equity stocks, such as leverage, Asset turnover, Net margin. 
**Data Source:** Canonical processed returns in `data/raw/equities_fundamentals/` repo.



### 7. (NEW) `fetch_returns.py`
**Purpose:** Unified fetcher that resolves asset-class universes (ETF JSONs, per-sector ticker lists, or crypto manifests), fetches price series via the universal fetcher, computes returns (basic, dividends, total), and writes processed pickles into the canonical `data/processed/returns/` tree.
**Important behavior:** The script intentionally does NOT write or modify `data/raw/fallback_cache*` — cache maintenance is handled by a separate cache-management tool. It will inspect fallback cache directories to decide whether to fetch.
**Key flags (high-level):** `--missing-file`, `--missing-dir`, `--tickers`, `--asset-class`, `--universe`, `--frequency`, `--output-root`, `--date`, `--dry-run`, `--force`, `--write-provenance`.
**Outputs:** Frequency-tagged returns pickles (e.g. `us_equities/XLK/20250922/us_equities_XLK_D_basic_returns.pkl`) and paired metadata JSON files under `data/processed/returns/` by default. When `--write-provenance` is set a `provenance_{DATE}.json` is emitted summarizing inputs, generated files, and script versions.
**Usage / orchestration:** For full-run automation use `ops/run_all_fetches.sh` which calls `scripts/fetch_returns.py` across all asset classes, sectors and frequencies and writes run logs to `logs/fetcher_runs/`.

---

## Usage Notes
- All scripts are designed to be run from the project root for correct path resolution.
- Output files are saved in versioned directories for reproducibility.
- For batch workflows, ensure input files (e.g., ticker lists, asset universe JSON) are up to date.
- See each script for specific configuration options and dependencies.

---

## References for Replication and Further Details

- Data directory structure and sources: `data/README.md`
- Returns calculation and schema: `docs/compute_returns_analysis.md`, `docs/data_schema.md`
- Universal fetcher workflow: `docs/universal_fetcher_guide.md`, `docs/universal_fetcher_walkthrough.md`
- Asset universe and input formats: `data/raw/asset_universe.json`, `data/raw/us_equities_tickers_YYYYMMDD/`

For further details, refer to the inline comments in each script or the main project documentation in the `docs/` directory.

---

## Scripts/tools utilities
The `scripts/tools/` folder contains small utilities used by developers and the fetcher pipeline. Documented tools below.

### `scripts/tools/ticker_resolver.py` CLI
Checks tickers from the latest `us_equities_tickers_*` sets, the ETF manifest (e.g. `data/raw/index_etfs.json`), and the repo `crypto_list.json` against the `fallback_cache` and produces aggregated missing lists and optional CSV summaries.

Flags
- `--date YYYYMMDD` — use a specific run date for naming outputs.
- `--outputs-dir /path/to/dir` — override the default outputs directory.
- `--write-csv` — write a CSV summary to the outputs directory. CSV filename: `summary_{DATE}.csv`.
- `--write-per-universe` — emit per-universe missing files.

Example
```
python scripts/tools/ticker_resolver.py --date 20250920 --write-csv
```

Output files
- `data/outputs/fetcher_outputs_{DATE}/missing_all_{DATE}.txt`
- `data/outputs/fetcher_outputs_{DATE}/summary_{DATE}.csv` (if `--write-csv`)
- Per-universe files (if `--write-per-universe`): `data/outputs/fetcher_outputs_{DATE}/missing_by_universe/` e.g. `missing_us_equities_XLY_20250920.txt`, `missing_etfs_20250920.txt`, `missing_crypto_20250920.txt`.

### `scripts/tools/inspect_pickle.py`
Simple CLI helper to inspect a stored returns pickle and print quick metadata (shape, columns, date range) to stdout. Useful for quick validation of `data/processed/returns/` files.

Example
```
python scripts/tools/inspect_pickle.py data/processed/returns/us_equities/XLK/20250922/us_equities_XLK_D_basic_returns.pkl
```

Output: summary to stdout and exit code 0 on success.
