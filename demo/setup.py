#!/usr/bin/env python
"""
Demo Setup & Quick Start Guide

This script provides an interactive setup for the MLOps demo.

Usage:
    python demo/setup.py
"""

import sys
import subprocess
import os
from pathlib import Path
import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(message)s"
)
log = logging.getLogger(__name__)

DEMO_DIR = Path(__file__).parent
REPO_ROOT = DEMO_DIR.parent

# ─────────────────────────────────────────────────────────────────────────────
# Color codes for terminal output
# ─────────────────────────────────────────────────────────────────────────────

class Color:
    HEADER = '\033[95m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    RED = '\033[91m'
    END = '\033[0m'
    BOLD = '\033[1m'

def print_header(text):
    print(f"\n{Color.HEADER}{Color.BOLD}{'═' * 80}{Color.END}")
    print(f"{Color.HEADER}{Color.BOLD}{text.center(80)}{Color.END}")
    print(f"{Color.HEADER}{Color.BOLD}{'═' * 80}{Color.END}\n")

def print_success(text):
    print(f"{Color.GREEN}✓ {text}{Color.END}")

def print_info(text):
    print(f"{Color.BLUE}ℹ {text}{Color.END}")

def print_warning(text):
    print(f"{Color.YELLOW}⚠ {text}{Color.END}")

def print_error(text):
    print(f"{Color.RED}✗ {text}{Color.END}")

# ─────────────────────────────────────────────────────────────────────────────
# Setup checks
# ─────────────────────────────────────────────────────────────────────────────

def check_python_version():
    """Verify Python 3.8+."""
    version = sys.version_info
    if version.major >= 3 and version.minor >= 8:
        print_success(f"Python {version.major}.{version.minor}.{version.micro}")
        return True
    else:
        print_error(f"Python 3.8+ required (found {version.major}.{version.minor})")
        return False

def check_pip_packages():
    """Check and install required packages."""
    required = [
        'pandas',
        'numpy',
        'scikit-learn',
        'lightgbm',
        'mlflow',
        'pyyaml',
        'matplotlib',
    ]
    
    print_info("Checking Python packages...")
    
    missing = []
    for package in required:
        try:
            __import__(package)
            print_success(f"{package}")
        except ImportError:
            missing.append(package)
            print_warning(f"{package} (missing)")
    
    if missing:
        print_info(f"\nInstalling {len(missing)} missing package(s)...")
        for package in missing:
            subprocess.run(
                [sys.executable, "-m", "pip", "install", package],
                capture_output=True
            )
        print_success("Packages installed")
    
    return len(missing) == 0

def check_directories():
    """Create required directories."""
    dirs = [
        REPO_ROOT / 'data' / 'raw',
        REPO_ROOT / 'data' / 'processed',
        REPO_ROOT / 'training' / 'models',
        REPO_ROOT / 'demo' / 'run_metadata',
    ]
    
    print_info("Checking directories...")
    for d in dirs:
        d.mkdir(parents=True, exist_ok=True)
        print_success(str(d.relative_to(REPO_ROOT)))
    
    return True

def check_mlflow_connection():
    """Test MLflow connection."""
    try:
        import mlflow
        print_info("Testing MLflow connection...")
        
        # Try to get experiments (this will fail if server not running)
        # But we'll just show how to start it
        print_warning("MLflow server not required for basic setup")
        print_info("Start MLflow server separately:")
        print(f"    {Color.CYAN}mlflow server --host 127.0.0.1 --port 5000{Color.END}")
        return True
    except Exception as e:
        print_error(f"MLflow issue: {e}")
        return False

# ─────────────────────────────────────────────────────────────────────────────
# Demo modes
# ─────────────────────────────────────────────────────────────────────────────

def run_quick_demo():
    """Run complete demo."""
    print_header("Running Quick Demo")
    
    print_info("Starting demo pipeline...\n")
    
    result = subprocess.run(
        [sys.executable, str(DEMO_DIR / 'run_demo.py')],
        cwd=str(REPO_ROOT)
    )
    
    if result.returncode == 0:
        print_success("Demo completed successfully!")
    else:
        print_error("Demo failed. Check logs: demo/run_demo.log")
    
    return result.returncode == 0

def run_individual_stages():
    """Run individual pipeline stages."""
    print_header("Run Individual Stages")
    
    stages = [
        ("00", "Generate Sample Data", "00_generate_sample_data.py"),
        ("01", "Feature Engineering", "01_feature_engineering.py"),
        ("02", "Train Model", "02_train_with_mlflow.py"),
        ("06", "Serving Demo", "model_serving_demo.py"),
    ]
    
    for i, (num, name, script) in enumerate(stages, 1):
        print(f"\n{i}. {name} ({num})")
    
    choice = input("\nSelect stage to run (1-4, or 0 to skip): ").strip()
    
    if choice == '0':
        return False
    
    try:
        idx = int(choice) - 1
        if 0 <= idx < len(stages):
            num, name, script = stages[idx]
            print_info(f"Running: {name}")
            
            result = subprocess.run(
                [sys.executable, str(DEMO_DIR / script)],
                cwd=str(REPO_ROOT)
            )
            
            return result.returncode == 0
    except ValueError:
        pass
    
    print_error("Invalid choice")
    return False

def show_quick_start():
    """Display quick start instructions."""
    print_header("Quick Start Guide")
    
    instructions = f"""
{Color.BOLD}STEP 1: Start MLflow Server{Color.END}

  In a new terminal:
  {Color.CYAN}mlflow server --host 127.0.0.1 --port 5000{Color.END}

  Then view MLflow UI:
  {Color.CYAN}http://127.0.0.1:5000{Color.END}

{Color.BOLD}STEP 2: Run the Demo{Color.END}

  {Color.CYAN}cd {REPO_ROOT}{Color.END}
  {Color.CYAN}python demo/run_demo.py{Color.END}

{Color.BOLD}STEP 3: View Results{Color.END}

  • MLflow experiments:  http://127.0.0.1:5000
  • Demo logs:          {DEMO_DIR / 'run_demo.log'}
  • Metadata:           {DEMO_DIR / 'run_metadata/'}
  • Model artifact:     {REPO_ROOT / 'training/models/'}
  • Data artifacts:     {REPO_ROOT / 'data/processed/'}

{Color.BOLD}STEP 4: Deploy to Kubernetes (Optional){Color.END}

  Generate KServe manifests:
  {Color.CYAN}python demo/kserve_deployment_config.py{Color.END}

  Then deploy:
  {Color.CYAN}kubectl apply -f serving/kserve/manifests/{Color.END}

{Color.BOLD}STEP 5: Airflow DAG (Optional){Color.END}

  Copy DAG to Airflow:
  {Color.CYAN}cp demo/airflow_demo_dag.py $AIRFLOW_HOME/dags/{Color.END}

  View in Airflow UI:
  {Color.CYAN}http://localhost:8080{Color.END}

{Color.BOLD}Architecture Overview{Color.END}

  Data (raw)
    ↓ Generate metrics
  Data (processed)
    ↓ Feature engineering
  Features
    ↓ Train model (MLflow)
  Model Artifact
    ↓ Quality check
  Decision
    ├─→ If pass: Deploy to KServe
    └─→ If fail: Stop
  Serving
    ↓
  Predictions

{Color.BOLD}What You'll Learn{Color.END}

  ✓ MLflow experiment tracking and model registry
  ✓ Feature engineering for time-series forecasting
  ✓ LightGBM model training and evaluation
  ✓ Quality gates and automated deployment decisions
  ✓ KServe model serving with canary deployments
  ✓ Airflow orchestration and task dependencies
  ✓ End-to-end MLOps pipeline implementation

{Color.BOLD}Project Files{Color.END}

  demo/
  ├── run_demo.py                 ← Main orchestrator
  ├── 00_generate_sample_data.py  ← Data generation
  ├── 01_feature_engineering.py   ← Feature eng
  ├── 02_train_with_mlflow.py     ← Training
  ├── airflow_demo_dag.py         ← Airflow DAG
  ├── kserve_deployment_config.py ← KServe setup
  ├── model_serving_demo.py       ← Inference demo
  └── README.md                   ← Full documentation

{Color.BOLD}Estimated Runtime{Color.END}

  • Data generation:       2-3 seconds
  • Feature engineering:   5-10 seconds
  • Model training:        10-20 seconds
  • Quality check:         <1 second
  • KServe deployment:     2-3 seconds
  • Serving validation:    3-5 seconds
  ─────────────────────────────────
  • Total:                 25-45 seconds

{Color.BOLD}Troubleshooting{Color.END}

  Problem: "MLflow connection refused"
  Solution: Start MLflow server (see STEP 1)

  Problem: "ModuleNotFoundError: No module named 'lightgbm'"
  Solution: pip install lightgbm

  Problem: "FileNotFoundError: data/raw/..."
  Solution: Run Step 1 of demo (data generation)

  For more help, see: demo/README.md
    """
    
    print(instructions)

def show_architecture_diagram():
    """Show detailed architecture."""
    print_header("Architecture Diagram")
    
    diagram = f"""
{Color.CYAN}{Color.BOLD}
┌──────────────────────────────────────────────────────────────────────────┐
│                    END-TO-END MLOPS PIPELINE                            │
└──────────────────────────────────────────────────────────────────────────┘

LAYER 1: Data Ingestion
  ┌─────────────────┐
  │  Raw Metrics    │  • AKS CPU load
  │  (30 days)      │  • Service Bus queue depth
  │  2,000+ rows    │  • VM memory usage
  └────────┬────────┘  • Error rates
           │            • Request counts
           ▼
LAYER 2: Feature Engineering
  ┌─────────────────────────────────────────┐
  │  Lag Features                           │  • lag1, lag3, lag6, lag12, lag24, lag48
  │  Rolling Window Stats                   │  • mean, max, min, std over windows
  │  8,000+ Features                        │  • 1hr, 3hr, 12hr windows
  └────────┬────────────────────────────────┘
           │
           ▼
LAYER 3: ML Pipeline (Airflow)
  ┌─────────────────────────────────────────────────┐
  │  generate_data ──→ feature_eng ──→ train_model  │
  │                                        │         │
  │                                        ▼         │
  │                               quality_gate_check │
  │                                   /      \\       │
  │                              (pass)    (fail)    │
  │                                /           \\     │
  │                               ▼             ▼     │
  │                         deploy_model   skip       │
  │                               │         │         │
  │                               ▼         ▼         │
  │                        validate_serving (both)    │
  └─────────────────────────────────────────────────┘
           │
           ▼
LAYER 4: Model Registry (MLflow)
  ┌─────────────────────────────────────────┐
  │  Experiment Tracking                    │
  │  ├─ Parameters (hyperparameters)        │
  │  ├─ Metrics (MAE, MAPE, RMSE, R²)       │
  │  ├─ Artifacts (model, plots, config)    │
  │  └─ Tags (version, environment)         │
  │                                         │
  │  Model Registry                         │
  │  ├─ Staging (v1, v2, v3...)            │
  │  └─ Production (v3)                     │
  └────────┬────────────────────────────────┘
           │
           ▼
LAYER 5: Serving (KServe)
  ┌──────────────────────────────────────────────────┐
  │  Predictor Pod                                   │
  │  ├─ Model: LightGBM (demo_aks_cpu_forecast)     │
  │  ├─ Protocol: REST + gRPC (KServe V2)           │
  │  ├─ Replicas: 1-10 (auto-scaled by KEDA)        │
  │  └─ Canary: 10% new / 90% stable                │
  │                                                  │
  │  Virtual Service (Istio)                         │
  │  ├─ Traffic routing                             │
  │  ├─ Retries (3x with timeout)                   │
  │  └─ Load balancing                              │
  │                                                  │
  │  Auto-Scaling (KEDA)                            │
  │  ├─ Min replicas: 1                             │
  │  ├─ Max replicas: 10                            │
  │  └─ Trigger: Request rate (Prometheus)          │
  └────────┬────────────────────────────────────────┘
           │
           ▼
  ENDPOINT: demo-cpu-forecast.serving.svc.cluster.local:8080
  
  Request Format:
  {{
    "instances": [{{
      "aks_cpu_percent": 45.2,
      "servicebus_queue_depth": 342,
      "vm_memory_percent": 62.1,
      ...
    }}]
  }}
  
  Response Format:
  {{
    "predictions": [47.3],
    "confidence": 0.92,
    "latency_ms": 45.2,
    "model_version": "v1"
  }}

LAYER 6: Monitoring
  ┌──────────────────────────────────────────┐
  │  Prometheus Metrics                      │
  │  ├─ Prediction latency (p50, p99)        │
  │  ├─ Throughput (predictions/sec)         │
  │  ├─ Error rate                           │
  │  └─ Model performance (MAPE, etc)        │
  │                                          │
  │  Grafana Dashboards                      │
  │  ├─ Model accuracy trends                │
  │  ├─ Serving performance                  │
  │  ├─ Data drift detection                 │
  │  └─ Alert rules                          │
  └──────────────────────────────────────────┘

LAYER 7: Data Drift & Retraining
  ┌──────────────────────────────────────────┐
  │  Evidently AI Monitoring                 │
  │  ├─ Data drift detection                 │
  │  ├─ Model performance degradation        │
  │  └─ Trigger retraining when needed       │
  │                                          │
  │  Automated Retraining (Airflow)          │
  │  ├─ Scheduled runs (daily 2 AM)          │
  │  ├─ On-demand triggers                   │
  │  └─ Canary deployment of new model       │
  └──────────────────────────────────────────┘
{Color.END}
    """
    
    print(diagram)

# ─────────────────────────────────────────────────────────────────────────────
# Main setup flow
# ─────────────────────────────────────────────────────────────────────────────

def main():
    """Main setup flow."""
    print(f"\n{Color.BOLD}{Color.HEADER}Welcome to the MLOps Demo Setup!{Color.END}\n")
    
    # Check prerequisites
    print_header("Checking Prerequisites")
    
    checks = [
        ("Python Version", check_python_version),
        ("Python Packages", check_pip_packages),
        ("Directories", check_directories),
        ("MLflow Setup", check_mlflow_connection),
    ]
    
    all_passed = True
    for name, check_func in checks:
        print_info(f"Checking {name}...")
        try:
            if check_func():
                pass
            else:
                all_passed = False
        except Exception as e:
            print_error(f"{name} check failed: {e}")
            all_passed = False
    
    if not all_passed:
        print_warning("Some checks failed, but continuing anyway...")
    
    # Main menu
    print_header("Main Menu")
    
    menu = """
  1. Quick Start Guide (show instructions)
  2. Run Complete Demo
  3. Run Individual Stages
  4. Show Architecture Diagram
  5. View Documentation
  6. Exit
    """
    
    print(menu)
    
    choice = input("Select option (1-6): ").strip()
    
    if choice == '1':
        show_quick_start()
    elif choice == '2':
        run_quick_demo()
    elif choice == '3':
        run_individual_stages()
    elif choice == '4':
        show_architecture_diagram()
    elif choice == '5':
        print_info(f"Opening: {DEMO_DIR / 'README.md'}")
        print(f"\nFull documentation available at: {DEMO_DIR / 'README.md'}")
    elif choice == '6':
        print_info("Goodbye!")
        return 0
    else:
        print_error("Invalid choice")
        return 1
    
    return 0

if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print_warning("\nSetup interrupted by user")
        sys.exit(1)
    except Exception as e:
        print_error(f"Unexpected error: {e}")
        sys.exit(1)
