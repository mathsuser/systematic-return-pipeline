import os
import pandas as pd
import pytest
import json
import tempfile
from return_pipeline.data_loader import create_metadata, save_metadata

def test_create_metadata_basic():
    # Create a simple returns DataFrame
    dates = pd.date_range(start="2020-01-31", periods=3, freq="ME")
    df = pd.DataFrame({
        "BTC": [0.1, 0.2, 0.15],
        "AAPL": [0.05, 0.07, 0.06]
    }, index=dates)

    asset_name = "TestAssets"
    source = "unit_test"
    frequency = "monthly"

    metadata = create_metadata(df, asset_name, source, frequency)

    # Check keys
    expected_keys = {"asset", "source", "frequency", "columns", "last_update", "start_date", "end_date", "row_count"}
    assert set(metadata.keys()) == expected_keys

    # Check values
    assert metadata["asset"] == asset_name
    assert metadata["source"] == source
    assert metadata["frequency"] == frequency
    assert metadata["columns"] == ["BTC", "AAPL"]
    assert metadata["row_count"] == 3
    assert metadata["start_date"] == "2020-01-31"
    assert metadata["end_date"] == "2020-03-31"


def test_save_metadata(tmp_path):
    # Create a sample metadata dict
    metadata = {
        "asset": "BTC",
        "source": "yfinance",
        "frequency": "monthly",
        "columns": ["BTC"],
        "last_update": "2025-07-23",
        "start_date": "2020-01-31",
        "end_date": "2020-03-31",
        "row_count": 3
    }
    out_path = tmp_path / "btc_returns_metadata.json"
    save_metadata(metadata, out_path)

    # Check file exists and content is correct
    assert out_path.exists()
    with open(out_path, "r") as f:
        loaded = json.load(f)
    assert loaded == metadata


def test_create_and_save_metadata(tmp_path):
    # Create a sample returns DataFrame
    dates = pd.date_range(start="2021-01-31", periods=2, freq="ME")
    df = pd.DataFrame({
        "SP500": [0.03, 0.04],
        "GOLD": [0.01, -0.02]
    }, index=dates)
    asset_name = "MultiAsset"
    source = "test_source"
    frequency = "monthly"

    # Create metadata
    metadata = create_metadata(df, asset_name, source, frequency)
    out_path = tmp_path / "multiasset_returns_metadata.json"
    save_metadata(metadata, out_path)

    # Read back and check
    with open(out_path, "r") as f:
        loaded = json.load(f)
    assert loaded == metadata
    assert loaded["columns"] == ["SP500", "GOLD"]
    assert loaded["row_count"] == 2
    assert loaded["start_date"] == "2021-01-31"
    assert loaded["end_date"] == "2021-02-28"


def test_create_metadata_empty_df():
    import pandas as pd
    df = pd.DataFrame()
    asset_name = "EmptyAsset"
    source = "unit_test"
    frequency = "monthly"
    metadata = create_metadata(df, asset_name, source, frequency)
    # Check that columns is empty, row_count is 0, and dates are None
    assert metadata["columns"] == []
    assert metadata["row_count"] == 0
    assert metadata["start_date"] is None
    assert metadata["end_date"] is None
