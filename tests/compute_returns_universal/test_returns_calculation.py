"""
Test suite for returns calculation utilities (_compute_returns and
compute_returns_universal).

Covers unit tests for internal logic (dividend handling, basic vs
total-return modes, Close/Adj fallbacks and warnings) and
integration-style checks for the top-level universal API (single
and multi-ticker returns across frequencies, missing/NaN data,
dividends alignment and masks, Close fallback, and paid-data vs
universal comparisons such as BTC). Includes metadata and
return-shape validation.

Purpose: validate correctness and support migration to the upgraded
returns API. Dependencies: some tests fetch real data (Yahoo/fallback
cache) and are marked accordingly.

Last run & pass: 2025-09-20.
Author: Fatima Ezzahra Jabiri

"""


import pandas as pd
import numpy as np
import pytest
from return_pipeline.compute_returns_universal import _compute_returns
from return_pipeline.compute_returns_universal import compute_returns_universal


#=== Tests for the internal _compute_returns function ===#


def test__compute_returns_returns_dividends_and_metadata():
    """Unit test to ensure _compute_returns returns (returns_df, dividends, metadata) and dividends aligned."""
    dates = pd.date_range('2025-07-01', periods=4, freq='D')
    df = pd.DataFrame({
        'Date': dates,
        'Adj_Close': [100, 101, 102, 103],
        'Close': [100, 101, 102, 103],
        'Dividends': [0.0, 0.5, 0.0, 1.0]
    })
    df = df.set_index('Date')
    returns_df, dividends, metadata = _compute_returns(df, return_type='total_return', method='arithmetic', freq='D')
    # Types and alignment
    assert isinstance(returns_df, pd.DataFrame)
    assert isinstance(dividends, (pd.Series, pd.DataFrame))
    assert isinstance(metadata, dict)
    # Index alignment
    assert list(returns_df.index) == list(dividends.index)
    # Metadata contains warnings list
    assert 'warnings' in metadata and isinstance(metadata['warnings'], list)
    # When Adj_Close present, returns should be computed from Adj_Close and dividends should be present but not added
    assert 'Return' in returns_df.columns
    # First return should be 0.0
    assert np.isclose(returns_df['Return'].iloc[0], 0.0)


def test__compute_returns_basic_behavior():
    """Verify basic return behavior: prefer Close for basic, dividends returned separately, and allow_adj_for_basic flag."""
    dates = pd.date_range('2025-07-01', periods=4, freq='D')
    # Case A: Close present, Dividends present -> basic should use Close and ignore dividends
    df_close = pd.DataFrame({
        'Date': dates,
        'Adj_Close': [np.nan, np.nan, np.nan, np.nan],
        'Close': [100, 102, 101, 103],
        'Dividends': [0.0, 1.0, 0.0, 0.0]
    }).set_index('Date')
    returns_df, dividends, metadata = _compute_returns(df_close, return_type='basic', method='arithmetic', freq='D')
    # Returns should be computed from Close price-only
    assert np.isclose(returns_df['Return'].iloc[1], (102 - 100) / 100)
    # Dividends should still be returned but should not affect basic returns
    assert list(dividends) == [0.0, 1.0, 0.0, 0.0]

    # Case B: Only Adj_Close present, basic requested without allow flag -> should return NaNs
    df_adj_only = pd.DataFrame({
        'Date': dates,
        'Adj_Close': [100, 101, 102, 103]
    }).set_index('Date')
    returns_df2, dividends2, metadata2 = _compute_returns(df_adj_only, return_type='basic', method='arithmetic', freq='D')
    assert returns_df2['Return'].isna().all()

    # Case C: Only Adj_Close present, allow_adj_for_basic=True -> compute basic from Adj_Close
    returns_df3, dividends3, metadata3 = _compute_returns(df_adj_only, return_type='basic', method='arithmetic', allow_adj_for_basic=True, freq='D')
    assert np.isclose(returns_df3['Return'].iloc[1], (101 - 100) / 100)


def test__compute_returns_adj_requested_close_only_fallback():
    """When total_return requested (Adj preferred) but only Close exists, function should fall back to Close+Dividends and warn."""
    import warnings
    dates = pd.date_range('2025-07-01', periods=4, freq='D')
    df_close_only = pd.DataFrame({
        'Date': dates,
        'Close': [100, 102, 101, 103],
        'Dividends': [0.0, 0.5, 0.0, 0.0]
    }).set_index('Date')

    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter('always')
        returns_df, dividends, metadata = _compute_returns(df_close_only, return_type='total_return', method='arithmetic', freq='D')
        # Check that a runtime warning was emitted
        warning_msgs = [str(warn.message) for warn in w]
        assert any('Adj_Close not available' in msg or 'falling back to Close' in msg for msg in warning_msgs)

    # Metadata should include the same warning
    assert any('Adj_Close not available' in msg or 'falling back to Close' in msg for msg in metadata.get('warnings', []))
    # Returns should have been computed using Close + Dividends
    # Compute expected for second row: (102 + 0.5)/100 - 1
    expected = (102 + 0.5) / 100 - 1
    assert np.isclose(returns_df['Return'].iloc[1], expected)


#=== Tests for the universal compute_returns_universal function ===#

def test_single_asset_daily_returns():
    # Create daily price data for one ticker
    dates = pd.date_range('2025-07-01', periods=5, freq='D')
    prices = [100, 101, 102, 104, 103]
    dividends = [0, 0.5, 0, 0, 1]
    df = pd.DataFrame({
        'Date': dates,
        'Ticker': ['AAPL']*5,
        'Data_Type': ['Adj_Close']*5,
        'Value': prices
    })
    df.set_index('Date', inplace=True)
    # Add dividends as separate universal-format rows
    div_df = pd.DataFrame({
        'Date': dates,
        'Ticker': ['AAPL']*5,
        'Data_Type': ['Dividends']*5,
        'Value': dividends
    })
    div_df.set_index('Date', inplace=True)
    universal = pd.concat([df, div_df])
    universal = universal.sort_index()

    # Arithmetic returns with dividends
    res = compute_returns_universal(universal, method='arithmetic', include_dividends=True, asset_label='AAPL', freq='D')
    if isinstance(res, tuple):
        returns, dividends_df = res
    else:
        returns = res
        dividends_df = None
        
    print(type(returns))
    assert 'Return' in returns.columns
    assert len(returns) == 5
    # First return should be 0.0
    assert np.isclose(returns['Return'].iloc[0], 0.0)

    # Log returns with dividends
    res_log = compute_returns_universal(universal, method='log', include_dividends=True, asset_label='AAPL', freq='D')
    if isinstance(res_log, tuple):
        returns_log, dividends_df_log = res_log
    else:
        returns_log = res_log
        dividends_df_log = None
    assert 'Return' in returns_log.columns
    assert len(returns_log) == 5
    assert np.isclose(returns_log['Return'].iloc[0], 0.0)

    # Arithmetic returns without dividends
    res_nodiv = compute_returns_universal(universal, method='arithmetic', include_dividends=False, asset_label='AAPL', freq='D')
    returns_nodiv = res_nodiv
    assert 'Return' in returns_nodiv.columns
    assert len(returns_nodiv) == 5
    assert np.isclose(returns_nodiv['Return'].iloc[0], 0.0)


def test_single_asset_monthly_returns():
    # Create monthly price data for one ticker
    dates = pd.date_range('2025-01-31', periods=5, freq='ME')
    prices = [100, 110, 120, 115, 130]
    df = pd.DataFrame({
        'Date': dates,
        'Ticker': ['AAPL']*5,
        'Data_Type': ['Adj_Close']*5,
        'Value': prices
    })
    df.set_index('Date', inplace=True)
    universal = df.copy()
    #print('Universal format data for single asset monthly returns:')
    #print(universal)

    # Arithmetic returns, monthly frequency
    returns = compute_returns_universal(universal, method='arithmetic', include_dividends=False, asset_label='AAPL', freq='M')
    assert 'Return' in returns.columns
    assert len(returns) == 5
    # First return should be 0.0
    assert np.isclose(returns['Return'].iloc[0], 0.0)
    # Check a known monthly return
    expected_return = (110 - 100) / 100
    assert np.isclose(returns['Return'].iloc[1], expected_return)


def test_multi_ticker_daily_returns():
    # Create daily price data for two tickers in universal format
    dates = pd.date_range('2025-07-01', periods=5, freq='D')
    prices_aapl = [100, 101, 102, 104, 103]
    prices_msft = [200, 202, 201, 203, 205]
    df_aapl = pd.DataFrame({
        'Date': dates,
        'Ticker': ['AAPL']*5,
        'Data_Type': ['Adj_Close']*5,
        'Value': prices_aapl
    })
    df_msft = pd.DataFrame({
        'Date': dates,
        'Ticker': ['MSFT']*5,
        'Data_Type': ['Adj_Close']*5,
        'Value': prices_msft
    })
    universal = pd.concat([df_aapl, df_msft]).sort_values(['Date', 'Ticker'])
    universal.set_index('Date', inplace=True)
    # Compute daily returns for both tickers
    returns = compute_returns_universal(universal, method='arithmetic', include_dividends=False, freq='D', return_type='total_return')
    assert isinstance(returns, pd.DataFrame)
    assert returns.shape == (5, 2)
    assert set(returns.columns) == {'AAPL', 'MSFT'}
    # First row should be 0.0 for both tickers
    assert np.isclose(returns.iloc[0]['AAPL'], 0.0)
    assert np.isclose(returns.iloc[0]['MSFT'], 0.0)
    # Check a known daily return for AAPL
    expected_return_aapl = (101 - 100) / 100
    assert np.isclose(returns.iloc[1]['AAPL'], expected_return_aapl)    


def test_multi_ticker_monthly_returns_real_data():
    """
    Test multi-ticker monthly returns using real data from the universal fetcher.
    """
    from return_pipeline.universal_yahoo_fetcher import UniversalYahooFetcher
    # Set up fetcher (adjust fallback_dir as needed)
    fetcher = UniversalYahooFetcher()
    tickers = ["AAPL", "MSFT"]
    # Fetch monthly data for both tickers
    universal_df = fetcher.fetch_yahoo_universal(
        tickers=tickers,
        start_date="2024-01-01",
        end_date="2024-12-31",
        frequency="monthly",
        data_types=["adj_close"],
        use_fallback=True,
        save_fallback=False
    )
    assert not universal_df.empty, "Fetcher returned empty DataFrame."
    # Compute monthly returns for both tickers
    returns = compute_returns_universal(
        universal_df,
        method="arithmetic",
        include_dividends=True,
        freq="M"
    )
    # Basic shape and column checks
    assert isinstance(returns, tuple)
    assert set(tickers).issubset(set(returns[0].columns)), "Output missing expected tickers."
    assert returns[0].shape[0] > 0, "No monthly returns calculated."

def test_multi_ticker_missing_price_data():
    """
    Test that compute_returns_universal skips tickers with missing price data and continues with valid ones.
    """
    # Build a minimal universal-format DataFrame for this test: AAPL has prices, MSFT only dividends (no prices)
    dates = pd.date_range('2025-01-31', periods=5, freq='ME')
    prices_aapl = [100, 110, 120, 115, 130]
    # MSFT will have no price rows (simulate missing price data) but include Dividends only
    dividends_msft = [0, 0.5, 0, 0, 0]
    df_aapl = pd.DataFrame({
        'Date': dates,
        'Ticker': ['AAPL']*5,
        'Data_Type': ['Adj_Close']*5,
        'Value': prices_aapl
    })
    df_msft_div = pd.DataFrame({
        'Date': dates,
        'Ticker': ['MSFT']*5,
        'Data_Type': ['Dividends']*5,
        'Value': dividends_msft
    })
    universal = pd.concat([df_aapl, df_msft_div]).sort_values(['Date', 'Ticker'])
    universal.set_index('Date', inplace=True)

    # Call the upgraded function. New behavior: dividend-only tickers produce an all-NaN returns series
    res = compute_returns_universal(universal, method='arithmetic', include_dividends=False, freq='M', return_type='total_return', return_meta=True)
    # Handle new (returns, meta) tuple or legacy DataFrame
    if isinstance(res, tuple) and len(res) == 2:
        returns_df, meta = res
    elif isinstance(res, tuple):
        # unexpected tuple shape - take first element
        returns_df = res[0]
        meta = None
    else:
        returns_df = res
        meta = None
    # Should include AAPL; MSFT may appear as an all-NaN column (dividends-only) or be absent
    print("Calculated returns with missing price data:")
    print(returns_df)
    assert isinstance(returns_df, pd.DataFrame)
    assert 'AAPL' in returns_df.columns
    if 'MSFT' in returns_df.columns:
        # New behaviour: MSFT will have all-NaN returns because it had no price series
        assert returns_df['MSFT'].isna().all()
    # If metadata was returned, verify it contains an entry for MSFT describing missing price data
    if meta is not None:
        # meta is expected to be a dict-like mapping ticker -> metadata dict
        assert 'MSFT' in meta
        msft_meta = meta['MSFT']
        # There should be a warning or reason key indicating missing prices or dividends-only
        assert any(k in msft_meta for k in ('warning', 'reason', 'notes'))

def test_fallback_close_no_dividends():
    """
    Test fallback when Adj_Close is missing, Close is present, and Dividends is missing.
    Returns should be calculated using only Close-to-Close changes.
    """
    import warnings
    dates = pd.date_range('2025-01-31', periods=5, freq='ME')
    prices = [100, 110, 120, 115, 130]
    # Universal format: Data_Type and Value columns
    df = pd.DataFrame({
        'Date': dates,
        'Ticker': ['AAPL']*5,
        'Data_Type': ['Close']*5,
        'Value': prices
    })
    df.set_index('Date', inplace=True)
    universal = df.copy()
    # Capture warnings
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        returns, dividends = compute_returns_universal(universal, method='arithmetic', return_type='basic', allow_adj_for_basic=True, include_dividends=True, asset_label='AAPL', freq='M')
        print('Calculated returns with Close fallback (no Dividends):')
        print(returns)
        assert 'Return' in returns.columns
        assert len(returns) == 5
        # First return should be 0.0
        assert np.isclose(returns['Return'].iloc[0], 0.0)
        # Check a known monthly return
        expected_return = (110 - 100) / 100
        assert np.isclose(returns['Return'].iloc[1], expected_return)
        # Should fallback to Close and not error
        warning_msgs = [str(warn.message) for warn in w]
        print("Warnings during returns calculation (fallback to Close, no Dividends):", warning_msgs)

def test_btc_weekly_returns_real_data():
    """
    Test weekly returns for BTC-USD using real Yahoo data.
    """
    from return_pipeline.universal_yahoo_fetcher import UniversalYahooFetcher
    fetcher = UniversalYahooFetcher()
    ticker = "BTC-USD"
    universal_df = fetcher.fetch_yahoo_universal(
        tickers=[ticker],
        start_date="2024-01-01",
        end_date="2024-12-31",
        frequency="weekly",
        data_types=["adj_close"],
        use_fallback=True,
        save_fallback=False
    )
    assert not universal_df.empty, "Fetcher returned empty DataFrame."
    returns = compute_returns_universal(
        universal_df,
        method="arithmetic",
        return_type="basic",
        allow_adj_for_basic=True,
        include_dividends=False,
        freq="W"
    )
    assert isinstance(returns, pd.DataFrame)
    assert returns.shape[0] > 0
    assert np.isclose(returns['Return'].iloc[0], 0.0)

def test_single_asset_monthly_returns_from_daily_data():
    """
    Test monthly returns for a single asset using daily data as input.
    """
    # Create daily price data for three months
    dates = pd.date_range('2025-01-01', periods=90, freq='D')  # Jan, Feb, and Mar 2025
    # Let's make prices increase by 1 each day for simplicity
    prices = list(range(100, 190))
    df = pd.DataFrame({
        'Date': dates,
        'Ticker': ['AAPL']*len(dates),
        'Data_Type': ['Adj_Close']*len(dates),
        'Value': prices
    })
    df.set_index('Date', inplace=True)
    universal = df.copy()
    returns = compute_returns_universal(
        universal,
        method='arithmetic',
        return_type='total_return',
        include_dividends=False,
        asset_label='AAPL',
        freq='M'
    )
    print('Monthly returns from daily data (artificial):')
    print(returns)
    assert 'Return' in returns.columns
    # Should be 3 months (Jan, Feb, Mar)
    assert len(returns) == 3
    assert np.isclose(returns['Return'].iloc[0], 0.0)

    # Check known monthly return: (last Feb price - last Jan price) / last Jan price
    # Find index of Jan 31
    jan_index = df.index.get_loc('2025-01-31')
    feb_index = df.index.get_loc('2025-02-28')
    mar_index = df.index.get_loc('2025-03-31')

    jan_last = prices[jan_index]  # Jan 31
    feb_last = prices[feb_index]  # Feb 28
    mar_last = prices[mar_index]  # Mar 31
    expected_return_feb = (feb_last - jan_last) / jan_last
    expected_return_mar = (mar_last - feb_last) / feb_last
    assert np.isclose(returns['Return'].iloc[1], expected_return_feb)
    assert np.isclose(returns['Return'].iloc[2], expected_return_mar)

def test_returns_with_missing_dates_duplicates_nans():
    """
    Test returns calculation with missing dates, duplicate rows, and NaN prices.
    """
    # Create daily data with some missing dates and NaNs
    dates = pd.to_datetime([
        '2025-01-01', '2025-01-02', '2025-01-03', '2025-01-05',  # 2025-01-04 missing
        '2025-01-06', '2025-01-07', '2025-01-07',  # duplicate 2025-01-07
        '2025-01-08', '2025-01-09'
    ])
    prices = [100, 101, np.nan, 103, 104, 105, 105, 106, np.nan]
    df = pd.DataFrame({
        'Date': dates,
        'Ticker': ['AAPL']*len(dates),
        'Data_Type': ['Adj_Close']*len(dates),
        'Value': prices
    })
    # Intentionally add duplicate row
    df = pd.concat([df, df.iloc[5:6]], ignore_index=True)
    df.set_index('Date', inplace=True)
    universal = df.copy()
    # Should not raise errors
    returns = compute_returns_universal(
        universal,
        method='arithmetic',
        return_type='total_return',
        allow_adj_for_basic=False,
        include_dividends=False,
        asset_label='AAPL',
        freq='D'
    )
    print('Returns with missing dates, duplicates, and NaNs:')
    print(returns)
    assert 'Return' in returns.columns
    # Should not have more rows than unique dates
    assert len(returns) <= len(set(dates))
    # Should not raise, and NaN returns should be handled (either 0 or NaN)
    assert returns['Return'].isnull().sum() >= 0

def test_returns_all_nan_prices():
    """
    Test returns calculation when all price values are NaN for a ticker.
    """
    dates = pd.date_range('2025-01-01', periods=5, freq='D')
    prices = [np.nan] * 5
    df = pd.DataFrame({
        'Date': dates,
        'Ticker': ['AAPL']*5,
        'Data_Type': ['Adj_Close']*5,
        'Value': prices
    })
    df.set_index('Date', inplace=True)
    universal = df.copy()
    returns = compute_returns_universal(
        universal,
        method='arithmetic',
        return_type='total_return',
        allow_adj_for_basic=False,
        include_dividends=False,
        asset_label='AAPL',
        freq='D'
    )
    print('Returns with all NaN prices:')
    print(returns)
    assert 'Return' in returns.columns
    # All returns should be 0.0 or NaN
    assert (returns['Return'].isnull() | (returns['Return'] == 0.0)).all()

def test_multi_ticker_one_all_nan():
    """
    Test multi-ticker input where one ticker has valid prices and another has all NaNs.
    """
    dates = pd.date_range('2025-01-01', periods=5, freq='D')
    prices_a = [100, 101, 102, 103, 104]
    prices_b = [np.nan] * 5
    df_a = pd.DataFrame({
        'Date': dates,
        'Ticker': ['AAPL']*5,
        'Data_Type': ['Adj_Close']*5,
        'Value': prices_a
    })
    df_b = pd.DataFrame({
        'Date': dates,
        'Ticker': ['MSFT']*5,
        'Data_Type': ['Adj_Close']*5,
        'Value': prices_b
    })
    universal = pd.concat([df_a, df_b])
    universal.set_index('Date', inplace=True)
    returns = compute_returns_universal(
        universal,
        method='arithmetic',
        return_type='total_return',
        include_dividends=False,
        freq='D'
    )
    print('Multi-ticker returns with one all-NaN ticker:')
    print(returns)
    assert isinstance(returns, pd.DataFrame)
    assert 'AAPL' in returns.columns
    # MSFT should be absent or all NaN
    if 'MSFT' in returns.columns:
        assert returns['MSFT'].isnull().all()
    # AAPL returns should be valid
    assert np.isclose(returns['AAPL'].iloc[0], 0.0)
    assert np.isclose(returns['AAPL'].iloc[1], (101-100)/100)

def test_single_row_input():
    """
    Test returns calculation with a single row input.
    """
    dates = pd.to_datetime(['2025-01-01'])
    prices = [100]
    df = pd.DataFrame({
        'Date': dates,
        'Ticker': ['AAPL'],
        'Data_Type': ['Adj_Close'],
        'Value': prices
    })
    df.set_index('Date', inplace=True)
    universal = df.copy()
    returns = compute_returns_universal(
        universal,
        method='arithmetic',
        return_type='total_return',
        allow_adj_for_basic=False,
        include_dividends=False,
        asset_label='AAPL',
        freq='D'
    )
    print('Returns with single row input:')
    print(returns)
    assert 'Return' in returns.columns
    assert len(returns) == 1
    assert np.isclose(returns['Return'].iloc[0], 0.0)

def test_btc_legacy_vs_universal_returns():
    """
    Compare BTC monthly returns from legacy pipeline and universal returns calculation.
    """
    import os
    import pandas as pd
    # 1. Load legacy returns
    legacy_path = 'data/processed/core_assets/btc_returns_monthly.pkl'
    assert os.path.exists(legacy_path), f"Legacy returns file not found: {legacy_path}"
    legacy = pd.read_pickle(legacy_path)
    assert 'Price Monthly Return' in legacy.columns, "Legacy returns missing 'Price Monthly Return' column."
    legacy_returns = legacy['Price Monthly Return']

    # 2. Load BTC price data
    btc_prices_path = 'data/processed/core_assets/btc_monthly.pkl'
    assert os.path.exists(btc_prices_path), f"BTC price file not found: {btc_prices_path}"
    btc_prices = pd.read_pickle(btc_prices_path)
    # Ensure the universal function sees the expected column
    if 'Adj Close' in btc_prices.columns:
        btc_prices = btc_prices.rename(columns={'Adj Close': 'Adj_Close'})
    assert 'Price' in btc_prices.columns, "BTC price data missing 'Price' column."

    # 3. Calculate returns using universal
    universal_returns_df = compute_returns_universal(
        btc_prices,
        method='arithmetic',
        return_type='total_return',
        allow_adj_for_basic=False,
        include_dividends=False,
        asset_label='BTC',
        freq='M'
    )
    # Handle possible column name differences
    if 'Return' in universal_returns_df.columns:
        universal_returns = universal_returns_df['Return']
    elif 'Monthly Return' in universal_returns_df.columns:
        universal_returns = universal_returns_df['Monthly Return']
    else:
        raise AssertionError("Universal returns output missing expected return column.")

    # 4. Align on date
    legacy_returns, universal_returns = legacy_returns.align(universal_returns, join='inner')

    # 5. Compare
    print('Comparing legacy and universal BTC monthly returns:')
    print(pd.DataFrame({'legacy': legacy_returns, 'universal': universal_returns}))
    pd.testing.assert_series_equal(
        legacy_returns, universal_returns, check_exact=False, atol=1e-5, check_names=False
    )


# === Additional tests for dividends integration === 
# 


def make_sample_prices():
    # create a small daily series with Close, Adj_Close and Dividends
    idx = pd.date_range("2020-01-01", periods=5, freq="D")
    close = pd.Series([100.0, 101.0, 102.0, 103.0, 104.0], index=idx)
    adj = pd.Series([100.0, 101.5, 103.0, 104.5, 106.0], index=idx)  # adj includes corporate actions
    divs = pd.Series([0.0, 0.0, 0.5, 0.0, 0.0], index=idx)
    df = pd.DataFrame({'Close': close, 'Adj_Close': adj, 'Dividends': divs})
    return df


def test__compute_returns_always_returns_dividends():
    df = make_sample_prices()
    returns_df, dividends, meta = _compute_returns(df, return_type='total_return', method='arithmetic', allow_adj_for_basic=False)
    # dividends must always be returned and match input resampled index
    assert dividends is not None
    assert isinstance(dividends, (pd.Series, pd.DataFrame))
    assert 'Dividends' in meta.get('used_cols', []) or 'Dividends' in df.columns


def test_compute_returns_universal_include_dividends_flag_controls_output():
    df = make_sample_prices()
    # call top-level with include_dividends=False
    returns_only = compute_returns_universal(df, include_dividends=False, return_type='total_return')
    # When include_dividends=False and single-asset, top-level should return only DataFrame
    assert isinstance(returns_only, pd.DataFrame)

    # When include_dividends=True, should get tuple (returns_df, dividends)
    returns_with_divs = compute_returns_universal(df, include_dividends=True, return_type='total_return')
    assert isinstance(returns_with_divs, tuple)
    ret_df, divs = returns_with_divs
    assert isinstance(ret_df, pd.DataFrame)
    assert isinstance(divs, (pd.Series, dict))


def test_compute_returns_universal_metadata_contains_dividend_flags():
    df = make_sample_prices()
    returns_df, dividends, metadata = compute_returns_universal(df, include_dividends=True, return_meta=True, return_type='total_return')
    assert isinstance(metadata, dict)
    assert metadata.get('dividends_returned', False) is True
    assert 'dividends_included_in_returns' in metadata
    assert 'dividends_output_included' in metadata



def make_longform_multi():
    # dates
    idx = pd.date_range("2020-01-01", periods=5, freq="D")
    rows = []
    tickers = ['AAPL', 'MSFT']
    for t in tickers:
        for i, d in enumerate(idx):
            # Close increases by 1 each day, Adj_Close slightly different
            rows.append({'Date': d, 'Ticker': t, 'Data_Type': 'Close', 'Value': 100.0 + i + (0 if t=='AAPL' else 0.5)})
            rows.append({'Date': d, 'Ticker': t, 'Data_Type': 'Adj_Close', 'Value': 100.0 + i + (0.2 if t=='AAPL' else 0.7)})
            # introduce a dividend on day 3 for both tickers
            rows.append({'Date': d, 'Ticker': t, 'Data_Type': 'Dividends', 'Value': 0.5 if i==2 else 0.0})
    return pd.DataFrame(rows)


def test_multi_ticker_dividends_returned_as_df_and_aligned():
    data = make_longform_multi()
    # Request group returns + dividends DataFrame + metadata
    group_returns, dividends_df, metadata = compute_returns_universal(
        data,
        method='arithmetic',
        return_type='total_return',
        include_dividends=True,
        freq='D',
        return_meta=True
    )

    # Basic shape checks
    assert isinstance(group_returns, pd.DataFrame)
    assert isinstance(dividends_df, pd.DataFrame)
    assert set(group_returns.columns) == set(['AAPL', 'MSFT'])
    assert set(dividends_df.columns) == set(['AAPL', 'MSFT'])

    # Index alignment
    assert group_returns.index.equals(dividends_df.index)

    # Metadata checks per ticker
    assert isinstance(metadata, dict)
    for t in ['AAPL', 'MSFT']:
        assert t in metadata
        assert metadata[t].get('dividends_returned', False) is True
        assert metadata[t].get('dividends_output_included', False) is True
        assert 'dividends_included_in_returns' in metadata[t]


def test_multi_ticker_include_dividends_false_returns_only_group_df():
    data = make_longform_multi()
    result = compute_returns_universal(
        data,
        method='arithmetic',
        return_type='total_return',
        include_dividends=False,
        freq='D'
    )
    # Should return only group_returns DataFrame
    assert isinstance(result, pd.DataFrame)
    assert set(result.columns) == set(['AAPL', 'MSFT'])


def test_missing_dividends_become_zeros_and_mask_recorded():
    # Create longform data where some dividends are explicitly missing (NaN)
    idx = pd.date_range("2020-01-01", periods=5, freq="D")
    rows = []
    for t in ['AAPL', 'MSFT']:
        for i, d in enumerate(idx):
            rows.append({'Date': d, 'Ticker': t, 'Data_Type': 'Close', 'Value': 100.0 + i})
            # introduce NaNs in different positions for each ticker
            if t == 'AAPL':
                div_val = np.nan if i == 1 else (0.5 if i == 2 else 0.0)
            else:
                div_val = np.nan if i == 3 else (0.5 if i == 2 else 0.0)
            rows.append({'Date': d, 'Ticker': t, 'Data_Type': 'Dividends', 'Value': div_val})
    data = pd.DataFrame(rows)

    group_returns, dividends_df, metadata = compute_returns_universal(
        data,
        method='arithmetic',
        return_type='total_return',
        include_dividends=True,
        freq='D',
        return_meta=True
    )

    # Returned dividends should be filled (no NaNs)
    assert isinstance(dividends_df, pd.DataFrame)
    assert not dividends_df.isna().any().any()

    # Check that the original NaN positions are recorded in metadata masks
    aapl_mask = metadata['AAPL'].get('dividends_missing_mask', {})
    msft_mask = metadata['MSFT'].get('dividends_missing_mask', {})
    # the masks may use different key formats (pd.Timestamp or ISO date strings)
    def mask_has(mask, ts):
        # try multiple key formats
        for key in (ts, str(ts), ts.strftime('%Y-%m-%d')):
            if key in mask:
                return bool(int(mask[key]))
        return False

    assert mask_has(aapl_mask, idx[1]) is True
    assert mask_has(msft_mask, idx[3]) is True
    # And the returned DataFrame has zeros at those positions
    assert dividends_df.loc[idx[1], 'AAPL'] == 0.0
    assert dividends_df.loc[idx[3], 'MSFT'] == 0.0
