"""
This metrics script ingests and processes time-series metrics for model training and evaluation.
Pull azure monitor metrics for aks , service bus and VMs
Saves the raw CSVs to data/raw/.  DVC tracks these files for versioning and reproducibility.
The script also performs basic preprocessing, such as handling missing values and resampling the time-series

Azure AKS
Azure Service Bus
Azure VM
        ↓
Azure Monitor Metrics API
        ↓
ingest_metrics.py
        ↓
CSV Files
        ↓
DVC Storage (Azure Blob)
        ↓
Training Pipeline
        ↓
Prediction / Monitoring

"""


"""
Stage 1 of the DVC pipeline: ingest_metrics.py

Responsibility: Pull time-series metric data from Azure Monitor REST API
and save it as CSV files in data/raw/.

Why CSVs and not Parquet here?
CSVs are human-readable so you can quickly inspect them in Excel or
less command. The featurize stage converts to Parquet for efficiency.

Why Azure Monitor and not a custom logging solution?
Azure Monitor automatically collects metrics from all Azure resources
(AKS, VMs, Service Bus) with no instrumentation required. It retains
30 days of data at 5-minute granularity for free.

Authentication:
Uses DefaultAzureCredential which tries multiple auth methods in order:
1. Environment variables (AZURE_CLIENT_ID etc.)
2. Workload identity (when running as a pod in AKS)
3. Azure CLI credentials (when running locally after az login)
This means the same code works locally and in the cluster with no changes.
"""

import os
import json
import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import yaml
from azure.identity import DefaultAzureCredential

# Try importing MetricsQueryClient with better error handling
try:
    from azure.monitor.query import MetricsQueryClient, MetricAggregationType
except ImportError as e:
    print(f"ERROR: Failed to import from azure.monitor.query")
    print(f"Details: {e}")
    print(f"\nTrying to diagnose...")
    try:
        import azure.monitor.query as aq
        print(f"Available in azure.monitor.query: {dir(aq)}")
    except Exception as e2:
        print(f"Could not even import azure.monitor.query: {e2}")
    raise

# Configure logging — every ML script should log what it's doing
# This output appears in Airflow task logs and kubectl logs
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)
log = logging.getLogger(__name__)

# ── Load configuration from params.yaml ────────────────────────────────────────
# All parameters come from params.yaml, never hardcoded in scripts.
# This way changing a parameter in params.yaml reruns only affected DVC stages.
with open("params.yaml") as f:
    config = yaml.safe_load(f)

ingest_config   = config["ingest"]
LOOKBACK_DAYS   = ingest_config["lookback_days"]
INTERVAL_MINS   = ingest_config["interval_minutes"]
RESOURCE_FLAGS  = ingest_config["resources"]

# ── Read environment variables ─────────────────────────────────────────────────
# These come from:
# - Local: .env file (loaded manually or via python-dotenv)
# - CI/CD: GitHub Actions secrets
# - AKS pods: Kubernetes secrets mounted as env vars
SUBSCRIPTION_ID = os.environ["AZURE_SUBSCRIPTION_ID"]
RESOURCE_GROUP  = os.environ["AZURE_RESOURCE_GROUP"]
AKS_NAME        = os.environ.get("AKS_CLUSTER_NAME", "")
SB_NAMESPACE    = os.environ.get("AZURE_SERVICEBUS_NAMESPACE", "")

# Build resource IDs — these are the full Azure ARM resource paths
# Format: /subscriptions/{sub}/resourceGroups/{rg}/providers/{namespace}/{type}/{name}
BASE = f"/subscriptions/{SUBSCRIPTION_ID}/resourceGroups/{RESOURCE_GROUP}/providers"

RESOURCES = {}

if RESOURCE_FLAGS.get("aks_node") and AKS_NAME:
    RESOURCES["aks"] = (
        f"{BASE}/Microsoft.ContainerService/managedClusters/{AKS_NAME}"
    )
    log.info(f"Will collect AKS metrics from: {AKS_NAME}")

if RESOURCE_FLAGS.get("servicebus") and SB_NAMESPACE:
    RESOURCES["servicebus"] = (
        f"{BASE}/Microsoft.ServiceBus/namespaces/{SB_NAMESPACE}"
    )
    log.info(f"Will collect Service Bus metrics from: {SB_NAMESPACE}")

if RESOURCE_FLAGS.get("vm_nonprod"):
    RESOURCES["vm_nonprod"] = (
        f"{BASE}/Microsoft.Compute/virtualMachines/SMS-Non-Prod-1"
    )
    log.info("Will collect VM metrics from: SMS-Non-Prod-1")

if RESOURCE_FLAGS.get("vm_jumpbox"):
    RESOURCES["vm_jumpbox"] = (
        f"{BASE}/Microsoft.Compute/virtualMachines/sms-jumpbox"
    )
    log.info("Will collect VM metrics from: sms-jumpbox")

# ── Metric definitions per resource type ───────────────────────────────────────
# These are the exact metric names as Azure Monitor knows them.
# To discover available metrics for a resource:
#   az monitor metrics list-definitions --resource <resource-id> --output table
METRIC_CONFIGS = {
    "aks": [
        "node_cpu_usage_percentage",
        "node_memory_working_set_percentage",
        "node_disk_usage_percentage",
        "kube_pod_status_ready",
        "kube_node_status_allocatable_cpu_cores",
        "kube_node_status_allocatable_memory_bytes",
    ],
    "servicebus": [
        "ActiveMessages",
        "IncomingMessages",
        "OutgoingMessages",
        "DeadletteredMessages",
        "ServerErrors",
        "ThrottledRequests",
        "Size",
    ],
    "vm_nonprod": [
        "Percentage CPU",
        "Available Memory Bytes",
        "Disk Read Bytes",
        "Disk Write Bytes",
        "Network In Total",
        "Network Out Total",
        "OS Disk Queue Depth",
    ],
    "vm_jumpbox": [
        "Percentage CPU",
        "Available Memory Bytes",
        "Network In Total",
        "Network Out Total",
    ],
}

OUTPUT_DIR = Path("data/raw")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def get_azure_credential():
    """
    DefaultAzureCredential tries these in order:
    1. EnvironmentCredential: AZURE_CLIENT_ID + AZURE_CLIENT_SECRET + AZURE_TENANT_ID
    2. WorkloadIdentityCredential: token file at /var/run/secrets/azure/tokens/
    3. ManagedIdentityCredential: Azure VM/App Service managed identity
    4. AzureCliCredential: uses your 'az login' session
    5. AzurePowerShellCredential: uses PowerShell Az module session

    For local dev: option 4 is used (az login must be done)
    For AKS pods: option 2 is used (workload identity annotation on service account)
    """
    log.info("Creating Azure credential via DefaultAzureCredential")
    return DefaultAzureCredential()


def fetch_resource_metrics(client, resource_id, metric_names, start, end):
    """
    Fetch time-series metrics for a single resource.

    Azure Monitor returns metrics in this structure:
    response.metrics[] -> each metric has:
        .name -> "node_cpu_usage_percentage"
        .timeseries[] -> each timeseries has:
            .data[] -> each datapoint has:
                .timestamp, .average, .maximum, .minimum

    We flatten this into a long-format DataFrame:
    timestamp | metric | resource_type | avg | max | min
    """
    rows = []

    try:
        response = client.query_resource(
            resource_uri=resource_id,
            metric_names=metric_names,
            timespan=(start, end),
            # granularity: timedelta(minutes=5) = one datapoint every 5 minutes
            granularity=timedelta(minutes=INTERVAL_MINS),
            aggregations=[
                MetricAggregationType.AVERAGE,
                MetricAggregationType.MAXIMUM,
                MetricAggregationType.MINIMUM,
            ],
        )

        for metric in response.metrics:
            metric_name = metric.name
            for ts in metric.timeseries:
                for dp in ts.data:
                    # Some datapoints have None values — gaps in collection
                    rows.append({
                        "timestamp": dp.timestamp.isoformat(),
                        "metric":    metric_name,
                        "avg":       dp.average,
                        "max":       dp.maximum,
                        "min":       dp.minimum,
                    })

        log.info(
            f"  Fetched {len(rows)} datapoints for "
            f"{len(metric_names)} metrics"
        )

    except Exception as exc:
        log.error(f"  Failed to fetch metrics: {exc}")
        # Re-raise so DVC marks this stage as failed
        # Don't silently continue with empty data
        raise

    return pd.DataFrame(rows)


def validate_dataframe(df, resource_name):
    """
    Basic sanity checks before saving.
    Better to fail here than silently produce bad training data.
    """
    if df.empty:
        raise ValueError(
            f"Empty DataFrame for {resource_name} — "
            f"check resource ID and metric names"
        )

    null_pct = df["avg"].isna().mean()
    if null_pct > 0.30:
        raise ValueError(
            f"Too many null values in {resource_name}: "
            f"{null_pct:.1%} (threshold: 30%)"
        )

    log.info(
        f"  Validation passed: {len(df)} rows, "
        f"{null_pct:.1%} null avg values"
    )


def main():
    credential = get_azure_credential()
    client = MetricsQueryClient(credential)

    # Time window: last N days
    end_time   = datetime.now(timezone.utc)
    start_time = end_time - timedelta(days=LOOKBACK_DAYS)

    log.info(
        f"Ingestion window: {start_time.date()} → {end_time.date()} "
        f"({LOOKBACK_DAYS} days, {INTERVAL_MINS}-min granularity)"
    )

    summary = {
        "ingested_at": end_time.isoformat(),
        "window_start": start_time.isoformat(),
        "window_end": end_time.isoformat(),
        "lookback_days": LOOKBACK_DAYS,
        "resources": {}
    }

    for resource_name, resource_id in RESOURCES.items():
        log.info(f"Fetching metrics for: {resource_name}")
        metric_names = METRIC_CONFIGS.get(resource_name, [])

        if not metric_names:
            log.warning(f"No metrics configured for {resource_name}, skipping")
            continue

        df = fetch_resource_metrics(
            client, resource_id, metric_names, start_time, end_time
        )
        validate_dataframe(df, resource_name)

        # Save to CSV
        out_path = OUTPUT_DIR / f"{resource_name}_metrics.csv"
        df.to_csv(out_path, index=False)

        summary["resources"][resource_name] = {
            "rows":         len(df),
            "metrics":      df["metric"].unique().tolist(),
            "null_pct_avg": float(df["avg"].isna().mean()),
            "path":         str(out_path),
        }
        log.info(f"  Saved {len(df)} rows → {out_path}")

    # Save summary JSON — DVC uses this as a metrics file
    summary_path = OUTPUT_DIR / "ingestion_summary.json"
    with open(summary_path, "w") as f:
        json.dump(summary, f, indent=2)

    log.info("=== Ingestion complete ===")
    log.info(json.dumps(summary["resources"], indent=2))


if __name__ == "__main__":
    # Load .env file when running locally
    # This does nothing in production (no .env file in containers)
    try:
        from dotenv import load_dotenv
        load_dotenv()
        log.info("Loaded .env file")
    except ImportError:
        pass

    main()
