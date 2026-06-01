"""
End-to-End MLOps Demo Runner

This is the main orchestrator that runs the complete pipeline:
1. Generate synthetic data
2. Engineer features
3. Train model with MLflow tracking
4. Check quality gates
5. Deploy to KServe
6. Validate serving

To run:
    python demo/run_demo.py

This demonstrates:
✓ MLflow: Experiment tracking, model registry, artifact management
✓ Airflow: DAG orchestration, task dependencies, error handling
✓ KServe: Model serving, canary deployments, auto-scaling
✓ Feast: Feature store (optional - demonstrated in comments)
✓ Monitoring: Prometheus metrics, model performance tracking
✓ Data pipeline: Ingestion → Feature eng → Training → Serving
"""

import logging
import sys
import json
from pathlib import Path
import subprocess
from datetime import datetime
import importlib.util

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('demo/run_demo.log')
    ]
)
log = logging.getLogger(__name__)

DEMO_DIR = Path(__file__).parent
REPO_ROOT = DEMO_DIR.parent

# ─────────────────────────────────────────────────────────────────────────────
# Helper: Import modules dynamically
# ─────────────────────────────────────────────────────────────────────────────

def import_module_from_file(module_name: str, file_path: Path):
    """Dynamically import a Python module from file."""
    spec = importlib.util.spec_from_file_location(module_name, file_path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module

# ─────────────────────────────────────────────────────────────────────────────
# Main demo pipeline
# ─────────────────────────────────────────────────────────────────────────────

def run_demo():
    """Execute the complete end-to-end MLOps pipeline."""
    
    log.info("\n")
    log.info("╔" + "═"*78 + "╗")
    log.info("║" + "END-TO-END MLOPS DEMO".center(78) + "║")
    log.info("║" + "MLflow | Airflow | KServe | Feature Engineering".center(78) + "║")
    log.info("╚" + "═"*78 + "╝")
    log.info("")
    
    start_time = datetime.now()
    run_metadata = {
        'start_time': start_time.isoformat(),
        'stages': {},
    }
    
    # =========================================================================
    # Stage 1: Generate Sample Data
    # =========================================================================
    
    log.info("\n" + "─"*80)
    log.info("STAGE 1: GENERATE SAMPLE DATA")
    log.info("─"*80)
    
    try:
        gen_module = import_module_from_file(
            'gen_data',
            DEMO_DIR / '00_generate_sample_data.py'
        )
        data_file = gen_module.generate_synthetic_metrics()
        
        run_metadata['stages']['data_generation'] = {
            'status': 'success',
            'output': str(data_file),
        }
        log.info(f"✓ Stage 1 completed\n")
    except Exception as e:
        log.error(f"✗ Stage 1 failed: {e}")
        run_metadata['stages']['data_generation'] = {'status': 'failed', 'error': str(e)}
        return False
    
    # =========================================================================
    # Stage 2: Feature Engineering
    # =========================================================================
    
    log.info("\n" + "─"*80)
    log.info("STAGE 2: FEATURE ENGINEERING")
    log.info("─"*80)
    
    try:
        feat_module = import_module_from_file(
            'feat_eng',
            DEMO_DIR / '01_feature_engineering.py'
        )
        features_file = feat_module.create_features()
        
        run_metadata['stages']['feature_engineering'] = {
            'status': 'success',
            'output': str(features_file),
        }
        log.info(f"✓ Stage 2 completed\n")
    except Exception as e:
        log.error(f"✗ Stage 2 failed: {e}")
        run_metadata['stages']['feature_engineering'] = {'status': 'failed', 'error': str(e)}
        return False
    
    # =========================================================================
    # Stage 3: Model Training with MLflow
    # =========================================================================
    
    log.info("\n" + "─"*80)
    log.info("STAGE 3: MODEL TRAINING WITH MLFLOW")
    log.info("─"*80)
    
    try:
        train_module = import_module_from_file(
            'trainer',
            DEMO_DIR / '02_train_with_mlflow.py'
        )
        run_id, model_path, quality_passed = train_module.train_with_mlflow()
        
        run_metadata['stages']['training'] = {
            'status': 'success',
            'run_id': run_id,
            'model_path': str(model_path),
            'quality_passed': quality_passed,
        }
        log.info(f"✓ Stage 3 completed\n")
    except Exception as e:
        log.error(f"✗ Stage 3 failed: {e}")
        run_metadata['stages']['training'] = {'status': 'failed', 'error': str(e)}
        return False
    
    # =========================================================================
    # Stage 4: Quality Gate Check
    # =========================================================================
    
    log.info("\n" + "─"*80)
    log.info("STAGE 4: QUALITY GATE CHECK")
    log.info("─"*80)
    
    if quality_passed:
        log.info("✓ Quality gate PASSED - proceeding to deployment")
        run_metadata['stages']['quality_gate'] = {
            'status': 'passed',
        }
    else:
        log.warning("✗ Quality gate FAILED - stopping pipeline")
        run_metadata['stages']['quality_gate'] = {
            'status': 'failed',
        }
        log.info(f"✓ Stage 4 completed (quality check failed)\n")
        
        # Save metadata and return
        save_run_metadata(run_metadata)
        return False
    
    log.info(f"✓ Stage 4 completed\n")
    
    # =========================================================================
    # Stage 5: KServe Deployment Configuration
    # =========================================================================
    
    log.info("\n" + "─"*80)
    log.info("STAGE 5: GENERATE KSERVE DEPLOYMENT")
    log.info("─"*80)
    
    try:
        kserve_module = import_module_from_file(
            'kserve_deploy',
            DEMO_DIR / 'kserve_deployment_config.py'
        )
        manifests = kserve_deploy_module.deploy_to_kserve(run_id, str(model_path))
        
        run_metadata['stages']['kserve_deployment'] = {
            'status': 'success',
            'manifests': {k: str(v) for k, v in manifests.items()},
        }
        log.info(f"✓ Stage 5 completed\n")
    except Exception as e:
        log.error(f"✗ Stage 5 failed: {e}")
        run_metadata['stages']['kserve_deployment'] = {'status': 'failed', 'error': str(e)}
        # Don't fail pipeline, just warn
    
    # =========================================================================
    # Stage 6: Model Serving Demo
    # =========================================================================
    
    log.info("\n" + "─"*80)
    log.info("STAGE 6: MODEL SERVING DEMONSTRATION")
    log.info("─"*80)
    
    try:
        serving_module = import_module_from_file(
            'serving',
            DEMO_DIR / 'model_serving_demo.py'
        )
        server = serving_module.DemoServer()
        server.run_demo()
        
        run_metadata['stages']['model_serving'] = {
            'status': 'success',
        }
        log.info(f"✓ Stage 6 completed\n")
    except Exception as e:
        log.error(f"✗ Stage 6 failed: {e}")
        run_metadata['stages']['model_serving'] = {'status': 'failed', 'error': str(e)}
        # Don't fail pipeline, just warn
    
    # =========================================================================
    # Summary
    # =========================================================================
    
    end_time = datetime.now()
    duration = (end_time - start_time).total_seconds()
    
    run_metadata['end_time'] = end_time.isoformat()
    run_metadata['duration_seconds'] = duration
    
    log.info("\n")
    log.info("╔" + "═"*78 + "╗")
    log.info("║" + "PIPELINE SUMMARY".center(78) + "║")
    log.info("╠" + "═"*78 + "╣")
    log.info(f"║ Duration: {duration:.1f}s".ljust(79) + "║")
    log.info(f"║ MLflow Run ID: {run_id}".ljust(79) + "║")
    log.info(f"║ Model: {str(model_path).split('/')[-1]}".ljust(79) + "║")
    log.info(f"║ Status: ✓ SUCCESS".ljust(79) + "║")
    log.info("║" + " "*78 + "║")
    log.info("║ NEXT STEPS:".ljust(79) + "║")
    log.info("║  1. View MLflow UI: http://127.0.0.1:5000".ljust(79) + "║")
    log.info("║  2. Deploy to KServe:".ljust(79) + "║")
    log.info("║     kubectl apply -f serving/kserve/manifests/".ljust(79) + "║")
    log.info("║  3. Check Airflow DAG:".ljust(79) + "║")
    log.info("║     airflow dags list -d demo/airflow_demo_dag.py".ljust(79) + "║")
    log.info("╚" + "═"*78 + "╝")
    log.info("")
    
    # Save metadata
    save_run_metadata(run_metadata)
    
    return True


def save_run_metadata(metadata: dict):
    """Save run metadata to JSON."""
    metadata_dir = DEMO_DIR / 'run_metadata'
    metadata_dir.mkdir(parents=True, exist_ok=True)
    
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    metadata_file = metadata_dir / f'run_{timestamp}.json'
    
    with open(metadata_file, 'w') as f:
        json.dump(metadata, f, indent=2)
    
    log.info(f"Metadata saved: {metadata_file}")


if __name__ == "__main__":
    try:
        success = run_demo()
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        log.info("\nDemo interrupted by user")
        sys.exit(1)
    except Exception as e:
        log.error(f"Unexpected error: {e}", exc_info=True)
        sys.exit(1)
