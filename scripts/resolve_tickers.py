"""Script wrapper for the package CLI."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from return_pipeline.cli.resolve_tickers import main  # noqa: E402

if __name__ == "__main__":
    main()
