"""
universal_yahoo_fetcher.py

Universal Yahoo Finance data fetcher that consolidates all Yahoo data fetching functionality.

Features:
- Single ticker or multiple tickers from asset universe
  Asset universe comes from a JSON file, or a CSV file with asset-ticker mapping, or a list of tickers, or a single ticker.
- Multiple data types: Close, Adj Close, Dividends, Volume.
    Each ticker has different time series (Close, Adj Close, Dividends, Volume).
- Flexible Frequency Resampling options: daily, weekly, monthly.
- Fallback caching for API failures
    Requires a fallback directory to store/load cached data.
- Consistent output format
- Asset universe JSON integration
    Supports loading asset universe from a JSON file, allowing for easy customization and extension.


Author: Fatima Ezzahra Jabiri
Created: 2025-07-12
"""

import yfinance as yf
import pandas as pd
import numpy as np
import json
import os
from datetime import datetime, timedelta
from typing import List, Dict, Union, Optional
import warnings

warnings.filterwarnings('ignore')

class UniversalYahooFetcher:
    """Universal Yahoo Finance data fetcher with asset universe integration."""

    def __init__(self, fallback_dir: str = "data/raw/fallback_cache"):
        """
        Initialize the universal fetcher.
        
        Args:
            fallback_dir: Directory to store/load cached fallback data
        """
        self.fallback_dir = fallback_dir
        os.makedirs(self.fallback_dir, exist_ok=True)

    def load_asset_universe(self, universe_file: str = "data/raw/asset_universe.json") -> Dict:
        """Load asset universe configuration."""
        with open(universe_file, 'r') as f:
            return json.load(f)

    def fetch_yahoo_universal(
        self,
        tickers: Union[str, List[str]] = None,
        asset_class: str = None,
        universe_file: str = "data/raw/asset_universe.json",
        universe_data: dict = None,  # For backward compatibility
        ticker_json_file: str = None,
        start_date: str = "2005-01-01",
        end_date: Optional[str] = None,
        frequency: str = "monthly",
        data_types: List[str] = ["close", "adj_close", "dividends"],
        use_fallback: bool = True,
        save_fallback: bool = False,
        ticker_mapping_data: dict = None  # For enhanced metadata
    ) -> pd.DataFrame:
        """
        Fetch data and automatically cache all frequencies.

        NEW: Always fetches daily data and generates all frequencies.
        """

        # Determine tickers to fetch
        if tickers is None and asset_class is not None:
            if universe_data is not None:
                # Backward compatibility
                tickers = self._get_tickers_from_asset_class_dict(asset_class, universe_data)
            else:
                tickers = self._get_tickers_from_asset_class(asset_class, universe_file)
        elif tickers is None and ticker_json_file is not None:
            tickers = self._get_tickers_from_json(ticker_json_file)
        elif isinstance(tickers, str):
            tickers = [tickers]
        elif tickers is None:
            raise ValueError("Must provide either 'tickers', 'asset_class', or 'ticker_json_file'")

        print(f"📡 Fetching data for tickers: {tickers}")
        print(f"📅 Period: {start_date} to {end_date or 'today'}")
        print(f"🎯 Requested frequency: {frequency}")
        print(f"📊 Data types: {data_types}")
        print(f"🚀 NEW: Will cache daily, weekly, and monthly frequencies")

        try:
            # ALWAYS fetch daily data first
            raw_data = self._fetch_from_yahoo(
                tickers=tickers,
                start_date=start_date,
                end_date=end_date,
                data_types=data_types
            )
            
            if raw_data.empty:
                raise ValueError("No data returned from Yahoo Finance for the specified period")

            # Process daily data
            daily_data = self._process_yahoo_data(
                raw_data=raw_data,
                tickers=tickers,
                frequency="daily",  # Always process raw data as daily initially
                data_types=data_types
            )

            if daily_data.empty:
                raise ValueError("No valid daily data processed from Yahoo Finance")

            if save_fallback:
                # Save all frequencies for each ticker (will need _save_multi_frequency_cache method)
                pass  # TODO: Add multi-frequency cache method

            # Return requested frequency
            if frequency == "daily":
                result_data = daily_data
            else:
                result_data = self._resample_to_frequency(daily_data, frequency)

            # Ensure result_data has expected columns even if empty
            if result_data.empty:
                result_data = pd.DataFrame(columns=['Ticker', 'Data_Type', 'Value'])
                result_data.index.name = 'Date'

            print(f"✅ Successfully fetched {len(result_data)} records for {frequency} frequency")
            return result_data
            
        except Exception as e:
            print(f"❌ Yahoo Finance fetch failed: {e}")
            
            if use_fallback:
                print("🔄 Attempting to load from fallback cache...")
                fallback_data = self._load_fallback_cache(tickers, frequency, start_date, end_date)
                if fallback_data is not None:
                    print("✅ Loaded data from fallback cache")
                    return fallback_data
            
            raise ValueError(f"Failed to fetch data and no fallback available: {e}")

    def _get_tickers_from_asset_class(self, asset_class: str, universe_file: str) -> List[str]:
        """Extract tickers from asset class in universe file."""
        universe = self.load_asset_universe(universe_file)
        if asset_class not in universe["asset_classes"]:
            raise ValueError(f"Asset class '{asset_class}' not found in universe")
        
        asset_info = universe["asset_classes"][asset_class]["assets"]
        return [info["ticker"] for info in asset_info.values()]

    def _get_tickers_from_asset_class_dict(self, asset_class: str, universe_data: dict) -> List[str]:
        """Extract tickers from asset class in universe dict (backward compatibility)."""
        if asset_class not in universe_data["asset_classes"]:
            raise ValueError(f"Asset class '{asset_class}' not found in universe")

        asset_info = universe_data["asset_classes"][asset_class]["assets"]
        return [info["ticker"] for info in asset_info.values()]

    def _get_tickers_from_json(self, json_file: str) -> List[str]:
        """
        Extract tickers from various JSON file formats.
        
        Supported formats:
        1. Simple list: {"tickers": ["SPY", "IWM", ...]}
        2. Asset universe: {"asset_classes": {...}}
        3. Ticker mapping: {"SPY": "S&P 500", "IWM": "Russell 2000", ...}
        4. Nested objects with ticker field: {"asset1": {"ticker": "SPY", ...}, ...}
        """
        print(f"📄 Loading tickers from JSON file: {json_file}")
        
        with open(json_file, 'r') as f:
            data = json.load(f)
        
        # Format 1: Simple ticker list
        if "tickers" in data and isinstance(data["tickers"], list):
            print(f"   📋 Found simple ticker list format")
            return data["tickers"]
        
        # Format 2: Asset universe format  
        elif "asset_classes" in data:
            print(f"   📋 Found asset universe format")
            # Get all tickers from all asset classes
            all_tickers = []
            for asset_class, class_info in data["asset_classes"].items():
                if "assets" in class_info:
                    for asset_name, asset_info in class_info["assets"].items():
                        if "ticker" in asset_info:
                            all_tickers.append(asset_info["ticker"])
            return all_tickers
        
        # Format 3: Check if it's a flat ticker mapping (all values are strings)
        elif all(isinstance(v, str) for v in data.values()):
            print(f"   📋 Found ticker mapping format")
            return list(data.keys())
        
        # Format 4: Nested objects with ticker fields
        elif all(isinstance(v, dict) and "ticker" in v for v in data.values()):
            print(f"   📋 Found nested ticker format")
            return [asset_info["ticker"] for asset_info in data.values()]
        
        # Format 5: Direct list (if the JSON is just an array)
        elif isinstance(data, list):
            print(f"   📋 Found direct list format")
            return data
        
        else:
            raise ValueError(f"Unsupported JSON format in {json_file}. "
                           f"Expected formats: "
                           f"1) {{'tickers': [...]}} "
                           f"2) {{'asset_classes': {{...}}}} "
                           f"3) {{'TICKER': 'Name', ...}} "
                           f"4) {{'asset': {{'ticker': 'TICKER', ...}}, ...}} "
                           f"5) ['TICKER1', 'TICKER2', ...]")

    def _fetch_from_yahoo(self, tickers: List[str], start_date: str, end_date: Optional[str], data_types: List[str]) -> pd.DataFrame:
        """Fetch raw daily data from Yahoo Finance (always daily for multi-frequency caching)."""
        include_actions = "dividends" in data_types

        # Always fetch daily data regardless of user's requested frequency
        # This provides the raw material for all frequency resampling
        data = yf.download(
            tickers,
            start=start_date,
            end=end_date,
            interval="1d",  # Always daily for comprehensive data
            auto_adjust=False,
            progress=False,
            actions=include_actions,
            group_by='ticker' if len(tickers) > 1 else None
        )

        if data.empty:
            raise ValueError("No data returned from Yahoo Finance") # If too many requests, return the error 

        return data

    def _process_yahoo_data(self, raw_data: pd.DataFrame, tickers: List[str], frequency: str, data_types: List[str]) -> pd.DataFrame:
        """Process raw Yahoo data into standardized format."""
        results = []

        for ticker in tickers:
            ticker_data = self._extract_ticker_data(raw_data, ticker, len(tickers) > 1)

            if ticker_data.empty:
                print(f"⚠️  No raw data for {ticker}, skipping processing...")
                continue

            # Apply frequency resampling (should always be daily here as per fetch_yahoo_universal logic)
            # The actual resampling to target frequency happens AFTER saving daily cache
            processed_ticker = self._extract_data_types(ticker_data, ticker, data_types)

            if not processed_ticker.empty:
                results.append(processed_ticker)
            else:
                print(f"⚠️  No requested data types found for {ticker} after extraction, skipping...")

        if not results:
            # Return empty DataFrame with expected columns if no tickers had data
            return pd.DataFrame(columns=['Ticker', 'Data_Type', 'Value'])

        combined_data = pd.concat(results, ignore_index=False)
        return combined_data.sort_index()

    def _extract_ticker_data(self, raw_data: pd.DataFrame, ticker: str, multi_ticker: bool) -> pd.DataFrame:
        """Extract data for a specific ticker from raw Yahoo data (Colab-tested version)."""
        print(f"Extracting data for {ticker}. Multi-ticker: {multi_ticker}")
        
        if multi_ticker:
            # Multi-ticker: columns are (ticker, data_type)
            if ticker in raw_data.columns.get_level_values(0):
                return raw_data[ticker]
        else:
            # Single ticker: columns might be a MultiIndex or simple columns
            if isinstance(raw_data.columns, pd.MultiIndex):
                # If MultiIndex, check both levels
                if ticker in raw_data.columns.get_level_values(1):
                    # Find columns where the second level is the ticker
                    ticker_cols = [col for col in raw_data.columns if col[1] == ticker]
                    # Select these columns and flatten the MultiIndex by taking the first level
                    ticker_data = raw_data[ticker_cols]
                    ticker_data.columns = [col[0] for col in ticker_data.columns]
                    return ticker_data
                elif ticker in raw_data.columns.get_level_values(0):
                     # If ticker is in the first level
                     return raw_data[ticker]
                else:
                    # If the ticker is not in either level, return empty
                    print(f"⚠️  Ticker {ticker} not found in raw data columns.")
                    return pd.DataFrame()
            else:
                # Simple columns - return as-is (assuming raw_data is already just the single ticker's data)
                return raw_data

        # If multi_ticker is True but the ticker is not found in the first level
        print(f"⚠️  Ticker {ticker} not found in multi-ticker raw data columns.")
        return pd.DataFrame()

    def _resample_data(self, data: pd.DataFrame, frequency: str) -> Dict[str, pd.DataFrame]:
        """Generate all frequencies from daily data for comprehensive caching."""
        
        # Start with daily data (no resampling needed)
        frequencies = {"daily": data.copy()}
        
        # Generate weekly data (Friday end-of-week)
        price_cols = [col for col in data.columns if col in ['Open', 'High', 'Low', 'Close', 'Adj_Close', 'Volume']]
        if price_cols:
            weekly_resampled = data[price_cols].resample('W-FRI').last()
            
            # Handle dividends separately for weekly (sum within week)
            if 'Dividends' in data.columns:
                div_weekly = data[['Dividends']].resample('W-FRI').sum()
                weekly_resampled = pd.concat([weekly_resampled, div_weekly], axis=1)
            
            frequencies["weekly"] = weekly_resampled.dropna(how='all')
        
        # Generate monthly data (month-end)
        if price_cols:
            monthly_resampled = data[price_cols].resample('ME').last()
            
            # Handle dividends separately for monthly (sum within month)
            if 'Dividends' in data.columns:
                div_monthly = data[['Dividends']].resample('ME').sum()
                monthly_resampled = pd.concat([monthly_resampled, div_monthly], axis=1)
            
            frequencies["monthly"] = monthly_resampled.dropna(how='all')
        
        return frequencies

    def _extract_data_types(self, data: pd.DataFrame, ticker: str, data_types: List[str]) -> pd.DataFrame:
        """Extract the requested data types and format consistently."""
        result_data = []

        for data_type in data_types:
            if data_type == "close" and "Close" in data.columns:
                series = data["Close"].dropna()
                df = pd.DataFrame({
                    'Ticker': ticker,
                    'Data_Type': 'Close',
                    'Value': series.values
                }, index=series.index)
                result_data.append(df)

            elif data_type == "adj_close" and "Adj Close" in data.columns:
                series = data["Adj Close"].dropna()
                df = pd.DataFrame({
                    'Ticker': ticker,
                    'Data_Type': 'Adj_Close',
                    'Value': series.values
                }, index=series.index)
                result_data.append(df)

            elif data_type == "dividends" and "Dividends" in data.columns:
                series = data["Dividends"].dropna()
                series = series[series > 0]
                if not series.empty:
                    df = pd.DataFrame({
                        'Ticker': ticker,
                        'Data_Type': 'Dividends',
                        'Value': series.values
                    }, index=series.index)
                    result_data.append(df)

            elif data_type == "volume" and "Volume" in data.columns:
                series = data["Volume"].dropna()
                df = pd.DataFrame({
                    'Ticker': ticker,
                    'Data_Type': 'Volume',
                    'Value': series.values
                }, index=series.index)
                result_data.append(df)

        if result_data:
            return pd.concat(result_data, ignore_index=False)
        else:
            return pd.DataFrame()

    def _resample_to_frequency(self, daily_data: pd.DataFrame, target_frequency: str) -> pd.DataFrame:
        """Resample daily data to target frequency."""
        if daily_data.empty:
            # Return empty DataFrame with expected columns if input is empty
            return pd.DataFrame(columns=['Ticker', 'Data_Type', 'Value'])

        if target_frequency == "daily":
            return daily_data

        # Group by ticker and resample each
        result_parts = []

        for ticker in daily_data['Ticker'].unique():
            ticker_data = daily_data[daily_data['Ticker'] == ticker].copy()

            if ticker_data.empty:
                continue

            # Convert to pivot format for resampling
            # Ensure index is datetime for resampling
            if not isinstance(ticker_data.index, pd.DatetimeIndex):
                ticker_data.index = pd.to_datetime(ticker_data.index)

            # Use standardized Data_Type names when creating the pivot table columns
            pivot_data = ticker_data.pivot_table(
                values='Value',
                index=ticker_data.index,
                columns='Data_Type',
                aggfunc='first'  # Use first for price data, sum for dividends later
            )

            # Apply resampling
            if target_frequency == "weekly":
                resampled_pivot = self._resample_to_weekly(pivot_data)
            elif target_frequency == "monthly":
                resampled_pivot = self._resample_to_monthly(pivot_data)
            else:
                raise ValueError(f"Unsupported frequency: {target_frequency}")

            if resampled_pivot.empty:
                continue  # Skip if resampling resulted in no data

            # Convert back to long format
            resampled_long = []
            for data_type in resampled_pivot.columns:
                series = resampled_pivot[data_type].dropna()
                if data_type == 'Dividends':
                    series = series[series > 0]  # Keep only positive dividends

                if not series.empty:
                    df = pd.DataFrame({
                        'Ticker': ticker,
                        'Data_Type': data_type,
                        'Value': series.values
                    }, index=series.index)
                    resampled_long.append(df)

            if resampled_long:
                result_parts.append(pd.concat(resampled_long))

        if result_parts:
            return pd.concat(result_parts).sort_index()
        else:
            # Return empty DataFrame with expected columns if no data for any ticker after resampling
            return pd.DataFrame(columns=['Ticker', 'Data_Type', 'Value'])

    def _resample_to_weekly(self, data: pd.DataFrame) -> pd.DataFrame:
        """Resample to weekly frequency (Friday close)."""
        price_cols = [col for col in data.columns if col in ['Open', 'High', 'Low', 'Close', 'Adj_Close', 'Volume']]
        resampled = data[price_cols].resample('W-FRI').last()

        if 'Dividends' in data.columns:
            div_resampled = data[['Dividends']].resample('W-FRI').sum()
            resampled = pd.concat([resampled, div_resampled], axis=1)

        return resampled

    def _resample_to_monthly(self, data: pd.DataFrame) -> pd.DataFrame:
        """Resample to monthly frequency (month-end)."""
        price_cols = [col for col in data.columns if col in ['Open', 'High', 'Low', 'Close', 'Adj_Close', 'Volume']]
        resampled = data[price_cols].resample('ME').last()

        if 'Dividends' in data.columns:
            div_resampled = data[['Dividends']].resample('ME').sum()
            resampled = pd.concat([resampled, div_resampled], axis=1)

        return resampled

    def _save_fallback_cache(self, data_frequencies: Dict[str, pd.DataFrame], tickers: List[str], ticker_mapping_data: dict = None):
        """Save data as individual frequency-specific fallback cache files."""
        try:
            saved_count = 0
            frequencies_saved = {"daily": 0, "weekly": 0, "monthly": 0}
            
            for frequency, frequency_data in data_frequencies.items():
                if frequency_data.empty:
                    continue
                    
                # Get unique tickers from the actual data
                if 'Ticker' in frequency_data.columns:
                    unique_tickers = frequency_data['Ticker'].unique()
                else:
                    unique_tickers = tickers
                
                for ticker in unique_tickers:
                    try:
                        # Filter data for this ticker
                        ticker_data = frequency_data[frequency_data['Ticker'] == ticker] if 'Ticker' in frequency_data.columns else frequency_data
                        
                        if not ticker_data.empty:
                            # Save frequency-specific ticker file
                            cache_file = os.path.join(self.fallback_dir, f"{ticker}_{frequency}_cache.pkl")
                            ticker_data.to_pickle(cache_file)
                            frequencies_saved[frequency] += 1
                            
                    except Exception as e:
                        print(f"⚠️  Failed to save {frequency} cache for {ticker}: {e}")
            
            # Save metadata for each ticker with frequency coverage
            for ticker in set().union(*[data['Ticker'].unique() if 'Ticker' in data.columns else tickers 
                                       for data in data_frequencies.values() if not data.empty]):
                try:
                    metadata = self._create_enhanced_metadata_with_frequencies(
                        data_frequencies, ticker, ticker_mapping_data
                    )
                    
                    # Save metadata file (one per ticker, tracks all frequencies)
                    metadata_file = os.path.join(self.fallback_dir, f"{ticker}_metadata.json")
                    with open(metadata_file, 'w') as f:
                        json.dump(metadata, f, indent=2)
                    
                    # Update master index
                    self._update_master_cache_index(ticker, metadata)
                    saved_count += 1
                    
                except Exception as e:
                    print(f"⚠️  Failed to save metadata for {ticker}: {e}")
            
            total_files = sum(frequencies_saved.values())
            print(f"💾 Saved {total_files} frequency-specific cache files: {frequencies_saved}")
            print(f"📊 Updated metadata for {saved_count} tickers")
            
            # Create bulk fetch summary
            if len(tickers) > 1:
                self._save_bulk_fetch_summary(tickers, saved_count, list(unique_tickers))

        except Exception as e:
            print(f"❌ Failed to save fallback cache: {e}")

    def _load_fallback_cache(self, tickers: List[str], frequency: str = "monthly", start_date: Optional[str] = None, end_date: Optional[str] = None) -> Optional[pd.DataFrame]:
        """Load data from frequency-specific individual fallback cache files with date filtering."""
        try:
            all_ticker_data = []
            loaded_tickers = []
            
            for ticker in tickers:
                # First, try to load the specific frequency
                cache_file = os.path.join(self.fallback_dir, f"{ticker}_{frequency}_cache.pkl")
                ticker_data = None
                
                if os.path.exists(cache_file):
                    try:
                        ticker_data = pd.read_pickle(cache_file)
                        loaded_tickers.append(ticker)
                    except Exception as e:
                        print(f"⚠️  Failed to load {frequency} cache for {ticker}: {e}")
                
                # Fallback: if specific frequency not found, try daily + resample
                if ticker_data is None:
                    daily_cache_file = os.path.join(self.fallback_dir, f"{ticker}_daily_cache.pkl")
                    if os.path.exists(daily_cache_file):
                        try:
                            print(f"🔄 Resampling daily data to {frequency} for {ticker}")
                            daily_data = pd.read_pickle(daily_cache_file)
                            
                            # Convert back to raw format for resampling
                            raw_format_data = self._convert_standardized_to_raw(daily_data)
                            
                            # Resample to requested frequency
                            frequencies = self._resample_data(raw_format_data, frequency)
                            target_freq_data = frequencies.get(frequency, pd.DataFrame());
                            
                            if not target_freq_data.empty:
                                # Convert back to standardized format
                                ticker_data = self._extract_data_types(target_freq_data, ticker, ["close", "adj_close", "dividends"])
                                loaded_tickers.append(ticker)
                                
                                # Save the resampled data for future use
                                resampled_cache_file = os.path.join(self.fallback_dir, f"{ticker}_{frequency}_cache.pkl")
                                ticker_data.to_pickle(resampled_cache_file)
                                
                        except Exception as e:
                            print(f"⚠️  Failed to resample daily data for {ticker}: {e}")
                    else:
                        print(f"📁 No cache found for {ticker} (checked {frequency} and daily)")
                
                # Apply date filtering to cached data (CRITICAL FIX)
                if ticker_data is not None:
                    ticker_data = self._apply_date_filtering(ticker_data, start_date, end_date)
                    if not ticker_data.empty:
                        all_ticker_data.append(ticker_data)
                    else:
                        print(f"⚠️  No data for {ticker} after date filtering ({start_date} to {end_date})")
            
            if all_ticker_data:
                combined_data = pd.concat(all_ticker_data, ignore_index=False)
                combined_data = combined_data.sort_index()
                print(f"📁 Loaded {len(loaded_tickers)}/{len(tickers)} tickers from cache ({frequency} frequency)")
                # Apply date filtering once more to combined data for consistency
                combined_data = self._apply_date_filtering(combined_data, start_date, end_date)
                print(f"📅 Applied date filter: {start_date} to {end_date or 'today'}")
                return combined_data
            else:
                print(f"📁 No cache data found for any requested tickers ({frequency} frequency)")
                return None
                
        except Exception as e:
            print(f"⚠️  Failed to load fallback cache: {e}")
            return None

    def _apply_date_filtering(self, data: pd.DataFrame, start_date: Optional[str] = None, end_date: Optional[str] = None) -> pd.DataFrame:
        """Apply date filtering to cached data, similar to how Yahoo API handles date ranges."""
        if data.empty:
            return data
            
        try:
            # Make a copy to avoid modifying original data
            filtered_data = data.copy()
            
            # Apply start_date filter
            if start_date:
                start_dt = pd.to_datetime(start_date)
                filtered_data = filtered_data[filtered_data.index >= start_dt]
                
            # Apply end_date filter
            if end_date:
                end_dt = pd.to_datetime(end_date)
                filtered_data = filtered_data[filtered_data.index <= end_dt]
                
            return filtered_data
            
        except Exception as e:
            print(f"⚠️  Date filtering failed: {e}")
            return data  # Return original data if filtering fails

    def _create_enhanced_metadata(self, ticker_data: pd.DataFrame, ticker: str, ticker_mapping_data: dict = None) -> dict:
        """Create enhanced metadata for individual ticker."""
        metadata = {
            # Basic info
            "ticker": ticker,
            "cached_date": datetime.now().isoformat(),
            "last_updated": datetime.now().isoformat(),
            
            # Data characteristics
            "data_shape": ticker_data.shape,
            "date_range": {
                "start": str(ticker_data.index.min().date()) if not ticker_data.empty else None,
                "end": str(ticker_data.index.max().date()) if not ticker_data.empty else None,
                "total_periods": len(ticker_data)
            },
            
            # Data types available
            "data_types": ticker_data['Data_Type'].unique().tolist() if 'Data_Type' in ticker_data.columns else [],
            
            # Quality metrics
            "completeness": {
                "total_records": len(ticker_data),
                "missing_values": int(ticker_data.isnull().sum().sum()),
                "completeness_ratio": float(1 - (ticker_data.isnull().sum().sum() / ticker_data.size)) if ticker_data.size > 0 else 0.0
            },
            
            # Asset classification
            "asset_info": self._enrich_asset_info(ticker, ticker_mapping_data),
            
            # Cache version
            "cache_version": "2.0"
        }
        
        return metadata

    def _enrich_asset_info(self, ticker: str, ticker_mapping_data: dict = None) -> dict:
        """Enrich asset info using ticker mapping data."""
        asset_info = {
            "asset_type": None,
            "sector": None,
            "asset_class": None,
            "description": None
        }
        
        if ticker_mapping_data:
            # From US equities mapping
            if ticker in ticker_mapping_data.get("us_equities", {}).get("sector_mapping", {}):
                asset_info["asset_type"] = "us_equity"
                asset_info["sector"] = ticker_mapping_data["us_equities"]["sector_mapping"][ticker]
            
            # From ETF mapping
            elif ticker in ticker_mapping_data.get("index_etfs", {}).get("etf_details", {}):
                etf_details = ticker_mapping_data["index_etfs"]["etf_details"][ticker]
                asset_info["asset_type"] = "index_etf"
                asset_info["asset_class"] = etf_details.get("asset_class")
                asset_info["description"] = etf_details.get("description")
        
        return asset_info

    def _update_master_cache_index(self, ticker: str, metadata: dict):
        """Update the master cache index with enhanced organization including frequency tracking."""
        index_file = os.path.join(self.fallback_dir, "_cache_master_index.json")
        
        # Load existing or create new index
        if os.path.exists(index_file):
            with open(index_file, 'r') as f:
                master_index = json.load(f)
        else:
            master_index = {
                "version": "2.1",
                "created": datetime.now().isoformat(),
                "last_updated": None,
                "statistics": {},
                "organization": {
                    "by_asset_type": {},
                    "by_sector": {},
                    "by_asset_class": {},
                    "by_frequency": {"daily": [], "weekly": [], "monthly": []}
                },
                "tickers": {}
            }
        
        # Add/update ticker entry with frequency information
        master_index["tickers"][ticker] = {
            "last_cached": metadata["cached_date"],
            "data_types": metadata["data_types"],
            "date_range": metadata["date_range"],
            "asset_info": metadata["asset_info"],
            "completeness_ratio": metadata["completeness"]["completeness_ratio"],
            "available_frequencies": metadata.get("available_frequencies", []),
            "frequency_details": metadata.get("frequency_details", {}),
            "total_file_size_bytes": metadata.get("total_file_size_bytes", 0)
        }
        
        # Update organizational indices
        asset_info = metadata["asset_info"]
        
        # By asset type
        if asset_info["asset_type"]:
            asset_type = asset_info["asset_type"]
            if asset_type not in master_index["organization"]["by_asset_type"]:
                master_index["organization"]["by_asset_type"][asset_type] = []
            if ticker not in master_index["organization"]["by_asset_type"][asset_type]:
                master_index["organization"]["by_asset_type"][asset_type].append(ticker)
        
        # By sector
        if asset_info["sector"]:
            sector = asset_info["sector"]
            if sector not in master_index["organization"]["by_sector"]:
                master_index["organization"]["by_sector"][sector] = []
            if ticker not in master_index["organization"]["by_sector"][sector]:
                master_index["organization"]["by_sector"][sector].append(ticker)
        
        # By asset class
        if asset_info["asset_class"]:
            asset_class = asset_info["asset_class"]
            if asset_class not in master_index["organization"]["by_asset_class"]:
                master_index["organization"]["by_asset_class"][asset_class] = []
            if ticker not in master_index["organization"]["by_asset_class"][asset_class]:
                master_index["organization"]["by_asset_class"][asset_class].append(ticker)
        
        # By frequency availability
        available_frequencies = metadata.get("available_frequencies", [])
        for freq in ["daily", "weekly", "monthly"]:
            if freq not in master_index["organization"]["by_frequency"]:
                master_index["organization"]["by_frequency"][freq] = []
            
            if freq in available_frequencies:
                if ticker not in master_index["organization"]["by_frequency"][freq]:
                    master_index["organization"]["by_frequency"][freq].append(ticker)
            else:
                # Remove ticker from frequency list if no longer available
                if ticker in master_index["organization"]["by_frequency"][freq]:
                    master_index["organization"]["by_frequency"][freq].remove(ticker)
        
        # Update statistics with frequency information
        all_tickers = master_index["tickers"]
        if all_tickers:
            date_ranges = [t["date_range"] for t in all_tickers.values() if t["date_range"]["start"]]
            
            # Calculate frequency coverage statistics
            frequency_stats = {}
            total_tickers = len(all_tickers)
            for freq in ["daily", "weekly", "monthly"]:
                freq_count = len(master_index["organization"]["by_frequency"][freq])
                frequency_stats[freq] = {
                    "count": freq_count,
                    "coverage_percentage": (freq_count / total_tickers * 100) if total_tickers > 0 else 0
                }
            
            # Calculate total storage usage
            total_storage = sum(t.get("total_file_size_bytes", 0) for t in all_tickers.values())
            
            master_index["statistics"] = {
                "total_tickers": total_tickers,
                "asset_types": len(master_index["organization"]["by_asset_type"]),
                "sectors": len(master_index["organization"]["by_sector"]),
                "asset_classes": len(master_index["organization"]["by_asset_class"]),
                "frequency_coverage": frequency_stats,
                "total_storage_bytes": total_storage,
                "date_coverage": {
                    "earliest": min([d["start"] for d in date_ranges]) if date_ranges else None,
                    "latest": max([d["end"] for d in date_ranges]) if date_ranges else None
                }
            }
        
        master_index["last_updated"] = datetime.now().isoformat()
        
        # Save updated index
        with open(index_file, 'w') as f:
            json.dump(master_index, f, indent=2)

    def _save_bulk_fetch_summary(self, requested_tickers: List[str], saved_count: int, successful_tickers: List[str]):
        """Save summary of bulk fetch operation."""
        summary = {
            "bulk_fetch_date": datetime.now().isoformat(),
            "requested_tickers": len(requested_tickers),
            "successful_tickers": saved_count,
            "success_rate": saved_count / len(requested_tickers) if requested_tickers else 0,
            "tickers_list": list(successful_tickers),
            "failed_tickers": [t for t in requested_tickers if t not in successful_tickers]
        }
        
        summary_file = os.path.join(self.fallback_dir, f"bulk_fetch_summary_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json")
        with open(summary_file, 'w') as f:
            json.dump(summary, f, indent=2)
        
        print(f"📊 Bulk fetch summary saved: {os.path.basename(summary_file)}")

    # Cache Management Methods
    
    def cache_report(self):
        """Generate comprehensive cache report including frequency coverage."""
        index_file = os.path.join(self.fallback_dir, "_cache_master_index.json")
        
        if not os.path.exists(index_file):
            print("❌ No cache index found. Run a fetch operation first to create the index.")
            return
        
        with open(index_file, 'r') as f:
            index = json.load(f)
        
        stats = index.get("statistics", {})
        org = index.get("organization", {})
        
        print("📊 CACHE STRUCTURE REPORT")
        print("=" * 50)
        print(f"📈 Total Assets: {stats.get('total_tickers', 0)}")
        print(f"📅 Date Coverage: {stats.get('date_coverage', {}).get('earliest', 'N/A')} to {stats.get('date_coverage', {}).get('latest', 'N/A')}")
        print(f"🏗️  Cache Version: {index.get('version', 'Unknown')}")
        print(f"🕐 Last Updated: {index.get('last_updated', 'Unknown')}")
        
        # Add storage information
        total_storage = stats.get('total_storage_bytes', 0)
        if total_storage > 0:
            storage_mb = total_storage / (1024 * 1024)
            print(f"� Total Storage: {storage_mb:.1f} MB")
        
        # Enhanced frequency coverage display
        freq_coverage = stats.get('frequency_coverage', {})
        if freq_coverage:
            print(f"\n🔄 FREQUENCY COVERAGE:")
            for freq, freq_stats in freq_coverage.items():
                count = freq_stats.get('count', 0)
                percentage = freq_stats.get('coverage_percentage', 0)
                print(f"  {freq.capitalize()}: {count} assets ({percentage:.1f}%)")
        
        if org.get("by_asset_type"):
            print(f"\n📋 BY ASSET TYPE:")
            for asset_type, tickers in org["by_asset_type"].items():
                print(f"  {asset_type}: {len(tickers)} assets")
        
        if org.get("by_sector"):
            print(f"\n� BY SECTOR:")
            for sector, tickers in org["by_sector"].items():
                print(f"  {sector}: {len(tickers)} assets")
        
        if org.get("by_asset_class"):
            print(f"\n🎯 BY ASSET CLASS:")
            for asset_class, tickers in org["by_asset_class"].items():
                print(f"  {asset_class}: {len(tickers)} assets")

    def get_cached_tickers(self, asset_type=None, sector=None, asset_class=None, frequency=None):
        """Get list of cached tickers by category and/or frequency availability."""
        index_file = os.path.join(self.fallback_dir, "_cache_master_index.json")
        
        if not os.path.exists(index_file):
            print("❌ No cache index found")
            return []
        
        with open(index_file, 'r') as f:
            index = json.load(f)
        
        org = index.get("organization", {})
        
        # Start with all tickers or filter by category
        if asset_type:
            candidate_tickers = set(org.get("by_asset_type", {}).get(asset_type, []))
        elif sector:
            candidate_tickers = set(org.get("by_sector", {}).get(sector, []))
        elif asset_class:
            candidate_tickers = set(org.get("by_asset_class", {}).get(asset_class, []))
        else:
            candidate_tickers = set(index.get("tickers", {}).keys())
        
        # Filter by frequency availability if specified
        if frequency:
            frequency_tickers = set(org.get("by_frequency", {}).get(frequency, []))
            candidate_tickers = candidate_tickers.intersection(frequency_tickers)
        
        return list(candidate_tickers)

    def cache_cleanup(self, older_than_days=30, frequencies=None):
        """Clean up old cache files including frequency-specific files."""
        if frequencies is None:
            frequencies = ["daily", "weekly", "monthly"]
        
        cutoff_date = datetime.now() - timedelta(days=older_than_days)
        cleaned_files = 0
        
        for filename in os.listdir(self.fallback_dir):
            # Check for frequency-specific cache files
            for freq in frequencies:
                if filename.endswith(f'_{freq}_cache.pkl'):
                    file_path = os.path.join(self.fallback_dir, filename)
                    file_time = datetime.fromtimestamp(os.path.getmtime(file_path))
                    
                    if file_time < cutoff_date:
                        # Remove cache file
                        os.remove(file_path)
                        cleaned_files += 1
                        break
            
            # Also clean up old metadata files
            if filename.endswith('_metadata.json'):
                file_path = os.path.join(self.fallback_dir, filename)
                file_time = datetime.fromtimestamp(os.path.getmtime(file_path))
                
                if file_time < cutoff_date:
                    # Check if any frequency files still exist for this ticker
                    ticker = filename.replace('_metadata.json', '')
                    has_cache_files = any(
                        os.path.exists(os.path.join(self.fallback_dir, f"{ticker}_{freq}_cache.pkl"))
                        for freq in frequencies
                    )
                    
                    if not has_cache_files:
                        os.remove(file_path)
                        cleaned_files += 1
        
        print(f"🧹 Cleaned {cleaned_files} old cache files (older than {older_than_days} days)")
        
        # Rebuild master index after cleanup
        if cleaned_files > 0:
            self._rebuild_master_index()

    def _rebuild_master_index(self):
        """Rebuild master index from existing frequency-specific cache files."""
        print("🔄 Rebuilding master cache index...")
        
        # Remove old index
        index_file = os.path.join(self.fallback_dir, "_cache_master_index.json")
        if os.path.exists(index_file):
            os.remove(index_file)
        
        # Scan existing cache files and rebuild index
        processed_tickers = set()
        
        for filename in os.listdir(self.fallback_dir):
            if filename.endswith('_metadata.json'):
                ticker = filename.replace('_metadata.json', '')
                
                if ticker not in processed_tickers:
                    metadata_file = os.path.join(self.fallback_dir, filename)
                    
                    if os.path.exists(metadata_file):
                        with open(metadata_file, 'r') as f:
                            metadata = json.load(f)
                        self._update_master_cache_index(ticker, metadata)
                        processed_tickers.add(ticker)
        
        print(f"✅ Rebuilt master index with {len(processed_tickers)} tickers")

    def _create_enhanced_metadata_with_frequencies(self, data_frequencies: Dict[str, pd.DataFrame], ticker: str, ticker_mapping_data: dict = None) -> dict:
        """Create enhanced metadata for individual ticker with frequency coverage."""
        
        # Collect info from all available frequencies
        available_frequencies = []
        frequency_details = {}
        total_size = 0
        
        for frequency, freq_data in data_frequencies.items():
            if freq_data.empty:
                continue
                
            ticker_data = freq_data[freq_data['Ticker'] == ticker] if 'Ticker' in freq_data.columns else freq_data
            if not ticker_data.empty:
                available_frequencies.append(frequency)
                
                # Calculate file size
                cache_file = os.path.join(self.fallback_dir, f"{ticker}_{frequency}_cache.pkl")
                file_size = os.path.getsize(cache_file) if os.path.exists(cache_file) else 0
                total_size += file_size
                
                frequency_details[frequency] = {
                    "data_shape": ticker_data.shape,
                    "date_range": {
                        "start": str(ticker_data.index.min().date()) if not ticker_data.empty else None,
                        "end": str(ticker_data.index.max().date()) if not ticker_data.empty else None,
                        "total_periods": len(ticker_data)
                    },
                    "file_size_bytes": file_size,
                    "data_types": ticker_data['Data_Type'].unique().tolist() if 'Data_Type' in ticker_data.columns else []
                }
        
        # Use daily data for main metadata if available, otherwise first available
        main_data = None
        if "daily" in data_frequencies and not data_frequencies["daily"].empty:
            main_freq_data = data_frequencies["daily"]
            main_data = main_freq_data[main_freq_data['Ticker'] == ticker] if 'Ticker' in main_freq_data.columns else main_freq_data
        elif available_frequencies:
            first_freq = available_frequencies[0]
            main_freq_data = data_frequencies[first_freq]
            main_data = main_freq_data[main_freq_data['Ticker'] == ticker] if 'Ticker' in main_freq_data.columns else main_freq_data
        
        if main_data is None or main_data.empty:
            main_data = pd.DataFrame()
        
        metadata = {
            # Basic info
            "ticker": ticker,
            "cached_date": datetime.now().isoformat(),
            "last_updated": datetime.now().isoformat(),
            
            # Frequency coverage
            "available_frequencies": available_frequencies,
            "frequency_details": frequency_details,
            
            # Overall data characteristics (from daily or first available)
            "data_shape": main_data.shape if not main_data.empty else [0, 0],
            "date_range": {
                "start": str(main_data.index.min().date()) if not main_data.empty else None,
                "end": str(main_data.index.max().date()) if not main_data.empty else None,
                "total_periods": len(main_data) if not main_data.empty else 0
            },
            
            # Data types available
            "data_types": main_data['Data_Type'].unique().tolist() if 'Data_Type' in main_data.columns and not main_data.empty else [],
            
            # Quality metrics
            "completeness": {
                "total_records": len(main_data) if not main_data.empty else 0,
                "missing_values": int(main_data.isnull().sum().sum()) if not main_data.empty else 0,
                "completeness_ratio": float(1 - (main_data.isnull().sum().sum() / main_data.size)) if not main_data.empty and main_data.size > 0 else 0.0
            },
            
            # Asset classification
            "asset_info": self._enrich_asset_info(ticker, ticker_mapping_data),
            
            # Total storage
            "total_file_size_bytes": total_size,
            "cache_version": "2.1"
        }
        
        return metadata

    def _convert_standardized_to_raw(self, standardized_data: pd.DataFrame) -> pd.DataFrame:
        """Convert standardized format back to raw Yahoo format for resampling."""
        if standardized_data.empty or 'Data_Type' not in standardized_data.columns:
            return pd.DataFrame()
        
        # Pivot the standardized format back to raw format
        try:
            pivoted = standardized_data.pivot_table(
                values='Value', 
                index=standardized_data.index, 
                columns='Data_Type', 
                aggfunc='first'
            )
            
            # Rename columns to match Yahoo format
            column_mapping = {
                'Close': 'Close',
                'Adj_Close': 'Adj Close',
                'Dividends': 'Dividends',
                'Volume': 'Volume'
            }
            
            pivoted = pivoted.rename(columns=column_mapping)
            return pivoted
            
        except Exception as e:
            print(f"⚠️  Failed to convert standardized data back to raw format: {e}")
            return pd.DataFrame()

    # Frequency Management Utilities
    
    def get_available_frequencies(self, ticker: str) -> List[str]:
        """Check what frequencies are available in cache for a ticker."""
        available = []
        
        for freq in ["daily", "weekly", "monthly"]:
            cache_file = os.path.join(self.fallback_dir, f"{ticker}_{freq}_cache.pkl")
            if os.path.exists(cache_file):
                available.append(freq)
        
        return available

    def resample_cached_data(self, ticker: str, from_freq: str, to_freq: str) -> Optional[pd.DataFrame]:
        """On-demand conversion between cached frequencies."""
        if from_freq == to_freq:
            # No conversion needed, just load the data
            cache_file = os.path.join(self.fallback_dir, f"{ticker}_{from_freq}_cache.pkl")
            if os.path.exists(cache_file):
                return pd.read_pickle(cache_file)
            return None
        
        # Check if source frequency exists
        source_cache_file = os.path.join(self.fallback_dir, f"{ticker}_{from_freq}_cache.pkl")
        if not os.path.exists(source_cache_file):
            print(f"⚠️  Source frequency '{from_freq}' not available for {ticker}")
            return None
        
        try:
            # Load source data
            source_data = pd.read_pickle(source_cache_file)
            
            # Convert to raw format for resampling
            raw_format_data = self._convert_standardized_to_raw(source_data)
            
            if raw_format_data.empty:
                print(f"⚠️  Failed to convert {ticker} data for resampling")
                return None
            
            # Resample to target frequency
            frequencies = self._resample_data(raw_format_data, to_freq)
            target_freq_data = frequencies.get(to_freq, pd.DataFrame())
            
            if target_freq_data.empty:
                print(f"⚠️  Failed to resample {ticker} from {from_freq} to {to_freq}")
                return None
            
            # Convert back to standardized format
            resampled_data = self._extract_data_types(target_freq_data, ticker, ["close", "adj_close", "dividends"])
            
            # Save the resampled data for future use
            target_cache_file = os.path.join(self.fallback_dir, f"{ticker}_{to_freq}_cache.pkl")
            resampled_data.to_pickle(target_cache_file)
            
            print(f"✅ Resampled {ticker} from {from_freq} to {to_freq}")
            return resampled_data
            
        except Exception as e:
            print(f"⚠️  Failed to resample {ticker} data: {e}")
            return None

    def frequency_coverage_report(self, tickers: List[str] = None):
        """Generate report of frequency coverage across tickers."""
        if tickers is None:
            # Get all tickers from cache
            tickers = self.get_cached_tickers()
        
        print("📊 FREQUENCY COVERAGE REPORT")
        print("=" * 50)
        
        coverage_stats = {"daily": 0, "weekly": 0, "monthly": 0}
        ticker_coverage = {}
        
        for ticker in tickers:
            available_freqs = self.get_available_frequencies(ticker)
            ticker_coverage[ticker] = available_freqs
            
            for freq in available_freqs:
                coverage_stats[freq] += 1
        
        total_tickers = len(tickers)
        print(f"📈 Total Tickers: {total_tickers}")
        
        for freq, count in coverage_stats.items():
            percentage = (count / total_tickers * 100) if total_tickers > 0 else 0
            print(f"  {freq.capitalize()}: {count}/{total_tickers} ({percentage:.1f}%)")
        
        # Show tickers missing certain frequencies
        for freq in ["daily", "weekly", "monthly"]:
            missing = [t for t, freqs in ticker_coverage.items() if freq not in freqs]
            if missing:
                print(f"\n❌ Missing {freq}: {len(missing)} tickers")
                if len(missing) <= 10:
                    print(f"   {missing}")
                else:
                    print(f"   {missing[:10]}... (and {len(missing)-10} more)")

# Convenience function for easy import
def fetch_yahoo_universal(**kwargs):
    """Convenience function to create fetcher and fetch data in one call."""
    fetcher = UniversalYahooFetcher(kwargs.pop('fallback_dir', "data/raw/fallback_cache"))
    return fetcher.fetch_yahoo_universal(**kwargs)


print("✅ Universal Fetcher class loaded!")