cat > data/scripts/ingest_metrics.py << 'PYEOF'
"""
Stage 1: Pull Azure Monitor metrics for AKS, Service Bus, and VMs.
Saves raw CSVs to data/raw/. DVC tracks these files.
"""
import os
import json
import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import yaml
from azure.identity import DefaultAzureCredential, ClientSecretCredential
from azure.monitor.query import MetricsQueryClient, MetricAggregationType

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)

# ── Load config ────────────────────────────────────────────────────────────────
with open("params.yaml") as f:
    params = yaml.safe_load(f)["ingest"]

SUBSCRIPTION_ID = os.environ["AZURE_SUBSCRIPTION_ID"]
RESOURCE_GROUP  = os.environ["AZURE_RESOURCE_GROUP"]
LOOKBACK_DAYS   = params["lookback_days"]
INTERVAL_MINS   = params["interval_minutes"]
OUTPUT_DIR      = Path("data/raw")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# ── Resource IDs — update with your actual resource names ─────────────────────
AKS_NAME = os.environ.get("AKS_CLUSTER_NAME", "")
SB_NAMESPACE = os.environ.get("AZURE_SERVICEBUS_NAMESPACE", "")
VM_NAME = "SMS-Non-Prod-1"

BASE = f"/subscriptions/{SUBSCRIPTION_ID}/resourceGroups/{RESOURCE_GROUP}/providers"

RESOURCES = {}
if params.get("aks_node") and AKS_NAME:
    RESOURCES["aks"] = f"{BASE}/Microsoft.ContainerService/managedClusters/{AKS_NAME}"
if params.get("servicebus") and SB_NAMESPACE:
    RESOURCES["servicebus"] = f"{BASE}/Microsoft.ServiceBus/namespaces/{SB_NAMESPACE}"
if params.get("vm_nonprod"):
    RESOURCES["vm_nonprod"] = f"{BASE}/Microsoft.Compute/virtualMachines/{VM_NAME}"

# Metrics to collect per resource type
METRIC_CONFIGS = {
    "aks": [
        "node_cpu_usage_percentage",
        "node_memory_working_set_percentage",
        "node_disk_usage_percentage",
        "kube_pod_ready",
    ],
    "servicebus": [
        "ActiveMessages",
        "IncomingMessages",
        "OutgoingMessages",
        "DeadletteredMessages",
        "ServerErrors",
    ],
    "vm_nonprod": [
        "Percentage CPU",
        "Available Memory Bytes",
        "Disk Read Bytes/sec",
        "Disk Write Bytes/sec",
        "Network In Total",
        "Network Out Total",
    ],
}

def get_credential():
    """Use workload identity in cluster, DefaultAzureCredential locally."""
    return DefaultAzureCredential()

def fetch_metrics(client, resource_id, metrics, start, end, granularity_mins=5):
    """Fetch metric time series and return a long-format DataFrame."""
    rows = []
    try:
        response = client.query_resource(
            resource_uri=resource_id,
            metric_names=metrics,
            timespan=(start, end),
            granularity=timedelta(minutes=granularity_mins),
            aggregations=[
                MetricAggregationType.AVERAGE,
                MetricAggregationType.MAXIMUM,
                MetricAggregationType.MINIMUM,
            ],
        )
        for metric in response.metrics:
            for ts in metric.timeseries:
                for dp in ts.data:
                    rows.append({
                        "timestamp": dp.timestamp.isoformat(),
                        "metric":    metric.name,
                        "avg":       dp.average,
                        "max":       dp.maximum,
                        "min":       dp.minimum,
                    })
    except Exception as e:
        log.error(f"Failed to fetch {metrics} from {resource_id}: {e}")
        raise
    return pd.DataFrame(rows)

def main():
    credential = get_credential()
    client = MetricsQueryClient(credential)

    end   = datetime.now(timezone.utc)
    start = end - timedelta(days=LOOKBACK_DAYS)
    log.info(f"Fetching metrics from {start.date()} to {end.date()}")

    summary = {}
    for name, resource_id in RESOURCES.items():
        log.info(f"Fetching: {name}")
        metrics = METRIC_CONFIGS.get(name, [])
        if not metrics:
            log.warning(f"No metrics configured for {name}, skipping")
            continue

        df = fetch_metrics(client, resource_id, metrics, start, end, INTERVAL_MINS)
        out_path = OUTPUT_DIR / f"{name}_metrics.csv"
        df.to_csv(out_path, index=False)
        summary[name] = {"rows": len(df), "path": str(out_path)}
        log.info(f"  Saved {len(df)} rows → {out_path}")

    # Write ingestion summary (used by DVC metrics)
    summary_path = OUTPUT_DIR / "ingestion_summary.json"
    with open(summary_path, "w") as f:
        json.dump({
            "ingested_at": end.isoformat(),
            "lookback_days": LOOKBACK_DAYS,
            "resources": summary,
        }, f, indent=2)
    log.info(f"Ingestion complete. Summary: {summary_path}")

if __name__ == "__main__":
    main()
PYEOF