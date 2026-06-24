"""
standardize_data.py

Standardizes and validates input DataFrames to match the universal schema defined in docs/data_schema.md.
Supports both single-asset and multi-ticker formats.
This module also provides conservative CPI resampling utilities used by the
backtester: `resample_cpi_to_target` and `cpi_inflation_factors`.

Author: Fatima Ezzahra Jabiri
Date: 2025-07-21
Updated: 2025-09-17

"""

import numpy as np
import pandas as pd

REQUIRED_COLUMNS = ["Date", "Adj_Close", "Close", "Dividends"]


def validate_input_data(df, required_columns=None, multi_ticker=False):
    """
    Validate input DataFrame for standardization.
    Checks for required columns, correct types, and ambiguous formats.
    Returns cleaned DataFrame and list of issues (if any).
    """
    issues = []
    df = df.copy()
    # Default required columns
    if required_columns is None:
        if multi_ticker:
            required_columns = ["Date"]
        else:
            required_columns = REQUIRED_COLUMNS
    # Check for required columns
    for col in required_columns:
        if col not in df.columns:
            issues.append(f"Missing required column: {col}")
    # Check for ambiguous columns
    ambiguous = [col for col in df.columns if col.lower() in ["date", "tradedate"]]
    if len(ambiguous) > 1:
        issues.append(f"Ambiguous date columns: {ambiguous}")
    # Check for duplicate rows
    if df.duplicated().any():
        issues.append("Duplicate rows detected")
    # Check for non-datetime date column
    if "Date" in df.columns:
        try:
            df["Date"] = pd.to_datetime(df["Date"])
        except Exception:
            issues.append("Date column could not be converted to datetime")
    # Check for unexpected types
    for col in df.columns:
        if df[col].dtype == object and col != "Date":
            try:
                df[col] = pd.to_numeric(df[col], errors="ignore")
            except Exception:
                issues.append(f"Column {col} could not be converted to numeric")
    return df, issues


def standardize_data(df, asset=None, source=None, frequency=None, multi_ticker=False):
    """
    Standardizes input DataFrame to universal schema.
    Fills missing columns, aligns dates, and validates format.

    Parameters
    ----------
    df : pd.DataFrame
        Input DataFrame (raw or legacy format).
    asset : str or None
        Asset name or ticker (for single asset).
    source : str or None
        Data source (e.g., 'Yahoo', 'Shiller').
    frequency : str or None
        Data frequency ('daily', 'monthly', etc.).
    multi_ticker : bool
        If True, expects multi-ticker columns (e.g., 'AAPL_Price').

    Returns
    -------
    pd.DataFrame
        Standardized DataFrame matching universal schema.
    """

    # Detect universal-format (long) data and pivot to wide format
    if set(["Ticker", "Data_Type", "Value"]).issubset(df.columns):
        # Ensure Date is datetime and drop duplicates before pivoting
        if "Date" in df.columns:
            df["Date"] = pd.to_datetime(df["Date"])
            subset_cols = ["Date", "Ticker", "Data_Type"]
            df = df.drop_duplicates(subset=subset_cols)
            df = df.set_index("Date")
            df = df.sort_index()
        if multi_ticker or df["Ticker"].nunique() > 1:
            # Pivot on both Ticker and Data_Type for multi-ticker
            df = df.pivot_table(
                index=df.index, columns=["Ticker", "Data_Type"], values="Value", aggfunc="first"
            )
            # Flatten columns: ('XOM', 'Adj_Close') -> 'XOM_Adj_Close', ('XOM', 'Close') -> 'XOM_Close', etc.
            df.columns = [f"{ticker}_{dtype}" for ticker, dtype in df.columns]
        else:
            # Single ticker: pivot as before, no renaming
            df = df.pivot_table(
                index=df.index, columns="Data_Type", values="Value", aggfunc="first"
            )
            df.columns.name = None

    df = df.copy()
    # Ensure Date is datetime and set as index
    if "Date" in df.columns:
        df["Date"] = pd.to_datetime(df["Date"])
        df = df.set_index("Date")
    elif df.index.name != "Date":
        df.index = pd.to_datetime(df.index)
        df.index.name = "Date"
    # Define required columns for single asset
    required_cols = REQUIRED_COLUMNS
    # For multi-ticker, check for columns like 'AAPL_Price', 'MSFT_Price', etc.
    if multi_ticker:
        tickers = set()
        for col in df.columns:
            if "_Adj_Close" in col or "_Close" in col:
                tickers.add(col.split("_")[0])
        # Ensure all required columns for each ticker
        for ticker in tickers:
            for suffix in REQUIRED_COLUMNS[1:]:
                colname = f"{ticker}_{suffix}"
                if colname not in df.columns:
                    df[colname] = np.nan
        # Reorder columns: group by ticker, order: Adj_Close, Close, Dividends, CPI
        ordered_cols = []
        for ticker in sorted(tickers):
            for suffix in REQUIRED_COLUMNS[1:]:
                colname = f"{ticker}_{suffix}"
                if colname in df.columns:
                    ordered_cols.append(colname)
        # Keep any extra columns at the end
        extra_cols = [col for col in df.columns if col not in ordered_cols]
        df = df[ordered_cols + extra_cols]
    else:
        for col in required_cols:
            if col not in df.columns:
                df[col] = np.nan
    # Add metadata columns if not present
    if not multi_ticker:
        if "Asset" not in df.columns and asset:
            df["Asset"] = asset
        if "Source" not in df.columns and source:
            df["Source"] = source
        if "Frequency" not in df.columns and frequency:
            df["Frequency"] = frequency
    # Sort by date
    df = df.sort_index()
    return df


def resample_cpi_to_target(
    cpi_series: pd.Series,
    target_index: pd.DatetimeIndex,
    method: str = "native",
    allow_impute: bool = False,
) -> pd.Series:
    """
    Align or resample a CPI series to a target index according to a conservative policy.

    Parameters
    ----------
    cpi_series : pd.Series
        CPI index series (positive numbers) with a DatetimeIndex.
    target_index : pd.DatetimeIndex
        Desired output index. May be higher-frequency (daily) or lower-frequency (monthly) than CPI.
    method : {'native','last','ffill','log_interp'}
        'native'   : return CPI unchanged (default, conservative)
        'last'     : downsample by taking the last CPI value in each target period
        'ffill'    : upsample by forward-filling the period-end CPI to all timestamps inside the period
        'log_interp': upsample by log-linear interpolation between CPI endpoints
    allow_impute : bool
            elif median_delta <= pd.Timedelta(days=95):
                target_freq = pd.offsets.MonthEnd()

    Returns
    -------
    pd.Series
        CPI series aligned to `target_index` when method != 'native', otherwise the original series.
    """
    if cpi_series is None:
        return None
    if not isinstance(cpi_series, pd.Series):
        raise TypeError("cpi_series must be a pandas Series")
    if not isinstance(cpi_series.index, pd.DatetimeIndex):
        raise TypeError("cpi_series must have a DatetimeIndex")
    if (cpi_series <= 0).any():
        raise ValueError("cpi_series must be positive")

    method = method or "native"
    method = method.lower()

    period_ends = cpi_series.groupby(
        pd.Grouper(freq=pd.offsets.MonthEnd(), label="right", closed="right")
    ).last()
    # Default native behavior: return unchanged series.
    # If the caller explicitly allows imputation and the CPI index does not
    # equal the target_index, perform the conservative forward-fill mapping
    # implemented in the 'ffill' branch so downstream code receives an
    # aligned CPI series instead of an unaligned one.
    if method == "native":
        if not allow_impute or cpi_series.index.equals(target_index):
            return cpi_series
        # Use the same conservative upsample logic as 'ffill'
        if len(cpi_series) == 0:
            return pd.Series(index=target_index, dtype=float)
        month_end = pd.offsets.MonthEnd()
        period_ends = cpi_series.groupby(
            pd.Grouper(freq=month_end, label="right", closed="right")
        ).last()
        try:
            prev_periods = target_index.to_period(month_end) - 1
            period_indexed = period_ends.copy()
            period_indexed.index = period_indexed.index.to_period(month_end)
            vals = period_indexed.reindex(prev_periods).values
        except Exception:
            merged = cpi_series.reindex(cpi_series.index.union(target_index)).sort_index()
            filled = merged.ffill().reindex(target_index)
            return filled

        out = pd.Series(vals, index=target_index, name=cpi_series.name)
        return out

    # Determine a target frequency alias from target_index (best-effort)
    # Use the median delta between consecutive target_index entries to guess freq
    if len(target_index) < 2:
        target_freq = None
    else:
        median_delta = pd.Series(target_index).diff().median()
        # convert to pandas offset string where reasonable
        if median_delta <= pd.Timedelta(days=1):
            target_freq = "D"
        elif median_delta <= pd.Timedelta(days=7):
            target_freq = "W"
        elif median_delta <= pd.Timedelta(days=31):
            target_freq = "M"
        elif median_delta <= pd.Timedelta(days=95):
            target_freq = "Q"
        else:
            target_freq = "A"

    # LAST: downsample by period endpoint
    if method == "last":
        if target_freq is None:
            # fallback: reindex by nearest previous
            out = cpi_series.reindex(target_index, method="ffill")
            return out
        grouped = cpi_series.groupby(
            pd.Grouper(freq=target_freq, label="right", closed="right")
        ).last()
        # Reindex to target_index; forward-fill small gaps if any
        out = grouped.reindex(target_index).ffill()
        return out

    # Imputation required for upsampling
    if method in {"ffill", "log_interp"} and not allow_impute:
        raise ValueError(f"CPI upsampling method '{method}' requires allow_impute=True")

    # Build a full timeline for interpolation/filling by using target_index
    if method == "ffill":
        # Conservative upsampling: map each target timestamp to the CPI at the
        # previous period's month-end. For example, any day in January maps to
        # the CPI observed at the end of December (lagged month-end).
        if len(cpi_series) == 0:
            return pd.Series(index=target_index, dtype=float)
        # Aggregate CPI to month-end endpoints using MonthEnd offset
        month_end = pd.offsets.MonthEnd()
        period_ends = cpi_series.groupby(
            pd.Grouper(freq=month_end, label="right", closed="right")
        ).last()

        # Compute the previous calendar month (as Period('M')) for each target timestamp.
        # Then reindex the aggregated month-end CPI by those Periods. This avoids
        # timezone or timestamp-flooring mismatches when reindexing by timestamps.
        try:
            prev_periods = target_index.to_period(month_end) - 1
            # Create a Period-indexed series from our month-end CPI values
            period_indexed = period_ends.copy()
            period_indexed.index = period_indexed.index.to_period(month_end)
            vals = period_indexed.reindex(prev_periods).values
        except Exception:
            # Fallback: conservative forward-fill from merged timeline
            merged = cpi_series.reindex(cpi_series.index.union(target_index)).sort_index()
            filled = merged.ffill().reindex(target_index)
            return filled

        out = pd.Series(vals, index=target_index, name=cpi_series.name)
        return out

    if method == "log_interp":
        # Log-linear interpolation between CPI endpoints
        log_cpi = np.log(cpi_series.dropna())
        # reindex to include target_index and interpolate in log-space
        comb = log_cpi.reindex(log_cpi.index.union(target_index)).sort_index()
        interp = comb.interpolate(method="time").reindex(target_index)
        out = np.exp(interp)
        return out

    raise ValueError(f"Unknown cpi resampling method: {method}")


def cpi_inflation_factors(cpi_series: pd.Series, periods: str = "M") -> pd.Series:
    """Return period inflation factors indexed by period end (I_t / I_{t-1} - 1).

    periods: pandas offset alias (e.g., 'M', 'Q', 'A')
    """
    if cpi_series is None:
        return None
    if not isinstance(cpi_series.index, pd.DatetimeIndex):
        raise TypeError("cpi_series must have a DatetimeIndex")
    # Map simple string aliases to offset objects when appropriate
    from pandas.tseries import offsets

    if isinstance(periods, str):
        p = periods.upper()
        if p in {"M", "ME"}:
            periods_offset = offsets.MonthEnd()
        elif p in {"Q"}:
            periods_offset = offsets.QuarterEnd()
        elif p in {"A", "Y"}:
            periods_offset = offsets.YearEnd()
        else:
            periods_offset = periods
    else:
        periods_offset = periods
    # Aggregate to period endpoints using last observation
    grouped = cpi_series.groupby(
        pd.Grouper(freq=periods_offset, label="right", closed="right")
    ).last()
    return grouped.pct_change()


# Example usage
if __name__ == "__main__":
    # Example: single asset
    data = pd.DataFrame(
        {
            "Date": ["2025-06-30", "2025-07-31"],
            "Price": [4500.12, 4550.34],
            "Dividend": [15.23, 15.45],
            "CPI": [305.12, 306.01],
        }
    )
    std_data = standardize_data(data, asset="S&P500", source="Shiller", frequency="monthly")
    print("Standardized single asset:")
    print(std_data)
    # Example: multi-ticker
    multi_data = pd.DataFrame(
        {
            "Date": ["2025-07-10", "2025-07-11"],
            "AAPL_Price": [195.23, 196.01],
            "AAPL_Dividend": [0.22, 0.0],
            "MSFT_Price": [345.12, 346.05],
            "MSFT_Dividend": [0.34, 0.0],
        }
    )
    std_multi = standardize_data(multi_data, frequency="daily", multi_ticker=True)
    print("Standardized multi-ticker:")
    print(std_multi)
