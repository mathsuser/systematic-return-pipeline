"""
return_types/__init__.py

Package containing return type definitions for different asset classes.
Provides standardized return type and column name definitions while maintaining
asset-specific terminology and requirements.

Author: Fatima-Ezzahra Jabiri
Date: 2025-08-20
"""

from .equity_returns import EQUITY_RETURN_TYPES, EQUITY_COLUMN_NAMES
from .cash_returns import CASH_RETURN_TYPES, CASH_COLUMN_NAMES
from .bond_returns import BOND_RETURN_TYPES, BOND_COLUMN_NAMES
from .base_types import AssetReturnTypes, AssetColumnNames

__all__ = [
    'EQUITY_RETURN_TYPES',
    'EQUITY_COLUMN_NAMES',
    'CASH_RETURN_TYPES',
    'CASH_COLUMN_NAMES',
    'BOND_RETURN_TYPES',
    'BOND_COLUMN_NAMES',
    'AssetReturnTypes',
    'AssetColumnNames'
]
