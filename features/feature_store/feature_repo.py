'''
Raw Azure Metrics
        ↓
Feature Engineering Pipeline
        ↓
features.parquet
        ↓
Feast FileSource
        ↓
Feature Views
        ↓
Redis Online Store
        ↓
ML Model Inference
'''

from datetime import timedelta
from feast import (
    Entity, Feature, FeatureView, FileSource,
    FeatureService, ValueType, RequestSource, Field,
)
from feast.types import Float32, Float64, Int32, Int64, String

# ── Entities ───────────────────────────────────────────────────────────────────
# resource_entity = Entity(
#     name="resource_id",
#     join_keys=["resource_id"],
#     description="Azure resource (aks-cluster, vm-name, queue-name)",
# )

resource_entity = Entity(
    name="resource_id",
    join_keys=["resource_id"],
    value_type=ValueType.STRING,
    description="Azure resource (aks-cluster, vm-name, queue-name)",
)

# ── File sources (backed by your DVC-managed Parquet) ─────────────────────────
aks_source = FileSource(
    name="aks_features_source",
    path="../../data/processed/features.parquet",
    timestamp_field="timestamp",
)

# ── Feature views ──────────────────────────────────────────────────────────────
aks_realtime_fv = FeatureView(
    name="aks_realtime_features",
    entities=[resource_entity],
    ttl=timedelta(hours=6),
    schema=[
        Field(name="node_cpu_usage_percentage",         dtype=Float32),
        Field(name="node_memory_working_set_percentage", dtype=Float32),
        Field(name="node_cpu_usage_percentage__lag1",    dtype=Float32),
        Field(name="node_cpu_usage_percentage__lag3",    dtype=Float32),
        Field(name="node_cpu_usage_percentage__lag6",    dtype=Float32),
        Field(name="node_cpu_usage_percentage__lag12",   dtype=Float32),
        Field(name="node_cpu_usage_percentage__lag24",   dtype=Float32),
        Field(name="node_cpu_usage_percentage__roll12_mean", dtype=Float32),
        Field(name="node_cpu_usage_percentage__roll36_mean", dtype=Float32),
        Field(name="node_cpu_usage_percentage__diff1",   dtype=Float32),
        Field(name="hour_sin",         dtype=Float32),
        Field(name="hour_cos",         dtype=Float32),
        Field(name="dow_sin",          dtype=Float32),
        Field(name="dow_cos",          dtype=Float32),
        Field(name="is_weekend",       dtype=Int32),
        Field(name="is_business_hours",dtype=Int32),
    ],
    online=True,
    source=aks_source,
)

queue_fv = FeatureView(
    name="servicebus_queue_features",
    entities=[resource_entity],
    ttl=timedelta(hours=2),
    schema=[
        Field(name="ActiveMessages",               dtype=Float32),
        Field(name="IncomingMessages",             dtype=Float32),
        Field(name="OutgoingMessages",             dtype=Float32),
        Field(name="DeadletteredMessages",         dtype=Float32),
        Field(name="ActiveMessages__lag1",         dtype=Float32),
        Field(name="ActiveMessages__lag6",         dtype=Float32),
        Field(name="ActiveMessages__roll12_mean",  dtype=Float32),
        Field(name="ActiveMessages__roll36_mean",  dtype=Float32),
        Field(name="ActiveMessages__diff1",        dtype=Float32),
    ],
    online=True,
    source=aks_source,
)

# ── Feature service (groups features for serving) ─────────────────────────────
cpu_prediction_service = FeatureService(
    name="cpu_prediction_feature_service",
    features=[aks_realtime_fv],
    description="All features needed for the AKS CPU forecast model",
)

queue_prediction_service = FeatureService(
    name="queue_prediction_feature_service",
    features=[queue_fv],
    description="All features needed for queue depth forecasting",
)
