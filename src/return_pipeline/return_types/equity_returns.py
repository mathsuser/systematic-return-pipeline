"""
equity_returns.py

Return type and column name definitions specific to equity investments.
Includes definitions for price-based returns and dividend handling.

Author: Fatima-Ezzahra Jabiri
Date: 2025-08-20
"""

from .base_types import AssetReturnTypes, AssetColumnNames

# Return Types for Equity Investments
EQUITY_RETURN_TYPES: AssetReturnTypes = {
    'total_return': {
        'name': 'Total Return',
        'description': 'Full reinvestment of dividends, maximizing compound growth',
        'required_cols': ['Price', 'Dividend'],
        'wealth_type': 'compound'
    },
    'accumulated': {
        'name': 'Price + Accumulated Dividends',
        'description': 'Price changes plus dividends stored as cash',
        'required_cols': ['Price', 'Dividend'],
        'wealth_type': 'split'
    },
    'basic': {
        'name': 'Price-Only Return',
        'description': 'Price changes only, dividends extracted as income',
        'required_cols': ['Price'],
        'wealth_type': 'basic'
    }
}

# Column Names for Equity Data and Results
EQUITY_COLUMN_NAMES: AssetColumnNames = {
    'inputs': {
        'price': 'Price',
        'dividend': 'Dividend'
    },
    'total_return': {
        'return_col': 'Total Monthly Return',
        'index': 'Total Return Index',
        'nominal_wealth': 'TR Nominal Wealth ($)',
        'real_wealth': 'TR Real Wealth ($)'
    },
    'accumulated': {
        'return_col': 'Price Monthly Return',
        'index': 'Price Index',
        'nominal_wealth': 'Price+Div Nominal Wealth ($)',
        'real_wealth': 'Price+Div Real Wealth ($)',
        'income_accumulated': 'Accumulated Dividends ($)'
    },
    'basic': {
        'return_col': 'Price Monthly Return',
        'index': 'Price Index',
        'nominal_wealth': 'Price-Only Nominal Wealth ($)',
        'real_wealth': 'Price-Only Real Wealth ($)',
        'income_current': 'Monthly Dividend Income ($)'
    },
    'inflation': {
        'cpi': 'CPI',
        'cpi_normalized': 'CPI Normalized'
    },
    'metrics': {
        'nominal_cumulative': 'Nominal Cumulative Return',
        'real_cumulative': 'Real Cumulative Return',
        'drawdown': 'Drawdown'
    }
}
