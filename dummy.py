# MLflow Tracking Server Helm values
# Chart: community-charts/mlflow

replicaCount: 1
# Single replica is fine for a POC/team use.
# For HA: set to 2+ and ensure PostgreSQL connection pooling.

image:
  repository: ghcr.io/mlflow/mlflow
  tag: v2.14.0
  pullPolicy: IfNotPresent
  # IfNotPresent: pull only if image not cached on node
  # Always: pull on every pod start (useful if you use :latest tag)

service:
  type: ClusterIP
  # ClusterIP: only accessible within the cluster
  # Access locally via: kubectl port-forward svc/mlflow 5000:5000 -n mlflow
  # Access from other pods via: http://mlflow.mlflow.svc.cluster.local:5000
  port: 5000

# Environment variables injected into the MLflow pod
extraEnvVars:
  # PostgreSQL backend store URI
  # Format: dialect+driver://username:password@host:port/database
  # We use a Kubernetes secret for the password (referenced below)
  - name: MLFLOW_BACKEND_STORE_URI
    value: "postgresql://mlflow:$(POSTGRES_PASSWORD)@mlflow-postgres-postgresql.mlflow.svc.cluster.local:5432/mlflow"

  # Azure Blob artifact store
  # wasbs:// = Windows Azure Storage Blob Secure (HTTPS)
  # Format: wasbs://<container>@<account>.blob.core.windows.net/<path>
  - name: MLFLOW_DEFAULT_ARTIFACT_ROOT
    value: "wasbs://mlflow-artifacts@STORAGE_ACCOUNT_PLACEHOLDER.blob.core.windows.net/"

  # Connection string for Azure Blob (mlflow uses this for wasbs:// URIs)
  - name: AZURE_STORAGE_CONNECTION_STRING
    valueFrom:
      secretKeyRef:
        name: mlflow-azure-secret
        key: connection-string

  # PostgreSQL password from Kubernetes secret
  - name: POSTGRES_PASSWORD
    valueFrom:
      secretKeyRef:
        name: mlflow-postgres-secret
        key: password

# Command that starts the MLflow server
# We use gunicorn for production (Flask dev server is single-threaded)
command:
  - mlflow
  - server
  - --host=0.0.0.0
  - --port=5000
  - --workers=2

resources:
  requests:
    memory: "512Mi"
    cpu: "250m"
  limits:
    memory: "1Gi"
    cpu: "500m"

# Liveness probe: if MLflow stops responding, Kubernetes restarts the pod
livenessProbe:
  httpGet:
    path: /health
    port: 5000
  initialDelaySeconds: 30
  periodSeconds: 30
  failureThreshold: 3

readinessProbe:
  httpGet:
    path: /health
    port: 5000
  initialDelaySeconds: 15
  periodSeconds: 10


# Replace STORAGE_ACCOUNT_PLACEHOLDER with actual value
sed -i "s/STORAGE_ACCOUNT_PLACEHOLDER/$STORAGE_ACCOUNT/" \
    infra/helm-values/mlflow-values.yaml

# Install MLflow
helm install mlflow community-charts/mlflow \
    --namespace mlflow \
    --values infra/helm-values/mlflow-values.yaml \
    --wait \
    --timeout 10m

# Watch the pod start
kubectl rollout status deployment/mlflow -n mlflow
kubectl get pods -n mlflow

# Check logs for any startup errors
kubectl logs deployment/mlflow -n mlflow

# Expected in logs:
# [INFO] mlflow.store.db.utils: Creating initial MLflow database tables...
# [INFO] Starting gunicorn 21.x.x
# [INFO] Listening at: http://0.0.0.0:5000

# Access the UI
kubectl port-forward svc/mlflow 5000:5000 -n mlflow &
echo "MLflow UI: http://localhost:5000"