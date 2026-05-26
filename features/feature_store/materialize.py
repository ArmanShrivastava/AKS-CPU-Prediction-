"""
Incremental materialization: pushes only NEW features to Redis.
Called by the Airflow DAG after featurize stage completes.

feast materialize-incremental vs feast materialize:
  - Remembers the last materialization timestamp per feature view
  - Only processes data AFTER that timestamp
  - Much faster for regular incremental runs
  - Use full `feast materialize` only for backfills or first-time setup
"""
import subprocess
import sys
import os
from datetime import datetime, timezone
from pathlib import Path

# Resolve the feature store directory relative to this script
FEATURE_STORE_DIR = Path(__file__).parent.resolve()

# Current UTC timestamp in Feast's expected format
now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")

print(f"[materialize] Feature store : {FEATURE_STORE_DIR}")
print(f"[materialize] Materializing up to {now} (UTC)")

result = subprocess.run(
    ["feast", "-c", str(FEATURE_STORE_DIR), "materialize-incremental", now],
    capture_output=False,   # stream output directly to terminal
    text=True,
)

if result.returncode != 0:
    print(f"[materialize] ERROR: feast exited with code {result.returncode}",
          file=sys.stderr)
    sys.exit(1)

print("[materialize] Done.")