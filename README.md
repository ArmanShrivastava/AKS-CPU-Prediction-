# Introduction 
TODO: This Repository contains the POC of the AKS cluster + queues + VMs generate telemetry every second. We are building an ML system that ingests that telemetry, predicts failures and resource exhaustion, serves predictions via an API, monitors itself for drift, and retrains automatically -- all orchestrated end-to-end..

# End-to-End Azure DevOps MLOps Platform

This repository contains an enterprise-grade **MLOps + DevOps platform** built on Azure using:

* Azure Kubernetes Service (AKS)
* Azure DevOps CI/CD
* Kubeflow Pipelines
* Airflow
* MLflow
* Feast
* KServe
* BentoML
* Terraform
* Helm
* Prometheus & Grafana
* Evidently AI
* DVC + Azure Blob Storage

The platform supports:

* Automated ML training pipelines
* Feature engineering pipelines
* Model versioning & registry
* Canary deployments
* Drift monitoring
* Auto-retraining workflows
* End-to-end CI/CD automation
* Infrastructure as Code (IaC)

---
Five prediction targets — each teaches you something different:

Target 1 — AKS pod CPU saturation (15-min ahead): time-series forecasting. Uses LightGBM with lag features. This is the primary model.
Target 2 — Service Bus queue depth (30-min ahead): the easiest win. Queue behavior is highly predictable. Great for first deployment.
Target 3 — VM memory exhaustion (1-hr ahead): binary classification — will this VM hit 90% memory in the next hour? Teaches you a different model type.
Target 4 — Request error rate spike (5-min ahead): anomaly detection using isolation forest. Teaches unsupervised learning path.
Target 5 — Scale-out recommendation (real-time): reinforcement of predictions #1 and #2 combined into an actionable recommendation: "scale to N replicas now."


# Architecture Flow
```text
┌──────────────────────────────────────────────────────────────────────────────┐
│                     END-TO-END AZURE MLOPS ARCHITECTURE                     │
└──────────────────────────────────────────────────────────────────────────────┘


L0 ───────────────────── Infrastructure & Platform Signals ────────────────────

   [AKS Pods]        [Azure Service Bus]      [Azure VMs]
   CPU/Mem/Replicas  Queue Depth/DLQ          CPU/Disk/Network

            [Application Telemetry]
             Latency / Error Rate

                  [Azure Key Vault]
                   Secrets Storage


                                │
                                ▼


L1 ─────────────────────── Data Validation Layer ──────────────────────────────

   ┌───────────────────────┐
   │ DVC + Azure Blob      │
   │ Dataset Versioning    │
   │ Pipeline Reproducible │
   └───────────────────────┘

   ┌───────────────────────┐
   │ Great Expectations    │
   │ Schema Validation     │
   │ Drift Validation      │
   └───────────────────────┘

   ┌───────────────────────┐
   │ DVC Pipeline Stages   │
   │ Ingest → Validate     │
   │ → Transform → Feature │
   └───────────────────────┘


                                │
                                ▼


L2 ───────────────── Feature Engineering & Dataset Layer ──────────────────────

   ┌───────────────────────┐
   │ Feature Engineering   │
   │ Lag Features          │
   │ Rolling Average       │
   │ Time Features         │
   └───────────────────────┘

   ┌───────────────────────┐
   │ Feast Feature Store   │
   │ Redis Online Store    │
   │ Blob Offline Store    │
   └───────────────────────┘

   ┌───────────────────────┐
   │ Training Dataset      │
   │ Point-in-Time Join    │
   └───────────────────────┘


                                │
                                ▼


L3 ───────────────────── Training Orchestration Layer ─────────────────────────

   ┌───────────────────────┐
   │ Airflow DAG on AKS    │
   │ KubernetesPodOperator │
   └───────────────────────┘

   ┌───────────────────────┐
   │ Kubeflow Pipeline     │
   │ Airflow Triggers KFP  │
   └───────────────────────┘

   ┌───────────────────────┐
   │ Model Validation Gate │
   │ Accuracy / MAPE / RMSE│
   └───────────────────────┘


                                │
                                ▼


L4 ───────────────────── ML Tracking & Registry ───────────────────────────────

   ┌───────────────────────┐
   │ MLflow Tracking       │
   │ PostgreSQL Metadata   │
   │ Blob Artifact Store   │
   └───────────────────────┘

   ┌───────────────────────┐
   │ MLflow Registry       │
   │ Staging → Production  │
   └───────────────────────┘

   ┌───────────────────────┐
   │ Registry Webhook      │
   │ Triggers Deployment   │
   └───────────────────────┘


                                │
                                ▼


L5 ─────────────────────── Inference & Serving Layer ──────────────────────────

   ┌───────────────────────┐
   │ KServe Inference      │
   │ Canary Deployment     │
   │ 10% → 90% Traffic     │
   └───────────────────────┘

   ┌───────────────────────┐
   │ BentoML API           │
   │ REST + Batch Endpoint │
   └───────────────────────┘

   ┌───────────────────────┐
   │ KEDA Autoscaler       │
   │ Prediction Scaling    │
   └───────────────────────┘


                                │
                                ▼


L6 ───────────────────── Monitoring & Drift Detection ─────────────────────────

   ┌───────────────────────┐
   │ Evidently AI          │
   │ Prediction Drift      │
   │ Feature Drift         │
   └───────────────────────┘

   ┌───────────────────────┐
   │ Prometheus + Grafana  │
   │ Latency / Metrics     │
   │ Confidence Monitoring │
   └───────────────────────┘

   ┌───────────────────────┐
   │ Drift Alert Engine    │
   │ Retraining Trigger    │
   └───────────────────────┘


                                │
                                ▼


L7 ───────────────────── Azure DevOps & IaC Layer ─────────────────────────────

   ┌───────────────────────┐
   │ GitHub Actions + CML  │
   │ PR Validation         │
   │ Metrics & Linting     │
   └───────────────────────┘

   ┌───────────────────────┐
   │ Azure DevOps CI/CD    │
   │ Build → Train         │
   │ Deploy → Promote      │
   └───────────────────────┘

   ┌───────────────────────┐
   │ Terraform + Helm      │
   │ Full Platform IaC     │
   └───────────────────────┘



──────────────────────────── FEEDBACK LOOP ────────────────────────────────────

        Drift Detection
                │
                ▼
      Retraining DAG Trigger
                │
                ▼
        New Model Training
                │
                ▼
      Validation & Promotion
```

---

# Platform Workflow

## 1. Infrastructure Provisioning

Terraform provisions:

* AKS clusters
* Azure Blob Storage
* Azure Key Vault
* Azure Service Bus
* Azure Database for PostgreSQL
* Virtual Networks & Subnets
* Monitoring stack
* DNS & ingress

Helm deploys:

* Airflow
* Kubeflow
* MLflow
* KServe
* Prometheus
* Grafana
* Evidently AI

---

# 2. DataOps Layer

The platform uses:

* **DVC** for dataset versioning
* **Azure Blob Storage** as remote storage
* **Great Expectations** for:

  * schema validation
  * null checks
  * drift checks
  * statistical validation

---

# 3. Feature Engineering

Features are generated using:

* rolling averages
* lag features
* datetime extraction
* aggregations

Feast stores:

* Offline features in Blob Storage
* Online features in Redis

---

# 4. Training Pipeline

Airflow DAG triggers:

1. Data ingestion
2. Validation
3. Feature engineering
4. Dataset generation
5. Kubeflow training pipeline
6. Model evaluation
7. MLflow registration

---

# 5. Model Registry & Promotion

MLflow handles:

* experiment tracking
* metrics logging
* artifact storage
* model registry
* stage transitions

Promotion flow:

```text
None → Staging → Production
```

---

# 6. Deployment Strategy

KServe performs:

* serverless inference
* canary rollout
* traffic splitting
* inference scaling

BentoML exposes:

* REST endpoints
* batch inference APIs

KEDA scales workloads based on:

* queue depth
* request rate
* prediction load

---

# 7. Monitoring & Observability

The platform monitors:

* prediction drift
* feature drift
* latency
* throughput
* confidence scores
* system health

Tools used:

* Evidently AI
* Prometheus
* Grafana

---

# 8. Retraining Automation

If drift exceeds threshold:

1. Drift alert is triggered
2. Airflow retraining DAG starts
3. New model is trained
4. Validation gate checks metrics
5. Model promoted automatically

---

# Azure DevOps CI/CD Pipeline

## CI Pipeline

Stages:

* Code checkout
* Unit testing
* Linting
* Security scanning
* Docker image build
* Push to ACR
* Helm validation

## CD Pipeline

Stages:

* AKS deployment
* Helm upgrade
* Canary deployment
* Smoke testing
* Production rollout

---

# Tech Stack

| Layer               | Tools                |
| ------------------- | -------------------- |
| Cloud               | Azure                |
| Container Platform  | AKS                  |
| CI/CD               | Azure DevOps         |
| IaC                 | Terraform + Helm     |
| Workflow            | Airflow + Kubeflow   |
| Feature Store       | Feast                |
| Experiment Tracking | MLflow               |
| Serving             | KServe + BentoML     |
| Monitoring          | Prometheus + Grafana |
| Drift Detection     | Evidently AI         |
| Data Versioning     | DVC                  |
| Secrets             | Azure Key Vault      |

---

# Key Features

* Enterprise-grade MLOps architecture
* Fully automated retraining pipeline
* GitOps + CI/CD workflows
* Scalable Kubernetes-native deployment
* Canary model deployment support
* Drift-aware retraining
* Production observability
* Infrastructure as Code
* Secure secret management
* End-to-end model lifecycle management



## Why AKS is Used

Microsoft Azure Kubernetes Service is the core platform where the entire MLOps system runs.

Used for:

* deploying MLflow
* Airflow
* Kubeflow
* Feast
* KServe
* BentoML
* Prometheus
* Grafana
* Evidently AI

Why:

* container orchestration
* auto scaling
* high availability
* rolling deployments
* GPU/CPU workload management
* workload isolation using namespaces

In the project:

* training jobs run as Kubernetes pods
* inference APIs run on AKS
* Airflow DAGs trigger Kubernetes jobs
* KServe deploys models on AKS
* KEDA scales pods automatically

Without AKS:

* no scalable orchestration layer
* difficult production deployment
* no enterprise-grade autoscaling

the architecture specifically uses AKS as the central compute platform. 

---

# Why Azure Blob Storage (Storage Account) is Used

Azure Blob Storage stores large files and ML artifacts.

Used for:

* DVC datasets
* MLflow artifacts
* trained models
* checkpoints
* feature store offline data
* raw telemetry
* processed datasets

Why:

* cheap scalable storage
* versionable datasets
* centralized artifact storage
* integrates with MLflow & DVC
* durable storage for ML pipelines

In the project:

* DVC pushes datasets to Blob Storage
* MLflow stores models/artifacts there
* Feast offline store uses Blob
* telemetry CSVs are stored there

Example:

```text
AKS Metrics CSV → Blob Storage → DVC → Training Pipeline
```



---

# Why Redis is Used

Redis is used as the online feature store for Feast.

Used for:

* low-latency feature retrieval
* real-time inference features
* serving-time feature lookup

Why:

* extremely fast (milliseconds)
* in-memory database
* ideal for online ML serving
* avoids slow database queries during predictions

In the project:

* Feast stores online features in Redis
* KServe/BentoML fetch features from Redis
* real-time prediction APIs use Redis-backed features

Example:

```text
Incoming Prediction Request
        ↓
Fetch Latest Features from Redis
        ↓
Model Prediction
```

Without Redis:

* inference becomes slower
* online feature serving becomes difficult



---

# Why Azure Service Bus is Used

Azure Service Bus is used for asynchronous event-driven communication.

Used for:

* drift alerts
* retraining triggers
* prediction events
* batch inference notifications
* decoupled workflows

Why:

* reliable messaging
* queue-based architecture
* asynchronous processing
* retry handling
* decouples components

In the project:

* Evidently AI drift alert publishes message
* Azure Function consumes queue
* Airflow retraining DAG gets triggered
* BentoML batch predictions publish events

Example:

```text
Drift Detected
      ↓
Service Bus Queue
      ↓
Airflow Retraining Trigger
```

Without Service Bus:

* components become tightly coupled
* difficult event-driven automation



---

# Simple Overall Understanding

| Component    | Why Needed                                  |
| ------------ | ------------------------------------------- |
| AKS          | Run/scaling platform for all MLOps services |
| Blob Storage | Store datasets, models, artifacts           |
| Redis        | Fast online feature serving                 |
| Service Bus  | Event-driven communication between services |

---

# Complete Flow in the Architecture

```text
Azure Monitor Metrics
        ↓
Blob Storage (datasets)
        ↓
DVC + Feature Engineering
        ↓
Redis (online features)
        ↓
AKS-hosted ML Models
        ↓
Predictions
        ↓
Service Bus Events
        ↓
Retraining / Scaling / Alerts
```

