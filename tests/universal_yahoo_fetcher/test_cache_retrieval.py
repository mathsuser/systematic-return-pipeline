#!/usr/bin/env python3
"""
test_cache_retrieval.py

Comprehensive offline cache retrieval testing for UniversalYahooFetcher.
Tests cache loading logic, multi-frequency operations, date filtering, and performance
using existing fallback cache data (no API calls required).

This test suite validates:
- Cache loading for individual and batch tickers
- Multi-frequency cache operations (daily/weekly/monthly)
- Date filtering integration with cache retrieval
- Automatic resampling when specific frequency cache missing
- Performance benchmarks and memory usage
- Error handling and edge cases

Author: Fatima Ezzahra Jabiri
Created: 2025-07-17
"""

import os
import sys
import time
from datetime import datetime

import pandas as pd
import psutil

# Add the src directory to Python path for imports
current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(os.path.dirname(current_dir))
src_path = os.path.join(project_root, "src")
sys.path.insert(0, src_path)

from return_pipeline.universal_yahoo_fetcher import UniversalYahooFetcher  # noqa: E402


class CacheRetrievalTester:
    """
    Comprehensive cache retrieval testing suite.

    Focus: Validate cache loading, multi-frequency operations, date filtering,
    and performance using existing production fallback cache data.
    """

    def __init__(self):
        """Initialize cache retrieval tester with production cache."""
        # Configure paths
        self.project_root = project_root
        self.cache_dir = os.path.abspath(
            os.path.join(project_root, "data", "raw", "fallback_cache")
        )
        self.test_output_dir = os.path.join(current_dir, "data", "test_outputs")

        # Ensure test output directory exists
        os.makedirs(self.test_output_dir, exist_ok=True)

        # Initialize fetcher with production cache
        self.fetcher = UniversalYahooFetcher(fallback_dir=self.cache_dir)

        # Test configuration
        self.test_results = []
        self.performance_metrics = {}
        self.memory_snapshots = {}

        # Test data configuration
        self.test_tickers = {
            "single": ["AAPL"],
            "small_batch": ["AAPL", "MSFT", "GOOGL"],
            "medium_batch": ["AAPL", "MSFT", "GOOGL", "AMZN", "TSLA"],
            "large_batch": [
                "AAPL",
                "MSFT",
                "GOOGL",
                "AMZN",
                "TSLA",
                "META",
                "NVDA",
                "SPY",
                "QQQ",
                "IWM",
            ],
        }

        # Test date ranges
        self.test_date_ranges = {
            "recent": ("2023-01-01", "2024-12-31"),
            "historical": ("2020-01-01", "2022-12-31"),
            "focused": ("2023-06-01", "2023-08-31"),
            "single_month": ("2023-07-01", "2023-07-31"),
            "wide_range": ("2015-01-01", "2024-12-31"),
        }

        # Supported frequencies
        self.frequencies = ["daily", "weekly", "monthly"]

        print("🔧 Cache Retrieval Tester Initialized")
        print(f"📁 Cache directory: {self.cache_dir}")
        print(f"📂 Test output directory: {self.test_output_dir}")
        print(f"🎯 Test tickers configured: {len(self.test_tickers)} groups")
        print(f"📅 Test date ranges: {len(self.test_date_ranges)} scenarios")
        print("=" * 60)

    def setup_environment(self):
        """Setup test environment and validate cache availability."""
        print("\n🔧 Setting up test environment...")

        # Validate cache directory exists
        if not os.path.exists(self.cache_dir):
            raise FileNotFoundError(f"Cache directory not found: {self.cache_dir}")

        # Check available cache files
        cache_files = [f for f in os.listdir(self.cache_dir) if f.endswith("_cache.pkl")]
        if not cache_files:
            raise FileNotFoundError(f"No cache files found in {self.cache_dir}")

        print(f"✅ Cache directory validated: {len(cache_files)} cache files found")

        # Validate test tickers have cache data
        available_tickers = set()
        for cache_file in cache_files:
            # Extract ticker from filename (e.g., "AAPL_monthly_cache.pkl" -> "AAPL")
            ticker = cache_file.split("_")[0]
            available_tickers.add(ticker)

        print(f"📊 Available tickers in cache: {sorted(available_tickers)}")

        # Check if our test tickers are available
        all_test_tickers = set()
        for ticker_group in self.test_tickers.values():
            all_test_tickers.update(ticker_group)

        missing_tickers = all_test_tickers - available_tickers
        if missing_tickers:
            print(f"⚠️  Missing tickers in cache: {missing_tickers}")
            # Update test ticker groups to only include available tickers
            for group_name, tickers in self.test_tickers.items():
                self.test_tickers[group_name] = [t for t in tickers if t in available_tickers]

        print("✅ Test environment ready")
        return True

    def log_test_result(
        self,
        test_name: str,
        status: str,
        message: str = "",
        data: dict = None,
        duration: float = None,
    ):
        """Log test result with timestamp and details."""
        result = {
            "test_name": test_name,
            "status": status,  # PASS, FAIL, SKIP, WARN
            "timestamp": datetime.now().isoformat(),
            "message": message,
            "duration_seconds": duration,
            "data": data or {},
        }
        self.test_results.append(result)

        # Format output
        status_icon = {"PASS": "✅", "FAIL": "❌", "SKIP": "⏭️", "WARN": "⚠️"}.get(status, "❓")

        duration_str = f" ({duration:.2f}s)" if duration else ""
        print(f"{status_icon} {test_name}: {status}{duration_str} - {message}")

    def get_memory_usage(self) -> dict[str, float]:
        """Get current memory usage statistics."""
        process = psutil.Process()
        memory_info = process.memory_info()
        return {
            "rss_mb": memory_info.rss / 1024 / 1024,  # Resident Set Size in MB
            "vms_mb": memory_info.vms / 1024 / 1024,  # Virtual Memory Size in MB
            "percent": process.memory_percent(),
        }

    def validate_cache_data_structure(
        self, data: pd.DataFrame, ticker: str, frequency: str
    ) -> tuple[bool, str]:
        """Validate that cached data has expected structure."""
        if data is None or data.empty:
            return False, "Data is None or empty"

        # Check required columns
        required_columns = {"Ticker", "Data_Type", "Value"}
        if not required_columns.issubset(set(data.columns)):
            missing = required_columns - set(data.columns)
            return False, f"Missing columns: {missing}"

        # Check data types
        expected_data_types = {"Close", "Adj_Close", "Dividends"}
        actual_data_types = set(data["Data_Type"].unique())
        if not actual_data_types.intersection(expected_data_types):
            return False, f"No expected data types found. Got: {actual_data_types}"

        # Check ticker consistency
        data_tickers = set(data["Ticker"].unique())
        if ticker not in data_tickers:
            return False, f"Ticker {ticker} not found in data. Got: {data_tickers}"

        # Check date index
        if not isinstance(data.index, pd.DatetimeIndex):
            return False, f"Index is not DatetimeIndex: {type(data.index)}"

        return True, "Data structure valid"

    def calculate_expected_record_count(
        self, start_date: str, end_date: str, frequency: str
    ) -> int:
        """Calculate expected number of records for date range and frequency."""
        start_dt = pd.to_datetime(start_date)
        end_dt = pd.to_datetime(end_date)

        if frequency == "daily":
            # Business days approximation
            total_days = (end_dt - start_dt).days
            return int(total_days * 5 / 7)  # Rough estimate for business days
        elif frequency == "weekly":
            total_weeks = (end_dt - start_dt).days / 7
            return int(total_weeks)
        elif frequency == "monthly":
            months = (end_dt.year - start_dt.year) * 12 + (end_dt.month - start_dt.month)
            return max(1, months)

        return 0

    # ===========================================
    # PHASE 2: CORE CACHE LOADING TESTS
    # ===========================================

    def test_basic_cache_loading(self):
        """Test 5: Basic cache loading for individual tickers by frequency."""
        print("\n🔍 Test 5: Basic Cache Loading")
        print("-" * 40)

        test_ticker = self.test_tickers["single"][0]

        for frequency in self.frequencies:
            test_name = f"Basic Cache Loading - {frequency.upper()}"
            start_time = time.time()

            try:
                # Load cache data for single ticker
                data = self.fetcher._load_fallback_cache([test_ticker], frequency)
                duration = time.time() - start_time

                if data is not None and not data.empty:
                    # Validate data structure
                    is_valid, validation_msg = self.validate_cache_data_structure(
                        data, test_ticker, frequency
                    )

                    if is_valid:
                        record_count = len(data)
                        date_range = f"{data.index.min().date()} to {data.index.max().date()}"
                        data_types = list(data["Data_Type"].unique())

                        self.log_test_result(
                            test_name,
                            "PASS",
                            f"{record_count} records, {date_range}, types: {data_types}",
                            data={
                                "ticker": test_ticker,
                                "frequency": frequency,
                                "record_count": record_count,
                                "date_range": date_range,
                                "data_types": data_types,
                            },
                            duration=duration,
                        )
                    else:
                        self.log_test_result(
                            test_name,
                            "FAIL",
                            f"Data validation failed: {validation_msg}",
                            duration=duration,
                        )
                else:
                    self.log_test_result(
                        test_name,
                        "FAIL",
                        f"No cache data loaded for {test_ticker}",
                        duration=duration,
                    )

            except Exception as e:
                duration = time.time() - start_time
                self.log_test_result(test_name, "FAIL", f"Exception: {str(e)}", duration=duration)

    def test_multi_ticker_loading(self):
        """Test 6: Batch loading multiple tickers."""
        print("\n🔍 Test 6: Multi-Ticker Loading")
        print("-" * 40)

        for batch_name, tickers in self.test_tickers.items():
            if not tickers:  # Skip empty ticker groups
                continue

            for frequency in self.frequencies:
                test_name = f"Multi-Ticker Loading - {batch_name.upper()} ({frequency})"
                start_time = time.time()
                memory_before = self.get_memory_usage()

                try:
                    # Load cache data for multiple tickers
                    data = self.fetcher._load_fallback_cache(tickers, frequency)
                    duration = time.time() - start_time
                    memory_after = self.get_memory_usage()
                    memory_delta = memory_after["rss_mb"] - memory_before["rss_mb"]

                    if data is not None and not data.empty:
                        # Validate overall structure
                        loaded_tickers = list(data["Ticker"].unique())
                        successful_tickers = [t for t in tickers if t in loaded_tickers]
                        success_rate = len(successful_tickers) / len(tickers) * 100

                        record_count = len(data)
                        status = (
                            "PASS"
                            if success_rate >= 80
                            else "WARN"
                            if success_rate >= 50
                            else "FAIL"
                        )

                        self.log_test_result(
                            test_name,
                            status,
                            f"{len(successful_tickers)}/{len(tickers)} tickers ({success_rate:.1f}%), {record_count} records",
                            data={
                                "batch_name": batch_name,
                                "frequency": frequency,
                                "requested_tickers": tickers,
                                "successful_tickers": successful_tickers,
                                "success_rate": success_rate,
                                "record_count": record_count,
                                "memory_usage_mb": memory_delta,
                            },
                            duration=duration,
                        )
                    else:
                        self.log_test_result(
                            test_name,
                            "FAIL",
                            f"No cache data loaded for batch {batch_name}",
                            duration=duration,
                        )

                except Exception as e:
                    duration = time.time() - start_time
                    self.log_test_result(
                        test_name, "FAIL", f"Exception: {str(e)}", duration=duration
                    )

    def test_missing_cache_handling(self):
        """Test 7: Behavior when cache files don't exist."""
        print("\n🔍 Test 7: Missing Cache Handling")
        print("-" * 40)

        # Test with non-existent ticker
        fake_tickers = ["NONEXISTENT", "FAKE123", "INVALID"]

        for frequency in self.frequencies:
            test_name = f"Missing Cache Handling - {frequency.upper()}"
            start_time = time.time()

            try:
                # Attempt to load cache for non-existent tickers
                data = self.fetcher._load_fallback_cache(fake_tickers, frequency)
                duration = time.time() - start_time

                # Should return None or empty DataFrame gracefully
                if data is None or data.empty:
                    self.log_test_result(
                        test_name,
                        "PASS",
                        "Gracefully handled missing cache files",
                        data={"frequency": frequency, "fake_tickers": fake_tickers},
                        duration=duration,
                    )
                else:
                    self.log_test_result(
                        test_name,
                        "WARN",
                        f"Unexpected data returned for fake tickers: {len(data)} records",
                        duration=duration,
                    )

            except Exception as e:
                duration = time.time() - start_time
                # Check if it's a graceful error or unexpected crash
                if "cache" in str(e).lower() or "not found" in str(e).lower():
                    self.log_test_result(
                        test_name, "PASS", f"Graceful error handling: {str(e)}", duration=duration
                    )
                else:
                    self.log_test_result(
                        test_name, "FAIL", f"Unexpected exception: {str(e)}", duration=duration
                    )

    def test_date_filtering_integration(self):
        """Test 8: Date filtering integration with cache loading."""
        print("\n🔍 Test 8: Date Filtering Integration")
        print("-" * 40)

        test_ticker = self.test_tickers["single"][0]

        for range_name, (start_date, end_date) in self.test_date_ranges.items():
            for frequency in ["monthly"]:  # Focus on monthly for clear date filtering results
                test_name = f"Date Filtering - {range_name.upper()} ({frequency})"
                start_time = time.time()

                try:
                    # Load cache with date filtering
                    filtered_data = self.fetcher._load_fallback_cache(
                        [test_ticker], frequency, start_date, end_date
                    )

                    # Load cache without date filtering for comparison
                    full_data = self.fetcher._load_fallback_cache([test_ticker], frequency)

                    duration = time.time() - start_time

                    if filtered_data is not None and full_data is not None:
                        filtered_count = len(filtered_data)
                        full_count = len(full_data)

                        # Validate date boundaries
                        if not filtered_data.empty:
                            min_date = filtered_data.index.min()
                            max_date = filtered_data.index.max()
                            start_dt = pd.to_datetime(start_date)
                            end_dt = pd.to_datetime(end_date)

                            dates_valid = min_date >= start_dt and max_date <= end_dt
                            reduction_valid = filtered_count <= full_count

                            if dates_valid and reduction_valid:
                                reduction_pct = (
                                    (1 - filtered_count / full_count) * 100 if full_count > 0 else 0
                                )
                                self.log_test_result(
                                    test_name,
                                    "PASS",
                                    f"{filtered_count}/{full_count} records ({reduction_pct:.1f}% reduction), dates valid",
                                    data={
                                        "range_name": range_name,
                                        "frequency": frequency,
                                        "start_date": start_date,
                                        "end_date": end_date,
                                        "filtered_count": filtered_count,
                                        "full_count": full_count,
                                        "reduction_percent": reduction_pct,
                                        "date_range_actual": f"{min_date.date()} to {max_date.date()}",
                                    },
                                    duration=duration,
                                )
                            else:
                                issues = []
                                if not dates_valid:
                                    issues.append(
                                        f"dates outside range: {min_date.date()} to {max_date.date()}"
                                    )
                                if not reduction_valid:
                                    issues.append(
                                        f"filtered count > full count: {filtered_count} > {full_count}"
                                    )

                                self.log_test_result(
                                    test_name,
                                    "FAIL",
                                    f"Validation failed: {', '.join(issues)}",
                                    duration=duration,
                                )
                        else:
                            # Empty result might be valid for some date ranges
                            self.log_test_result(
                                test_name,
                                "PASS" if range_name in ["single_month", "focused"] else "WARN",
                                f"No data in date range {start_date} to {end_date}",
                                duration=duration,
                            )
                    else:
                        self.log_test_result(
                            test_name, "FAIL", "Failed to load cache data", duration=duration
                        )

                except Exception as e:
                    duration = time.time() - start_time
                    self.log_test_result(
                        test_name, "FAIL", f"Exception: {str(e)}", duration=duration
                    )

    # ===========================================
    # PHASE 3: MULTI-FREQUENCY LOGIC TESTS
    # ===========================================

    def test_frequency_specific_loading(self):
        """Test 9: Frequency-specific loading and data characteristics."""
        print("\n🔍 Test 9: Frequency-Specific Loading")
        print("-" * 40)

        test_ticker = self.test_tickers["single"][0]
        frequency_data = {}

        # Load all frequencies
        for frequency in self.frequencies:
            test_name = f"Frequency Loading - {frequency.upper()}"
            start_time = time.time()

            try:
                data = self.fetcher._load_fallback_cache([test_ticker], frequency)
                duration = time.time() - start_time

                if data is not None and not data.empty:
                    frequency_data[frequency] = {
                        "record_count": len(data),
                        "date_range": (data.index.min(), data.index.max()),
                        "data_types": list(data["Data_Type"].unique()),
                        "sample_values": data.head(3)["Value"].tolist(),
                    }

                    self.log_test_result(
                        test_name,
                        "PASS",
                        f"{len(data)} records, {data.index.min().date()} to {data.index.max().date()}",
                        data=frequency_data[frequency],
                        duration=duration,
                    )
                else:
                    self.log_test_result(
                        test_name, "FAIL", f"No data loaded for {frequency}", duration=duration
                    )

            except Exception as e:
                duration = time.time() - start_time
                self.log_test_result(test_name, "FAIL", f"Exception: {str(e)}", duration=duration)

        # Compare frequency characteristics
        if len(frequency_data) >= 2:
            test_name = "Frequency Data Relationship Validation"
            start_time = time.time()

            try:
                daily_count = frequency_data.get("daily", {}).get("record_count", 0)
                weekly_count = frequency_data.get("weekly", {}).get("record_count", 0)
                monthly_count = frequency_data.get("monthly", {}).get("record_count", 0)

                # Daily should have the most records, monthly the least
                relationship_valid = True
                relationship_msg = []

                if daily_count > 0 and weekly_count > 0:
                    if daily_count <= weekly_count:
                        relationship_valid = False
                        relationship_msg.append(
                            f"Daily ({daily_count}) should > Weekly ({weekly_count})"
                        )

                if weekly_count > 0 and monthly_count > 0:
                    if weekly_count <= monthly_count:
                        relationship_valid = False
                        relationship_msg.append(
                            f"Weekly ({weekly_count}) should > Monthly ({monthly_count})"
                        )

                if daily_count > 0 and monthly_count > 0:
                    if daily_count <= monthly_count:
                        relationship_valid = False
                        relationship_msg.append(
                            f"Daily ({daily_count}) should > Monthly ({monthly_count})"
                        )

                duration = time.time() - start_time

                if relationship_valid:
                    self.log_test_result(
                        test_name,
                        "PASS",
                        f"Daily:{daily_count} > Weekly:{weekly_count} > Monthly:{monthly_count}",
                        data={
                            "daily": daily_count,
                            "weekly": weekly_count,
                            "monthly": monthly_count,
                        },
                        duration=duration,
                    )
                else:
                    self.log_test_result(
                        test_name,
                        "FAIL",
                        f"Invalid relationship: {'; '.join(relationship_msg)}",
                        duration=duration,
                    )

            except Exception as e:
                duration = time.time() - start_time
                self.log_test_result(test_name, "FAIL", f"Exception: {str(e)}", duration=duration)

    def test_automatic_resampling(self):
        """Test 10: Automatic daily→weekly/monthly resampling when specific frequency missing."""
        print("\n🔍 Test 10: Automatic Resampling")
        print("-" * 40)

        test_ticker = self.test_tickers["single"][0]

        # Test resampling for weekly and monthly (assuming daily cache exists)
        for target_frequency in ["weekly", "monthly"]:
            test_name = f"Automatic Resampling - {target_frequency.upper()}"
            start_time = time.time()

            try:
                # Check if we have daily cache data
                daily_data = self.fetcher._load_fallback_cache([test_ticker], "daily")
                if daily_data is None or daily_data.empty:
                    self.log_test_result(
                        test_name,
                        "SKIP",
                        "No daily cache data available for resampling",
                        duration=0,
                    )
                    continue

                # Load target frequency (may trigger resampling if cache missing)
                target_data = self.fetcher._load_fallback_cache([test_ticker], target_frequency)
                duration = time.time() - start_time

                if target_data is not None and not target_data.empty:
                    # Verify the resampling worked correctly
                    daily_count = len(daily_data)
                    target_count = len(target_data)

                    # Target frequency should have fewer records than daily
                    if target_count < daily_count:
                        # Check date alignment
                        daily_start = daily_data.index.min()
                        daily_end = daily_data.index.max()
                        target_start = target_data.index.min()
                        target_end = target_data.index.max()

                        # Date ranges should be reasonably aligned
                        start_diff = abs((target_start - daily_start).days)
                        end_diff = abs((target_end - daily_end).days)

                        # Allow some tolerance for date alignment
                        max_tolerance = 31 if target_frequency == "monthly" else 7  # days

                        if start_diff <= max_tolerance and end_diff <= max_tolerance:
                            self.log_test_result(
                                test_name,
                                "PASS",
                                f"Resampling successful: {daily_count} daily → {target_count} {target_frequency}",
                                data={
                                    "daily_count": daily_count,
                                    "target_count": target_count,
                                    "compression_ratio": daily_count / target_count,
                                    "date_alignment": f"±{max(start_diff, end_diff)} days",
                                },
                                duration=duration,
                            )
                        else:
                            self.log_test_result(
                                test_name,
                                "WARN",
                                f"Date alignment issue: start±{start_diff}d, end±{end_diff}d",
                                duration=duration,
                            )
                    else:
                        self.log_test_result(
                            test_name,
                            "FAIL",
                            f"Invalid record counts: {target_count} {target_frequency} >= {daily_count} daily",
                            duration=duration,
                        )
                else:
                    self.log_test_result(
                        test_name,
                        "FAIL",
                        f"Resampling failed - no {target_frequency} data generated",
                        duration=duration,
                    )

            except Exception as e:
                duration = time.time() - start_time
                self.log_test_result(test_name, "FAIL", f"Exception: {str(e)}", duration=duration)

    def test_resampling_accuracy(self):
        """Test 11: Compare resampled data vs pre-computed cache accuracy."""
        print("\n🔍 Test 11: Resampling Accuracy")
        print("-" * 40)

        test_ticker = self.test_tickers["single"][0]

        for target_frequency in ["monthly"]:  # Focus on monthly for clear validation
            test_name = f"Resampling Accuracy - {target_frequency.upper()}"
            start_time = time.time()

            try:
                # Get pre-computed cache data
                precomputed_data = self.fetcher._load_fallback_cache(
                    [test_ticker], target_frequency
                )

                # Get daily data for manual resampling
                daily_data = self.fetcher._load_fallback_cache([test_ticker], "daily")

                if precomputed_data is None or daily_data is None:
                    self.log_test_result(
                        test_name, "SKIP", "Missing data for accuracy comparison", duration=0
                    )
                    continue

                # Filter to a common time period for comparison
                test_start = "2023-01-01"
                test_end = "2023-12-31"

                precomputed_filtered = self.fetcher._apply_date_filtering(
                    precomputed_data, test_start, test_end
                )
                daily_filtered = self.fetcher._apply_date_filtering(
                    daily_data, test_start, test_end
                )

                if precomputed_filtered.empty or daily_filtered.empty:
                    self.log_test_result(
                        test_name,
                        "SKIP",
                        f"No data in test period {test_start} to {test_end}",
                        duration=0,
                    )
                    continue

                # Manual resampling simulation (simplified)
                # Focus on Close prices for comparison
                daily_close = daily_filtered[daily_filtered["Data_Type"] == "Close"].copy()
                precomputed_close = precomputed_filtered[
                    precomputed_filtered["Data_Type"] == "Close"
                ].copy()

                if daily_close.empty or precomputed_close.empty:
                    self.log_test_result(
                        test_name, "SKIP", "No Close prices for comparison", duration=0
                    )
                    continue

                # Simple monthly end validation - compare a few data points
                # Get end-of-month values from both datasets
                daily_monthly = daily_close.resample("M")["Value"].last().dropna()
                precomputed_monthly = precomputed_close.set_index(precomputed_close.index)["Value"]

                # Find common dates for comparison
                common_dates = daily_monthly.index.intersection(precomputed_monthly.index)

                if len(common_dates) >= 3:  # Need at least 3 points for meaningful comparison
                    differences = []
                    for date in common_dates[:5]:  # Compare first 5 common dates
                        daily_val = daily_monthly[date]
                        precomputed_val = precomputed_monthly[date]
                        if pd.notna(daily_val) and pd.notna(precomputed_val):
                            pct_diff = abs(daily_val - precomputed_val) / daily_val * 100
                            differences.append(pct_diff)

                    if differences:
                        avg_difference = sum(differences) / len(differences)
                        max_difference = max(differences)

                        duration = time.time() - start_time

                        # Allow small tolerance for floating point differences
                        if (
                            avg_difference < 0.01 and max_difference < 0.1
                        ):  # Less than 0.01% average, 0.1% max
                            self.log_test_result(
                                test_name,
                                "PASS",
                                f"Accurate resampling: avg diff {avg_difference:.4f}%, max {max_difference:.4f}%",
                                data={
                                    "comparison_points": len(differences),
                                    "avg_difference_pct": avg_difference,
                                    "max_difference_pct": max_difference,
                                    "test_period": f"{test_start} to {test_end}",
                                },
                                duration=duration,
                            )
                        else:
                            self.log_test_result(
                                test_name,
                                "WARN",
                                f"Resampling differences: avg {avg_difference:.4f}%, max {max_difference:.4f}%",
                                duration=duration,
                            )
                    else:
                        self.log_test_result(
                            test_name, "SKIP", "No valid comparison values found", duration=0
                        )
                else:
                    self.log_test_result(
                        test_name,
                        "SKIP",
                        f"Insufficient common dates: {len(common_dates)}",
                        duration=0,
                    )

            except Exception as e:
                duration = time.time() - start_time
                self.log_test_result(test_name, "FAIL", f"Exception: {str(e)}", duration=duration)

    def test_cache_file_operations(self):
        """Test 12: Cache file creation and management operations."""
        print("\n🔍 Test 12: Cache File Operations")
        print("-" * 40)

        test_ticker = self.test_tickers["single"][0]

        # Test cache file existence verification
        test_name = "Cache File Existence Verification"
        start_time = time.time()

        try:
            cache_files_found = {}

            for frequency in self.frequencies:
                cache_file = os.path.join(self.cache_dir, f"{test_ticker}_{frequency}_cache.pkl")
                exists = os.path.exists(cache_file)
                cache_files_found[frequency] = {"exists": exists, "path": cache_file}

                if exists:
                    # Get file stats
                    stat_info = os.stat(cache_file)
                    cache_files_found[frequency].update(
                        {
                            "size_mb": stat_info.st_size / 1024 / 1024,
                            "modified": datetime.fromtimestamp(stat_info.st_mtime).isoformat(),
                        }
                    )

            duration = time.time() - start_time
            found_count = sum(1 for info in cache_files_found.values() if info["exists"])

            self.log_test_result(
                test_name,
                "PASS",
                f"{found_count}/{len(self.frequencies)} cache files exist for {test_ticker}",
                data=cache_files_found,
                duration=duration,
            )

        except Exception as e:
            duration = time.time() - start_time
            self.log_test_result(test_name, "FAIL", f"Exception: {str(e)}", duration=duration)

        # Test cache loading performance for different file sizes
        test_name = "Cache Loading Performance by Frequency"
        start_time = time.time()

        try:
            performance_data = {}

            for frequency in self.frequencies:
                freq_start = time.time()
                data = self.fetcher._load_fallback_cache([test_ticker], frequency)
                freq_duration = time.time() - freq_start

                if data is not None:
                    performance_data[frequency] = {
                        "load_time_ms": freq_duration * 1000,
                        "records_loaded": len(data),
                        "records_per_second": len(data) / freq_duration if freq_duration > 0 else 0,
                    }

            duration = time.time() - start_time

            if performance_data:
                # Find fastest and slowest
                fastest = min(performance_data.items(), key=lambda x: x[1]["load_time_ms"])
                slowest = max(performance_data.items(), key=lambda x: x[1]["load_time_ms"])

                self.log_test_result(
                    test_name,
                    "PASS",
                    f"Fastest: {fastest[0]} ({fastest[1]['load_time_ms']:.1f}ms), Slowest: {slowest[0]} ({slowest[1]['load_time_ms']:.1f}ms)",
                    data=performance_data,
                    duration=duration,
                )
            else:
                self.log_test_result(
                    test_name, "FAIL", "No performance data collected", duration=duration
                )

        except Exception as e:
            duration = time.time() - start_time
            self.log_test_result(test_name, "FAIL", f"Exception: {str(e)}", duration=duration)

    # ===========================================
    # PHASE 4: PERFORMANCE & EDGE CASES
    # ===========================================

    def test_loading_performance(self):
        """Test 13: Measure cache loading speed for different batch sizes."""
        print("\n🔍 Test 13: Loading Performance")
        print("-" * 40)

        batch_performance = {}

        for batch_name, tickers in self.test_tickers.items():
            if not tickers:  # Skip empty ticker groups
                continue

            test_name = f"Loading Performance - {batch_name.upper()}"
            start_time = time.time()
            memory_before = self.get_memory_usage()

            try:
                # Test monthly frequency for consistent comparison
                data = self.fetcher._load_fallback_cache(tickers, "monthly")
                duration = time.time() - start_time
                memory_after = self.get_memory_usage()
                memory_delta = memory_after["rss_mb"] - memory_before["rss_mb"]

                if data is not None and not data.empty:
                    records_loaded = len(data)
                    tickers_loaded = len(data["Ticker"].unique())
                    records_per_second = records_loaded / duration if duration > 0 else 0
                    records_per_ticker = records_loaded / len(tickers) if tickers else 0

                    batch_performance[batch_name] = {
                        "ticker_count": len(tickers),
                        "duration_ms": duration * 1000,
                        "records_loaded": records_loaded,
                        "records_per_second": records_per_second,
                        "records_per_ticker": records_per_ticker,
                        "memory_delta_mb": memory_delta,
                        "tickers_loaded": tickers_loaded,
                    }

                    self.log_test_result(
                        test_name,
                        "PASS",
                        f"{len(tickers)} tickers, {records_loaded} records, {duration * 1000:.1f}ms, {records_per_second:.0f} rec/s",
                        data=batch_performance[batch_name],
                        duration=duration,
                    )
                else:
                    self.log_test_result(
                        test_name,
                        "FAIL",
                        f"No data loaded for batch {batch_name}",
                        duration=duration,
                    )

            except Exception as e:
                duration = time.time() - start_time
                self.log_test_result(test_name, "FAIL", f"Exception: {str(e)}", duration=duration)

        # Performance scaling analysis
        if len(batch_performance) >= 2:
            test_name = "Performance Scaling Analysis"
            start_time = time.time()

            try:
                # Calculate performance scaling
                batch_items = list(batch_performance.items())
                scaling_analysis = {}

                for i, (batch_name, perf) in enumerate(batch_items):
                    if i > 0:
                        prev_name, prev_perf = batch_items[i - 1]

                        ticker_ratio = perf["ticker_count"] / prev_perf["ticker_count"]
                        time_ratio = perf["duration_ms"] / prev_perf["duration_ms"]
                        memory_ratio = (
                            (perf["memory_delta_mb"] / prev_perf["memory_delta_mb"])
                            if prev_perf["memory_delta_mb"] > 0
                            else 1
                        )

                        scaling_analysis[f"{prev_name}_to_{batch_name}"] = {
                            "ticker_ratio": ticker_ratio,
                            "time_ratio": time_ratio,
                            "memory_ratio": memory_ratio,
                            "efficiency": ticker_ratio / time_ratio if time_ratio > 0 else 0,
                        }

                duration = time.time() - start_time

                # Evaluate scaling efficiency
                avg_efficiency = sum(s["efficiency"] for s in scaling_analysis.values()) / len(
                    scaling_analysis
                )

                if avg_efficiency > 0.8:  # Good scaling if efficiency > 80%
                    self.log_test_result(
                        test_name,
                        "PASS",
                        f"Good scaling efficiency: {avg_efficiency:.2f}",
                        data=scaling_analysis,
                        duration=duration,
                    )
                else:
                    self.log_test_result(
                        test_name,
                        "WARN",
                        f"Suboptimal scaling efficiency: {avg_efficiency:.2f}",
                        data=scaling_analysis,
                        duration=duration,
                    )

            except Exception as e:
                duration = time.time() - start_time
                self.log_test_result(test_name, "FAIL", f"Exception: {str(e)}", duration=duration)

    def test_memory_usage(self):
        """Test 14: Monitor memory consumption during large cache operations."""
        print("\n🔍 Test 14: Memory Usage")
        print("-" * 40)

        test_name = "Memory Usage During Large Operations"
        start_time = time.time()

        try:
            large_batch = self.test_tickers.get(
                "large_batch", self.test_tickers.get("medium_batch", [])
            )
            if not large_batch:
                self.log_test_result(
                    test_name, "SKIP", "No large batch tickers available", duration=0
                )
                return

            memory_snapshots = {}

            # Initial memory
            memory_snapshots["initial"] = self.get_memory_usage()

            # Load daily data (largest)
            daily_data = self.fetcher._load_fallback_cache(large_batch, "daily")
            memory_snapshots["after_daily"] = self.get_memory_usage()

            # Load weekly data
            weekly_data = self.fetcher._load_fallback_cache(large_batch, "weekly")
            memory_snapshots["after_weekly"] = self.get_memory_usage()

            # Load monthly data
            monthly_data = self.fetcher._load_fallback_cache(large_batch, "monthly")
            memory_snapshots["after_monthly"] = self.get_memory_usage()

            # Apply date filtering (memory intensive operation)
            if daily_data is not None:
                filtered_data = self.fetcher._apply_date_filtering(
                    daily_data, "2023-01-01", "2023-12-31"
                )
                memory_snapshots["after_filtering"] = self.get_memory_usage()

            # Calculate memory deltas
            memory_analysis = {}
            base_memory = memory_snapshots["initial"]["rss_mb"]

            for operation, snapshot in memory_snapshots.items():
                if operation != "initial":
                    memory_analysis[operation] = {
                        "absolute_mb": snapshot["rss_mb"],
                        "delta_mb": snapshot["rss_mb"] - base_memory,
                        "percent_used": snapshot["percent"],
                    }

            duration = time.time() - start_time

            # Evaluate memory usage
            max_memory_delta = max(
                (analysis["delta_mb"] for analysis in memory_analysis.values()), default=0
            )

            # Check if memory usage is reasonable (less than 500MB increase)
            if max_memory_delta < 500:
                self.log_test_result(
                    test_name,
                    "PASS",
                    f"Reasonable memory usage: max {max_memory_delta:.1f}MB increase",
                    data=memory_analysis,
                    duration=duration,
                )
            elif max_memory_delta < 1000:
                self.log_test_result(
                    test_name,
                    "WARN",
                    f"High memory usage: max {max_memory_delta:.1f}MB increase",
                    data=memory_analysis,
                    duration=duration,
                )
            else:
                self.log_test_result(
                    test_name,
                    "FAIL",
                    f"Excessive memory usage: max {max_memory_delta:.1f}MB increase",
                    data=memory_analysis,
                    duration=duration,
                )

            # Memory cleanup test
            del daily_data, weekly_data, monthly_data
            if "filtered_data" in locals():
                del filtered_data

            memory_snapshots["after_cleanup"] = self.get_memory_usage()
            memory_cleanup = memory_snapshots["after_cleanup"]["rss_mb"] - base_memory

            cleanup_test_name = "Memory Cleanup Efficiency"
            if memory_cleanup < max_memory_delta * 0.5:  # At least 50% cleanup
                self.log_test_result(
                    cleanup_test_name,
                    "PASS",
                    f"Good cleanup: {memory_cleanup:.1f}MB remaining vs {max_memory_delta:.1f}MB max",
                    duration=0,
                )
            else:
                self.log_test_result(
                    cleanup_test_name,
                    "WARN",
                    f"Poor cleanup: {memory_cleanup:.1f}MB remaining vs {max_memory_delta:.1f}MB max",
                    duration=0,
                )

        except Exception as e:
            duration = time.time() - start_time
            self.log_test_result(test_name, "FAIL", f"Exception: {str(e)}", duration=duration)

    def test_edge_case_handling(self):
        """Test 15: Edge cases - empty cache, invalid date ranges, etc."""
        print("\n🔍 Test 15: Edge Case Handling")
        print("-" * 40)

        # Test invalid date ranges
        test_name = "Invalid Date Range Handling"
        start_time = time.time()

        try:
            test_ticker = self.test_tickers["single"][0]
            edge_cases = [
                ("future_dates", "2030-01-01", "2030-12-31"),
                ("reverse_dates", "2023-12-31", "2023-01-01"),  # End before start
                ("invalid_format", "2023-13-01", "2023-12-31"),  # Invalid month
                ("very_old", "1900-01-01", "1900-12-31"),
            ]

            edge_results = {}

            for case_name, start_date, end_date in edge_cases:
                try:
                    data = self.fetcher._load_fallback_cache(
                        [test_ticker], "monthly", start_date, end_date
                    )
                    edge_results[case_name] = {
                        "status": "no_error",
                        "data_returned": data is not None and not data.empty,
                        "record_count": len(data) if data is not None else 0,
                    }
                except Exception as e:
                    edge_results[case_name] = {
                        "status": "error_raised",
                        "error_type": type(e).__name__,
                        "error_message": str(e)[:100],  # Truncate long messages
                    }

            duration = time.time() - start_time

            # Evaluate edge case handling
            graceful_count = sum(
                1
                for result in edge_results.values()
                if result["status"] == "no_error"
                or "date" in result.get("error_message", "").lower()
            )

            if graceful_count >= len(edge_cases) * 0.8:  # 80% graceful handling
                self.log_test_result(
                    test_name,
                    "PASS",
                    f"Graceful handling: {graceful_count}/{len(edge_cases)} cases",
                    data=edge_results,
                    duration=duration,
                )
            else:
                self.log_test_result(
                    test_name,
                    "WARN",
                    f"Some edge cases not handled gracefully: {graceful_count}/{len(edge_cases)}",
                    data=edge_results,
                    duration=duration,
                )

        except Exception as e:
            duration = time.time() - start_time
            self.log_test_result(test_name, "FAIL", f"Exception: {str(e)}", duration=duration)

        # Test empty ticker lists
        test_name = "Empty Ticker List Handling"
        start_time = time.time()

        try:
            empty_data = self.fetcher._load_fallback_cache([], "monthly")
            duration = time.time() - start_time

            if empty_data is None or empty_data.empty:
                self.log_test_result(
                    test_name, "PASS", "Empty ticker list handled gracefully", duration=duration
                )
            else:
                self.log_test_result(
                    test_name,
                    "WARN",
                    f"Unexpected data returned for empty list: {len(empty_data)} records",
                    duration=duration,
                )

        except Exception as e:
            duration = time.time() - start_time
            self.log_test_result(
                test_name, "PASS", f"Graceful error for empty list: {str(e)}", duration=duration
            )

        # Test extremely large date ranges
        test_name = "Large Date Range Handling"
        start_time = time.time()

        try:
            test_ticker = self.test_tickers["single"][0]
            large_range_data = self.fetcher._load_fallback_cache(
                [test_ticker], "daily", "1980-01-01", "2025-12-31"
            )
            duration = time.time() - start_time

            if large_range_data is not None:
                record_count = len(large_range_data)
                # Should be a substantial number of records for this range
                if record_count > 1000:
                    self.log_test_result(
                        test_name,
                        "PASS",
                        f"Large date range handled: {record_count} records in {duration:.2f}s",
                        data={"record_count": record_count, "duration": duration},
                        duration=duration,
                    )
                else:
                    self.log_test_result(
                        test_name,
                        "WARN",
                        f"Unexpectedly few records for large range: {record_count}",
                        duration=duration,
                    )
            else:
                self.log_test_result(
                    test_name, "FAIL", "No data returned for large date range", duration=duration
                )

        except Exception as e:
            duration = time.time() - start_time
            self.log_test_result(test_name, "FAIL", f"Exception: {str(e)}", duration=duration)

    def test_data_quality_validation(self):
        """Test 16: Verify data structure, columns, index consistency."""
        print("\n🔍 Test 16: Data Quality Validation")
        print("-" * 40)

        test_ticker = self.test_tickers["single"][0]

        # Test data structure consistency across frequencies
        test_name = "Data Structure Consistency"
        start_time = time.time()

        try:
            structure_analysis = {}

            for frequency in self.frequencies:
                data = self.fetcher._load_fallback_cache([test_ticker], frequency)

                if data is not None and not data.empty:
                    structure_analysis[frequency] = {
                        "columns": list(data.columns),
                        "index_type": type(data.index).__name__,
                        "data_types": {col: str(data[col].dtype) for col in data.columns},
                        "has_nulls": {col: data[col].isnull().any() for col in data.columns},
                        "unique_tickers": len(data["Ticker"].unique()),
                        "unique_data_types": list(data["Data_Type"].unique()),
                    }

            duration = time.time() - start_time

            # Check consistency across frequencies
            if len(structure_analysis) >= 2:
                first_freq = list(structure_analysis.keys())[0]
                reference = structure_analysis[first_freq]

                inconsistencies = []
                for freq, analysis in structure_analysis.items():
                    if freq != first_freq:
                        if analysis["columns"] != reference["columns"]:
                            inconsistencies.append(f"{freq}: different columns")
                        if analysis["index_type"] != reference["index_type"]:
                            inconsistencies.append(f"{freq}: different index type")
                        if set(analysis["unique_data_types"]) != set(
                            reference["unique_data_types"]
                        ):
                            inconsistencies.append(f"{freq}: different data types")

                if not inconsistencies:
                    self.log_test_result(
                        test_name,
                        "PASS",
                        f"Consistent structure across {len(structure_analysis)} frequencies",
                        data=structure_analysis,
                        duration=duration,
                    )
                else:
                    self.log_test_result(
                        test_name,
                        "FAIL",
                        f"Structure inconsistencies: {'; '.join(inconsistencies)}",
                        data=structure_analysis,
                        duration=duration,
                    )
            else:
                self.log_test_result(
                    test_name, "SKIP", "Insufficient data for consistency check", duration=duration
                )

        except Exception as e:
            duration = time.time() - start_time
            self.log_test_result(test_name, "FAIL", f"Exception: {str(e)}", duration=duration)

        # Test data value ranges and sanity
        test_name = "Data Value Sanity Checks"
        start_time = time.time()

        try:
            monthly_data = self.fetcher._load_fallback_cache([test_ticker], "monthly")

            if monthly_data is not None and not monthly_data.empty:
                sanity_checks = {}

                # Check Close prices
                close_data = monthly_data[monthly_data["Data_Type"] == "Close"]
                if not close_data.empty:
                    close_values = close_data["Value"]
                    sanity_checks["close_prices"] = {
                        "min_value": float(close_values.min()),
                        "max_value": float(close_values.max()),
                        "mean_value": float(close_values.mean()),
                        "has_negatives": (close_values < 0).any(),
                        "has_zeros": (close_values == 0).any(),
                        "reasonable_range": (close_values.min() > 0)
                        and (close_values.max() < 10000),  # Reasonable for most stocks
                    }

                # Check date index ordering
                date_checks = {
                    "is_sorted": monthly_data.index.is_monotonic_increasing,
                    "has_duplicates": monthly_data.index.duplicated().any(),
                    "date_range_days": (monthly_data.index.max() - monthly_data.index.min()).days,
                }
                sanity_checks["date_index"] = date_checks

                duration = time.time() - start_time

                # Evaluate sanity
                issues = []
                if "close_prices" in sanity_checks:
                    close_checks = sanity_checks["close_prices"]
                    if close_checks["has_negatives"]:
                        issues.append("negative prices")
                    if close_checks["has_zeros"]:
                        issues.append("zero prices")
                    if not close_checks["reasonable_range"]:
                        issues.append("unreasonable price range")

                if not date_checks["is_sorted"]:
                    issues.append("unsorted dates")
                if date_checks["has_duplicates"]:
                    issues.append("duplicate dates")

                if not issues:
                    self.log_test_result(
                        test_name,
                        "PASS",
                        "All data sanity checks passed",
                        data=sanity_checks,
                        duration=duration,
                    )
                else:
                    self.log_test_result(
                        test_name,
                        "WARN",
                        f"Data quality issues: {'; '.join(issues)}",
                        data=sanity_checks,
                        duration=duration,
                    )
            else:
                self.log_test_result(
                    test_name, "SKIP", "No monthly data available for sanity checks", duration=0
                )

        except Exception as e:
            duration = time.time() - start_time
            self.log_test_result(test_name, "FAIL", f"Exception: {str(e)}", duration=duration)

        # ===========================================
        # TEST RUNNER METHODS
        # ===========================================    def run_phase_1_2_tests(self):
        """Run Phase 1 & 2 tests for validation."""
        print("🚀 Running Phase 1 & 2 Cache Retrieval Tests")
        print("=" * 60)

        try:
            # Phase 1: Setup
            print("\n📋 PHASE 1: Foundation & Setup")
            self.setup_environment()

            # Phase 2: Core Cache Loading Tests
            print("\n📋 PHASE 2: Core Cache Loading Tests")
            self.test_basic_cache_loading()
            self.test_multi_ticker_loading()
            self.test_missing_cache_handling()
            self.test_date_filtering_integration()

            # Generate summary
            self.generate_test_summary()

        except Exception as e:
            print(f"\n❌ Critical test failure: {e}")
            import traceback

            traceback.print_exc()

    def run_phase_3_tests(self):
        """Run Phase 3 tests for multi-frequency logic validation."""
        print("🚀 Running Phase 3 Multi-Frequency Logic Tests")
        print("=" * 60)

        try:
            # Setup
            print("\n📋 PHASE 1: Foundation & Setup")
            self.setup_environment()

            # Phase 3: Multi-Frequency Logic Tests
            print("\n📋 PHASE 3: Multi-Frequency Logic Tests")
            self.test_frequency_specific_loading()
            self.test_automatic_resampling()
            self.test_resampling_accuracy()
            self.test_cache_file_operations()

            # Generate summary
            self.generate_test_summary()

        except Exception as e:
            print(f"\n❌ Critical test failure: {e}")
            import traceback

            traceback.print_exc()

    def run_phase_4_tests(self):
        """Run Phase 4 tests for performance and edge case validation."""
        print("🚀 Running Phase 4 Performance & Edge Cases Tests")
        print("=" * 60)

        try:
            # Setup
            print("\n📋 PHASE 1: Foundation & Setup")
            self.setup_environment()

            # Phase 4: Performance & Edge Cases Tests
            print("\n📋 PHASE 4: Performance & Edge Cases Tests")
            self.test_loading_performance()
            self.test_memory_usage()
            self.test_edge_case_handling()
            self.test_data_quality_validation()

            # Generate summary
            self.generate_test_summary()

        except Exception as e:
            print(f"\n❌ Critical test failure: {e}")
            import traceback

            traceback.print_exc()

    def run_all_tests(self):
        """Run complete test suite - Phases 1, 2, 3, and 4."""
        print("🚀 Running Complete Cache Retrieval Test Suite")
        print("=" * 60)

        try:
            # Phase 1: Setup
            print("\n📋 PHASE 1: Foundation & Setup")
            self.setup_environment()

            # Phase 2: Core Cache Loading Tests
            print("\n📋 PHASE 2: Core Cache Loading Tests")
            self.test_basic_cache_loading()
            self.test_multi_ticker_loading()
            self.test_missing_cache_handling()
            self.test_date_filtering_integration()

            # Phase 3: Multi-Frequency Logic Tests
            print("\n📋 PHASE 3: Multi-Frequency Logic Tests")
            self.test_frequency_specific_loading()
            self.test_automatic_resampling()
            self.test_resampling_accuracy()
            self.test_cache_file_operations()

            # Phase 4: Performance & Edge Cases Tests
            print("\n📋 PHASE 4: Performance & Edge Cases Tests")
            self.test_loading_performance()
            self.test_memory_usage()
            self.test_edge_case_handling()
            self.test_data_quality_validation()

            # Generate summary
            self.generate_test_summary()

        except Exception as e:
            print(f"\n❌ Critical test failure: {e}")
            import traceback

            traceback.print_exc()

    def generate_test_summary(self):
        """Generate test summary for completed tests."""
        print("\n📊 TEST SUMMARY")
        print("=" * 60)

        if not self.test_results:
            print("No test results to summarize")
            return

        total_tests = len(self.test_results)
        passed = len([r for r in self.test_results if r["status"] == "PASS"])
        failed = len([r for r in self.test_results if r["status"] == "FAIL"])
        warned = len([r for r in self.test_results if r["status"] == "WARN"])
        skipped = len([r for r in self.test_results if r["status"] == "SKIP"])

        print(f"Total Tests: {total_tests}")
        print(f"✅ Passed: {passed}")
        print(f"❌ Failed: {failed}")
        print(f"⚠️  Warned: {warned}")
        print(f"⏭️  Skipped: {skipped}")
        print(f"📈 Success Rate: {(passed / total_tests) * 100:.1f}%")

        # Show failed tests
        if failed > 0:
            print("\n❌ FAILED TESTS:")
            for result in self.test_results:
                if result["status"] == "FAIL":
                    print(f"  - {result['test_name']}: {result['message']}")

        # Show warnings
        if warned > 0:
            print("\n⚠️  WARNED TESTS:")
            for result in self.test_results:
                if result["status"] == "WARN":
                    print(f"  - {result['test_name']}: {result['message']}")

        # Performance summary
        durations = [r["duration_seconds"] for r in self.test_results if r["duration_seconds"]]
        if durations:
            avg_duration = sum(durations) / len(durations)
            total_duration = sum(durations)
            print(
                f"\n⏱️  Performance: Total {total_duration:.2f}s, Average {avg_duration:.2f}s per test"
            )


def main():
    """Main test runner for Phase 4 validation."""
    tester = CacheRetrievalTester()
    tester.run_phase_4_tests()


if __name__ == "__main__":
    main()

print("✅ Cache Retrieval Tester class loaded successfully!")
