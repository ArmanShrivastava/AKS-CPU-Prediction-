"""


Emergency retraining DAG triggered by drift detection.

This DAG has schedule_interval=None — it never runs automatically.
It is triggered externally by:
1. An Azure Function that reads the "mlops-retrain-trigger" Service Bus queue
2. The function calls the Airflow REST API: POST /api/v1/dags/{dag_id}/dagRuns

The triggering Azure Function code:
    import requests
    def main(msg: func.ServiceBusMessage):
        payload = json.loads(msg.get_body().decode())
        requests.post(
            "http://airflow-webserver.airflow.svc.cluster.local:8080"
            "/api/v1/dags/sms_aiop_drift_retrain/dagRuns",
            json={"conf": payload},
            auth=("admin", AIRFLOW_PASSWORD)
        )

This DAG skips ingestion (data was already ingested today by the daily DAG).
It only re-featurizes, re-trains, and re-deploys.
"""

from datetime import datetime, timedelta
from airflow import DAG
from airflow.providers.cncf.kubernetes.operators.pod import KubernetesPodOperator
from kubernetes.client import models as k8s

PIPELINE_IMAGE  = "smsacrdev.azurecr.io/sms-aiop/pipeline-runner:latest"
TASK_NAMESPACE  = "mlops-pipelines"
SERVICE_ACCOUNT = "sms-aiop-sa"

env_from = [k8s.V1EnvFromSource(
    secret_ref=k8s.V1SecretEnvSource(name="airflow-azure-secrets")
)]

standard_resources = k8s.V1ResourceRequirements(
    requests={"memory": "1Gi", "cpu": "500m"},
    limits=  {"memory": "2Gi", "cpu": "1"},
)
training_resources = k8s.V1ResourceRequirements(
    requests={"memory": "4Gi", "cpu": "2"},
    limits=  {"memory": "8Gi", "cpu": "4"},
)

default_args = {
    "owner":           "mlops-team",
    "depends_on_past": False,
    "start_date":      datetime(2024, 1, 1),
    "retries":         2,
    "retry_delay":     timedelta(minutes=5),
    "email_on_failure":False,
}

with DAG(
    dag_id="sms_aiop_drift_retrain",
    default_args=default_args,
    description=(
        "Emergency retraining triggered by Evidently drift detection. "
        "Triggered via Service Bus → Azure Function → Airflow REST API."
    ),
    # schedule_interval=None means: ONLY run when explicitly triggered
    # It will NEVER run automatically
    schedule_interval=None,
    catchup=False,
    max_active_runs=1,
    dagrun_timeout=timedelta(hours=3),
    tags=["mlops", "drift", "emergency", "retrain"],
) as dag:

    featurize = KubernetesPodOperator(
        task_id="featurize",
        name="drift-featurize",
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
    )

    split = KubernetesPodOperator(
        task_id="split_dataset",
        name="drift-split",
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
    )

    feast_materialize = KubernetesPodOperator(
        task_id="feast_materialize",
        name="drift-feast",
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
    )

    train = KubernetesPodOperator(
        task_id="retrain_model",
        name="drift-train",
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
    )

    promote = KubernetesPodOperator(
        task_id="promote_model",
        name="drift-promote",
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
    )

    deploy = KubernetesPodOperator(
        task_id="deploy",
        name="drift-deploy",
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
    )
