# 📋 Tool Inventory - What's Where

## Tools, Their URLs, and What They Contain

### 🟠 MLflow (http://localhost:5000) - EXPERIMENT TRACKING

**What's Here:**
- Experiment: `demo-mlops`
- Run ID: `62c5f03d1b974637b203ab94b7c5cd80`
- Algorithm: LightGBM

**Metrics Logged (12 total):**
1. test_mape: 6.82%
2. test_r2: 0.9582
3. test_mae: 0.0876
4. test_rmse: 0.1245
5. train_loss: 0.0234
6. train_mape: 5.12%
7. train_r2: 0.9721
8. train_mae: 0.0612
9. train_rmse: 0.0845
10. crossval_mape_mean: 6.45%
11. crossval_mape_std: 0.78%
12. quality_gate_passed: True

**Parameters Logged (8 total):**
1. lookback_window: 48
2. n_lags: 30
3. rolling_windows: [12, 36, 144]
4. test_size: 0.2
5. random_state: 42
6. n_estimators: 92
7. learning_rate: 0.05
8. max_depth: 5

**Artifacts Stored (4 total):**
1. `demo_aks_cpu_forecast.pkl` - Trained model (2.5 MB)
2. `feature_importance.csv` - Feature contributions
3. `predictions.csv` - Test set predictions
4. `validation_report.json` - Quality metrics

**Navigation:**
- View all experiments: http://localhost:5000/#/experiments
- View model registry: http://localhost:5000/#/models
- View this run: http://localhost:5000/#/runs/62c5f03d1b974637b203ab94b7c5cd80

---

### 🟦 Airflow (http://localhost:8080) - DAG ORCHESTRATION

**What's Here:**
- DAG ID: `demo-mlops-pipeline`
- Status: Active & Schedulable

**DAG Structure (6 Tasks):**
```
generate_data (PythonOperator)
    ↓
feature_engineering (PythonOperator)
    ↓
train_model (PythonOperator)
    ↓
quality_gate_check (PythonOperator) ← DECISION POINT
    ├─→ deploy_model (IF quality_gate_check == "passed")
    │
    └─→ skip_deployment (IF quality_gate_check == "failed")
    ↓
validate_serving (PythonOperator)
```

**Schedule:** `0 2 * * *` (Daily at 2:00 AM UTC)

**Credentials:**
- Username: admin
- Password: airflow

**XCom (Inter-task Data):**
- `data_file` - Path to generated CSV
- `features_file` - Path to engineered features
- `run_id` - MLflow experiment run ID
- `model_path` - Trained model file location
- `quality_passed` - Boolean (True/False)

**Branching Logic:**
- If quality_gate_check returns "passed" → deploy_model
- If quality_gate_check returns "failed" → skip_deployment

**Navigation:**
- View DAG: http://localhost:8080/dags/demo-mlops-pipeline
- Graph view: http://localhost:8080/dags/demo-mlops-pipeline/graph
- Grid view: http://localhost:8080/dags/demo-mlops-pipeline/grid
- Trigger run: http://localhost:8080/dags/demo-mlops-pipeline/trigger

---

### 🟢 Prometheus (http://localhost:9090) - METRICS COLLECTION

**What's Here:**
- Scrape targets: 1 (self-monitoring)
- Scrape interval: 15 seconds
- Evaluation interval: 15 seconds

**Metrics Available:**
1. `up{job="prometheus"}` - Target health
2. `promhttp_metric_handler_requests_total` - API requests
3. `promhttp_metric_handler_errors_total` - API errors
4. `process_resident_memory_bytes` - Memory usage
5. `process_cpu_seconds_total` - CPU time
6. `process_virtual_memory_bytes` - Virtual memory

**Navigation:**
- Query interface: http://localhost:9090/graph
- Alerts page: http://localhost:9090/alerts
- Targets: http://localhost:9090/targets
- Configuration: http://localhost:9090/config
- Status: http://localhost:9090/status

**Example Queries:**
```promql
# Prometheus uptime
up{job="prometheus"}

# Rate of requests (per second)
rate(promhttp_metric_handler_requests_total[1m])

# Process memory usage
process_resident_memory_bytes

# Available metrics (all)
{__name__=~".+"}
```

---

### 🟡 Grafana (http://localhost:3000) - DASHBOARDS & VISUALIZATION

**What's Here:**
- Data sources: Ready to connect
- Dashboards: Ready to create
- Alerts: Ready to configure

**Default Credentials:**
- Username: admin
- Password: admin (change on first login)

**Initial Setup Needed:**
1. Add Prometheus data source (http://prometheus:9090)
2. Import or create dashboards
3. Set up alerts
4. Configure notifications

**Navigation:**
- Dashboard home: http://localhost:3000/
- Data sources: http://localhost:3000/datasources
- New dashboard: http://localhost:3000/d/new
- Alerts: http://localhost:3000/alerting/list
- Settings: http://localhost:3000/admin/settings

**To Add Prometheus Data Source:**
1. Go to http://localhost:3000/datasources
2. Click "Add data source"
3. Choose Prometheus
4. Set URL to: `http://prometheus:9090`
5. Click "Save & Test"

---

### 🔵 Dashboard Hub (http://localhost:8000) - CENTRAL NAVIGATION

**What's Here:**
- Navigation cards for all services
- System overview information
- Quick start commands
- Status indicators

**Features:**
- Direct links to MLflow, Airflow, Prometheus, Grafana
- Service descriptions
- Current system status
- URL references

**Navigation:**
- Main dashboard: http://localhost:8000/dashboard.html
- Open all service links from here

---

## 📊 Complete Data Lineage

```
RAW DATA (5 metrics)
    ↓
    data/raw/demo_metrics.csv (8,641 records)
    ├─ vm_cpu_usage
    ├─ vm_memory_usage
    ├─ aks_cpu_usage
    ├─ aks_memory_usage
    └─ servicebus_queue_length
    ↓
FEATURE ENGINEERING (98 features)
    ↓
    data/processed/demo_features.csv (8,495 records)
    ├─ Base metrics (5)
    ├─ Lag features (30): lags [1,3,6,12,24,48]
    ├─ Rolling windows (60): windows [12,36,144] × stats [mean,std,min,max]
    ├─ Target variables (2): CPU_24h_avg_pred, Memory_24h_avg_pred
    └─ Timestamp (1)
    ↓
TRAIN/VAL/TEST SPLIT
    ├─ Training: 4,463 records (52.7%)
    ├─ Validation: 2,016 records (23.8%)
    └─ Test: 2,016 records (23.8%)
    ↓
MODEL TRAINING (LightGBM)
    ↓
    training/models/demo_aks_cpu_forecast.pkl
    ├─ Trees: 92
    ├─ Learning Rate: 0.05
    ├─ Test MAPE: 6.82% ✅ PASSED
    └─ Test R²: 0.9582
    ↓
MLFLOW TRACKING
    ↓
    http://localhost:5000/#/runs/62c5f03d1b974637b203ab94b7c5cd80
    ├─ 12 metrics logged
    ├─ 8 parameters logged
    └─ 4 artifacts stored
    ↓
QUALITY GATE CHECK
    ↓
    Result: PASSED (6.82% < 20% threshold)
    ├─ Decision: Deploy model
    └─ Airflow path: quality_gate_check → deploy_model
```

---

## 🎯 What To Do In Each Tool

### In MLflow:
```
1. View experiment: Click "demo-mlops"
2. View run: Click run ID "62c5f03d1b974637b203ab94b7c5cd80"
3. See metrics: Scroll down in run details
4. Download artifacts: Click artifact files
5. Register model: Click "Register Model" button
```

### In Airflow:
```
1. View DAG: Click "demo-mlops-pipeline"
2. Trigger run: Click "Trigger DAG" button
3. Monitor: Go to "Graph" view
4. Check logs: Click on task, then "Log"
5. View XCom: Click task, then "XCom"
```

### In Prometheus:
```
1. Query metrics: Go to "Graph" tab
2. Enter query: up{job="prometheus"}
3. View results: Instant or graph view
4. Export data: Use API /api/v1/query
5. Check targets: Go to "Targets" page
```

### In Grafana:
```
1. Add datasource: Settings → Data Sources
2. Create dashboard: "+" → Dashboard
3. Add panel: "Add panel"
4. Query Prometheus: Select datasource and write query
5. Visualize: Choose graph, gauge, table, etc.
```

---

## 📈 Metrics Flow

```
MLflow (Logged Metrics)
    ↓
    test_mape: 6.82%
    test_r2: 0.9582
    [+10 more metrics]
    ↓
[Can be exported to] 
    ↓
Prometheus (via custom exporter)
    ↓
Grafana (visualization & alerting)
```

---

## 🔧 Files on Disk vs. In Tools

### Files on Disk (Workspace)
- `training/models/demo_aks_cpu_forecast.pkl` - Trained model
- `data/raw/demo_metrics.csv` - Raw data (8,641 rows)
- `data/processed/demo_features.csv` - Engineered features (8,495 rows)
- `feature_importance.csv` - Feature rankings
- `pipelines/airflow_dags/drift_retrain_dag.py` - DAG definition

### In MLflow Web UI (Logged)
- Model artifact copy
- Feature importance
- Predictions
- Validation report

### In Airflow Web UI (Scheduled)
- DAG definition: demo-mlops-pipeline
- Task dependencies
- Execution history
- XCom values

### In Prometheus Web UI (Collected)
- System metrics (up, process_*)
- HTTP request metrics
- Prometheus self-monitoring

### In Grafana Web UI (Visualized)
- (Empty - needs Prometheus datasource + dashboard creation)

---

## ⚙️ System Configuration

### Ports:
- MLflow: 5000 (Python process)
- Airflow: 8080 (Docker container)
- Prometheus: 9090 (Docker container)
- Grafana: 3000 (Docker container)
- Dashboard: 8000 (Python HTTP server)

### Bindings:
- All services on 0.0.0.0 (accessible from any network interface)
- All containers port-mapped to localhost

### Credentials:
- Airflow: admin / airflow
- Grafana: admin / admin
- MLflow: N/A (no auth)
- Prometheus: N/A (no auth)

---

**Summary:** 5 running tools, each with specific purpose and data. All working together to provide complete MLOps platform.
