# 📈 Universal Returns Calculation Guide

## Overview

The Universal Returns Calculator (`compute_returns_universal.py`) provides a robust, production-ready solution for calculating asset returns across all asset classes and data formats in QuantInsightLab. It supports both single-asset and multi-ticker workflows, handles legacy and universal data formats, and ensures output consistency with the lab's data schema.

**Version:** 1.0 (Production-Ready, Metadata-Integrated)

---

## 🏗️ Architecture

### Core Function: `compute_returns_universal`

- **Input Standardization:** Uses `standardize_data` to align all input DataFrames to the universal schema.
- **Flexible Input Handling:** Accepts raw, legacy, or universal-format DataFrames.
- **Single & Multi-Ticker Support:** Automatically detects and processes both single-asset and group returns.
- **Return Calculation:** Supports arithmetic and log returns, with or without dividends, and frequency resampling.
- **Metadata Integration:** Designed to work with the shared `create_metadata` and `save_metadata` utilities for output documentation.

---

## 📋 Input Cases Handled

### 1. **Single Asset (Raw or Standardized)**
```python
from src.performance.compute_returns_universal import compute_returns_universal

# Example: Standardized price DataFrame
returns = compute_returns_universal(
    data=price_df,  # DataFrame with 'Date', 'Adj_Close', 'Close', etc.
    method='arithmetic',
    use_adjusted=True,
    include_dividends=True,
    asset_label='AAPL',
    freq='M'  # 'D', 'W', or 'M'
)
```

### 2. **Multi-Ticker (Wide or Universal Format)**
```python
# Example: Universal-format DataFrame (long format)
returns = compute_returns_universal(
    data=universal_df,  # DataFrame with 'Date', 'Ticker', 'Data_Type', 'Value'
    method='log',
    freq='M'
)
```

### 3. **Legacy Format (with Dividends)**
```python
# Example: Legacy DataFrame with 'Close', 'Dividends'
returns = compute_returns_universal(
    data=legacy_df,
    include_dividends=True,
    freq='M'
)
```

---

## ⚙️ Methodology & Processing Pipeline

### Step 1: **Input Standardization**
- All input DataFrames are passed through `standardize_data` to ensure compliance with the universal schema (see `data_schema.md`).
- Handles both wide and long formats, fills missing columns, and aligns dates.

### Step 2: **Return Calculation**
- For each asset/ticker:
  - Uses adjusted close if available, otherwise falls back to close price.
  - Optionally includes dividends for total return.
  - Supports both arithmetic and log return calculation.
  - Handles frequency resampling (daily, weekly, monthly).
- For multi-ticker DataFrames, returns are calculated for each ticker and combined into a single DataFrame.

### Step 3: **Output & Metadata**
- Output is a DataFrame with dates as index and tickers as columns (multi-ticker) or a single 'Return' column (single asset).
- Metadata is generated using `create_metadata` and saved with `save_metadata` for every output file.

---

## 🗃️ Output Format

### Single Asset Example
| Date       | Return  |
|------------|---------|
| 2025-06-30 | 0.0123  |
| 2025-07-31 | 0.0087  |

### Multi-Ticker Example
| Date       | BTC     | AAPL    | SP500   |
|------------|---------|---------|---------|
| 2025-06-30 | 0.0456  | 0.0123  | 0.0087  |
| 2025-07-31 | 0.0231  | 0.0098  | 0.0075  |

---

## 📝 Usage Examples

### Basic Usage
```python
from src.performance.compute_returns_universal import compute_returns_universal
from src.shared.data_loader import create_metadata, save_metadata

returns = compute_returns_universal(data=price_df, asset_label='AAPL', freq='M')
metadata = create_metadata(returns, asset_name='AAPL', source='Yahoo', frequency='monthly')
save_metadata(metadata, 'outputs/AAPL_monthly_returns_metadata.json')
```

### Multi-Ticker Workflow
```python
returns = compute_returns_universal(data=multi_df, freq='M')
metadata = create_metadata(returns, asset_name='us_equities', source='Yahoo', frequency='monthly')
save_metadata(metadata, 'outputs/us_equities_monthly_returns_metadata.json')
```

---

## 🛡️ Error Handling & Edge Cases
- Handles missing price/dividend columns gracefully (returns NaN or skips asset).
- Warns on ambiguous or incomplete input data.
- Returns empty DataFrame if no valid price data is found.

---

## 🚀 Production Readiness
- Fully tested with single and multi-ticker workflows.
- Integrated with shared metadata utilities for robust output documentation.
- Compliant with `data_schema.md` for all outputs.

---

## 📖 Additional Resources
- **Data Schema:** `docs/data_schema.md`
- **Standardization Utility:** `src/shared/standardize_data.py`
- **Metadata Utilities:** `src/shared/data_loader.py`
- **Returns Enhancement Notes:** `docs/future_enhancement.md`

---

**Maintainer:** Fatima Ezzahra Jabiri  
**Last Updated:** 2025-07-23
