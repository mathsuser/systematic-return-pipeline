"""
compute_returns_universal.py

Production-ready utilities to compute asset returns for the QuantInsightLab
project. This module provides a single, well-documented entry point
(`compute_returns_universal`) that accepts standardized or raw price/dividend
inputs (single- or multi-ticker), applies consistent resampling and frequency
handling, and returns price returns plus optionally dividends and per-ticker
metadata. It encapsulates a robust, documented replacement for earlier
ad-hoc return calculators while preserving backward-compatible behaviors
required by research notebooks and tests.

Main features
- compute_returns_universal: high-level API for single-asset or multi-ticker
    inputs. Handles canonicalization (via `standardize_data`), per-ticker
    delegations, optional dividends output, and rich, serializable metadata.
- _compute_returns: focal per-asset routine that implements precedence rules
    (Adj_Close vs Close), supports both arithmetic and log returns, aggregates
    dividends when resampling, and returns (returns_df, dividends, metadata).
- _freq_to_resample: small helper mapping user-friendly freq tokens to
    pandas Offset objects to avoid deprecation warnings and ensure consistent
    resampling behavior.

Design goals
- Clear input/output contract: functions return DataFrames/Series and
    explicit metadata structures that are easy to test and serialize.
- Deterministic precedence rules: `total_return` prefers adjusted prices
    when available; otherwise falls back to Close+Dividends with documented
    warnings recorded in metadata.
- Backwards-compatible surface area for research notebooks and unit tests.

Notes
- All public functions include docstrings describing parameters, return
    shapes and error modes. When modifying behavior, update the per-function
    docstrings and the tests under `tests/compute_returns_universal/`.

Author: Fatima Ezzahra Jabiri
Date: 2025-07-21 (updated 2025-09-20)
"""

import warnings

import numpy as np
import pandas as pd
from pandas.tseries import offsets

from return_pipeline.standardize_data import standardize_data


# Module-level helper to map freq tokens to pandas offset objects for resample/groupby usage
def _freq_to_resample(freq_in):
    """
    Map user-provided frequency tokens to pandas Offset objects.

    This helper normalizes common frequency inputs used by the
    returns pipeline so downstream `.resample()` calls get a
    pandas-compatible offset (avoids passing plain strings where an
    Offset object is preferred).

    Accepted inputs
    - None -> returns None
    - pandas offsets (subclass of offsets.BaseOffset) -> returned unchanged
    - string tokens (case-insensitive): 'D','B','W','M','ME','Q','A','Y'

    Returns
    - pandas.tseries.offsets.BaseOffset instance for recognized tokens
    - the original input (freq_in) as a fallback; pandas can accept
        many frequency strings, so returning the original token is a
        safe fallback for unrecognized values.

    Examples
    - 'M' or 'ME' -> offsets.MonthEnd()
    - 'D' -> offsets.Day()
    - 'W' -> offsets.Week()
        - string tokens (case-insensitive): 'D','B','W','M','ME','Q','A','Y'

    """

    if freq_in is None:
        return None
    if isinstance(freq_in, (offsets.BaseOffset,)):
        return freq_in
    f = str(freq_in).upper()
    if f in {"M", "ME"}:
        return offsets.MonthEnd()
    if f in {"D"}:
        return offsets.Day()
    if f in {"B"}:
        return offsets.BusinessDay()
    if f in {"W"}:
        return offsets.Week()
    if f in {"Q"}:
        return offsets.QuarterEnd()
    if f in {"A", "Y"}:
        return offsets.YearEnd()
    # fallback: return original token (pandas will accept strings)
    return freq_in


def _compute_returns(
    price_df,
    return_type="total_return",
    method="arithmetic",
    allow_adj_for_basic=False,
    asset_label=None,
    freq="M",
    round_decimals=6,
    strict=False,
):
    """
    Improved returns calculator that returns price returns and dividends separately, plus metadata.

    Parameters
    ----------
    price_df : pd.DataFrame
        DataFrame with price and optional dividend columns (standardized names: 'Adj_Close','Close','Dividends').
    return_type : str
        'basic' or 'total_return'. 'basic' = price-only percent change. 'total_return' prefers adj prices or uses Close+Dividends.
    method : str
        'arithmetic' or 'log'.
    allow_adj_for_basic : bool
        If True and only Adj_Close exists, allow computing basic from Adj_Close with warning.
    asset_label : str or None
        Optional asset label recorded in metadata and returned frames.
    freq : str
        Resampling frequency: 'D','W','M', etc.
    round_decimals : int or None
        Number of decimals to round returns to. None disables rounding.
    strict : bool
        If True, raise on missing required columns; otherwise return NaNs and metadata warnings.

    Returns
    -------
    tuple
        (returns_df, dividends_series_or_df, metadata_dict)
    """
    df = price_df.copy()
    meta_warnings = []

    # Early empty/invalid guard
    if df.empty or (
        (
            ("Adj_Close" in df.columns and df["Adj_Close"].isna().all())
            or "Adj_Close" not in df.columns
        )
        and (("Close" in df.columns and df["Close"].isna().all()) or "Close" not in df.columns)
    ):
        msg = "Input DataFrame is empty or all price columns are NaN. Returning all-NaN returns."
        meta_warnings.append(msg)
        if strict:
            raise ValueError(msg)
        out = pd.DataFrame(index=df.index)
        out["Return"] = np.nan
        if asset_label:
            out["Asset"] = asset_label
        dividends = pd.Series(index=df.index, data=np.nan)
        metadata = {
            "source_cols": list(df.columns),
            "used_cols": [],
            "frequency_inferred": None,
            "row_count": len(df),
            "skipped": True,
            "warnings": meta_warnings,
        }
        return out, dividends, metadata

    # Determine precedence deterministically (no use_adjusted flag)
    # For 'total_return' prefer 'Adj_Close' if present; for 'basic' prefer 'Close'.
    price_col = None

    if return_type == "total_return":
        if "Adj_Close" in df.columns and df["Adj_Close"].notna().any():
            price_col = "Adj_Close"
        elif "Close" in df.columns and df["Close"].notna().any():
            price_col = "Close"
            # Emit a runtime warning and record metadata warning that we're falling back to Close
            warn_msg = "Adj_Close not available; falling back to Close and aggregating Dividends for total_return."
            meta_warnings.append(warn_msg)
            warnings.warn(warn_msg, stacklevel=2)
        else:
            msg = "Neither 'Adj_Close' nor 'Close' column found or both empty for total_return."
            meta_warnings.append(msg)
            if strict:
                raise ValueError(msg)
            out = pd.DataFrame(index=df.index)
            out["Return"] = np.nan
            dividends = pd.Series(index=df.index, data=np.nan)
            metadata = {
                "source_cols": list(df.columns),
                "used_cols": [],
                "frequency_inferred": None,
                "row_count": len(df),
                "skipped": True,
                "warnings": meta_warnings,
            }
            return out, dividends, metadata
    elif return_type == "basic":
        if "Close" in df.columns and df["Close"].notna().any():
            price_col = "Close"
        elif "Adj_Close" in df.columns and df["Adj_Close"].notna().any():
            # Adj present but basic requested; only allow if explicit flag set
            if allow_adj_for_basic:
                price_col = "Adj_Close"
                meta_warnings.append(
                    "Only 'Adj_Close' available; computing basic from adjusted because allow_adj_for_basic=True."
                )
            else:
                msg = "Only 'Adj_Close' available but 'basic' requested; set allow_adj_for_basic=True to compute from adjusted."
                meta_warnings.append(msg)
                if strict:
                    raise ValueError(msg)
                out = pd.DataFrame(index=df.index)
                out["Return"] = np.nan
                dividends = pd.Series(index=df.index, data=np.nan)
                metadata = {
                    "source_cols": list(df.columns),
                    "used_cols": [],
                    "frequency_inferred": None,
                    "row_count": len(df),
                    "skipped": True,
                    "warnings": meta_warnings,
                }
                return out, dividends, metadata
        else:
            msg = "Neither 'Adj_Close' nor 'Close' column found or both empty for basic."
            meta_warnings.append(msg)
            if strict:
                raise ValueError(msg)
            out = pd.DataFrame(index=df.index)
            out["Return"] = np.nan
            dividends = pd.Series(index=df.index, data=np.nan)
            metadata = {
                "source_cols": list(df.columns),
                "used_cols": [],
                "frequency_inferred": None,
                "row_count": len(df),
                "skipped": True,
                "warnings": meta_warnings,
            }
            return out, dividends, metadata
    else:
        raise ValueError("return_type must be 'basic' or 'total_return'")

    # Normalize freq alias to avoid pandas deprecation (accept 'M' but map to 'ME')
    if freq == "M":
        freq = "ME"
    # Keep resampling/infer_freq logic unchanged
    df = df.sort_index()
    # Ensure price_col is numeric
    if not pd.api.types.is_numeric_dtype(df[price_col]):
        df[price_col] = pd.to_numeric(df[price_col], errors="coerce")

    def infer_freq(idx):
        date_diffs = pd.Series(idx).diff().dropna().dt.days
        if len(date_diffs) == 0:
            return None
        mode_diff = date_diffs.mode()[0]
        if mode_diff == 1:
            return "D"
        elif 6 <= mode_diff <= 8:
            return "W"
        elif 27 <= mode_diff <= 32:
            return "ME"
        else:
            return None

    def should_resample(idx, requested_freq):
        input_freq = infer_freq(idx)
        return input_freq is not None and input_freq != requested_freq

    freq_inferred = infer_freq(df.index)
    resample_freq = _freq_to_resample(freq)
    if should_resample(df.index, freq):
        agg_dict = {price_col: "last"}
        if "Dividends" in df.columns:
            agg_dict["Dividends"] = "sum"
        df = df.resample(resample_freq).agg(agg_dict)

    # Prepare dividends series to return (aligned to same index)
    if "Dividends" in df.columns:
        dividends = df["Dividends"].copy()
    else:
        dividends = pd.Series(index=df.index, data=0.0)

    # Compute returns according to requested return_type and method
    returns = pd.Series(index=df.index, dtype=float)

    if return_type == "basic":
        # Basic = price-only pct_change or log change
        if price_col == "Adj_Close" and not allow_adj_for_basic:
            msg = "Only 'Adj_Close' available but 'basic' requested; not computing basic from adjusted unless allow_adj_for_basic=True."
            meta_warnings.append(msg)
            if strict:
                raise ValueError(msg)
            returns[:] = np.nan
        else:
            if method == "arithmetic":
                returns = df[price_col].pct_change().fillna(0.0)
            elif method == "log":
                returns = np.log(df[price_col] / df[price_col].shift(1)).fillna(0.0)
            else:
                raise ValueError("method must be 'arithmetic' or 'log'")
    elif return_type == "total_return":
        # If using Adj_Close prefer it (Adj assumed to include corporate actions);
        # otherwise, compute from Close + Dividends (sum inside resampled period)
        if price_col == "Adj_Close":
            # Adj_Close is already total-return adjusted; compute basic pct/log over Adj_Close
            if method == "arithmetic":
                returns = df["Adj_Close"].pct_change().fillna(0.0)
            elif method == "log":
                returns = np.log(df["Adj_Close"] / df["Adj_Close"].shift(1)).fillna(0.0)
            else:
                raise ValueError("method must be 'arithmetic' or 'log'")
        else:
            # price_col == 'Close' -> must include dividends in numerator to compute total return
            prev = df["Close"].shift(1)
            if method == "arithmetic":
                returns = ((df["Close"] + dividends) / prev - 1).fillna(0.0)
            elif method == "log":
                returns = np.log((df["Close"] + dividends) / prev).fillna(0.0)
            else:
                raise ValueError("method must be 'arithmetic' or 'log'")
    else:
        raise ValueError("return_type must be 'basic' or 'total_return'")

    # Round if requested
    if round_decimals is not None:
        returns = returns.round(round_decimals)

    # Prepare return DataFrame and metadata
    returns_df = pd.DataFrame({"Return": returns})
    if asset_label:
        returns_df["Asset"] = asset_label

    used_cols = [price_col]
    if "Dividends" in df.columns:
        used_cols.append("Dividends")

    metadata = {
        "source_cols": list(price_df.columns),
        "used_cols": used_cols,
        "frequency_inferred": freq_inferred,
        "row_count": len(df),
        "skipped": False,
        "warnings": meta_warnings,
    }

    return returns_df, dividends, metadata


def compute_returns_universal(
    data,
    method="arithmetic",
    include_dividends=True,
    asset_label=None,
    freq="M",
    round_decimals=6,
    return_type="total_return",
    allow_adj_for_basic=False,
    strict=False,
    return_meta=False,
):
    """
    Universal returns calculation for single or group assets.

    This function standardizes input (raw/universal/legacy formats) and
    delegates per-asset work to `_compute_returns`.

    Parameters
    ----------
    data : pd.DataFrame
        Raw, universal, or standardized DataFrame. If `Ticker` column is
        present the function treats input as long-form multi-ticker data.
    method : {'arithmetic','log'}
        Return computation method.
    include_dividends : bool
        If True, function returns dividends alongside returns (see
        outputs). Note: dividends inclusion does not change per-ticker
        calculation decisions (Adj vs Close) performed by `_compute_returns`.
    asset_label : str or None
        Optional label for single-asset inputs.
    freq : str or pandas offset
        Resampling frequency (e.g. 'D','W','M' or pandas offsets). Internally
        normalized via `_freq_to_resample`.
    round_decimals : int or None
        Number of decimals to round numeric returns to; None disables.
    return_type : {'basic','total_return'}
        'basic' computes price-only changes; 'total_return' prefers
        adjusted prices or uses Close+Dividends when needed.
    allow_adj_for_basic : bool
        When True, allows computing 'basic' returns from 'Adj_Close'
        if no 'Close' column is present (emits metadata warning).
    strict : bool
        If True, raises on missing/invalid inputs; otherwise returns
        all-NaN result plus metadata warnings.
    return_meta : bool
        If True, returns metadata about per-ticker processing along with
        returns and dividends.

    Returns
    -------
    Single-asset (default behavior)
        - if return_meta=True and include_dividends=True:
            (returns_df, dividends_series, metadata_dict)
        - if return_meta=True and include_dividends=False:
            (returns_df, pd.Series(dtype=float), metadata_dict)
        - if return_meta=False and include_dividends=True:
            (returns_df, dividends_series)
        - if return_meta=False and include_dividends=False:
            returns_df

    Multi-ticker (group) input
        - if return_meta=True:
            (group_returns_df, dividends_df_or_empty, metadata_dict_per_ticker)
        - if return_meta=False and include_dividends=True:
            (group_returns_df, dividends_df)
        - if return_meta=False and include_dividends=False:
            group_returns_df

    Notes
    -----
    - Metadata entries include used source columns, inferred frequency,
      warnings, and dividend missing masks per ticker.
    - Function preserves behavior of the underlying `_compute_returns` for
      Adj/Close precedence and warnings.
    """
    # Standardize input data
    multi_ticker = False
    if isinstance(data, pd.DataFrame) and "Ticker" in data.columns:
        multi_ticker = data["Ticker"].nunique() > 1
    std_data = standardize_data(data, asset=asset_label, frequency=freq, multi_ticker=multi_ticker)

    # If multi-ticker, calculate returns for each ticker
    if multi_ticker:
        # Get all unique tickers from the standardized data
        if "Ticker" in std_data.columns:
            tickers = std_data["Ticker"].unique()
        else:
            # Fallback: extract tickers from column names
            tickers = set(col.split("_")[0] for col in std_data.columns if "_" in col)
        returns_dict = {}
        dividends_group = {}
        metadata_group = {}
        for ticker in set(tickers):
            adj_col = f"{ticker}_Adj_Close"
            close_col = f"{ticker}_Close"
            dividend_col = (
                f"{ticker}_Dividends" if f"{ticker}_Dividends" in std_data.columns else None
            )

            # Build per-ticker DataFrame with whatever columns are present (do not change calculation based on include_dividends)
            cols = []
            if adj_col in std_data.columns and std_data[adj_col].notna().any():
                cols.append(adj_col)
            if close_col in std_data.columns and std_data[close_col].notna().any():
                cols.append(close_col)
            if dividend_col and dividend_col in std_data.columns:
                cols.append(dividend_col)

            if not cols:
                warnings.warn(
                    f"No price data found for ticker '{ticker}'. Skipping returns calculation for this ticker.",
                    stacklevel=2,
                )
                continue

            df = std_data[cols].copy()
            # Rename to canonical names expected by _compute_returns
            rename_dict = {}
            if adj_col in df.columns:
                rename_dict[adj_col] = "Adj_Close"
            if close_col in df.columns:
                rename_dict[close_col] = "Close"
            if dividend_col and dividend_col in df.columns:
                rename_dict[dividend_col] = "Dividends"
            df = df.rename(columns=rename_dict)

            try:
                returns_df, dividends_ser, meta = _compute_returns(
                    df,
                    return_type=return_type,
                    method=method,
                    allow_adj_for_basic=allow_adj_for_basic,
                    asset_label=ticker,
                    freq=freq,
                    round_decimals=round_decimals,
                    strict=strict,
                )
            except ValueError as e:
                warnings.warn(
                    f"Returns calculation failed for ticker '{ticker}': {e}", stacklevel=2
                )
                continue

            returns_dict[ticker] = returns_df["Return"]
            # Always capture dividends and metadata from _compute_returns
            dividends_group[ticker] = dividends_ser
            # Enhance metadata with explicit dividend flags
            meta = dict(meta)  # shallow copy
            meta["dividends_returned"] = True
            meta["dividends_included_in_returns"] = "Dividends" in meta.get("used_cols", [])
            # dividends_output_included reflects whether this top-level call will include dividends in its output
            meta["dividends_output_included"] = bool(include_dividends)
            metadata_group[ticker] = meta

        if not returns_dict:
            warnings.warn(
                "No valid tickers with price data found. Returning empty DataFrame.",
                stacklevel=2,
            )
            return (
                pd.DataFrame()
                if not return_meta and not include_dividends
                else (pd.DataFrame(), {} if include_dividends else None, {})
            )

        group_returns = pd.DataFrame(returns_dict)
        group_returns.index.name = "Date"

        # Convert dividends_group (dict of Series) to a DataFrame for caller convenience
        if dividends_group:
            try:
                dividends_df = pd.concat(dividends_group, axis=1)
                # If concat produces a MultiIndex columns (ticker, original_name), flatten to tickers
                if isinstance(dividends_df.columns, pd.MultiIndex):
                    dividends_df.columns = [c[0] for c in dividends_df.columns]
                # align to group_returns index
                dividends_df = dividends_df.reindex(group_returns.index)
                # capture missing-mask before filling
                missing_mask_df = dividends_df.isna()
                # fill missing dividend values with zeros for storage/consumption
                dividends_df = dividends_df.fillna(0.0)
                # store serializable mask in metadata_group per ticker
                for t in metadata_group.keys():
                    mask_series = None
                    if t in missing_mask_df.columns:
                        mask_series = missing_mask_df[t].astype(int).to_dict()
                    else:
                        # no data -> all missing
                        mask_series = {str(d): 1 for d in group_returns.index.astype(str)}
                    metadata_group[t]["dividends_missing_mask"] = mask_series
            except Exception:
                # fallback: keep dict if concat fails
                dividends_df = dividends_group
                for t in metadata_group.keys():
                    metadata_group[t]["dividends_missing_mask"] = {}
        else:
            dividends_df = pd.DataFrame(index=group_returns.index)
            for t in metadata_group.keys():
                metadata_group[t]["dividends_missing_mask"] = {
                    str(d): 1 for d in group_returns.index.astype(str)
                }

        # Decide return shape depending on include_dividends and return_meta
        if return_meta:
            return (
                group_returns,
                (dividends_df if include_dividends else pd.DataFrame()),
                metadata_group,
            )
        if include_dividends:
            return group_returns, dividends_df
        return group_returns

    else:
        # Single asset
        cols = []
        if "Adj_Close" in std_data.columns and std_data["Adj_Close"].notna().any():
            cols.append("Adj_Close")
        if "Close" in std_data.columns and std_data["Close"].notna().any():
            cols.append("Close")
        if "Dividends" in std_data.columns:
            cols.append("Dividends")
        if not cols:
            raise ValueError("Neither 'Adj_Close' nor 'Close' found in standardized data.")
        df = std_data[cols].copy()
        returns_df, dividends, metadata = _compute_returns(
            df,
            return_type=return_type,
            method=method,
            allow_adj_for_basic=allow_adj_for_basic,
            asset_label=asset_label,
            freq=freq,
            round_decimals=round_decimals,
            strict=strict,
        )

        # Enhance metadata with explicit dividend flags (internal guarantee)
        metadata = dict(metadata)
        metadata["dividends_returned"] = True
        metadata["dividends_included_in_returns"] = "Dividends" in metadata.get("used_cols", [])
        metadata["dividends_output_included"] = bool(include_dividends)
        # capture missing mask and fill dividends for single-asset
        if isinstance(dividends, pd.Series):
            missing_mask = dividends.isna()
            metadata["dividends_missing_mask"] = missing_mask.astype(int).to_dict()
            dividends = dividends.fillna(0.0)
        elif isinstance(dividends, pd.DataFrame):
            missing_mask = dividends.isna()
            metadata["dividends_missing_mask"] = {
                c: missing_mask[c].astype(int).to_dict() for c in missing_mask.columns
            }

        # Return according to include_dividends and return_meta contract
        if return_meta:
            return (
                returns_df,
                (dividends if include_dividends else pd.Series(dtype=float)),
                metadata,
            )
        if include_dividends:
            return returns_df, dividends
        return returns_df
