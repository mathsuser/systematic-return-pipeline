"""Return calculation utilities."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

FREQUENCY_TO_PANDAS = {
    "daily": "D",
    "weekly": "W-FRI",
    "monthly": "ME",
}


@dataclass(frozen=True)
class ReturnPanels:
    """Portfolio-research-ready return panels."""

    basic_returns: pd.DataFrame
    total_returns: pd.DataFrame
    dividends: pd.DataFrame


def compute_return_panels(
    close: pd.DataFrame,
    adj_close: pd.DataFrame,
    dividends: pd.DataFrame | None = None,
    frequency: str = "monthly",
) -> ReturnPanels:
    """Compute price-only, total-return, and dividend return panels.

    Basic returns are calculated from close prices. Total returns use adjusted
    close where available. Dividend returns are dividends divided by previous
    period close.
    """
    if frequency not in FREQUENCY_TO_PANDAS:
        raise ValueError(f"Unsupported frequency '{frequency}'.")

    close_f = resample_prices(close, frequency)
    adj_f = resample_prices(adj_close, frequency)
    div_f = (
        resample_dividends(dividends, frequency, close_f.columns)
        if dividends is not None
        else 0 * close_f
    )

    basic = close_f.pct_change().dropna(how="all")
    total_source = adj_f if not adj_f.dropna(how="all").empty else close_f
    total = total_source.pct_change().dropna(how="all")

    previous_close = close_f.shift(1)
    dividend_returns = (div_f / previous_close).reindex(total.index).fillna(0.0)

    return ReturnPanels(
        basic_returns=basic.reindex(columns=close_f.columns),
        total_returns=total.reindex(columns=close_f.columns),
        dividends=dividend_returns.reindex(columns=close_f.columns),
    )


def resample_prices(prices: pd.DataFrame, frequency: str) -> pd.DataFrame:
    """Resample prices to the requested observation frequency."""
    prices = _clean_panel(prices)
    if frequency == "daily":
        return prices
    rule = FREQUENCY_TO_PANDAS[frequency]
    return prices.resample(rule).last().dropna(how="all")


def resample_dividends(
    dividends: pd.DataFrame,
    frequency: str,
    columns: pd.Index,
) -> pd.DataFrame:
    """Aggregate dividend cashflows to the requested period."""
    dividends = _clean_panel(dividends).reindex(columns=columns).fillna(0.0)
    if frequency == "daily":
        return dividends
    rule = FREQUENCY_TO_PANDAS[frequency]
    return dividends.resample(rule).sum().reindex(columns=columns).fillna(0.0)


def _clean_panel(panel: pd.DataFrame) -> pd.DataFrame:
    if panel is None or panel.empty:
        return pd.DataFrame()
    cleaned = panel.copy()
    cleaned.index = pd.to_datetime(cleaned.index)
    cleaned = cleaned.sort_index()
    cleaned = cleaned[~cleaned.index.duplicated(keep="last")]
    return cleaned.astype(float)
