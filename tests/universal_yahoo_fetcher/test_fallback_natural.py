"""
test_fallback_natural.py

Test 1: Natural Yahoo Fetch Failure → Fallback Cache Testing

Strategy:
- Try Yahoo fetch (save to safe test_outputs directory)
- On natural failure (rate limits, network issues), test fallback from protected cache
- No risk to existing fallback_cache data

Author: Fatima Ezzahra Jabiri
Date: 2025-07-17
"""

import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..', 'src'))

import pandas as pd
import json
from datetime import datetime, timedelta
from typing import List, Dict, Any
import warnings
import time

warnings.filterwarnings('ignore')

# Import the universal fetcher
from shared.universal_yahoo_fetcher import UniversalYahooFetcher

class NaturalFallbackTester:
    """
    Test natural Yahoo API failures and fallback cache functionality.
    Protects existing cache while testing realistic scenarios.
    """
    
    def __init__(self):
        """Initialize the tester with safe directories."""
        # Protected fallback cache (read-only) - FIXED ABSOLUTE PATH
        script_dir = os.path.dirname(__file__)
        self.protected_cache_dir = os.path.abspath(os.path.join(script_dir, "..", "..", "data", "raw", "fallback_cache"))
        
        # Safe test data directory (safe to write) - FIXED PATH
        self.test_data_dir = os.path.join(script_dir, "data", "test_outputs")
        os.makedirs(self.test_data_dir, exist_ok=True)
        
        # Test tickers (from your actual cache)
        #self.test_tickers = ["AAPL", "MSFT", "GOOGL", "SPY", "IWM"]
        # Apple only 
        self.test_tickers = ["AAPL"]
        self.start_date = "2023-01-01"
        self.end_date = "2023-12-31"
        
        # Verify paths exist
        self._verify_paths()
        
        print("🧪 Natural Fallback Cache Testing (Test 1)")
        print("=" * 60)
        print(f"🛡️  Protected cache: {self.protected_cache_dir}")
        print(f"📁 Test output dir: {self.test_data_dir}")
        print(f"🎯 Test tickers: {self.test_tickers}")
        print("=" * 60)
    
    def _verify_paths(self):
        """Verify that the cache directory exists and has AAPL files."""
        print(f"🔍 Verifying paths...")
        
        # Check protected cache directory
        if not os.path.exists(self.protected_cache_dir):
            raise FileNotFoundError(f"Protected cache directory not found: {self.protected_cache_dir}")
        
        print(f"   ✅ Protected cache exists: {self.protected_cache_dir}")
        
        # Check for AAPL cache files
        aapl_monthly = os.path.join(self.protected_cache_dir, "AAPL_monthly_cache.pkl")
        aapl_daily = os.path.join(self.protected_cache_dir, "AAPL_daily_cache.pkl")
        
        if os.path.exists(aapl_monthly):
            print(f"   ✅ AAPL monthly cache found: {aapl_monthly}")
        else:
            print(f"   ❌ AAPL monthly cache missing: {aapl_monthly}")
            
        if os.path.exists(aapl_daily):
            print(f"   ✅ AAPL daily cache found: {aapl_daily}")
        else:
            print(f"   ❌ AAPL daily cache missing: {aapl_daily}")
        
        # Check test output directory
        print(f"   ✅ Test output dir: {self.test_data_dir}")
        print()
    
    def run_test_1(self):
        """
        Test 1: Natural Yahoo Failure → Fallback Testing
        
        Flow:
        1. Try Yahoo fetch (natural success/failure)
        2. On failure, test fallback from protected cache
        3. Validate data quality and consistency
        """
        print("\n🚀 Starting Test 1: Natural Yahoo → Fallback Workflow")
        print("-" * 50)
        
        # Step 1: Attempt Yahoo fetch with safe directory
        yahoo_results = self._test_yahoo_fetch()
        
        # Step 2: Test fallback for any failed tickers
        fallback_results = self._test_fallback_cache()
        
        # Step 3: Analyze results
        self._analyze_results(yahoo_results, fallback_results)
        
        # Step 4: Data quality validation
        self._validate_data_quality(yahoo_results, fallback_results)
        
        print("\n✅ Test 1 Complete!")
        return yahoo_results, fallback_results
    
    def _test_yahoo_fetch(self) -> Dict[str, Any]:
        """
        Attempt Yahoo fetch with safe test directory.
        Natural failures are expected and useful for testing.
        """
        print("\n📡 Step 1: Testing Yahoo Finance Fetch")
        print("     (Natural failures expected - this is good for testing!)")
        
        results = {
            "success": [],
            "failed": [],
            "errors": {},
            "data": {},
            "fetch_time": None
        }
        
        # Create fetcher with SAFE test directory (for Yahoo-only attempts)
        test_fetcher = UniversalYahooFetcher(fallback_dir=self.test_data_dir)
        print("   Using test directory for saves:", self.test_data_dir)
        print("   NOTE: This fetcher will NOT use fallback (test_outputs is empty)")
        
        start_time = time.time()
        
        for ticker in self.test_tickers:
            try:
                print(f"   Fetching {ticker} from Yahoo API only...", end=" ")
                
                # IMPORTANT: Force Yahoo-only, no fallback from empty test_outputs
                data = test_fetcher.fetch_yahoo_universal(
                    tickers=[ticker],
                    start_date=self.start_date,
                    end_date=self.end_date,
                    frequency="monthly",
                    use_fallback=False,  # CRITICAL: Don't use fallback (test_outputs is empty)
                    save_fallback=True   # Save to test_outputs if Yahoo succeeds
                )
                #print("data shape:", data.shape if data is not None else "None")
                #breakpoint()
                if data is not None and not data.empty:
                    results["success"].append(ticker)
                    results["data"][ticker] = data
                    print("✅ SUCCESS")
                else:
                    results["failed"].append(ticker)
                    print("❌ NO DATA")
                    
            except Exception as e:
                results["failed"].append(ticker)
                results["errors"][ticker] = str(e)
                print(f"❌ ERROR: {str(e)[:50]}...")
                
            # Small delay to avoid immediate rate limiting
            time.sleep(1)
        
        results["fetch_time"] = time.time() - start_time
        
        print(f"\n📊 Yahoo Fetch Results:")
        print(f"   ✅ Successful: {len(results['success'])} tickers")
        print(f"   ❌ Failed: {len(results['failed'])} tickers") 
        print(f"   ⏱️  Total time: {results['fetch_time']:.2f} seconds")
        
        return results
    
    def _test_fallback_cache(self) -> Dict[str, Any]:
        """
        Test fallback cache loading from protected directory.
        This should work for tickers that have cached data.
        """
        print("\n🛡️  Step 2: Testing Fallback Cache Loading")
        print("     (Loading from protected cache - read-only)")
        
        results = {
            "success": [],
            "failed": [],
            "errors": {},
            "data": {},
            "load_time": None
        }
        
        # Create fetcher with PROTECTED cache directory (for fallback loading)
        fallback_fetcher = UniversalYahooFetcher(fallback_dir=self.protected_cache_dir)
        print("   Using protected cache directory:", self.protected_cache_dir)
        print("   NOTE: This fetcher will ONLY load from existing cache (no Yahoo API)")
        
        start_time = time.time()
        
        for ticker in self.test_tickers:
            try:
                print(f"   Loading {ticker} from protected cache...", end=" ")
                
                # IMPORTANT: This is pure cache loading, no Yahoo API attempts
                data = fallback_fetcher.fetch_yahoo_universal(
                    tickers=[ticker],
                    start_date=self.start_date,
                    end_date=self.end_date,
                    frequency="monthly",
                    use_fallback=True,   # Use the protected fallback cache
                    save_fallback=False  # CRITICAL: Don't overwrite protected cache
                )
                print(data.head())
                if data is not None and not data.empty:
                    results["success"].append(ticker)
                    results["data"][ticker] = data
                    print(f"✅ SUCCESS ({len(data)} records)")
                else:
                    results["failed"].append(ticker)
                    print("❌ NO CACHE DATA")
                    
            except Exception as e:
                results["failed"].append(ticker)
                results["errors"][ticker] = str(e)
                print(f"❌ ERROR: {str(e)[:50]}...")
        
        results["load_time"] = time.time() - start_time
        
        print(f"\n📊 Fallback Cache Results:")
        print(f"   ✅ Successful: {len(results['success'])} tickers")
        print(f"   ❌ Failed: {len(results['failed'])} tickers")
        print(f"   ⏱️  Total time: {results['load_time']:.2f} seconds")
        
        return results
    
    def _analyze_results(self, yahoo_results: Dict, fallback_results: Dict):
        """Analyze the combined results of Yahoo fetch and fallback testing."""
        print("\n📊 Step 3: Results Analysis")
        print("-" * 30)
        
        # Coverage analysis
        total_tickers = len(self.test_tickers)
        yahoo_success = len(yahoo_results["success"])
        fallback_success = len(fallback_results["success"])
        
        # Combined coverage
        all_successful = set(yahoo_results["success"]) | set(fallback_results["success"])
        combined_coverage = len(all_successful)
        
        print(f"📈 Coverage Analysis:")
        print(f"   Total tickers tested: {total_tickers}")
        print(f"   Yahoo success rate: {yahoo_success}/{total_tickers} ({yahoo_success/total_tickers*100:.1f}%)")
        print(f"   Fallback success rate: {fallback_success}/{total_tickers} ({fallback_success/total_tickers*100:.1f}%)")
        print(f"   Combined coverage: {combined_coverage}/{total_tickers} ({combined_coverage/total_tickers*100:.1f}%)")
        
        # Performance comparison
        if yahoo_results["fetch_time"] and fallback_results["load_time"]:
            yahoo_speed = yahoo_results["fetch_time"] / max(1, yahoo_success)
            fallback_speed = fallback_results["load_time"] / max(1, fallback_success)
            
            print(f"\n⚡ Performance Comparison:")
            print(f"   Yahoo avg time per ticker: {yahoo_speed:.2f} seconds")
            print(f"   Fallback avg time per ticker: {fallback_speed:.2f} seconds")
            print(f"   Fallback speedup: {yahoo_speed/fallback_speed:.1f}x faster" if fallback_speed > 0 else "")
        
        # Failure analysis
        yahoo_failures = set(yahoo_results["failed"])
        fallback_failures = set(fallback_results["failed"])
        
        print(f"\n🔍 Failure Analysis:")
        print(f"   Yahoo failures: {yahoo_failures}")
        print(f"   Fallback failures: {fallback_failures}")
        print(f"   Tickers with no data anywhere: {yahoo_failures & fallback_failures}")
        
        # Fallback effectiveness
        fallback_rescued = yahoo_failures - fallback_failures
        if fallback_rescued:
            print(f"   🛡️  Fallback rescued: {fallback_rescued}")
            print(f"   🎯 Fallback effectiveness: {len(fallback_rescued)}/{len(yahoo_failures)} failures rescued")
    
    def _validate_data_quality(self, yahoo_results: Dict, fallback_results: Dict):
        """Validate the quality of data from both sources."""
        print("\n🔍 Step 4: Data Quality Validation")
        print("-" * 35)
        
        # Check data for overlapping tickers
        common_tickers = set(yahoo_results["data"].keys()) & set(fallback_results["data"].keys())
        
        if common_tickers:
            print(f"📊 Comparing data quality for {len(common_tickers)} common tickers...")
            
            for ticker in list(common_tickers)[:3]:  # Limit to first 3 for brevity
                yahoo_data = yahoo_results["data"][ticker]
                fallback_data = fallback_results["data"][ticker]
                
                print(f"\n   {ticker} Data Comparison:")
                print(f"     Yahoo: {len(yahoo_data)} records, {yahoo_data.index.min().date()} to {yahoo_data.index.max().date()}")
                print(f"     Cache: {len(fallback_data)} records, {fallback_data.index.min().date()} to {fallback_data.index.max().date()}")
                
                # Check column consistency
                yahoo_cols = set(yahoo_data.columns)
                cache_cols = set(fallback_data.columns)
                
                if yahoo_cols == cache_cols:
                    print(f"     ✅ Columns match: {len(yahoo_cols)} columns")
                else:
                    print(f"     ⚠️  Column differences:")
                    print(f"       Yahoo only: {yahoo_cols - cache_cols}")
                    print(f"       Cache only: {cache_cols - yahoo_cols}")
        
        else:
            print("ℹ️  No overlapping data to compare (expected if Yahoo failed completely)")
        
        # General data quality checks
        self._check_data_structure(yahoo_results["data"], "Yahoo")
        self._check_data_structure(fallback_results["data"], "Fallback")
    
    def _check_data_structure(self, data_dict: Dict, source_name: str):
        """Check basic data structure and quality."""
        if not data_dict:
            print(f"   {source_name}: No data to validate")
            return
        
        print(f"\n   {source_name} Data Structure Validation:")
        
        for ticker, data in list(data_dict.items())[:2]:  # Check first 2
            if data is not None and not data.empty:
                print(f"     {ticker}: ✅ {len(data)} records, {len(data.columns)} columns")
                
                # Check for required columns
                required_cols = ['Ticker', 'Data_Type', 'Value']
                missing_cols = [col for col in required_cols if col not in data.columns]
                if missing_cols:
                    print(f"       ⚠️  Missing columns: {missing_cols}")
                else:
                    print(f"       ✅ All required columns present")
            else:
                print(f"     {ticker}: ❌ Empty or None data")


def main():
    """Run Test 1: Natural Yahoo Failure → Fallback Testing."""
    print("🧪 Starting Natural Fallback Testing Suite")
    print("🎯 Test 1: Yahoo API (natural) → Fallback Cache")
    print()
    
    # Initialize tester
    tester = NaturalFallbackTester()
    
    # Run Test 1
    yahoo_results, fallback_results = tester.run_test_1()
    
    print("\n" + "=" * 60)
    print("🏁 Test 1 Complete!")
    print("\n💭 Ready for Test 2 & 3?")
    print("   Test 2: Partial failure scenarios (mixed success/failure)")
    print("   Test 3: Cache quality validation (data consistency checks)")
    print("\n📝 Test 1 Summary:")
    print(f"   Yahoo fetch: {len(yahoo_results['success'])}/{len(tester.test_tickers)} successful")
    print(f"   Fallback load: {len(fallback_results['success'])}/{len(tester.test_tickers)} successful") 
    print(f"   Protected cache: Safely preserved ✅")


if __name__ == "__main__":
    main()
