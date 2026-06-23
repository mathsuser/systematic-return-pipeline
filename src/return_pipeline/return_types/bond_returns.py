"""
bond_returns.py

Return type and column name definitions specific to bond investments.
Includes definitions for coupon payments and par value considerations.

Author: Fatima-Ezzahra Jabiri
Date: 2025-08-20
"""

from .base_types import AssetReturnTypes, AssetColumnNames

# Return Types for Bond Investments
BOND_RETURN_TYPES: AssetReturnTypes = {
    'total_return': {
        'name': 'Total Return',
        'description': 'Full reinvestment of coupons, including price changes',
        'required_cols': ['Price', 'Yield', 'Coupon'],
        'wealth_type': 'compound'
    },
    'accumulated': {
        'name': 'Principal + Accumulated Coupons',
        'description': 'Principal value changes plus accumulated coupons',
        'required_cols': ['Price', 'Yield', 'Coupon'],
        'wealth_type': 'split'
    },
    'basic': {
        'name': 'Principal-Only',
        'description': 'Principal value changes only, coupons as income',
        'required_cols': ['Price', 'Yield'],
        'wealth_type': 'basic'
    }
}

# Column Names for Bond Data and Results
BOND_COLUMN_NAMES: AssetColumnNames = {
    'inputs': {
        'price': 'Price',
        'yield': 'Yield',
        'coupon': 'Coupon'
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
        'nominal_wealth': 'Principal+Cpn Nominal Wealth ($)',
        'real_wealth': 'Principal+Cpn Real Wealth ($)',
        'income_accumulated': 'Accumulated Coupons ($)'
    },
    'basic': {
        'return_col': 'Principal Monthly Return',
        'index': 'Principal Index',
        'nominal_wealth': 'Principal-Only Nominal Wealth ($)',
        'real_wealth': 'Principal-Only Real Wealth ($)',
        'income_current': 'Monthly Coupon Income ($)'
    },
    'inflation': {
        'cpi': 'CPI',
        'cpi_normalized': 'CPI Normalized'
    },
    'metrics': {
        'nominal_cumulative': 'Nominal Cumulative Return',
        'real_cumulative': 'Real Cumulative Return',
        'ytm': 'Yield to Maturity',
        'duration': 'Duration'
    }
}
