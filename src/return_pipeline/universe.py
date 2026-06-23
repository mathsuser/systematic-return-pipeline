"""Universe parsing helpers."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def load_universe(path: str | Path) -> dict[str, list[str]]:
    """Load a JSON universe mapping group names to ticker lists."""
    universe_path = Path(path)
    payload: Any = json.loads(universe_path.read_text())

    if isinstance(payload, list):
        return {"default": [str(t).strip() for t in payload if str(t).strip()]}

    if not isinstance(payload, dict):
        raise ValueError("Universe JSON must be a mapping or a list of tickers.")

    normalized: dict[str, list[str]] = {}
    for group, values in payload.items():
        if not isinstance(values, list):
            raise ValueError(f"Universe group '{group}' must contain a list of tickers.")
        normalized[str(group)] = [str(t).strip() for t in values if str(t).strip()]
    return normalized


def flatten_universe(universe: dict[str, list[str]]) -> list[str]:
    """Return unique tickers preserving first-seen order."""
    seen: set[str] = set()
    tickers: list[str] = []
    for values in universe.values():
        for ticker in values:
            if ticker not in seen:
                seen.add(ticker)
                tickers.append(ticker)
    return tickers
