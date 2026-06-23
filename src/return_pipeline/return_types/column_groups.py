"""
column_groups.py

Defines available column groups and validation for return calculations.
This helps users select specific columns when computing returns while
ensuring consistency and proper documentation.

Author: Fatima-Ezzahra Jabiri
Date: 2025-08-20
"""

from typing import Dict, List, Set

# Column groups by strategy and category
STRATEGY_COLUMNS = {
    'total_return': {
        'essential': [
            'Total Monthly Return',
            'Total Return Index'
        ],
        'wealth': [
            'TR Nominal Wealth ($)',
            'TR Real Wealth ($)'
        ],
        'metrics': [
            'Nominal Cumulative Return',
            'Real Cumulative Return',
            'Drawdown'
        ],
        'inputs': [
            'Price',
            'Dividend',
            'CPI',
            'CPI Normalized'
        ]
    },
    'accumulated': {
        'essential': [
            'Price Monthly Return',
            'Price Index'
        ],
        'wealth': [
            'Price+Div Nominal Wealth ($)',
            'Price+Div Real Wealth ($)',
            'Accumulated Dividends ($)'
        ],
        'metrics': [
            'Nominal Cumulative Return',
            'Real Cumulative Return'
        ],
        'inputs': [
            'Price',
            'Dividend',
            'CPI',
            'CPI Normalized'
        ]
    },
    'basic': {
        'essential': [
            'Price Monthly Return',
            'Price Index'
        ],
        'wealth': [
            'Price-Only Nominal Wealth ($)',
            'Price-Only Real Wealth ($)',
            'Monthly Dividend Income ($)'
        ],
        'metrics': [
            'Nominal Cumulative Return',
            'Real Cumulative Return'
        ],
        'inputs': [
            'Price',
            'Dividend',
            'CPI',
            'CPI Normalized'
        ]
    }
}

CASH_COLUMNS = {
    'total_return': {
        'essential': [
            'Total Monthly Return',
            'Total Return Index'
        ],
        'wealth': [
            'TR Nominal Wealth ($)',
            'TR Real Wealth ($)'
        ],
        'metrics': [
            'Nominal Cumulative Return',
            'Real Cumulative Return',
            'Effective Annual Rate'
        ],
        'inputs': [
            'Rate',
            'CPI',
            'CPI Normalized'
        ]
    },
    'accumulated': {
        'essential': [
            'Principal Monthly Return',
            'Principal Index'
        ],
        'wealth': [
            'Principal+Int Nominal Wealth ($)',
            'Principal+Int Real Wealth ($)',
            'Accumulated Interest ($)'
        ],
        'metrics': [
            'Nominal Cumulative Return',
            'Real Cumulative Return',
            'Effective Annual Rate'
        ],
        'inputs': [
            'Rate',
            'CPI',
            'CPI Normalized'
        ]
    },
    'basic': {
        'essential': [
            'Principal Monthly Return',
            'Principal Index'
        ],
        'wealth': [
            'Principal-Only Nominal Wealth ($)',
            'Principal-Only Real Wealth ($)',
            'Monthly Interest Income ($)'
        ],
        'metrics': [
            'Nominal Cumulative Return',
            'Real Cumulative Return',
            'Effective Annual Rate'
        ],
        'inputs': [
            'Rate',
            'CPI',
            'CPI Normalized'
        ]
    }
}

BOND_COLUMNS = {
    'total_return': {
        'essential': [
            'Total Monthly Return',
            'Total Return Index'
        ],
        'wealth': [
            'TR Nominal Wealth ($)',
            'TR Real Wealth ($)'
        ],
        'metrics': [
            'Nominal Cumulative Return',
            'Real Cumulative Return',
            'Yield to Maturity',
            'Duration'
        ],
        'inputs': [
            'Price',
            'Yield',
            'Coupon',
            'CPI',
            'CPI Normalized'
        ]
    },
    'accumulated': {
        'essential': [
            'Principal Monthly Return',
            'Principal Index'
        ],
        'wealth': [
            'Principal+Cpn Nominal Wealth ($)',
            'Principal+Cpn Real Wealth ($)',
            'Accumulated Coupons ($)'
        ],
        'metrics': [
            'Nominal Cumulative Return',
            'Real Cumulative Return',
            'Yield to Maturity',
            'Duration'
        ],
        'inputs': [
            'Price',
            'Yield',
            'Coupon',
            'CPI',
            'CPI Normalized'
        ]
    },
    'basic': {
        'essential': [
            'Principal Monthly Return',
            'Principal Index'
        ],
        'wealth': [
            'Principal-Only Nominal Wealth ($)',
            'Principal-Only Real Wealth ($)',
            'Monthly Coupon Income ($)'
        ],
        'metrics': [
            'Nominal Cumulative Return',
            'Real Cumulative Return',
            'Yield to Maturity',
            'Duration'
        ],
        'inputs': [
            'Price',
            'Yield',
            'Coupon',
            'CPI',
            'CPI Normalized'
        ]
    }
}

# Predefined column groups for common use cases
COLUMN_GROUPS = {
    'minimal': lambda strategy: STRATEGY_COLUMNS[strategy]['essential'],
    'wealth': lambda strategy: (
        STRATEGY_COLUMNS[strategy]['essential'] +
        STRATEGY_COLUMNS[strategy]['wealth']
    ),
    'analysis': lambda strategy: (
        STRATEGY_COLUMNS[strategy]['essential'] +
        STRATEGY_COLUMNS[strategy]['metrics']
    ),
    'all': lambda strategy: (
        STRATEGY_COLUMNS[strategy]['essential'] +
        STRATEGY_COLUMNS[strategy]['wealth'] +
        STRATEGY_COLUMNS[strategy]['metrics']
    )
}

def get_available_columns(strategy: str, asset_type: str = 'equity') -> List[str]:
    """
    Get all available columns for a given strategy and asset type.
    
    Parameters
    ----------
    strategy : str
        The return calculation strategy ('total_return', 'accumulated', or 'basic')
    asset_type : str, default='equity'
        The type of asset ('equity', 'cash', or 'bond')
    
    Returns
    -------
    list
        All available columns for the strategy
    """
    columns_map = {
        'equity': STRATEGY_COLUMNS,
        'cash': CASH_COLUMNS,
        'bond': BOND_COLUMNS
    }
    
    if asset_type not in columns_map:
        raise ValueError(f"Unknown asset type: {asset_type}")
        
    strategy_columns = columns_map[asset_type]
    if strategy not in strategy_columns:
        raise ValueError(f"Unknown strategy: {strategy}")
        
    all_cols = []
    for category in strategy_columns[strategy].values():
        all_cols.extend(category)
    return sorted(list(set(all_cols)))  # Remove duplicates and sort

def validate_columns(columns: List[str], strategy: str, asset_type: str = 'equity') -> List[str]:
    """
    Validate and process column selection.
    
    Parameters
    ----------
    columns : list or None
        Columns to validate. If None, returns all columns.
        Can include predefined groups prefixed with '@' (e.g., '@minimal', '@wealth')
    strategy : str
        The return calculation strategy
    asset_type : str, default='equity'
        The type of asset ('equity', 'cash', or 'bond')
    
    Returns
    -------
    list
        Valid columns to return
    
    Raises
    ------
    ValueError
        If any column is invalid or unknown
    """
    if columns is None:
        return get_available_columns(strategy, asset_type)
        
    available = set(get_available_columns(strategy, asset_type))
    result: Set[str] = set()
    
    for col in columns:
        if isinstance(col, str) and col.startswith('@'):
            # Handle predefined groups
            group = col[1:]  # Remove '@'
            if group not in COLUMN_GROUPS:
                raise ValueError(f"Unknown column group: {group}")
            result.update(COLUMN_GROUPS[group](strategy))
        elif col not in available:
            raise ValueError(f"Unknown column for strategy '{strategy}' and asset type '{asset_type}': {col}")
        else:
            result.add(col)
            
    return sorted(list(result))  # Convert to sorted list

def get_column_groups() -> Dict[str, List[str]]:
    """
    Get available predefined column groups.
    
    Returns
    -------
    dict
        Mapping of group names to descriptions
    """
    return {
        'minimal': 'Essential columns only (e.g., returns)',
        'wealth': 'Essential columns plus wealth paths',
        'analysis': 'Essential columns plus analysis metrics',
        'all': 'All available columns'
    }
