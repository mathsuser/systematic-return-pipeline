"""Shared data contracts for the return pipeline."""

from __future__ import annotations

from enum import Enum
from pathlib import Path

from pydantic import BaseModel, Field


class Frequency(str, Enum):
    """Supported output frequencies."""

    daily = "daily"
    weekly = "weekly"
    monthly = "monthly"


class PipelineRequest(BaseModel):
    """Validated inputs for a return pipeline run."""

    tickers: list[str] = Field(default_factory=list)
    universe_path: Path | None = None
    frequency: Frequency = Frequency.monthly
    start_date: str | None = None
    end_date: str | None = None
    output_root: Path = Path("data/processed")
    write_provenance: bool = True
    dry_run: bool = False


class PipelineRunSummary(BaseModel):
    """High-level run summary written to provenance."""

    requested_tickers: list[str]
    successful_tickers: list[str] = Field(default_factory=list)
    failed_tickers: list[str] = Field(default_factory=list)
    generated_files: list[str] = Field(default_factory=list)
    source_mode: str = "unknown"
