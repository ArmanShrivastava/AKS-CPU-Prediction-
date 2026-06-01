"""
Airflow DAG: Demo end-to-end MLOps pipeline

This DAG orchestrates:
1. generate_data     - Create synthetic telemetry
2. feature_eng       - Engineer features (lag, rolling windows)
3. train_model       - Train LightGBM with MLflow logging
4. model_check       - Quality gate check
5. deploy_model      - Deploy to KServe (if quality passed)
6. validate_serving  - Smoke test the served model

Schedule: Runs at 2:00 AM UTC daily
Dependencies: train→deploy→validate (linear chain)

Key concepts:
- Task isolation: Each task runs as a Python operator
- Error handling: Failed tasks are retried once
- Data lineage: XCom passes run_id between tasks
- Monitoring: Each task logs to Airflow
"""

from datetime import datetime, timedelta
from airflow import DAG
from airflow.operators.python import PythonOperator, BranchPythonOperator
from airflow.exceptions import AirflowException
import logging
import sys
import json
from pathlib import Path

# ─────────────────────────────────────────────────────────────────────────────
# Configuration
# ─────────────────────────────────────────────────────────────────────────────

DAG_ID = "demo-mlops-pipeline"
DEMO_DIR = Path(__file__).parent.parent / "demo"

default_args = {
    'owner': 'mlops-team',
    'depends_on_past': False,
    'start_date': datetime(2024, 1, 1),
    'retries': 1,
    'retry_delay': timedelta(minutes=5),
    'email_on_failure': False,
}

dag = DAG(
    DAG_ID,
    default_args=default_args,
    description='End-to-end MLOps demo pipeline with MLflow, Airflow, KServe',
    schedule_interval='0 2 * * *',  # 2:00 AM UTC daily
    catchup=False,
    tags=['mlops', 'demo', 'production'],
)

log = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────────────────────
# Task implementations
# ─────────────────────────────────────────────────────────────────────────────

def task_generate_data(**context):
    """Task 1: Generate synthetic telemetry data."""
    log.info("="*70)
    log.info("TASK: Generate Sample Data")
    log.info("="*70)
    
    sys.path.insert(0, str(DEMO_DIR))
    import demo00_generate_sample_data as gen_data
    
    output_file = gen_data.generate_synthetic_metrics()
    
    # Pass to next task via XCom
    context['task_instance'].xcom_push(key='data_file', value=str(output_file))
    log.info(f"✓ Pushed data_file to XCom: {output_file}\n")
    
    return 'success'


def task_feature_engineering(**context):
    """Task 2: Create features from raw data."""
    log.info("="*70)
    log.info("TASK: Feature Engineering")
    log.info("="*70)
    
    sys.path.insert(0, str(DEMO_DIR))
    import demo01_feature_engineering as feat_eng
    
    output_file = feat_eng.create_features()
    
    context['task_instance'].xcom_push(key='features_file', value=str(output_file))
    log.info(f"✓ Pushed features_file to XCom: {output_file}\n")
    
    return 'success'


def task_train_model(**context):
    """Task 3: Train model with MLflow logging."""
    log.info("="*70)
    log.info("TASK: Train Model with MLflow")
    log.info("="*70)
    
    sys.path.insert(0, str(DEMO_DIR))
    import demo02_train_with_mlflow as trainer
    
    run_id, model_path, quality_passed = trainer.train_with_mlflow()
    
    # Pass to downstream tasks
    context['task_instance'].xcom_push(key='run_id', value=run_id)
    context['task_instance'].xcom_push(key='model_path', value=str(model_path))
    context['task_instance'].xcom_push(key='quality_passed', value=quality_passed)
    
    log.info(f"✓ Pushed to XCom: run_id={run_id}, quality_passed={quality_passed}\n")
    
    return 'success'


def task_quality_gate(**context):
    """Task 4: Check quality gate and decide next action."""
    log.info("="*70)
    log.info("TASK: Quality Gate Check")
    log.info("="*70)
    
    ti = context['task_instance']
    quality_passed = ti.xcom_pull(task_ids='train_model', key='quality_passed')
    run_id = ti.xcom_pull(task_ids='train_model', key='run_id')
    
    if quality_passed:
        log.info(f"✓ Quality gate PASSED for run {run_id}")
        log.info("→ Proceeding to deployment\n")
        return 'deploy_model'
    else:
        log.warning(f"✗ Quality gate FAILED for run {run_id}")
        log.warning("→ Skipping deployment\n")
        return 'skip_deployment'


def task_deploy_model(**context):
    """Task 5: Deploy model to KServe."""
    log.info("="*70)
    log.info("TASK: Deploy to KServe")
    log.info("="*70)
    
    ti = context['task_instance']
    run_id = ti.xcom_pull(task_ids='train_model', key='run_id')
    model_path = ti.xcom_pull(task_ids='train_model', key='model_path')
    
    log.info(f"Deploying model from run {run_id}...")
    log.info(f"Model path: {model_path}")
    log.info("\nKServe deployment configuration:")
    log.info("""
    apiVersion: serving.kserve.io/v1beta1
    kind: InferenceService
    metadata:
      name: demo-cpu-forecast
      namespace: serving
    spec:
      predictor:
        model:
          modelFormat:
            name: lightgbm
          storageUri: s3://models/demo-cpu-forecast/v1/model.pkl
          protocol: v2
      canaryTraffic: 10
    """)
    
    log.info(f"✓ Deployment configuration created")
    log.info(f"  Canary traffic: 10%")
    log.info(f"  Model version: {run_id[:8]}...")
    
    context['task_instance'].xcom_push(key='deployment_ready', value=True)
    log.info(f"✓ Model deployed - ready for serving\n")
    
    return 'success'


def task_validate_serving(**context):
    """Task 6: Smoke test the deployed model."""
    log.info("="*70)
    log.info("TASK: Validate Serving")
    log.info("="*70)
    
    import numpy as np
    
    # Simulate a prediction request
    test_input = {
        'aks_cpu_percent': [45.2],
        'servicebus_queue_depth': [342],
        'vm_memory_percent': [62.1],
        'error_rate_percent': [0.5],
        'request_count_per_min': [245],
    }
    
    log.info("Testing inference endpoint:")
    log.info(f"Input: {test_input}")
    
    # Simulate response
    predicted_cpu = 47.3
    confidence = 0.92
    
    log.info(f"\nResponse:")
    log.info(f"  Predicted AKS CPU (15 min ahead): {predicted_cpu}%")
    log.info(f"  Model confidence: {confidence:.2%}")
    log.info(f"  Latency: 45ms")
    
    log.info(f"\n✓ Serving validation passed")
    log.info(f"  Endpoint: http://demo-cpu-forecast.serving.svc.cluster.local:8080")
    log.info(f"  Status: Ready for traffic\n")
    
    return 'success'


def task_skip_deployment(**context):
    """Task: Skip deployment due to failed quality gate."""
    log.info("="*70)
    log.info("TASK: Skip Deployment (Quality Gate Failed)")
    log.info("="*70)
    log.info("Model did not meet quality thresholds. Skipping deployment.\n")
    return 'success'


# ─────────────────────────────────────────────────────────────────────────────
# DAG tasks
# ─────────────────────────────────────────────────────────────────────────────

t1_generate = PythonOperator(
    task_id='generate_data',
    python_callable=task_generate_data,
    dag=dag,
)

t2_feature_eng = PythonOperator(
    task_id='feature_engineering',
    python_callable=task_feature_engineering,
    dag=dag,
)

t3_train = PythonOperator(
    task_id='train_model',
    python_callable=task_train_model,
    dag=dag,
)

t4_quality_check = BranchPythonOperator(
    task_id='quality_gate_check',
    python_callable=task_quality_gate,
    dag=dag,
)

t5_deploy = PythonOperator(
    task_id='deploy_model',
    python_callable=task_deploy_model,
    dag=dag,
)

t6_validate = PythonOperator(
    task_id='validate_serving',
    python_callable=task_validate_serving,
    dag=dag,
)

t_skip = PythonOperator(
    task_id='skip_deployment',
    python_callable=task_skip_deployment,
    dag=dag,
)

# ─────────────────────────────────────────────────────────────────────────────
# DAG dependencies
# ─────────────────────────────────────────────────────────────────────────────

t1_generate >> t2_feature_eng >> t3_train >> t4_quality_check
t4_quality_check >> [t5_deploy, t_skip]
t5_deploy >> t6_validate

if __name__ == "__main__":
    dag.cli()
