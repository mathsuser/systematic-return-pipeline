# ops

This folder contains operational shell helpers and orchestration scripts.

run_all_fetches.sh
- Purpose: orchestrate `scripts/fetch_returns.py` across asset classes, sectors and frequencies to produce a canonical `data/processed/returns/` run.
- Behavior: iterates configured asset classes and frequencies, invokes the Python fetcher for each combination, captures per-run logs under `logs/fetcher_runs/<DATE>/`, and records timing and exit status per invocation.
- Outputs: writes processed returns into `data/processed/returns/<asset_class>/<YYYYMMDD>/` and creates a run-level `provenance_{DATE}.json` when requested by the Python caller.
- Logs: per-invocation stdout/stderr redirected to `logs/fetcher_runs/<DATE>/fetch_<asset_class>_<freq>_<sector>.log`.

Usage

From the repository root:

```bash
chmod +x ops/run_all_fetches.sh
./ops/run_all_fetches.sh
```

Notes
- The script assumes `scripts/fetch_returns.py` is the canonical fetcher and that it is configured to write into `data/processed/returns/`.
- For development or debugging, run `scripts/fetch_returns.py --dry-run` directly with desired flags.
- Keep logs and outputs local to the repo (no external side-effects) for reproducibility.

Contact
- For changes to the orchestration (additional asset classes, scheduling, or CI integration), edit `ops/run_all_fetches.sh` and update this README.
