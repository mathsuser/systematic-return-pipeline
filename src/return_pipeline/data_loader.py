# src/data_loader.py
import json
import os
from datetime import datetime

import numpy as np
import pandas as pd
import yfinance as yf
from fredapi import Fred

"""
Module: data_loader.py
Purpose: Functions to load and preprocess financial data from various sources, including robust DataFrame alignment utilities.

Dependencies:
    - pandas
    - fredapi (for fetching Federal Funds Rate)
    - yfinance (for downloading BTC and other financial data)
    - numpy (for numerical operations)

Usage:
    - Load Shiller data, annual interest rates, Federal Funds Rate, gold prices, BTC prices, and bond yields.
    - Standardize asset DataFrames for unified analysis.
    - Merge multiple asset DataFrames into a single time-aligned DataFrame.
    - Convert annual rates to monthly rates.
    - Load and preprocess Fama-French 5-Factor data for both monthly and daily frequencies.
    - Align multiple DataFrames to the latest common date with no NaNs in essential columns using align_asset_dataframes().

Recent Updates:
    - 2025-08-26: Added align_asset_dataframes utility for robust DataFrame alignment across assets, now used in prepare_core_assets.py pipeline.
    - 2025-08-26: Updated documentation and workflow for robust NaN handling and DataFrame alignment.

Author: Fatima Ezzahra Jabiri
Created: 2025-06-04
Last updated: 2025-08-26
"""

# ------------------------------
# Stage 1: Raw Loaders
# ------------------------------

# Load data from yahoo finance

# --- Data Loaders ---


def fetch_yahoo_data(
    ticker, start_date, end_date=None, freq="MS", auto_adjust=False, include_dividends=True
):
    """
    Fetches monthly price and (optionally) dividend data for a Yahoo Finance ticker.

    Parameters:
        ticker (str): Yahoo Finance ticker symbol.
        start_date (str): Start date (YYYY-MM-DD).
        end_date (str or None): End date (YYYY-MM-DD), default today.
        freq (str): 'MS' for month start, 'M' for month end.
        auto_adjust (bool): If True, 'Close' is adjusted (total return); else raw close.
        include_dividends (bool): If True, include monthly dividends.

    Returns:
        pd.DataFrame: DataFrame with columns ['Price', 'Dividend'] (if available), indexed by month.
    """
    data = yf.download(
        ticker,
        start=start_date,
        end=end_date,
        auto_adjust=auto_adjust,
        progress=False,
        actions=include_dividends,
    )

    # Flatten MultiIndex columns (if any)
    if isinstance(data.columns, pd.MultiIndex):
        data.columns = [" ".join([str(i) for i in col if i]).strip() for col in data.columns.values]

    # Build column names (handles both single and multi-ticker cases)
    price_col = f"Close {ticker}" if f"Close {ticker}" in data.columns else "Close"
    dividend_col = f"Dividends {ticker}" if f"Dividends {ticker}" in data.columns else "Dividends"

    if price_col not in data.columns:
        raise ValueError(f"{price_col} not found in Yahoo data for {ticker}")

    # Resample price
    if freq == "MS":
        price = data[price_col].resample(freq).first()
    else:
        price = data[price_col].resample(freq).last()

    # Dividends (if requested and available)
    if include_dividends and dividend_col in data.columns:
        dividends = data[dividend_col].resample(freq).sum()
        df = pd.DataFrame({"Price": price, "Dividend": dividends})
    else:
        df = pd.DataFrame({"Price": price})

    df = df.loc[df.index >= pd.to_datetime(start_date)]
    if end_date:
        df = df.loc[df.index <= pd.to_datetime(end_date)]

    return df.dropna(subset=["Price"], how="all")


def pivot_asset_long_to_wide(df):
    # Assumes columns: ['Ticker', 'Data_Type', 'Value']
    wide = df.pivot_table(index=df.index, columns="Data_Type", values="Value", aggfunc="first")
    # Rename columns to match expected: 'Price', 'Adj Close', 'Dividend'
    wide = wide.rename(
        columns={"Close": "Price", "Adj_Close": "Adj Close", "Dividends": "Dividend"}
    )
    return wide


# Load Shiller data from an Excel file and process it
def shiller_data(filename):
    """
    Load Shiller data from the specified Excel file.
    Args:
        filename (str): Path to the Excel file containing Shiller data.
    Returns:
        pd.DataFrame: DataFrame containing the relevant Shiller data.
    """
    xls = pd.ExcelFile(filename)
    df = pd.read_excel(xls, sheet_name=xls.sheet_names[1], skiprows=7)
    relevant_cols = [
        "Date",
        "P",
        "D",
        "E",
        "CPI",
        "Fraction",
        "Rate GS10",
        "Price",
        "Dividend",
        "Price.1",
        "Earnings",
        "Earnings.1",
    ]
    df = df[relevant_cols]
    df = df.rename(
        columns={
            "Date": "DateStr",
            "Fraction": "DateDecimal",
            "Rate GS10": "10Y_Treasury_Rate",
            "Price": "Real P",
            "Dividend": "Real D",
            "Price.1": "Real TR P",
            "Earnings": "Real E",
            "Earnings.1": "Real TR Scaled E",
        }
    )
    data = df.dropna(subset=["DateStr", "DateDecimal"]).copy()
    data["Year"] = data["DateDecimal"].astype(int)
    data["Month"] = ((data["DateDecimal"] - data["Year"]) * 12 + 1).astype(int)
    data["Date"] = pd.to_datetime(
        dict(year=data["Year"], month=data["Month"], day=1)
    ) + pd.offsets.MonthEnd(0)
    data.set_index("Date", inplace=True)
    data.drop(columns=["Year", "Month", "DateStr", "DateDecimal"], inplace=True)
    return data


# Load Shiller annual interest rates from an Excel file
def shiller_annual_interest_rates(filename):
    """
    Load Shiller annual interest rates from the specified Excel file.
    Args:
        filename (str): Path to the Excel file containing Shiller annual interest rates.
    Returns:
        pd.DataFrame: DataFrame containing the relevant annual interest rates.
    """
    xls = pd.ExcelFile(filename)
    df = pd.read_excel(xls, sheet_name=xls.sheet_names[1], skiprows=7)
    df = df[["Unnamed: 0", "Unnamed: 4", "Unnamed: 7"]]
    df = df.rename(
        columns={
            "Unnamed: 0": "Year",
            "Unnamed: 4": "1Y_Nominal_Rate",
            "Unnamed: 7": "1Y_Real_Rate",
        }
    )
    df = df.dropna(subset=["Year"]).copy()
    df["Date"] = pd.to_datetime(df["Year"].astype(int), format="%Y") + pd.offsets.YearEnd(0)
    df.set_index("Date", inplace=True)
    df.drop(columns=["Year"], inplace=True)
    return df


# Load Federal Funds Rate data from FRED
# Note: This function requires the 'fredapi' package and a valid FRED API key.
# You can obtain an API key from the FRED website.
# https://fred.stlouisfed.org/
# Make sure to install the package using pip if you haven't already:
# pip install fredapi


def fetch_fedfunds_series(
    api_key: str, start_date: str = None, end_date: str = None, period: str = "monthly"
) -> pd.DataFrame:
    """
    Fetch the Federal Funds Rate series from FRED and calculate the specified rate.
    Args:
        api_key (str): FRED API key.
        start_date (str): Start date for the data in 'YYYY-MM-DD' format.
        end_date (str): End date for the data in 'YYYY-MM-DD' format.
        period (str): The period for the rate ('daily', 'monthly', 'quarterly', 'annually').
    Returns:
        pd.DataFrame: DataFrame containing the Federal Funds Rate and the specified rate.
    """
    period_map = {"daily": 365, "monthly": 12, "quarterly": 4, "annually": 1}
    if period not in period_map:
        raise ValueError("Period must be one of: 'daily', 'monthly', 'quarterly', 'annually'")
    periods_per_year = period_map[period]
    fred = Fred(api_key=api_key)
    data = fred.get_series("FEDFUNDS", observation_start=start_date, observation_end=end_date)
    df = data.to_frame(name="FEDFUNDS")
    df[f"{period}_rate"] = (1 + df["FEDFUNDS"] / 100) ** (1 / periods_per_year) - 1
    return df


def build_full_cash_return_series(
    df_shiller, df_annual_rates, df_fedfunds, spread=0.0, default_1870_rate=6.35
):
    """
    Build a full cash return series using Shiller data, annual interest rates, and Federal Funds data.
    Args:
        df_shiller (pd.DataFrame): Shiller data DataFrame.
        df_annual_rates (pd.DataFrame): Annual interest rates DataFrame.
        df_fedfunds (pd.DataFrame): Federal Funds data DataFrame.
        spread (float): Spread to apply to the rates.
        default_1870_rate (float): Default rate for 1870.
    Returns:
        pd.DataFrame: DataFrame containing the full cash return series.
    """
    df_annual = df_annual_rates.copy()
    first_row = pd.DataFrame(
        {"1Y_Nominal_Rate": [default_1870_rate]}, index=[pd.to_datetime("1870-01-31")]
    )
    df_annual = df_annual[df_annual.index <= "2011-12-31"]
    df_annual = pd.concat([first_row, df_annual])
    df_annual["Cash_Annual_Rate"] = (df_annual["1Y_Nominal_Rate"] - spread).clip(lower=0.0)
    # FIX: Resample to month-end instead of month-start
    df_monthly = df_annual.resample("ME").ffill()
    df_monthly["Cash_Monthly_Rate"] = (1 + df_monthly["Cash_Annual_Rate"] / 100) ** (1 / 12) - 1

    df_fedfunds_post2011 = df_fedfunds[df_fedfunds.index >= "2011-12-31"].copy()
    df_fedfunds_post2011["Cash_Annual_Rate"] = (df_fedfunds_post2011["FEDFUNDS"] - spread).clip(
        lower=0.0
    )
    df_fedfunds_post2011["Cash_Monthly_Rate"] = (
        df_fedfunds_post2011["monthly_rate"] - spread
    ).clip(lower=0.0)

    df_combined = pd.concat(
        [
            df_monthly[["Cash_Annual_Rate", "Cash_Monthly_Rate"]],
            df_fedfunds_post2011[["Cash_Annual_Rate", "Cash_Monthly_Rate"]],
        ]
    )
    df_combined = df_combined.sort_index()
    df_combined = df_combined[~df_combined.index.duplicated(keep="first")]
    df_combined = df_combined.reindex(df_shiller.index, method="ffill")
    return df_combined


# Load gold data from an Excel file and process it
def process_gold_data(filename):
    """
    Processes the gold data from a CSV or Excel file and filters it to start from 1871-01-01.
    Supports both .csv and .xls/.xlsx formats.
    Parameters:
        filename (str): Path to the gold data file (CSV or Excel).
    Returns:
        pd.DataFrame: Filtered DataFrame with gold prices from 1871 onwards.
    """
    import pandas as pd

    # Detect file type
    if filename.lower().endswith(".csv"):
        df = pd.read_csv(filename)
    else:
        xls = pd.ExcelFile(filename)
        df = pd.read_excel(xls, skiprows=1)
    # Rename columns for clarity
    df.columns = ["Date", "Gold Price"]
    # Convert 'Date' to datetime and set to end-of-month
    df["Date"] = pd.to_datetime(df["Date"]) + pd.offsets.MonthEnd(0)
    df.set_index("Date", inplace=True)
    # Filter to only include data from 1871-01-01 onwards
    df = df[df.index >= "1871-01-01"]
    return df


# Process bonds data


def process_bond_data(filename):
    """
    Processes the bond data from the given Excel file and filters it to start from 1870-01-01.

    Parameters:
        filename (str): Path to the Excel file containing bond data.

    Returns:
        pd.DataFrame: Filtered DataFrame with bond prices from 1870 onwards.
    """

    xls = pd.ExcelFile(filename)

    # Read the sheet, skipping header row if needed
    df = pd.read_excel(xls, skiprows=1)

    # Rename columns for clarity
    df = df.rename(columns={"date": "Date"})

    # Convert 'Date' to datetime format
    df["Date"] = pd.to_datetime(df["Date"])

    # Set 'Date' as index
    df.set_index("Date", inplace=True)

    return df


def resample_bond_data_monthly(df_daily):
    """
    Resamples daily bond yield data to month-start frequency using the first available value each month.

    Parameters:
        df_daily (pd.DataFrame): Daily bond yield data with columns like 'US1Y', 'US10Y', etc.

    Returns:
        pd.DataFrame: Monthly (start-of-month) resampled data with preserved NaNs.
    """
    df_daily = df_daily.copy()
    df_daily.index = pd.to_datetime(df_daily.index)

    # Use first non-NaN value of each month for each column
    df_monthly = df_daily.resample("MS").apply(
        lambda x: x.ffill().bfill().iloc[0] if not x.dropna().empty else np.nan
    )

    return df_monthly


def load_yield_curve_data(file_path, sheet_name="Sheet 1 - us_treasury_yields_da"):
    """
    Loads US Treasury par yields from Excel and formats them into a clean DataFrame.

    Returns:
        pd.DataFrame: DataFrame indexed by datetime with columns as tenors
    """
    raw = pd.read_excel(file_path, sheet_name=sheet_name)
    raw.columns = raw.iloc[0]
    raw = raw.drop(index=0)
    raw = raw.rename(columns={"date": "Date"})
    raw["Date"] = pd.to_datetime(raw["Date"])
    raw = raw.set_index("Date")
    return raw.apply(pd.to_numeric, errors="coerce")


def get_yields_on_date(yc_df, target_date):
    """
    Pulls Treasury yields on a given date, or nearest previous date if unavailable.

    Returns:
        yields (pd.Series): available yields
        missing (list): list of tenors with missing data
        used_date (pd.Timestamp): actual date used
    """
    target_date = pd.to_datetime(target_date)

    if target_date not in yc_df.index:
        # fallback to previous available date
        available_dates = yc_df.index[yc_df.index <= target_date]
        if available_dates.empty:
            raise ValueError("No available data before the requested date.")
        used_date = available_dates[-1]
        print(
            f"⚠️ No data for {target_date.date()}, using previous available date: {used_date.date()}"
        )
    else:
        used_date = target_date

    yields = yc_df.loc[used_date]
    available = yields.dropna()
    missing = list(yields[yields.isna()].index)

    print(f"\n✅ Yield Curve for {used_date.date()} (original request: {target_date.date()}):")
    print("Available tenors:")
    print(available)

    if missing:
        print("\n⛔ Missing tenors:")
        print(", ".join(missing))

    return available, missing, used_date


# Load any data from yahoo finance


# ------------------------------
# Stage 2: CPI Handling
# ------------------------------


def load_cpi_from_shiller(shiller_df, cpi_col="CPI"):
    """
    Extracts and cleans CPI from Shiller data.

    Parameters:
        shiller_df (pd.DataFrame): Full Shiller data.
        cpi_col (str): Name of the CPI column.

    Returns:
        pd.DataFrame: Clean CPI series with datetime index.
    """
    cpi = shiller_df[[cpi_col]].copy()
    cpi[cpi_col] = pd.to_numeric(cpi[cpi_col], errors="coerce")
    cpi[cpi_col] = cpi[cpi_col].interpolate(method="linear", limit_direction="both").ffill()
    return cpi


def merge_with_cpi(asset_df, cpi_df, cpi_col="CPI"):
    """
    Merges a CPI DataFrame into an asset DataFrame by date.

    Parameters:
        asset_df (pd.DataFrame): Asset price/dividend data.
        cpi_df (pd.DataFrame): Clean CPI series.
        cpi_col (str): CPI column name.

    Returns:
        pd.DataFrame: Asset data with CPI column added.
    """
    df = asset_df.merge(cpi_df[[cpi_col]], left_index=True, right_index=True, how="left")
    df[cpi_col] = pd.to_numeric(df[cpi_col], errors="coerce")
    df[cpi_col] = df[cpi_col].interpolate(method="linear", limit_direction="both").ffill()
    return df


# ------------------------------
# Stage 3: Asset Standardization
# ------------------------------


def standardize_asset_df(
    df,
    price_col,
    dividend_col=None,
    cpi_df=None,
    start_date=None,
    asset_label=None,
    source=None,
    frequency="monthly",
    dividend_mode="zero",  # "zero" (default) or "preserve"
):
    """
    Standardizes an asset DataFrame for unified analysis.
    Ensures output columns: ['Price', 'Dividend', 'Adj Close', 'Asset', 'Source', 'Frequency', 'CPI']
    """
    df = df.copy()
    df.index = pd.to_datetime(df.index)

    # Select and rename price
    df["Price"] = df[price_col]

    # Handle dividend column with mode
    if dividend_col and dividend_col in df.columns:
        df["Dividend"] = df[dividend_col]
        if dividend_mode == "zero":
            df["Dividend"] = df["Dividend"].fillna(0.0)
        # if "preserve", keep NaNs
    else:
        df["Dividend"] = 0.0 if dividend_mode == "zero" else np.nan

    # Keep only the relevant columns before merging CPI
    df = df[["Price", "Dividend"]]

    # Merge CPI
    if cpi_df is not None:
        df = merge_with_cpi(df, cpi_df)
    else:
        df["CPI"] = None

    # Trim by start date
    if start_date:
        df = df[df.index >= pd.to_datetime(start_date)]

    # Add asset label if specified
    df["Asset"] = asset_label if asset_label else None
    # Add source
    df["Source"] = source if source else None
    # Add frequency
    df["Frequency"] = frequency
    # Adj Close (default to Price)
    df["Adj Close"] = df["Price"]

    # Reorder columns to match expected output
    required_cols = ["Price", "Dividend", "Adj Close", "Asset", "Source", "Frequency", "CPI"]
    df = df[required_cols]

    return df


def standardize_rate_series(df, rate_col, cpi_df=None, asset_label=None, start_date=None):
    """
    Standardizes a rate-based DataFrame by including both decimal and percent versions of the rate.

    Parameters:
        df (pd.DataFrame): DataFrame with a rate column.
            IMPORTANT: The rate must be in monthly decimal form (e.g., 0.0048 for 0.48%).
        rate_col (str): Name of the column containing the rate.
        asset_label (str, optional): Name of the asset (e.g. 'Cash', '10Y Bond').
        start_date (str, optional): Optional date to trim data before.

    Returns:
        pd.DataFrame: DataFrame with columns ['Rate (decimal)', 'Rate (%)', 'Asset']
    """
    df = df.copy()
    df.index = pd.to_datetime(df.index)
    df = df[[rate_col]].copy()
    df["Monthly Rate (decimal)"] = df[rate_col]
    df["Monthly Rate (%)"] = df[rate_col] * 100
    df.drop(columns=[rate_col], inplace=True)

    # Merge CPI if provided
    # Merge CPI
    if cpi_df is not None:
        df = merge_with_cpi(df, cpi_df)

    if asset_label:
        df["Asset"] = asset_label
    if start_date:
        df = df[df.index >= pd.to_datetime(start_date)]
    return df


# ------------------------------
# Stage 4: Merging All Assets
# ------------------------------


def merge_standardized_assets(asset_dfs, cpi_df):
    """
    Merges multiple standardized asset DataFrames into a single time-aligned DataFrame,
    prefixing each column with its Asset label and placing CPI first.
    """
    renamed_dfs = []
    for df in asset_dfs:
        df = df.copy()
        asset_name = df["Asset"].iloc[0] if "Asset" in df.columns else "Unknown"
        df = df.drop(columns=["Asset"], errors="ignore")
        df.columns = [f"{asset_name} {col}" for col in df.columns]
        renamed_dfs.append(df)

    merged_df = pd.concat(renamed_dfs, axis=1, join="outer")

    if "CPI" not in merged_df.columns:
        merged_df = merged_df.join(cpi_df, how="left")

    merged_df.index = pd.to_datetime(merged_df.index)
    merged_df = merged_df.sort_index()

    # Reorder columns to put CPI first
    cols = merged_df.columns.tolist()
    if "CPI" in cols:
        cols.remove("CPI")
        merged_df = merged_df[["CPI"] + cols]

        # Remove duplicated CPI columns (keep only the main one)
    cpi_cols = [col for col in merged_df.columns if col.endswith("CPI") and col != "CPI"]
    merged_df.drop(columns=cpi_cols, inplace=True)

    # Reorder to put CPI first
    cols = merged_df.columns.tolist()
    if "CPI" in cols:
        cols.remove("CPI")
        merged_df = merged_df[["CPI"] + cols]

    return merged_df


# ------------------------------
# Stage : Rate Conversion Utility
# ------------------------------


def convert_annual_to_monthly_rate(
    df, annual_col, out_col="Monthly_Rate", method="linear", as_percent=False
):
    """
    Converts annual % rate to monthly rate.

    Parameters:
        df (pd.DataFrame): DataFrame with annual rate in percent (e.g., 5.2 for 5.2%).
        annual_col (str): Column name with annual rate.
        out_col (str): Output column name for monthly rate.
        method (str): 'compound' for exact, 'linear' for Shiller-style (annual / 12 / 100).
        as_percent (bool): If True, return in percent instead of decimal.

    Returns:
        pd.DataFrame: DataFrame with added monthly rate column.
    """
    df = df.copy()
    if method == "compound":
        monthly = (1 + df[annual_col] / 100) ** (1 / 12) - 1
    elif method == "linear":
        monthly = df[annual_col] / 1200
    else:
        raise ValueError("method must be 'compound' or 'linear'")

    df[out_col] = monthly * 100 if as_percent else monthly
    return df


# === File paths (flat structure for now) ===
RAW_FOLDER = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../data/raw"))
MONTHLY_FILE = os.path.join(RAW_FOLDER, "fama_french_5f_monthly.pkl")
DAILY_FILE = os.path.join(RAW_FOLDER, "fama_french_5f_daily.pkl")


def load_fama_french_5f(freq="monthly"):
    """
    Load Fama-French 5-Factor data from raw storage.

    Parameters
    ----------
    freq : str
        'monthly' or 'daily'

    Returns
    -------
    pandas.DataFrame
        Clean factor dataframe
    """
    if freq == "monthly":
        file_path = MONTHLY_FILE
    elif freq == "daily":
        file_path = DAILY_FILE
    else:
        raise ValueError("Frequency must be 'monthly' or 'daily'")

    print(f"Loading the {freq} returns in decimals - For percentages, multiply by 100!")
    df = pd.read_pickle(file_path)
    df = df.sort_index()

    return df


def load_returns_from_folder(data_folder, return_col="Monthly Return"):
    """
    Loads and concatenates return series from pickled files in a folder.

    Parameters
    ----------
    data_folder : str
        Path to the folder containing .pkl files for each asset.
    return_col : str
        Name of the column containing returns in each file.

    Returns
    -------
    pd.DataFrame
        DataFrame of returns (indexed by date, columns = tickers).
    """
    import os

    import pandas as pd

    files = [
        f for f in os.listdir(data_folder) if f.endswith(".pkl") and not f.endswith("_prices.pkl")
    ]
    rets_list = []

    for file in files:
        ticker = file.replace(".pkl", "")
        df = pd.read_pickle(os.path.join(data_folder, file))
        if return_col not in df.columns:
            print(f"Warning: '{return_col}' column not found in {file}")
            continue
        df_ticker = df[[return_col]].rename(columns={return_col: ticker})
        rets_list.append(df_ticker)

    rets_df = pd.concat(rets_list, axis=1, join="outer").sort_index()
    return rets_df


def create_metadata(df, asset_name, source, frequency="monthly"):
    """
    Create metadata dictionary for a standardized asset DataFrame.
    Handles empty DataFrames and NaT index values gracefully.
    """
    start_date = df.index.min()
    end_date = df.index.max()
    metadata = {
        "asset": asset_name,
        "source": source,
        "frequency": frequency,
        "columns": list(df.columns),
        "last_update": datetime.now().strftime("%Y-%m-%d"),
        "start_date": start_date.strftime("%Y-%m-%d") if pd.notnull(start_date) else None,
        "end_date": end_date.strftime("%Y-%m-%d") if pd.notnull(end_date) else None,
        "row_count": len(df),
    }
    return metadata


def save_metadata(metadata, out_path):
    """
    Save metadata dictionary as a JSON file.
    """
    with open(out_path, "w") as f:
        json.dump(metadata, f, indent=2)


# --- Comparison test for JSON metadata files ---
def compare_metadata_json(new_path, orig_path):
    """
    Compare two metadata JSON files and print differences.
    """
    with open(new_path) as f:
        new_meta = json.load(f)
    with open(orig_path) as f:
        orig_meta = json.load(f)
    print(f"\n=== METADATA COMPARISON: {new_path} vs {orig_path} ===")
    for key in orig_meta.keys():
        new_val = new_meta.get(key, "MISSING")
        orig_val = orig_meta[key]
        status = "✅ MATCH" if new_val == orig_val else "❌ DIFF"
        print(f"{key}:\n  New:  {new_val}\n  Orig: {orig_val}\n  Status: {status}\n")
    print("=== END ===")


### helpers:
#
#
#
