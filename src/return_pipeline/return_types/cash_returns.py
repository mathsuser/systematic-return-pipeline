"""
cash_returns.py

Return type and column name definitions specific to cash investments.
Includes definitions for interest-based returns and principal preservation.

Author: Fatima-Ezzahra Jabiri
Date: 2025-08-20
"""

from .base_types import AssetReturnTypes, AssetColumnNames

# Return Types for Cash Investments
CASH_RETURN_TYPES: AssetReturnTypes = {
    'total_return': {
        'name': 'Total Return',
        'description': 'Full reinvestment of interest, maximizing compound growth',
        'required_cols': ['Rate'],
        'wealth_type': 'compound'
    },
    'accumulated': {
        'name': 'Principal + Accumulated Interest',
        'description': 'Principal preserved, interest stored separately',
        'required_cols': ['Rate'],
        'wealth_type': 'split'
    },
    'basic': {
        'name': 'Principal-Only',
        'description': 'Principal preserved, interest extracted as income',
        'required_cols': ['Rate'],
        'wealth_type': 'basic'
    }
}

# Column Names for Cash Data and Results
CASH_COLUMN_NAMES: AssetColumnNames = {
    'inputs': {
        'rate': 'Rate'
    },
    'total_return': {
        'return_col': 'Total Monthly Return',
        'index': 'Total Return Index',
        'nominal_wealth': 'TR Nominal Wealth ($)',
        'real_wealth': 'TR Real Wealth ($)'
    },
    'accumulated': {
        'return_col': 'Principal Monthly Return',
        'index': 'Principal Index',
        'nominal_wealth': 'Principal+Int Nominal Wealth ($)',
        'real_wealth': 'Principal+Int Real Wealth ($)',
        'income_accumulated': 'Accumulated Interest ($)'
    },
    'basic': {
        'return_col': 'Principal Monthly Return',
        'index': 'Principal Index',
        'nominal_wealth': 'Principal-Only Nominal Wealth ($)',
        'real_wealth': 'Principal-Only Real Wealth ($)',
        'income_current': 'Monthly Interest Income ($)'
    },
    'inflation': {
        'cpi': 'CPI',
        'cpi_normalized': 'CPI Normalized'
    },
    'metrics': {
        'nominal_cumulative': 'Nominal Cumulative Return',
        'real_cumulative': 'Real Cumulative Return',
        'effective_rate': 'Effective Annual Rate'
    }
}
