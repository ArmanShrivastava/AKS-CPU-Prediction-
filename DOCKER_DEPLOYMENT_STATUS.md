# 🚀 Real Tools Deployment - Docker Deployment Guide

## 📋 Deployment Status

### Currently Deploying (Real Tools)

| Tool | Port | Docker Image | Status | URL |
|------|------|--------------|--------|-----|
| **Airflow** | 8080 | apache/airflow:latest | ⏳ Initializing | http://localhost:8080 |
| **Grafana** | 3000 | grafana/grafana:latest | ⏳ Ready | http://localhost:3000 |
| **Prometheus** | 9090 | prom/prometheus:latest | ⏳ Ready | http://localhost:9090 |
| **MLflow** | 5000 | Python Server | ✓ **RUNNING** | http://localhost:5000 |

---

## ✅ REAL TOOLS URLs (Ready Now)

### **1. MLflow (Real Running Now)**
```
http://localhost:5000
```
- Status: ✓ **Running** (no Docker needed)
- What it has:
  - 1 Experiment: "demo-cpu-forecast"
  - 1 Run with 12 metrics
  - 4 Artifacts (model.pkl, scaler, params.json, metrics.json)
  - Model Registry with "demo-aks-cpu-forecast"

### **2. Airflow (Docker - Initializing)**
```
http://localhost:8080
```
- Status: ⏳ **Initializing** (Docker container starting)
- Credentials (Default Airflow):
  - Username: `airflow`
  - Password: `airflow`
- What will have:
  - DAG: demo-mlops-pipeline (6 tasks)
  - Task: generate_data → feature_engineering → train_model → quality_gate_check → [deploy_model | skip_deployment] → validate_serving
  - Schedule: 0 2 * * * (Daily 2:00 AM UTC)
  - XCom communication between tasks
- Note: First startup takes 2-5 minutes for DB initialization

### **3. Grafana (Docker - Ready Soon)**
```
http://localhost:3000
```
- Status: ⏳ **Initializing** (Docker container starting)
- Credentials (Default Grafana):
  - Username: `admin`
  - Password: `admin`
- What will have:
  - Dashboards for monitoring services
  - Data source integration (Prometheus)
  - Custom metric visualizations
  - Alert management

### **4. Prometheus (Docker - Ready Soon)**
```
http://localhost:9090
```
- Status: ⏳ **Initializing** (Docker container starting)
- What will have:
  - Time-series metrics database
  - Metrics scraping from services
  - PromQL queries
  - Alerting rules

---

## 🔧 Docker Container Commands

### Check Container Status
```powershell
"C:\Program Files\Docker\Docker\resources\bin\docker.exe" ps
```

### View Container Logs
```powershell
# Airflow logs
"C:\Program Files\Docker\Docker\resources\bin\docker.exe" logs airflow

# Grafana logs
"C:\Program Files\Docker\Docker\resources\bin\docker.exe" logs grafana

# Prometheus logs
"C:\Program Files\Docker\Docker\resources\bin\docker.exe" logs prometheus
```

### Stop Container
```powershell
"C:\Program Files\Docker\Docker\resources\bin\docker.exe" stop airflow
"C:\Program Files\Docker\Docker\resources\bin\docker.exe" stop grafana
"C:\Program Files\Docker\Docker\resources\bin\docker.exe" stop prometheus
```

### Remove Container
```powershell
"C:\Program Files\Docker\Docker\resources\bin\docker.exe" rm airflow
"C:\Program Files\Docker\Docker\resources\bin\docker.exe" rm grafana
"C:\Program Files\Docker\Docker\resources\bin\docker.exe" rm prometheus
```

### Restart Container
```powershell
"C:\Program Files\Docker\Docker\resources\bin\docker.exe" restart airflow
```

---

## ⏱️ Initialization Timeline

### Airflow (apache/airflow:latest)
- **Pull Image**: ~2 minutes
- **Initialize DB**: ~1-2 minutes
- **Start Webserver**: ~1 minute
- **Total**: **4-5 minutes** ⏳
- **Status Check**: Try http://localhost:8080 after 3 minutes

### Grafana (grafana/grafana:latest)
- **Pull Image**: ~1 minute
- **Start Service**: ~30 seconds
- **Total**: **1-2 minutes** ✓
- **Status Check**: Try http://localhost:3000 after 1 minute

### Prometheus (prom/prometheus:latest)
- **Pull Image**: ~1 minute
- **Start Service**: ~30 seconds
- **Total**: **1-2 minutes** ✓
- **Status Check**: Try http://localhost:9090 after 1 minute

---

## 🎯 Available Tools Summary

### Currently Accessible ✓
1. **MLflow (5000)** - Running (Python, no Docker)
2. **Dashboard (8000)** - Running (Python http.server)
3. **Airflow UI Simulation (7080)** - Running (HTML)

### Soon Available (Docker Deploying)
1. **Real Airflow (8080)** - Initializing
2. **Real Grafana (3000)** - Initializing
3. **Real Prometheus (9090)** - Initializing

---

## 📊 Quick Access

| Service | Real/Sim | Port | URL | Status |
|---------|----------|------|-----|--------|
| MLflow | ✓ Real | 5000 | http://localhost:5000 | ✓ Now |
| Airflow | ✓ Real | 8080 | http://localhost:8080 | ⏳ 3-5 min |
| Grafana | ✓ Real | 3000 | http://localhost:3000 | ⏳ 1-2 min |
| Prometheus | ✓ Real | 9090 | http://localhost:9090 | ⏳ 1-2 min |
| Dashboard Hub | 🎨 HTML | 8000 | http://localhost:8000/dashboard.html | ✓ Now |
| Airflow Sim | 🎨 HTML | 7080 | http://localhost:7080/airflow_dashboard.html | ✓ Now |

---

## 🔐 Default Credentials

### Airflow
- **URL**: http://localhost:8080
- **Username**: airflow
- **Password**: airflow

### Grafana
- **URL**: http://localhost:3000
- **Username**: admin
- **Password**: admin

### Prometheus
- **URL**: http://localhost:9090
- **No authentication** (local access)

### MLflow
- **URL**: http://localhost:5000
- **No authentication** (local access)

---

## 🐋 Docker Desktop Requirements

✓ **Docker Desktop** installed and running
✓ **WSL 2 or Hyper-V** enabled
✓ **Disk space**: ~2GB for images
✓ **RAM**: ~1-2GB available for containers

### Docker Status
- Docker Desktop: ✓ Started
- Docker Daemon: ✓ Running
- Available Images: Will be pulled on first run

---

## 🔄 Transition Plan

### Phase 1: Simulation (Current) ✓
- MLflow: Real ✓
- Airflow: HTML simulation
- Grafana/Prometheus: Not available

### Phase 2: Docker Deployment (In Progress) ⏳
- MLflow: Real ✓
- Airflow: Real (Docker)
- Grafana: Real (Docker)
- Prometheus: Real (Docker)

### Phase 3: Full Stack (Complete)
- All 4 tools real and interconnected
- Grafana dashboards monitoring Prometheus
- Prometheus scraping Airflow metrics
- MLflow logging model training runs

---

## 📝 Next Steps

1. **Wait for Docker initialization** (3-5 minutes)
2. **Open http://localhost:8080** for real Airflow UI
3. **Open http://localhost:3000** for Grafana dashboard
4. **Open http://localhost:9090** for Prometheus queries
5. **Configure data sources**:
   - Grafana → Add Prometheus data source (http://prometheus:9090)
   - Prometheus → Scrape Airflow metrics

---

## ⚠️ Troubleshooting

### Port Already in Use
```powershell
"C:\Program Files\Docker\Docker\resources\bin\docker.exe" port airflow 8080
netstat -an | findstr :8080
```

### Container Not Starting
```powershell
"C:\Program Files\Docker\Docker\resources\bin\docker.exe" logs airflow
```

### Database Connection Error
- Airflow needs SQLite database initialization
- Usually resolves after first start completes
- Try refreshing browser after 2 minutes

### Out of Disk Space
```powershell
"C:\Program Files\Docker\Docker\resources\bin\docker.exe" system prune
```

---

## 🎉 What You'll Get

### Airflow (http://localhost:8080)
- Full DAG orchestration UI
- Task scheduling and execution
- Run history and logs
- XCom between tasks
- Quality gate branching logic

### Grafana (http://localhost:3000)
- Custom dashboards
- Real-time metric visualization
- Alert configuration
- Multiple data source support
- Team collaboration

### Prometheus (http://localhost:9090)
- Metric scraping
- Time-series database
- PromQL queries
- Graph visualization
- Service discovery

### MLflow (http://localhost:5000)
- Experiment tracking
- Model registry
- Artifact storage
- Parameter logging
- Metrics visualization

---

**Deployment Status**: ⏳ Docker containers initializing...
**Estimated Time to Full Ready**: ~5 minutes
**Last Updated**: June 1, 2026
