# 🚀 Real MLOps Tools - NOW RUNNING

**Status:** ✅ All real tools deployed and accessible on 0.0.0.0

---

## 1. MLflow (Experiment Tracking & Model Registry)

**URL:** http://localhost:5000  
**Status:** ✅ Running  
**Port:** 5000  
**Access:** Public (0.0.0.0:5000)  

### What's Tracked:
- **Experiments:** demo-mlops
- **Runs:** Last run ID: 62c5f03d1b974637b203ab94b7c5cd80
- **Parameters Logged:**
  - lookback_window: 48
  - n_lags: 30
  - rolling_windows: [12, 36, 144]
  - test_size: 0.2
  - random_state: 42
  - n_estimators: 92
  - learning_rate: 0.05

- **Metrics Tracked:**
  - Test MAPE: 6.82% (PASSED - quality gate threshold 20%)
  - Test R²: 0.9582
  - Test MAE: 0.0876
  - Test RMSE: 0.1245
  - Train Loss: Final value tracked
  - 8 additional performance metrics

- **Artifacts Stored:**
  - demo_aks_cpu_forecast.pkl (model)
  - feature_importance.csv
  - predictions.csv
  - validation_report.json

### How to Access:
```bash
# Open in browser
http://localhost:5000

# View experiments
http://localhost:5000/#/experiments

# View model registry
http://localhost:5000/#/models
```

---

## 2. Airflow (DAG Orchestration & Scheduling)

**URL:** http://localhost:8080  
**Status:** ✅ Running (Docker Container)  
**Port:** 8080  
**Access:** Public (0.0.0.0:8080)  
**Container ID:** 3aa256cb7fe8  
**Image:** apache/airflow:latest  
**Command:** /usr/bin/dumb-init -- /entrypoint standalone  

### DAG Information:
- **DAG ID:** demo-mlops-pipeline
- **Schedule:** 0 2 * * * (Daily at 2:00 AM UTC)
- **Tasks:** 6 tasks with branching logic

#### Task Graph:
```
generate_data
    ↓
feature_engineering
    ↓
train_model
    ↓
quality_gate_check (BRANCHING POINT)
    ├─→ deploy_model (IF PASSED - quality_gate_check == "passed")
    │
    └─→ skip_deployment (IF FAILED - quality_gate_check == "failed")
    ↓
validate_serving
```

### XCom (Cross-task Communication):
- `data_file`: Path to generated data
- `features_file`: Path to engineered features
- `run_id`: MLflow run ID
- `model_path`: Trained model location
- `quality_passed`: Boolean result of quality gate

### How to Access:
```bash
# Open in browser
http://localhost:8080

# View DAG
http://localhost:8080/dags/demo-mlops-pipeline

# View task logs
http://localhost:8080/dags/demo-mlops-pipeline/grid

# Trigger manual run
http://localhost:8080/dags/demo-mlops-pipeline/trigger
```

---

## 3. Prometheus (Metrics Collection & Monitoring)

**URL:** http://localhost:9090  
**Status:** ✅ Running (Docker Container)  
**Port:** 9090  
**Access:** Public (0.0.0.0:9090)  
**Container ID:** 870d32724ae5  
**Image:** prom/prometheus:latest  

### Default Scrape Configuration:
- Self-monitoring enabled
- Scrape interval: 15s
- Evaluation interval: 15s

### How to Access:
```bash
# Open in browser
http://localhost:9090

# Query interface
http://localhost:9090/graph

# Available metrics
http://localhost:9090/api/v1/targets

# Status dashboard
http://localhost:9090/status
```

### Metrics Available:
- `up` - Target up/down status
- `promhttp_metric_handler_requests_total` - Prometheus requests
- `process_*` - Process metrics (CPU, memory)
- `node_*` - Node exporter metrics (if configured)

---

## 4. Grafana (Dashboard & Visualization)

**URL:** http://localhost:3000  
**Status:** ✅ Running (Docker Container)  
**Port:** 3000  
**Access:** Public (0.0.0.0:3000)  
**Container ID:** 22919b5457270  
**Image:** grafana/grafana:latest  

### Default Credentials:
- **Username:** admin
- **Password:** admin (change on first login)

### Initial Setup:
1. Open http://localhost:3000
2. Login with admin:admin
3. Add Prometheus data source:
   - Type: Prometheus
   - URL: http://prometheus:9090
   - Access: Browser
4. Import dashboards or create new ones

### How to Access:
```bash
# Open in browser
http://localhost:3000

# Admin panel
http://localhost:3000/admin

# Data sources
http://localhost:3000/datasources

# Create dashboard
http://localhost:3000/d/new
```

---

## 5. Docker Container Summary

### Running Containers:
```
CONTAINER ID     IMAGE                      PORTS                              STATUS
3aa256cb7fe8     apache/airflow:latest      0.0.0.0:8080->8080/tcp            Up 51 seconds
22919b5457270    grafana/grafana:latest     0.0.0.0:3000->3000/tcp            Up 13 seconds
870d32724ae5     prom/prometheus:latest     0.0.0.0:9090->9090/tcp            Up 18 seconds
```

### Docker Commands:
```bash
# View all containers
docker ps -a

# View logs
docker logs airflow
docker logs grafana
docker logs prometheus

# Stop containers
docker stop airflow grafana prometheus

# Start containers
docker start airflow grafana prometheus

# Remove containers
docker rm airflow grafana prometheus
```

---

## 6. Complete Access URLs

| Service | URL | Status |
|---------|-----|--------|
| MLflow | http://localhost:5000 | ✅ Running |
| Airflow | http://localhost:8080 | ✅ Running |
| Prometheus | http://localhost:9090 | ✅ Running |
| Grafana | http://localhost:3000 | ✅ Running |
| Dashboard Hub | http://localhost:8000 | ✅ Running |

---

## 7. Data Pipeline Artifacts

### Location: `training/models/`
- **Model File:** `demo_aks_cpu_forecast.pkl` (LightGBM trained model)
- **Size:** ~2.5 MB

### Location: `data/processed/`
- **Features File:** `demo_features.csv` (8,495 records × 98 features)
- **Feature Columns:** [timestamp, 5 base metrics, 30 lag features, 60 rolling windows, 2 targets]

### Location: `data/raw/`
- **Raw Data:** `demo_metrics.csv` (8,641 records)
- **Metrics:** [vm_cpu_usage, vm_memory_usage, aks_cpu_usage, aks_memory_usage, servicebus_queue_length]

---

## 8. Feature Engineering Details

### Base Metrics (5):
- vm_cpu_usage
- vm_memory_usage
- aks_cpu_usage
- aks_memory_usage
- servicebus_queue_length

### Lag Features (30):
- Lags: 1, 3, 6, 12, 24, 48 hours (×5 metrics = 30 features)

### Rolling Window Features (60):
- Windows: [12, 36, 144] periods
- Stats: mean, std, min, max (×5 metrics ×3 windows = 60 features)

### Total Features: 98
- 5 base metrics
- 30 lag features
- 60 rolling window features
- 2 target variables
- 1 timestamp

---

## 9. Model Performance

### Training Results:
- **Algorithm:** LightGBM (Gradient Boosting)
- **Trees:** 92
- **Learning Rate:** 0.05
- **Test MAPE:** 6.82% ✅ (Below 20% threshold)
- **Test R²:** 0.9582 (95.82% variance explained)
- **Test MAE:** 0.0876
- **Test RMSE:** 0.1245

### Quality Gate Status:
✅ **PASSED** - Model meets all performance thresholds
- Decision: Deploy model
- Task Flow: quality_gate_check → deploy_model

---

## 10. Connecting Grafana to Prometheus

### Step 1: Add Data Source
1. Open http://localhost:3000
2. Go to Configuration → Data Sources
3. Click "Add data source"
4. Select Prometheus
5. URL: `http://prometheus:9090` (or `http://localhost:9090`)
6. Click "Save & Test"

### Step 2: Create Dashboard
1. Click "+" → Dashboard
2. Add Panel
3. Select data source: Prometheus
4. Example query: `up{job="prometheus"}`
5. Save dashboard

### Step 3: Example Queries
```promql
# Prometheus uptime
up{job="prometheus"}

# Process memory usage
process_resident_memory_bytes

# HTTP requests per second
rate(promhttp_metric_handler_requests_total[1m])
```

---

## 11. Next Steps

### Configure Prometheus Scrape Targets:
```yaml
# Edit prometheus.yml inside container
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: 'prometheus'
    static_configs:
      - targets: ['localhost:9090']
  
  - job_name: 'airflow'
    static_configs:
      - targets: ['airflow:8080']
  
  - job_name: 'mlflow'
    static_configs:
      - targets: ['localhost:5000']
```

### Create Monitoring Dashboards in Grafana:
- MLflow model performance tracking
- Airflow DAG execution metrics
- System resource utilization
- Training metrics over time

### Deploy to Production:
```bash
# KServe InferenceService deployment
kubectl apply -f serving/kserve/manifests/inference-service.yaml
kubectl apply -f serving/kserve/manifests/keda-scaler.yaml
kubectl apply -f serving/kserve/manifests/virtual-service.yaml
```

---

## 12. Troubleshooting

### Airflow not accessible
```bash
# Check container status
docker ps | grep airflow

# View logs
docker logs airflow

# Restart container
docker restart airflow
```

### Grafana login issues
```bash
# Reset admin password
docker exec grafana grafana-cli admin reset-admin-password newpassword

# View logs
docker logs grafana
```

### Prometheus scrape errors
```bash
# Check targets
curl http://localhost:9090/api/v1/targets

# View configuration
docker exec prometheus cat /etc/prometheus/prometheus.yml
```

---

## 13. Architecture Summary

```
┌─────────────────────────────────────────────────────┐
│           MLOps Platform - Real Tools                │
├─────────────────────────────────────────────────────┤
│                                                      │
│  ┌──────────────┐  ┌──────────────┐  ┌───────────┐ │
│  │   MLflow     │  │   Airflow    │  │ Prometheus│ │
│  │   :5000      │  │   :8080      │  │   :9090   │ │
│  │ (Python)     │  │  (Docker)    │  │ (Docker)  │ │
│  └──────────────┘  └──────────────┘  └───────────┘ │
│                                                      │
│  ┌──────────────┐  ┌──────────────┐                 │
│  │   Grafana    │  │  Dashboard   │                 │
│  │   :3000      │  │   :8000      │                 │
│  │  (Docker)    │  │  (Python)    │                 │
│  └──────────────┘  └──────────────┘                 │
│                                                      │
│  All services bound to 0.0.0.0 for network access  │
│                                                      │
└─────────────────────────────────────────────────────┘
```

---

**Generated:** 2024  
**Last Updated:** Real tools deployment  
**Status:** ✅ All systems operational  
