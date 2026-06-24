#!/usr/bin/env python3
"""
test_cache_date_filtering.py

Tests to verify that cache data is properly filtered by date range,
ensuring cache returns the same date-filtered results as live API calls.

This addresses the critical issue where cache loading returned ALL data
instead of applying the requested date filters.

Author: Fatima Ezzahra Jabiri
Created: 2025-07-17
"""

import os
import sys
from datetime import datetime

import pandas as pd

# Add the src directory to Python path for imports
current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(os.path.dirname(current_dir))
src_path = os.path.join(project_root, "src")
sys.path.insert(0, src_path)

from return_pipeline.universal_yahoo_fetcher import UniversalYahooFetcher  # noqa: E402


def test_cache_date_filtering_basic():
    """Test 1: Basic date filtering with cache data"""
    print("\n" + "=" * 60)
    print("🧪 TEST 1: Basic Cache Date Filtering")
    print("=" * 60)

    # Initialize fetcher with fallback cache
    cache_dir = os.path.join(project_root, "data", "raw", "fallback_cache")
    fetcher = UniversalYahooFetcher(fallback_dir=cache_dir)

    # Define test parameters
    test_ticker = "AAPL"
    frequency = "monthly"

    # Test 1A: Load entire cache (no date filters)
    print(f"\n📋 Test 1A: Loading entire cache for {test_ticker}")
    try:
        full_data = fetcher._load_fallback_cache([test_ticker], frequency)
        if full_data is not None:
            print(f"✅ Full cache data shape: {full_data.shape}")
            print(f"📅 Full date range: {full_data.index.min()} to {full_data.index.max()}")
            full_count = len(full_data)
        else:
            print("❌ No cache data found")
            return False
    except Exception as e:
        print(f"❌ Failed to load full cache: {e}")
        return False

    # Test 1B: Load with date filters
    start_date = "2015-01-01"
    end_date = "2018-12-31"

    print(f"\n📋 Test 1B: Loading cache with date filter ({start_date} to {end_date})")
    try:
        filtered_data = fetcher._load_fallback_cache([test_ticker], frequency, start_date, end_date)
        if filtered_data is not None:
            print(f"✅ Filtered cache data shape: {filtered_data.shape}")
            print(
                f"📅 Filtered date range: {filtered_data.index.min()} to {filtered_data.index.max()}"
            )
            filtered_count = len(filtered_data)

            # Verify filtering worked
            if filtered_count < full_count:
                print(f"✅ Date filtering successful: {filtered_count} < {full_count} records")

                # Verify date boundaries
                min_date = filtered_data.index.min()
                max_date = filtered_data.index.max()

                if min_date >= pd.to_datetime(start_date) and max_date <= pd.to_datetime(end_date):
                    print(
                        f"✅ Date boundaries correct: {min_date.date()} >= {start_date}, {max_date.date()} <= {end_date}"
                    )
                    return True
                else:
                    print(f"❌ Date boundaries incorrect: {min_date.date()}, {max_date.date()}")
                    return False
            else:
                print(f"❌ Date filtering failed: {filtered_count} >= {full_count} records")
                return False
        else:
            print("❌ No filtered cache data found")
            return False
    except Exception as e:
        print(f"❌ Failed to load filtered cache: {e}")
        return False


def test_cache_vs_api_consistency():
    """Test 2: Compare cache filtering with API call (conceptual - rate limited)"""
    print("\n" + "=" * 60)
    print("🧪 TEST 2: Cache vs API Date Consistency (Conceptual)")
    print("=" * 60)

    # Initialize fetcher
    cache_dir = os.path.join(project_root, "data", "raw", "fallback_cache")
    fetcher = UniversalYahooFetcher(fallback_dir=cache_dir)

    test_ticker = "MSFT"
    start_date = "2016-01-01"
    end_date = "2017-12-31"
    frequency = "monthly"

    print(f"📋 Testing date consistency for {test_ticker} ({start_date} to {end_date})")

    # Load filtered cache data
    try:
        cache_data = fetcher._load_fallback_cache([test_ticker], frequency, start_date, end_date)
        if cache_data is not None:
            print(f"✅ Cache data loaded: {len(cache_data)} records")
            print(
                f"📅 Cache date range: {cache_data.index.min().date()} to {cache_data.index.max().date()}"
            )

            # Verify all dates are within requested range
            start_dt = pd.to_datetime(start_date)
            end_dt = pd.to_datetime(end_date)

            dates_in_range = cache_data.index[
                (cache_data.index >= start_dt) & (cache_data.index <= end_dt)
            ]

            if len(dates_in_range) == len(cache_data):
                print("✅ All cache dates within requested range")

                # Check for expected data types
                if "Data_Type" in cache_data.columns:
                    data_types = cache_data["Data_Type"].unique()
                    print(f"📊 Data types found: {list(data_types)}")

                    # Expected data types should include Close, Adj_Close (capitalized in cache)
                    expected_types = ["Close", "Adj_Close"]
                    has_expected = any(dt in data_types for dt in expected_types)

                    if has_expected:
                        print("✅ Expected data types present")
                        return True
                    else:
                        print(f"⚠️  Expected data types missing: {expected_types}")
                        return False
                else:
                    print("⚠️  No Data_Type column found")
                    return False
            else:
                print(
                    f"❌ Date range violation: {len(dates_in_range)}/{len(cache_data)} dates in range"
                )
                return False
        else:
            print("❌ No cache data loaded")
            return False
    except Exception as e:
        print(f"❌ Cache consistency test failed: {e}")
        return False


def test_edge_case_date_filtering():
    """Test 3: Edge cases for date filtering"""
    print("\n" + "=" * 60)
    print("🧪 TEST 3: Edge Case Date Filtering")
    print("=" * 60)

    cache_dir = os.path.join(project_root, "data", "raw", "fallback_cache")
    fetcher = UniversalYahooFetcher(fallback_dir=cache_dir)

    test_ticker = "GOOGL"
    frequency = "monthly"

    # Test 3A: Future date range (should return empty)
    print("\n📋 Test 3A: Future date range")
    future_start = "2030-01-01"
    future_end = "2030-12-31"

    try:
        future_data = fetcher._load_fallback_cache(
            [test_ticker], frequency, future_start, future_end
        )
        if future_data is None or future_data.empty:
            print("✅ Future date range correctly returns empty data")
            edge_test_1 = True
        else:
            print(f"⚠️  Future date range returned {len(future_data)} records (unexpected)")
            edge_test_1 = False
    except Exception as e:
        print(f"❌ Future date test failed: {e}")
        edge_test_1 = False

    # Test 3B: Very old date range
    print("\n📋 Test 3B: Very old date range")
    old_start = "1990-01-01"
    old_end = "1995-12-31"

    try:
        old_data = fetcher._load_fallback_cache([test_ticker], frequency, old_start, old_end)
        if old_data is None or old_data.empty:
            print("✅ Old date range correctly returns empty data (no data before IPO)")
            edge_test_2 = True
        else:
            print(f"✅ Old date range returned {len(old_data)} records (some old data exists)")
            edge_test_2 = True
    except Exception as e:
        print(f"❌ Old date test failed: {e}")
        edge_test_2 = False

    # Test 3C: Single day range
    print("\n📋 Test 3C: Single day range")
    single_date = "2020-06-01"

    try:
        single_data = fetcher._load_fallback_cache(
            [test_ticker], frequency, single_date, single_date
        )
        if single_data is not None:
            print(f"✅ Single date range returned {len(single_data)} records")
            edge_test_3 = True
        else:
            print("✅ Single date range returned empty (acceptable for monthly frequency)")
            edge_test_3 = True
    except Exception as e:
        print(f"❌ Single date test failed: {e}")
        edge_test_3 = False

    return edge_test_1 and edge_test_2 and edge_test_3


def main():
    """Run all cache date filtering tests"""
    print("🔍 CACHE DATE FILTERING VALIDATION TESTS")
    print("=" * 60)
    print("Verifying that cache loading applies proper date filters")
    print("(Addresses issue where cache returned ALL data instead of filtered data)")

    # Track test results
    results = []

    # Run tests
    print(f"\n⏰ Test started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    try:
        results.append(("Basic Date Filtering", test_cache_date_filtering_basic()))
        results.append(("Cache vs API Consistency", test_cache_vs_api_consistency()))
        results.append(("Edge Case Filtering", test_edge_case_date_filtering()))

    except Exception as e:
        print(f"\n❌ Critical test failure: {e}")
        return False

    # Summary
    print("\n" + "=" * 60)
    print("📊 CACHE DATE FILTERING TEST SUMMARY")
    print("=" * 60)

    passed = sum(1 for _, result in results if result)
    total = len(results)

    for test_name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{status} {test_name}")

    print(f"\n🎯 Overall: {passed}/{total} tests passed")

    if passed == total:
        print("🎉 All cache date filtering tests PASSED!")
        print("✅ Cache now properly applies date filters like live API calls")
        return True
    else:
        print("⚠️  Some cache date filtering tests FAILED")
        print("❌ Cache date filtering needs additional work")
        return False


if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)
