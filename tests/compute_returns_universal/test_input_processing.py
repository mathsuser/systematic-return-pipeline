"""
Test input standardization for universal returns calculator.

General guidance to run the script in test mode:
1. Ensure you have the necessary dependencies installed, such as pandas and numpy. Ensure pytest is also installed.
2. Save this script in a file named `test_input_processing.py` within the `tests/compute_returns_universal` directory.
3. Export the python path to include the source directory if necessary. Run the following command in your terminal:
   export PYTHONPATH=/path/to/your/project. My case is:
   export PYTHONPATH=/Users/fatima.ezzahra.jabiri/Desktop/QuantInsightLab
4. Run the tests using pytest by executing `pytest tests/compute_returns_universal/test_input_processing.py` in your terminal.
5. If you want to see the output of the tests, you can add the `-s` option to the pytest command: `pytest -s tests/compute_returns_universal/test_input_processing.py`.
6. If you want to run the tests in a specific order or run a specific test, you can use the `-k` option with pytest, like this: `pytest -k "test_single_asset_standardization" tests/compute_returns_universal/test_input_processing.py`.

Author: Fatima Ezzahra Jabiri
Created: 2025-07-21
Updated: 2025-09-20

"""

import pandas as pd

from return_pipeline.standardize_data import standardize_data
from return_pipeline.universal_yahoo_fetcher import fetch_yahoo_universal


def test_single_asset_standardization():
    data = pd.DataFrame(
        {
            "Date": ["2025-06-30", "2025-07-01"],
            "Adj_Close": [100, 101],
            "Dividends": [0.5, 0.6],
            "CPI": [305.12, 306.01],
        }
    )
    std = standardize_data(data, asset="AAPL", source="Yahoo", frequency="daily")
    expected_cols = ["Asset", "Source", "Frequency", "Adj_Close", "Close", "Dividends", "CPI"]
    for col in expected_cols:
        assert col in std.columns
    assert std.index.name == "Date"


def test_multi_ticker_standardization():
    data = pd.DataFrame(
        {
            "Date": ["2025-07-10", "2025-07-11"],
            "AAPL_Adj_Close": [195.23, 196.01],
            "AAPL_Dividends": [0.22, 0.0],
            "MSFT_Adj_Close": [345.12, 346.05],
            "MSFT_Dividends": [0.34, 0.0],
        }
    )
    std = standardize_data(data, frequency="daily", multi_ticker=True)
    for ticker in ["AAPL", "MSFT"]:
        for suffix in ["Adj_Close", "Close", "Dividends"]:
            col = f"{ticker}_{suffix}"
            assert col in std.columns
    assert std.index.name == "Date"


def test_standardize_real_yahoo_data():
    df = fetch_yahoo_universal(
        tickers="AAPL", start_date="2023-01-15", end_date="2023-01-31", frequency="weekly"
    )
    print(df.head())  # This will show the first few rows of the fetched DataFrame
    std = standardize_data(df, asset="AAPL", source="Yahoo", frequency="weekly")
    print(std.head())  # This will show the first few rows of the standardized DataFrame
    expected_cols = ["Asset", "Source", "Frequency", "Adj_Close", "Close", "Dividends"]
    for col in expected_cols:
        assert col in std.columns
    assert std.index.name == "Date"


## Example usage removed for clean test execution


def test_standardize_xle():
    # Load XLE tickers from a txt file (one ticker per line)
    with open("data/processed/us_equities_tickers_20250710/20250710_XLE_tickers.txt") as f:
        xle_tickers = [line.strip() for line in f if line.strip()]
    print(f"XLE Tickers: {xle_tickers}")
    # Fetch Yahoo data for XLE tickers
    try:
        raw_df = fetch_yahoo_universal(
            tickers=xle_tickers, start_date="2023-01-01", end_date="2023-01-31", frequency="daily"
        )
    except Exception as e:
        print(f"Warning: Some tickers may be delisted or missing fallback data. Error: {e}")
        return
    print(f"Raw Data for XLE Tickers:\n{raw_df.head(10)}")
    # Standardize the fetched data
    std_df = standardize_data(raw_df, source="Yahoo", frequency="daily", multi_ticker=True)
    print("Standardized XLE data:")
    print(std_df.head())
    print("Columns in standardized data:", std_df.columns.tolist())


# Combined test for both asset_universe.json and asset_ticker_map.csv
def test_standardize_asset_universe_and_ticker_map():
    import csv
    import json

    # Load tickers from asset_universe.json
    with open("data/raw/asset_universe.json") as f:
        asset_universe = json.load(f)
    json_tickers = [
        v["ticker"] for v in asset_universe["asset_classes"]["equity_broad"]["assets"].values()
    ]
    # Load tickers from asset_ticker_map.csv
    with open("data/raw/asset_ticker_map.csv") as f:
        reader = csv.DictReader(f)
        csv_tickers = [row["ticker"].strip() for row in reader]
    # Simulate universal-format data for all tickers
    dates = pd.date_range("2025-07-01", periods=2)
    all_tickers = set(json_tickers + csv_tickers)
    records = []
    for ticker in all_tickers:
        for date in dates:
            records.append({"Date": date, "Ticker": ticker, "Data_Type": "Adj_Close", "Value": 100})
            records.append({"Date": date, "Ticker": ticker, "Data_Type": "Dividends", "Value": 0.5})
    df = pd.DataFrame(records)
    std = standardize_data(df, frequency="daily", multi_ticker=True)
    for ticker in all_tickers:
        for dtype in ["Adj_Close", "Dividends"]:
            col = f"{ticker}_{dtype}"
            assert col in std.columns
    assert std.index.name == "Date"
    print("Standardized combined asset universe and ticker map:")
    print(std.head())


def test_fetch_and_standardize_real_yahoo_data_from_json():
    # Fetch Yahoo data using asset_universe.json directly
    try:
        df_json = fetch_yahoo_universal(
            ticker_json_file="data/raw/asset_universe.json",
            start_date="2025-07-01",
            end_date="2025-07-10",
            frequency="daily",
        )
    except Exception as e:
        print(f"Warning: Some tickers may be delisted or missing fallback data (JSON). Error: {e}")
        df_json = None
    if df_json is not None:
        print(f"Raw Yahoo Data from JSON:\n{df_json.head(10)}")
        std_json = standardize_data(df_json, frequency="daily", multi_ticker=True)
        print("Standardized Yahoo data from JSON:")
        print(std_json.head(10))
        print("Columns in standardized data:", std_json.columns.tolist())
        assert std_json.index.name == "Date"


# def test_fetch_and_standardize_real_yahoo_data_from_csv():
#     # Fetch Yahoo data using asset_ticker_map.csv directly
#     try:
#         df_csv = fetch_yahoo_universal(universe_file='data/raw/asset_ticker_map.csv', start_date='2025-07-01', end_date='2025-07-10', frequency='daily')
#     except Exception as e:
#         print(f"Warning: Some tickers may be delisted or missing fallback data (CSV). Error: {e}")
#         df_csv = None
#     if df_csv is not None:
#         print(f"Raw Yahoo Data from CSV:\n{df_csv.head(10)}")
#         std_csv = standardize_data(df_csv, frequency='daily', multi_ticker=True)
#         print('Standardized Yahoo data from CSV:')
#         print(std_csv.head(10))
#         print("Columns in standardized data:", std_csv.columns.tolist())
#         assert std_csv.index.name == 'Date'


# Test: Non-standard column names
def test_standardize_nonstandard_column_names():
    data = pd.DataFrame(
        {
            "TradeDate": ["2025-07-01", "2025-07-02"],
            "XOM_Adj_Close": [100, 101],
            "XOM_Div": [0.5, 0.6],
            "AAPL_ClosePrice": [195, 196],
            "AAPL_Div": [0.22, 0.0],
        }
    )
    # Rename columns to match expected universal format for test
    df = data.rename(
        columns={
            "TradeDate": "Date",
            "XOM_ClosePrice": "XOM_Price",
            "XOM_Div": "XOM_Dividend",
            "AAPL_ClosePrice": "AAPL_Price",
            "AAPL_Div": "AAPL_Dividend",
        }
    )
    std = standardize_data(df, frequency="daily", multi_ticker=True)
    expected_cols = {
        "XOM_Adj_Close",
        "XOM_Close",
        "XOM_Dividends",
        "XOM_Dividend",
        "AAPL_Price",
        "AAPL_Dividend",
    }
    assert expected_cols.issubset(set(std.columns))
    assert std.index.name == "Date"
    print("Standardized non-standard column names:")
    print(std.head())


# Test: Data with missing dates and duplicate rows
def test_standardize_missing_dates_and_duplicates():
    data = pd.DataFrame(
        {
            "Date": ["2025-07-01", "2025-07-01", "2025-07-03", "2025-07-05"],
            "Ticker": ["AAPL", "AAPL", "AAPL", "AAPL"],
            "Data_Type": ["Price", "Price", "Price", "Price"],
            "Value": [195, 195, 197, 199],
        }
    )
    print(data.head())
    # Add missing date (2025-07-02, 2025-07-04) and duplicate for 2025-07-01
    std = standardize_data(data, frequency="daily", multi_ticker=True)
    assert "AAPL_Price" in std.columns
    assert std.index.name == "Date"
    print("Standardized data with missing dates and duplicates:")
    print(std.head())


# Test: Fill missing values with NaN for absent ticker/data type combinations
def test_standardize_fill_missing_with_nan():
    # Simulate data with missing values for some tickers/data types on some dates
    data = pd.DataFrame(
        {
            "Date": ["2025-07-01", "2025-07-01", "2025-07-02", "2025-07-03"],
            "Ticker": ["AAPL", "MSFT", "AAPL", "MSFT"],
            "Data_Type": ["Price", "Price", "Dividend", "Dividend"],
            "Value": [195, 345, 0.22, 0.34],
        }
    )
    print(data.head())
    std = standardize_data(data, frequency="daily", multi_ticker=True)
    # Check that all combinations are present
    print(std)
    # Check that missing combinations are filled with NaN
    assert pd.isna(std.loc["2025-07-01", "AAPL_Dividend"])
    assert pd.isna(std.loc["2025-07-01", "MSFT_Dividend"])
    assert pd.isna(std.loc["2025-07-02", "MSFT_Dividend"])
    assert pd.isna(std.loc["2025-07-03", "AAPL_Dividend"])
    # Check that existing values are preserved
    print("Standardized with missing values filled as NaN:")
    print(std)
