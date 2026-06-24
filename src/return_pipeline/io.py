"""Output writers for return panels and provenance."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from return_pipeline.returns import ReturnPanels


@dataclass(frozen=True)
class OutputManifest:
    """Files created by one pipeline run."""

    output_dir: str
    generated_files: list[str]


def write_return_panels(
    panels: ReturnPanels,
    output_root: str | Path,
    universe_name: str,
    frequency: str,
    run_label: str = "latest",
) -> OutputManifest:
    output_dir = Path(output_root) / universe_name / frequency / run_label
    output_dir.mkdir(parents=True, exist_ok=True)

    generated: list[str] = []
    for name, panel in {
        "basic_returns": panels.basic_returns,
        "total_returns": panels.total_returns,
        "dividends": panels.dividends,
    }.items():
        path = output_dir / f"{frequency}_{name}.pkl"
        panel.to_pickle(path)
        generated.append(str(path))

    return OutputManifest(output_dir=str(output_dir), generated_files=generated)


def write_json(payload: dict, path: str | Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True, default=str))


def build_metadata(
    panels: ReturnPanels,
    tickers: list[str],
    frequency: str,
    source: str,
) -> dict:
    index = panels.total_returns.index
    return {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "frequency": frequency,
        "source": source,
        "tickers": tickers,
        "n_tickers": len(tickers),
        "n_observations": int(len(index)),
        "start_date": str(index.min().date()) if len(index) else None,
        "end_date": str(index.max().date()) if len(index) else None,
        "panels": {
            "basic_returns": list(panels.basic_returns.shape),
            "total_returns": list(panels.total_returns.shape),
            "dividends": list(panels.dividends.shape),
        },
    }


def write_metadata_and_provenance(
    manifest: OutputManifest,
    metadata: dict,
    provenance: dict,
) -> None:
    output_dir = Path(manifest.output_dir)
    write_json(metadata, output_dir / "metadata.json")
    write_json(
        {**provenance, "generated_files": manifest.generated_files}, output_dir / "provenance.json"
    )


def read_return_panel(path: str | Path) -> pd.DataFrame:
    path = Path(path)
    if path.suffix == ".pkl":
        return pd.read_pickle(path)
    if path.suffix == ".parquet":
        return pd.read_parquet(path)
    if path.suffix == ".csv":
        return pd.read_csv(path, index_col=0, parse_dates=True)
    raise ValueError(f"Unsupported file extension: {path.suffix}")


def manifest_to_dict(manifest: OutputManifest) -> dict:
    return asdict(manifest)
