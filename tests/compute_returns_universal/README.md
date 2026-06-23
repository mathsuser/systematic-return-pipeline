
# Universal Returns Calculator Testing

## 📌 Purpose
Comprehensive testing suite for the Universal Returns Calculator, covering input standardization, returns calculation, edge cases, and integration with legacy outputs.

## 🏗️ Structure
```
compute_returns_universal/
├── README.md                  # This comprehensive guide
├── test_input_processing.py   # ✅ Input standardization & schema compliance
├── test_returns_calculation.py# ✅ Returns calculation, edge cases, integration
└── data/                      # Test input data & fixtures
```


## 🧪 Test Categories

### 0. Metadata Utility Tests (`test_metadata_utils.py`) ✅
**Purpose**: Validates the shared metadata creation and saving utilities from `src/shared/data_loader.py`.
- **Basic metadata creation:** Ensures correct keys and values for a typical returns DataFrame.
- **Saving metadata:** Verifies that metadata can be saved to a JSON file and read back correctly.
- **End-to-end creation and saving:** Checks the full workflow from DataFrame to file.
- **Empty DataFrame handling:** Confirms that empty DataFrames are handled gracefully in metadata.

These tests ensure that all returns and price engines can use a single, robust set of metadata utilities for consistent output documentation.

To run the tests, use:

```bash
pytest test_metadata_utils.py
```

or run all tests in this directory with:

```bash
pytest .
```

### 1. Input Standardization (`test_input_processing.py`) ✅
**Purpose**: Validates that all input data formats are standardized to the universal schema
- **Single Asset**: Standardizes legacy and raw formats for one asset
- **Multi-Ticker**: Handles wide and long formats for multiple tickers
- **Real Yahoo Data**: Standardizes data fetched from Yahoo
- **Edge Cases**: Handles missing columns, non-standard names, duplicates, and NaNs
- **Asset Universe**: Validates standardization for large asset universes (JSON/CSV)

### 2. Returns Calculation & Edge Cases (`test_returns_calculation.py`) ✅
**Purpose**: Validates returns calculation logic for all supported scenarios
- **Single Asset**: Daily, monthly, quarterly, and from daily-to-monthly
- **Multi-Ticker**: Daily and monthly returns for multiple tickers
- **Real Data**: Integration with real Yahoo and BTC data
- **Edge Cases**: Missing dates, duplicates, all-NaN, single-row, one-all-NaN ticker
- **Legacy Integration**: Compares universal returns to legacy pipeline outputs

## 🚀 Quick Start

### Setup Test Environment
```bash
# Navigate to test directory
cd tests/compute_returns_universal

# Set up Python path for imports
export PYTHONPATH="../../src:$PYTHONPATH"
```

### Run Individual Test Suites
```bash
# 1. Input Standardization Tests
pytest -s test_input_processing.py

# 2. Returns Calculation & Edge Case Tests
pytest -s test_returns_calculation.py
```

## 🏆 Testing Achievements & Production Status

### 🎯 Overall Test Results
- ✅ **All critical test cases implemented and passing**
- ✅ **Edge cases and integration with legacy outputs validated**
- ✅ **Universal returns calculator is production-ready**

### 📊 Coverage Highlights
- **Input Standardization**: All supported formats, edge cases, and real-world data
- **Returns Calculation**: All frequencies, multi-ticker, and integration scenarios
- **Robustness**: Handles missing/NaN data, duplicates, and schema mismatches
- **Legacy Comparison**: Output matches legacy pipeline within floating-point tolerance

## 🛠️ Development Workflow

### Adding New Tests
1. Create a new test in the appropriate `test_*.py` file
2. Add test data to `data/` if needed
3. Run the test suite to validate
4. Update this README if new categories are added

### Test Data Management
- Test data is maintained in the `data/` subfolder
- Tests reference these files directly as needed

## 📋 Production Readiness Checklist

- [x] **Input Standardization** - All formats and edge cases validated
- [x] **Returns Calculation** - All frequencies, multi-ticker, and edge cases
- [x] **Legacy Integration** - Universal output matches legacy pipeline
- [x] **Documentation** - Comprehensive README with usage and workflow

### ✅ **READY FOR PRODUCTION USE**
