"""
KServe InferenceService Deployment Configuration for the Demo

This demonstrates KServe serving patterns:
1. Predictor pod loads LightGBM model from blob storage
2. Canary deployment: 10% traffic to new version, 90% to stable
3. Auto-scaling: KEDA scales based on request rate
4. Monitoring: Prometheus metrics exposed on :8080/metrics

Deployment flow:
1. Model trained and logged to MLflow
2. MLflow artifact pushed to Azure Blob Storage (model.pkl)
3. KServe InferenceService created pointing to blob:// URL
4. KServe controller downloads model and starts predictor pod
5. Requests route through Istio virtual service
"""

import logging
import yaml
from pathlib import Path

log = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────────────────────
# KServe InferenceService specification
# ─────────────────────────────────────────────────────────────────────────────

KSERVE_INFERENCE_SERVICE = {
    'apiVersion': 'serving.kserve.io/v1beta1',
    'kind': 'InferenceService',
    'metadata': {
        'name': 'demo-cpu-forecast',
        'namespace': 'serving',
        'labels': {
            'app': 'mlops-demo',
            'version': 'v1',
        },
        'annotations': {
            'prometheus.io/scrape': 'true',
            'prometheus.io/port': '8080',
        }
    },
    'spec': {
        'predictor': {
            'canaryTrafficPercent': 10,  # 10% canary, 90% stable
            'containers': [
                {
                    'name': 'lightgbm-predictor',
                    'image': 'smsacrdev.azurecr.io/mlflow-predict:latest',
                    'ports': [
                        {
                            'name': 'http2',
                            'containerPort': 8080,
                            'protocol': 'TCP',
                        }
                    ],
                    'env': [
                        {
                            'name': 'MLFLOW_TRACKING_URI',
                            'value': 'http://mlflow.mlflow.svc.cluster.local:5000'
                        },
                        {
                            'name': 'MODEL_NAME',
                            'value': 'demo-aks-cpu-forecast'
                        },
                        {
                            'name': 'MODEL_VERSION',
                            'value': '1'
                        },
                        {
                            'name': 'MODEL_FORMAT',
                            'value': 'lightgbm'
                        },
                    ],
                    'resources': {
                        'requests': {
                            'cpu': '500m',
                            'memory': '512Mi'
                        },
                        'limits': {
                            'cpu': '1000m',
                            'memory': '1Gi'
                        }
                    },
                    'livenessProbe': {
                        'httpGet': {
                            'path': '/ready',
                            'port': 8080,
                        },
                        'initialDelaySeconds': 30,
                        'periodSeconds': 10,
                    },
                    'readinessProbe': {
                        'httpGet': {
                            'path': '/ready',
                            'port': 8080,
                        },
                        'initialDelaySeconds': 10,
                        'periodSeconds': 5,
                    }
                }
            ]
        }
    }
}

# ─────────────────────────────────────────────────────────────────────────────
# Autoscaling configuration (KEDA)
# ─────────────────────────────────────────────────────────────────────────────

KEDA_SCALER = {
    'apiVersion': 'keda.sh/v1alpha1',
    'kind': 'ScaledObject',
    'metadata': {
        'name': 'demo-cpu-forecast-scaler',
        'namespace': 'serving',
    },
    'spec': {
        'scaleTargetRef': {
            'kind': 'Service',
            'name': 'demo-cpu-forecast',
        },
        'minReplicaCount': 1,
        'maxReplicaCount': 10,
        'triggers': [
            {
                'type': 'prometheus',
                'metadata': {
                    'serverAddress': 'http://prometheus.monitoring.svc.cluster.local:9090',
                    'metricName': 'http_request_duration_seconds_sum',
                    'threshold': '10',  # Scale if avg request rate > 10 req/s
                    'query': 'rate(http_request_duration_seconds_sum[1m])',
                }
            }
        ]
    }
}

# ─────────────────────────────────────────────────────────────────────────────
# Virtual Service for traffic management (Istio)
# ─────────────────────────────────────────────────────────────────────────────

ISTIO_VIRTUAL_SERVICE = {
    'apiVersion': 'networking.istio.io/v1beta1',
    'kind': 'VirtualService',
    'metadata': {
        'name': 'demo-cpu-forecast',
        'namespace': 'serving',
    },
    'spec': {
        'hosts': ['demo-cpu-forecast.serving.svc.cluster.local'],
        'http': [
            {
                'match': [{'uri': {'prefix': '/v1/models'}}],
                'route': [
                    {
                        'destination': {
                            'host': 'demo-cpu-forecast.serving.svc.cluster.local',
                            'subset': 'stable',
                        },
                        'weight': 90,
                    },
                    {
                        'destination': {
                            'host': 'demo-cpu-forecast.serving.svc.cluster.local',
                            'subset': 'canary',
                        },
                        'weight': 10,
                    }
                ],
                'timeout': '30s',
                'retries': {
                    'attempts': 3,
                    'perTryTimeout': '10s',
                }
            }
        ]
    }
}

# ─────────────────────────────────────────────────────────────────────────────
# Deployment functions
# ─────────────────────────────────────────────────────────────────────────────

def generate_inference_service_yaml(output_path: Path = None):
    """Generate KServe InferenceService YAML."""
    
    service_yaml = yaml.dump(KSERVE_INFERENCE_SERVICE, default_flow_style=False)
    
    if output_path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, 'w') as f:
            f.write(service_yaml)
        log.info(f"✓ Generated KServe InferenceService YAML: {output_path}")
    
    return service_yaml


def generate_keda_scaler_yaml(output_path: Path = None):
    """Generate KEDA ScaledObject YAML."""
    
    scaler_yaml = yaml.dump(KEDA_SCALER, default_flow_style=False)
    
    if output_path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, 'w') as f:
            f.write(scaler_yaml)
        log.info(f"✓ Generated KEDA ScaledObject YAML: {output_path}")
    
    return scaler_yaml


def generate_virtual_service_yaml(output_path: Path = None):
    """Generate Istio VirtualService YAML."""
    
    vs_yaml = yaml.dump(ISTIO_VIRTUAL_SERVICE, default_flow_style=False)
    
    if output_path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, 'w') as f:
            f.write(vs_yaml)
        log.info(f"✓ Generated VirtualService YAML: {output_path}")
    
    return vs_yaml


def deploy_to_kserve(run_id: str, model_path: str):
    """
    Deploy model to KServe.
    
    In production, this would:
    1. Upload model to Azure Blob Storage
    2. Create/update InferenceService
    3. Wait for predictor pod to be ready
    4. Run smoke tests
    """
    
    log.info("="*70)
    log.info("Deploying to KServe")
    log.info("="*70)
    
    log.info(f"Run ID: {run_id}")
    log.info(f"Model: {model_path}")
    
    # Generate manifests
    output_dir = Path('serving/kserve/manifests')
    generate_inference_service_yaml(output_dir / 'inference_service.yaml')
    generate_keda_scaler_yaml(output_dir / 'keda_scaler.yaml')
    generate_virtual_service_yaml(output_dir / 'virtual_service.yaml')
    
    log.info("\nKubectl commands to deploy:")
    log.info("""
    # Deploy InferenceService
    kubectl apply -f serving/kserve/manifests/inference_service.yaml
    
    # Deploy autoscaling rules
    kubectl apply -f serving/kserve/manifests/keda_scaler.yaml
    
    # Deploy traffic management
    kubectl apply -f serving/kserve/manifests/virtual_service.yaml
    
    # Verify deployment
    kubectl get inferenceservice -n serving
    """)
    
    log.info("\n✓ Ready for deployment")
    
    return {
        'inference_service': output_dir / 'inference_service.yaml',
        'keda_scaler': output_dir / 'keda_scaler.yaml',
        'virtual_service': output_dir / 'virtual_service.yaml',
    }


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    )
    
    # Generate example YAMLs
    deploy_to_kserve("run-12345", "s3://models/demo-cpu/v1/model.pkl")
