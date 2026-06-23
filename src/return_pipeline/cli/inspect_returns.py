"""Return-panel inspection CLI."""

from __future__ import annotations

import argparse

from return_pipeline.io import read_return_panel


def main() -> None:
    parser = argparse.ArgumentParser(description="Inspect a generated return panel.")
    parser.add_argument("path")
    args = parser.parse_args()

    panel = read_return_panel(args.path)
    print(f"shape: {panel.shape}")
    print(f"start: {panel.index.min() if len(panel.index) else None}")
    print(f"end: {panel.index.max() if len(panel.index) else None}")
    print(f"columns: {list(panel.columns)}")


if __name__ == "__main__":
    main()
