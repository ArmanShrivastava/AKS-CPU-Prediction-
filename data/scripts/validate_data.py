'''
Azure Metrics
    ↓
CSV Files
    ↓
Validation Script

It checks:

Required columns exist
Data is not empty
CPU values are valid
Null values are acceptable
Service Bus metrics are valid

    ↓
If data is valid:
    Continue pipeline

If invalid:
    Stop pipeline
    This is callled Fail-fast validation
'''


"""
Stage 2: Validate raw CSVs using Great Expectations.
Fails the pipeline if data quality checks don't pass.
"""
import json
import logging
from pathlib import Path
import pandas as pd

log = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

def validate_aks_metrics(df):
    errors = []
    # Required columns
    for col in ["timestamp", "metric", "avg", "max"]:
        if col not in df.columns:
            errors.append(f"Missing required column: {col}")
    # No empty dataset
    if len(df) == 0:
        errors.append("AKS metrics DataFrame is empty")
    # CPU values must be 0-100
    cpu_rows = df[df["metric"] == "node_cpu_usage_percentage"]
    if len(cpu_rows) > 0:
        if cpu_rows["avg"].max() > 100 or cpu_rows["avg"].min() < 0:
            errors.append(f"CPU percentage out of range 0-100")
    # No more than 5% nulls in avg column
    null_pct = df["avg"].isna().mean()
    if null_pct > 0.05:
        errors.append(f"Too many nulls in avg: {null_pct:.1%} (max 5%)")
    return errors

def validate_servicebus_metrics(df):
    errors = []
    if len(df) == 0:
        errors.append("Service Bus metrics DataFrame is empty")
    # Active messages must be non-negative
    active = df[df["metric"] == "ActiveMessages"]
    if len(active) > 0 and (active["avg"] < 0).any():
        errors.append("ActiveMessages has negative values")
    return errors

def main():
    raw_dir = Path("data/raw")
    all_errors = {}
    metrics_output = {"checks_run": 0, "checks_failed": 0, "datasets": {}}

    validators = {
        "aks_metrics.csv":         validate_aks_metrics,
        "servicebus_metrics.csv":  validate_servicebus_metrics,
    }

    for filename, validator in validators.items():
        path = raw_dir / filename
        if not path.exists():
            all_errors[filename] = [f"File not found: {path}"]
            continue

        df = pd.read_csv(path)
        errors = validator(df)
        metrics_output["checks_run"] += 1
        metrics_output["datasets"][filename] = {
            "rows": len(df),
            "columns": list(df.columns),
            "errors": errors,
        }
        if errors:
            all_errors[filename] = errors
            metrics_output["checks_failed"] += 1
            log.error(f"VALIDATION FAILED — {filename}: {errors}")
        else:
            log.info(f"VALIDATION PASSED — {filename} ({len(df)} rows)")

    # Write metrics file for DVC + CML
    with open("data/validation_metrics.json", "w") as f:
        json.dump(metrics_output, f, indent=2)

    # Write full report
    with open("data/validation_report.json", "w") as f:
        json.dump({"errors": all_errors, "metrics": metrics_output}, f, indent=2)

    if all_errors:
        raise SystemExit(f"Data validation failed: {all_errors}")
    log.info("All validation checks passed.")

if __name__ == "__main__":
    main()
