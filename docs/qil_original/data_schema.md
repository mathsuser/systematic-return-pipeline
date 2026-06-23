# Universal Data Schema for QuantInsightLab

## Purpose

This document defines the standard data structure for all asset classes in QuantInsightLab.  
It ensures consistency, scalability, and ease of use across all modules, scripts, and analyses.

---

## DataFrame Structure

All asset DataFrames should follow this schema:

| Column         | Type        | Description                                                                 |
|----------------|------------|-----------------------------------------------------------------------------|
| Date           | datetime    | Period-end date (index or column). Always in pandas datetime format.         |
| Asset          | str         | Asset name or ticker (e.g., 'S&P500', 'AAPL', 'BTC').                       |
| Source         | str         | Data source (e.g., 'Shiller', 'Yahoo', 'WorldBank', 'French Library').                        |
| Frequency      | str         | Data frequency ('daily', 'monthly', 'quarterly', etc.).                     |
| Price          | float       | Asset price (Close or equivalent).                                          |
| Adj Close      | float       | Adjusted close price (if available, e.g., Yahoo Finance).                   |
| Dividend       | float       | Dividend paid in period (if available).                                     |
| CPI            | float       | Consumer Price Index (for inflation adjustment, if available).              |
| ...            | ...         | Additional columns as needed (e.g., yields, rates, fundamentals).           |

- **Index:**  
  - Preferably set to `Date` for time series operations.
  - All dates should be aligned to period end (e.g., month-end for monthly data).

---




## File Naming Convention

- `{asset}_{frequency}_returns.pkl` for single asset returns (e.g., `sp500_monthly_returns.pkl`, `btc_daily_returns.pkl`)
- `{group}_{frequency}_returns.pkl` for group returns (e.g., `us_equities_daily_returns.pkl`)
- `{asset}_{frequency}_returns_metadata.json` for single asset metadata (e.g., `sp500_monthly_returns_metadata.json`)
- `{group}_{frequency}_returns_metadata.json` for group metadata (e.g., `us_equities_daily_returns_metadata.json`)
- For price and other data, use `{asset}_{frequency}.pkl` or `{group}_{frequency}.pkl` as before
- Avoid saving individual files for each ticker; aggregate all tickers in a group into one DataFrame per frequency.

---

## Folder Structure

```
data/
├── raw/
│   └── {asset_type}/{frequency}/
├── processed/
│   └── {asset_type}/{frequency}/
│       └── {asset}_{frequency}.pkl
│       └── {group}_{frequency}.pkl
│       └── {group}_{frequency}_metadata.json
```

---


## Metadata File Example (`{asset}_returns_metadata.json` or `{group}_returns_metadata.json`)

All metadata files must be created using the shared `create_metadata` and `save_metadata` utilities from `src/shared/data_loader.py`.

```json
{
  "asset": "S&P500",
  "source": "Shiller",
  "frequency": "monthly",
  "columns": ["Price", "Dividend", "CPI"],
  "last_update": "2025-07-23",
  "start_date": "2025-01-31",
  "end_date": "2025-07-31",
  "row_count": 7
}
```

### Metadata Keys
| Key         | Type      | Description                                                      |
|-------------|-----------|------------------------------------------------------------------|
| asset       | str       | Asset name, ticker, or group label                               |
| source      | str       | Data source (e.g., 'Shiller', 'Yahoo', etc.)                     |
| frequency   | str       | Data frequency ('daily', 'monthly', etc.)                        |
| columns     | list      | List of columns in the DataFrame                                 |
| last_update | str (date)| Date the metadata was generated (YYYY-MM-DD)                     |
| start_date  | str (date)| First date in the DataFrame (YYYY-MM-DD)                         |
| end_date    | str (date)| Last date in the DataFrame (YYYY-MM-DD)                          |
| row_count   | int       | Number of rows in the DataFrame                                  |

---

## Data Standardization Rules

- All DataFrames must include the columns above, with missing values filled as `NaN`.
- For assets without dividends, set `Dividend` to `NaN` or `0.0`.
- For assets without CPI, set `CPI` to `NaN`.
- Always document the source and frequency in metadata.

---


## Example DataFrame (Single Asset, Monthly Returns)

| Date       | Return  |
|------------|---------|
| 2025-06-30 | 0.0123  |
| 2025-07-31 | 0.0087  |

## Example DataFrame (Multi-Ticker, Monthly Returns)

| Date       | BTC     | AAPL    | SP500   |
|------------|---------|---------|---------|
| 2025-06-30 | 0.0456  | 0.0123  | 0.0087  |
| 2025-07-31 | 0.0231  | 0.0098  | 0.0075  |

## Example DataFrame (Single Asset, Monthly Price)

| Date       | Asset  | Source  | Frequency | Price   | Dividend | CPI    |
|------------|--------|---------|-----------|---------|----------|--------|
| 2025-06-30 | S&P500 | Shiller | monthly   | 4500.12 | 15.23    | 305.12 |
| 2025-07-31 | S&P500 | Shiller | monthly   | 4550.34 | 15.45    | 306.01 |

## Example DataFrame (Multi-Ticker, Daily Price)

| Date       | AAPL_Price | AAPL_Dividend | MSFT_Price | MSFT_Dividend | ... |
|------------|------------|---------------|------------|---------------|-----|
| 2025-07-10 | 195.23     | 0.22          | 345.12     | 0.34          | ... |
| 2025-07-11 | 196.01     | 0.00          | 346.05     | 0.00          | ... |

Example: `us_equities_daily_returns.pkl` contains all tickers in the US equities universe.

| Date       | AAPL     | MSFT    | GOOGL   | ... |
|------------|---------|---------|---------|-----|
| 2025-07-10 | 0.0123  | 0.0087  | 0.0091  | ... |
| 2025-07-11 | 0.0115  | 0.0079  | 0.0088  | ... |



## Usage Notes

- All modules and scripts should read and write DataFrames in this format.
- All metadata files must be created using the shared `create_metadata` and `save_metadata` utilities from `src/shared/data_loader.py`.
- When adding new assets, update the asset map and ensure compliance with this schema.
- Use metadata files for tracking updates, sources, and data coverage.

---

## Future Extensions

- Add columns for additional asset types (e.g., yields, fundamentals).
- Support for alternative frequencies (weekly, quarterly).
- Integration with automated update scripts and validation routines.

---

**Maintainer:** Fatima Ezzahra Jabiri  
**Last Updated:** 2025-07-12
