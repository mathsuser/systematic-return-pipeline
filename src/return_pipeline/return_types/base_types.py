"""
base_types.py

Base type definitions and interfaces for return types across asset classes.
Provides common structure and type hints for return type definitions.

Author: Fatima-Ezzahra Jabiri
Date: 2025-08-20
"""

from typing import Dict, List, TypedDict, Optional

class ReturnTypeInfo(TypedDict):
    name: str
    description: str
    required_cols: List[str]
    wealth_type: str

class AssetReturnTypes(TypedDict):
    total_return: ReturnTypeInfo
    accumulated: ReturnTypeInfo
    basic: ReturnTypeInfo

class ColumnGroup(TypedDict):
    return_col: str
    index: str
    nominal_wealth: str
    real_wealth: str

class AssetColumnNames(TypedDict):
    inputs: Dict[str, str]
    total_return: ColumnGroup
    accumulated: ColumnGroup
    basic: ColumnGroup
    inflation: Dict[str, str]
    metrics: Dict[str, str]
