"""Market data fetchers.

The default implementation uses Yahoo Finance because it is public and easy to
reproduce. The interface is deliberately small so tests and future production
connectors can replace it.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd
import yfinance as yf


@dataclass(frozen=True)
class FetchResult:
    """Fetched market data in wide panel form."""

    close: pd.DataFrame
    adj_close: pd.DataFrame
    dividends: pd.DataFrame
    source_mode: str
    failed_tickers: list[str]


def _empty_panel(tickers: list[str]) -> pd.DataFrame:
    return pd.DataFrame(columns=tickers, dtype=float)


class YahooFinanceFetcher:
    """Small Yahoo Finance adapter for public research datasets."""

    def fetch(
        self,
        tickers: list[str],
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> FetchResult:
        if not tickers:
            raise ValueError("No tickers supplied to fetcher.")

        raw = yf.download(
            tickers=tickers,
            start=start_date,
            end=end_date,
            auto_adjust=False,
            actions=True,
            progress=False,
            group_by="column",
            threads=True,
        )

        if raw.empty:
            return FetchResult(
                close=_empty_panel(tickers),
                adj_close=_empty_panel(tickers),
                dividends=_empty_panel(tickers),
                source_mode="live",
                failed_tickers=tickers,
            )

        close = _extract_field(raw, "Close", tickers)
        adj_close = _extract_field(raw, "Adj Close", tickers)
        dividends = _extract_field(raw, "Dividends", tickers).fillna(0.0)

        failed = [
            ticker
            for ticker in tickers
            if ticker not in close.columns or close[ticker].dropna().empty
        ]

        return FetchResult(
            close=close,
            adj_close=adj_close,
            dividends=dividends,
            source_mode="live",
            failed_tickers=failed,
        )


def _extract_field(raw: pd.DataFrame, field: str, tickers: list[str]) -> pd.DataFrame:
    """Extract one Yahoo field as a date-indexed ticker-column panel."""
    if isinstance(raw.columns, pd.MultiIndex):
        if field not in raw.columns.get_level_values(0):
            return _empty_panel(tickers)
        panel = raw[field].copy()
    else:
        if field not in raw.columns:
            return _empty_panel(tickers)
        panel = raw[[field]].copy()
        panel.columns = tickers[:1]

    panel.index = pd.to_datetime(panel.index)
    panel = panel.sort_index()
    return panel.reindex(columns=tickers)
