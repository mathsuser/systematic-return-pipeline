#!/usr/bin/env bash
# ops/run_all_fetches.sh
# Run the fetcher across all asset classes, sectors and frequencies.
# Outputs are placed under repo /data/processed/returns to avoid
# polluting system dirs.

set -euo pipefail

REPO_ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
DATE=$(date +%Y%m%d)
# Use canonical returns dir as requested
OUT_ROOT="$REPO_ROOT/data/processed/returns"
mkdir -p "$OUT_ROOT"

# Timing start
START_TS=$(date +%s)

PY="python"
SCRIPT="$REPO_ROOT/scripts/fetch_returns.py"

# Logs directory for this run
LOG_DIR="$REPO_ROOT/logs/fetcher_runs/$DATE"
mkdir -p "$LOG_DIR"

# Frequencies and asset classes
FREQS=(daily weekly monthly)
ASSET_CLASSES=(etf crypto us_equities)

# Default sectors (kept in sync with fetch_returns.DEFAULT_SECTORS)
SECTORS=(XLB XLC XLE XLF XLI XLK XLP XLRE XLSR XLU XLV XLY)

# Run ETFs and crypto once per frequency (these accept --asset-class and will
# resolve canonical ticker_json paths). We run with --write-provenance so each
# run writes a provenance file into the OUT_ROOT provided.
for f in "${FREQS[@]}"; do
  for ac in etf crypto; do
    LOG_FILE="$LOG_DIR/${ac}_${f}.log"
    echo "Running fetcher: asset_class=$ac frequency=$f -> output $OUT_ROOT (log -> $LOG_FILE)"
    "$PY" "$SCRIPT" --asset-class "$ac" --frequency "$f" --output-root "$OUT_ROOT" --date "$DATE" --start-date 1995-01-01 --write-provenance > "$LOG_FILE" 2>&1 || echo "Failed for $ac $f (see $LOG_FILE)" 
  done
done

# For equities, run by sector so outputs are sector-scoped
for f in "${FREQS[@]}"; do
  for sector in "${SECTORS[@]}"; do
    LOG_FILE="$LOG_DIR/us_equities_${sector}_${f}.log"
    echo "Running fetcher: asset_class=us_equities sector=$sector frequency=$f -> output $OUT_ROOT (log -> $LOG_FILE)"
    "$PY" "$SCRIPT" --asset-class us_equities --universe "$sector" --frequency "$f" --output-root "$OUT_ROOT" --date "$DATE" --start-date 1995-01-01 --write-provenance > "$LOG_FILE" 2>&1 || echo "Failed for sector $sector $f (see $LOG_FILE)"
  done
done

echo
echo "Finished. Outputs are in: $OUT_ROOT"

echo "To inspect produced files run: python scripts/open_returns_files.py --path $OUT_ROOT"
echo "Logs for this run are in: $LOG_DIR"

# Timing end and report
END_TS=$(date +%s)
ELAPSED=$((END_TS-START_TS))
printf "Total elapsed: %02d:%02d:%02d\n" $((ELAPSED/3600)) $((ELAPSED%3600/60)) $((ELAPSED%60))
