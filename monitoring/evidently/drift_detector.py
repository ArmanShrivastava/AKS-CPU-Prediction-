"""
monitoring/evidently/drift_detector.py

Nightly data drift detection using Evidently AI.

What is drift?
The distribution of your input features changes over time.
Example: Your model was trained when CPU baseline was 40%.
After a new workload is deployed, baseline becomes 65%.
Features like cpu_roll12_mean now have completely different values.
The model's predictions become unreliable.

Evidently detects this by comparing:
- Reference: the training data distribution (baseline)
- Current: the last 24hr of production data

Drift detection methods used:
- Jensen-Shannon divergence for continuous features
- Chi-squared test for categorical features
- PSI (Population Stability Index) for overall health

If drift_share > threshold: fire retraining trigger via Service Bus.
"""

import json
import logging
import os
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd
from azure.servicebus import ServiceBusClient, ServiceBusMessage
from evidently import ColumnMapping
from evidently.metric_preset import DataDriftPreset, RegressionPreset
from evidently.metrics import (
    DataDriftTable,
    DatasetDriftMetric,
    ColumnDriftMetric,
)
from evidently.report import Report
from evidently.test_suite import TestSuite
from evidently.tests import (
    TestColumnDrift,
    TestShareOfDriftedColumns,
    TestNumberOfDriftedColumns,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
log = logging.getLogger(__name__)

# ── Configuration ──────────────────────────────────────────────────────────────
DRIFT_THRESHOLD = float(os.environ.get("DRIFT_THRESHOLD", "0.30"))
SB_CONN_STR     = os.environ.get("AZURE_SERVICEBUS_CONNECTION_STRING", "")
SB_QUEUE        = "mlops-retrain-trigger"
REPORT_DIR      = Path("monitoring/evidently/reports")
REPORT_DIR.mkdir(parents=True, exist_ok=True)

# Most important features for the CPU forecast model
# We monitor these individually as well as the overall drift share
KEY_FEATURES = [
    "node_cpu_usage_percentage",
    "node_cpu_usage_percentage__lag1",
    "node_cpu_usage_percentage__lag12",
    "node_cpu_usage_percentage__roll12_mean",
    "node_cpu_usage_percentage__diff1",
    "ActiveMessages",
    "ActiveMessages__lag1",
    "hour_sin",
    "hour_cos",
]


def load_reference_data():
    """
    Load training data as the reference distribution.
    This is what the model was trained on — our baseline.
    """
    path = Path("data/processed/train.parquet")
    if not path.exists():
        raise FileNotFoundError(
            f"Training data not found: {path}. "
            f"Run dvc pull to get the data."
        )
    df = pd.read_parquet(path)
    log.info(f"Reference data: {len(df):,} rows")
    return df


def load_current_data():
    """
    Load recent production data.

    In a complete production system:
    1. The prediction service logs each request (features + prediction) to Azure Blob
    2. A scheduled job aggregates these into a Parquet file
    3. This function reads that Parquet file

    For the POC: we use the test set as a proxy for recent production data.
    In a real deployment: replace this with actual logged predictions.
    """
    path = Path("data/processed/test.parquet")
    df = pd.read_parquet(path)

    # Simulate "last 24 hours" by taking the last 288 rows (288 × 5min = 24hr)
    df = df.tail(288).reset_index(drop=True)
    log.info(f"Current (production) data: {len(df):,} rows")
    return df


def get_column_mapping(df):
    """
    Tell Evidently which columns are targets, predictions, and features.
    Evidently uses this to apply appropriate drift tests per column type.
    """
    target_cols = [c for c in df.columns if c.startswith("target_")]
    time_cols   = ["timestamp", "resource_id"]
    id_cols     = [c for c in time_cols if c in df.columns]

    # Use the primary target and prediction
    target     = "target_cpu_15m" if "target_cpu_15m" in df.columns else None
    prediction = "predicted_cpu_15m" if "predicted_cpu_15m" in df.columns else None

    # All numeric columns that aren't targets or IDs
    numerical_features = [
        c for c in df.columns
        if c not in (target_cols + id_cols)
        and df[c].dtype in [float, "float32", "float64"]
    ]

    return ColumnMapping(
        target=target,
        prediction=prediction,
        numerical_features=numerical_features,
        datetime="timestamp" if "timestamp" in df.columns else None,
    )


def run_drift_report(reference, current, col_map):
    """
    Run the full Evidently drift report.
    Returns the report result dict and the HTML report path.
    """
    report = Report(metrics=[
        # Overall dataset drift summary
        DatasetDriftMetric(),
        # Per-column drift table (all features)
        DataDriftTable(),
        # Individual metrics for key features
        *[ColumnDriftMetric(column_name=f)
          for f in KEY_FEATURES if f in reference.columns]
    ])

    report.run(
        reference_data=reference,
        current_data=current,
        column_mapping=col_map,
    )

    # Save HTML report
    date_str = datetime.utcnow().strftime("%Y-%m-%d_%H-%M")
    html_path = REPORT_DIR / f"drift_report_{date_str}.html"
    report.save_html(str(html_path))
    log.info(f"Drift report saved: {html_path}")

    return report.as_dict(), html_path


def run_drift_tests(reference, current, col_map):
    """
    Run Evidently test suite — pass/fail checks.
    This gives a clear binary signal for alerting.
    """
    suite = TestSuite(tests=[
        # Fail if more than 30% of columns have drift
        TestShareOfDriftedColumns(lt=DRIFT_THRESHOLD),
        # Fail if any KEY_FEATURE has significant drift
        *[TestColumnDrift(column_name=f)
          for f in KEY_FEATURES if f in reference.columns],
    ])

    suite.run(
        reference_data=reference,
        current_data=current,
        column_mapping=col_map,
    )

    result = suite.as_dict()
    all_passed = result["summary"]["all_passed"]
    log.info(f"Test suite: {'ALL PASSED' if all_passed else 'SOME FAILED'}")
    return result, all_passed


def send_retrain_trigger(drift_info):
    """
    Send a message to Service Bus to trigger retraining.
    An Azure Function listens to this queue and calls the Airflow REST API.
    """
    if not SB_CONN_STR:
        log.warning("AZURE_SERVICEBUS_CONNECTION_STRING not set. Skipping trigger.")
        return

    payload = json.dumps({
        "trigger_reason":    "data_drift",
        "drift_share":       drift_info["drift_share"],
        "drifted_columns":   drift_info["drifted_columns"][:10],
        "triggered_at":      datetime.utcnow().isoformat(),
        "dag_id":            "sms_aiop_drift_retrain",
        "priority":          "high" if drift_info["drift_share"] > 0.5 else "normal",
    })

    log.info(f"Sending retraining trigger: {payload[:200]}")

    try:
        with ServiceBusClient.from_connection_string(SB_CONN_STR) as sb_client:
            sender = sb_client.get_queue_sender(queue_name=SB_QUEUE)
            with sender:
                message = ServiceBusMessage(
                    payload,
                    subject="mlops-retrain-trigger",
                    application_properties={"source": "evidently-drift-detector"},
                )
                sender.send_messages(message)
        log.info("Retraining trigger message sent to Service Bus.")
    except Exception as e:
        log.error(f"Failed to send trigger: {e}")


def main():
    log.info("=== Starting Evidently Drift Detection ===")
    log.info(f"Drift threshold: {DRIFT_THRESHOLD:.0%}")

    try:
        # Load data
        reference = load_reference_data()
        current   = load_current_data()

        # Get column mapping
        col_map = get_column_mapping(reference)
        log.info(f"Monitoring {len(col_map.numerical_features or [])} numerical features")

        # Run drift report
        report_dict, html_path = run_drift_report(reference, current, col_map)

        # Extract drift metrics
        dataset_drift = report_dict["metrics"][0]["result"]
        drift_share   = dataset_drift.get("share_of_drifted_columns", 0)
        n_drifted     = dataset_drift.get("number_of_drifted_columns", 0)
        n_total       = dataset_drift.get("number_of_columns", 0)

        # Which features drifted?
        drift_by_col  = dataset_drift.get("drift_by_columns", {})
        drifted_cols  = [
            col for col, info in drift_by_col.items()
            if info.get("drift_detected", False)
        ]

        log.info(f"Drift share: {drift_share:.2%} ({n_drifted}/{n_total} features)")
        if drifted_cols:
            log.info(f"Drifted features (top 10): {drifted_cols[:10]}")

        # Run test suite
        test_result, tests_passed = run_drift_tests(reference, current, col_map)

        # Build summary
        summary = {
            "checked_at":        datetime.utcnow().isoformat(),
            "drift_share":       float(drift_share),
            "n_drifted_columns": int(n_drifted),
            "n_total_columns":   int(n_total),
            "drifted_columns":   drifted_cols,
            "threshold":         DRIFT_THRESHOLD,
            "tests_passed":      tests_passed,
            "retrain_triggered": False,
            "html_report":       str(html_path),
        }

        # Decision: trigger retraining?
        if drift_share > DRIFT_THRESHOLD or not tests_passed:
            log.warning(
                f"DRIFT DETECTED! "
                f"share={drift_share:.2%} > threshold={DRIFT_THRESHOLD:.2%}. "
                f"Triggering retraining."
            )
            drift_info = {
                "drift_share":    drift_share,
                "drifted_columns": drifted_cols,
            }
            send_retrain_trigger(drift_info)
            summary["retrain_triggered"] = True
        else:
            log.info(
                f"No action needed. "
                f"drift_share={drift_share:.2%} < threshold={DRIFT_THRESHOLD:.2%}"
            )

        # Save summary
        summary_path = Path("monitoring/evidently/latest_drift_summary.json")
        with open(summary_path, "w") as f:
            json.dump(summary, f, indent=2)

        log.info(f"Summary saved: {summary_path}")
        log.info("=== Drift Detection Complete ===")

    except Exception as e:
        log.error(f"Drift detection failed: {e}", exc_info=True)
        raise


if __name__ == "__main__":
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass
    main()
