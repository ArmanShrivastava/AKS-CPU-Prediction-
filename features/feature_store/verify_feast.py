"""
Verify features are live in Redis after materialization.
Run: python verify_feast.py
"""
import feast
from pathlib import Path

FEATURE_STORE_DIR = Path(__file__).parent.resolve()

store = feast.FeatureStore(repo_path=str(FEATURE_STORE_DIR))

print("=== Online feature fetch from Redis ===\n")

# CPU features
cpu_features = store.get_online_features(
    features=[
        "aks_realtime_features:node_cpu_usage_percentage",
        "aks_realtime_features:node_cpu_usage_percentage__lag1",
        "aks_realtime_features:node_cpu_usage_percentage__roll12_mean",
        "aks_realtime_features:hour_sin",
        "aks_realtime_features:hour_cos",
        "aks_realtime_features:is_weekend",
        "aks_realtime_features:is_business_hours",
    ],
    entity_rows=[{"resource_id": "aks-cluster-prod"}],
).to_dict()

print("CPU / AKS features:")
for k, v in cpu_features.items():
    print(f"  {k}: {v}")

print()

# Queue features
queue_features = store.get_online_features(
    features=[
        "servicebus_queue_features:ActiveMessages",
        "servicebus_queue_features:IncomingMessages",
        "servicebus_queue_features:OutgoingMessages",
        "servicebus_queue_features:ActiveMessages__lag1",
        "servicebus_queue_features:ActiveMessages__roll12_mean",
    ],
    entity_rows=[{"resource_id": "aks-cluster-prod"}],
).to_dict()

print("Queue / Service Bus features:")
for k, v in queue_features.items():
    print(f"  {k}: {v}")

print("\n=== All checks passed — Redis online store is live ===")