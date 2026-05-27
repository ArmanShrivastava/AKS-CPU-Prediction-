"""
pipelines/airflow_dags/training_dag.py

Main daily training DAG for the SMS-AIOP platform.
"""

from datetime import datetime, timedelta
from airflow import DAG
from airflow.providers.cncf.kubernetes.operators.pod import KubernetesPodOperator
from kubernetes.client import models as k8s

PIPELINE_IMAGE = "smsacrdev.azurecr.io/sms-aiop/pipeline-runner:latest"
TASK_NAMESPACE = "mlops-pipelines"
SERVICE_ACCOUNT = "sms-aiop-sa"

env_from = [k8s.V1EnvFromSource(secret_ref=k8s.V1SecretEnvSource(name="airflow-azure-secrets"))]

standard_resources = k8s.V1ResourceRequirements(
    requests={"memory": "1Gi", "cpu": "500m"},
    limits={"memory": "2Gi", "cpu": "1"},
)

training_resources = k8s.V1ResourceRequirements(
    requests={"memory": "4Gi", "cpu": "2"},
    limits={"memory": "8Gi", "cpu": "4"},
)

default_args = {
    "owner": "mlops-team",
    "depends_on_past": False,
    "start_date": datetime(2024, 1, 1),
    "retries": 1,
    "retry_delay": timedelta(minutes=10),
    "email_on_failure": False,
    "email_on_retry": False,
}

with DAG(
    dag_id="sms_aiop_daily_training",
    default_args=default_args,
    description="Daily training pipeline: ingest → validate → featurize → split → train → promote → deploy",
    schedule_interval="0 2 * * *",
    catchup=False,
    max_active_runs=1,
    dagrun_timeout=timedelta(hours=4),
    tags=["mlops", "production", "daily"],
) as dag:

    ingest = KubernetesPodOperator(
        task_id="ingest_metrics",
        name="aiop-ingest",
        namespace=TASK_NAMESPACE,
        image=PIPELINE_IMAGE,
        image_pull_policy="Always",
        service_account_name=SERVICE_ACCOUNT,
        env_from=env_from,
        container_resources=standard_resources,
        cmds=["python"],
        arguments=["data/scripts/ingest_metrics.py"],
        get_logs=True,
        is_delete_operator_pod=True,
        startup_timeout_seconds=120,
        labels={"component": "ingest"},
    )

    validate = KubernetesPodOperator(
        task_id="validate_data",
        name="aiop-validate",
        namespace=TASK_NAMESPACE,
        image=PIPELINE_IMAGE,
        image_pull_policy="Always",
        service_account_name=SERVICE_ACCOUNT,
        env_from=env_from,
        container_resources=standard_resources,
        cmds=["python"],
        arguments=["data/scripts/validate_data.py"],
        get_logs=True,
        is_delete_operator_pod=True,
        labels={"component": "validate"},
    )

    featurize = KubernetesPodOperator(
        task_id="featurize",
        name="aiop-featurize",
        namespace=TASK_NAMESPACE,
        image=PIPELINE_IMAGE,
        image_pull_policy="Always",
        service_account_name=SERVICE_ACCOUNT,
        env_from=env_from,
        container_resources=standard_resources,
        cmds=["python"],
        arguments=["data/scripts/featurize.py"],
        get_logs=True,
        is_delete_operator_pod=True,
        labels={"component": "featurize"},
    )

    split = KubernetesPodOperator(
        task_id="split_dataset",
        name="aiop-split",
        namespace=TASK_NAMESPACE,
        image=PIPELINE_IMAGE,
        image_pull_policy="Always",
        service_account_name=SERVICE_ACCOUNT,
        env_from=env_from,
        container_resources=standard_resources,
        cmds=["python"],
        arguments=["data/scripts/split_dataset.py"],
        get_logs=True,
        is_delete_operator_pod=True,
        labels={"component": "split"},
    )

    feast_materialize = KubernetesPodOperator(
        task_id="feast_materialize",
        name="aiop-feast-materialize",
        namespace=TASK_NAMESPACE,
        image=PIPELINE_IMAGE,
        image_pull_policy="Always",
        service_account_name=SERVICE_ACCOUNT,
        env_from=env_from,
        container_resources=standard_resources,
        cmds=["python"],
        arguments=["features/feature_store/materialize.py"],
        get_logs=True,
        is_delete_operator_pod=True,
        labels={"component": "feast"},
    )

    train = KubernetesPodOperator(
        task_id="train_model",
        name="aiop-train",
        namespace=TASK_NAMESPACE,
        image=PIPELINE_IMAGE,
        image_pull_policy="Always",
        service_account_name=SERVICE_ACCOUNT,
        env_from=env_from,
        container_resources=training_resources,
        cmds=["python"],
        arguments=["training/scripts/train.py"],
        get_logs=True,
        is_delete_operator_pod=True,
        labels={"component": "train"},
    )

    promote_to_staging = KubernetesPodOperator(
        task_id="promote_to_staging",
        name="aiop-promote-staging",
        namespace=TASK_NAMESPACE,
        image=PIPELINE_IMAGE,
        image_pull_policy="Always",
        service_account_name=SERVICE_ACCOUNT,
        env_from=env_from,
        container_resources=standard_resources,
        cmds=["python"],
        arguments=["training/scripts/promote_model.py"],
        env_vars=[k8s.V1EnvVar(name="PROMOTE_ACTION", value="to_staging")],
        get_logs=True,
        is_delete_operator_pod=True,
        labels={"component": "promote"},
    )

    deploy = KubernetesPodOperator(
        task_id="deploy_to_kserve",
        name="aiop-deploy",
        namespace=TASK_NAMESPACE,
        image=PIPELINE_IMAGE,
        image_pull_policy="Always",
        service_account_name=SERVICE_ACCOUNT,
        env_from=env_from,
        container_resources=standard_resources,
        cmds=["python"],
        arguments=["serving/kserve/deploy.py"],
        get_logs=True,
        is_delete_operator_pod=True,
        labels={"component": "deploy"},
    )

    ingest >> validate >> featurize >> split >> feast_materialize >> train >> promote_to_staging >> deploy
