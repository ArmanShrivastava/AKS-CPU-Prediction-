"""
Demo: End-to-end model training with MLflow logging.

This script demonstrates the complete ML workflow:
1. Load engineered features
2. Split into train/val/test
3. Train a LightGBM model
4. Evaluate on all sets
5. Log everything to MLflow:
   - Metrics (MAE, MAPE, RMSE)
   - Artifacts (model, feature importance, evaluation plots)
   - Parameters (hyperparameters from params.yaml)
   - Tags (model version, environment)
6. Register model in MLflow Registry
7. Promote to production if quality gates pass

MLflow artifacts tracked:
  - models/aks_cpu_forecast.pkl - the trained model
  - plots/feature_importance.png - top 20 features
  - plots/train_vs_val_loss.png - training curves
  - metrics/evaluation_report.json - detailed metrics

This enables:
  - Full experiment tracking and comparison
  - Automatic model versioning
  - Easy rollback if needed
  - Audit trail of all training runs
"""

import json
import logging
import os
import sys
import tempfile
import yaml
from pathlib import Path
from datetime import datetime
import warnings

import lightgbm as lgb
import mlflow
import mlflow.lightgbm
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from sklearn.metrics import (
    mean_absolute_error,
    mean_absolute_percentage_error,
    mean_squared_error,
    r2_score,
)

warnings.filterwarnings("ignore")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
log = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────────────────────
# Configuration
# ─────────────────────────────────────────────────────────────────────────────

DATA_FILE = Path("data/processed/demo_features.csv")
MODEL_DIR = Path("training/models")
PARAMS_FILE = Path("params.yaml")

# MLflow tracking (set via env or use default)
MLFLOW_TRACKING_URI = os.environ.get("MLFLOW_TRACKING_URI", "http://127.0.0.1:5000")
MLFLOW_EXPERIMENT = "demo-cpu-forecast"
MODEL_NAME = "demo-aks-cpu-forecast"

# ─────────────────────────────────────────────────────────────────────────────
# Initialize MLflow
# ─────────────────────────────────────────────────────────────────────────────

mlflow.set_tracking_uri(MLFLOW_TRACKING_URI)

# Create experiment if it doesn't exist
try:
    experiment = mlflow.get_experiment_by_name(MLFLOW_EXPERIMENT)
    if experiment is None:
        exp_id = mlflow.create_experiment(MLFLOW_EXPERIMENT)
        log.info(f"✓ Created MLflow experiment: {MLFLOW_EXPERIMENT} (ID: {exp_id})")
    else:
        exp_id = experiment.experiment_id
        log.info(f"✓ Using existing MLflow experiment: {MLFLOW_EXPERIMENT}")
except Exception as e:
    log.warning(f"MLflow connection issue: {e}. Continuing without tracking.")

# ─────────────────────────────────────────────────────────────────────────────
# Load and split data
# ─────────────────────────────────────────────────────────────────────────────

def load_and_split_data():
    """Load features and split chronologically into train/val/test."""
    log.info(f"Loading features from {DATA_FILE}...")
    
    df = pd.read_csv(DATA_FILE)
    df['timestamp'] = pd.to_datetime(df['timestamp'])
    df = df.sort_values('timestamp').reset_index(drop=True)
    
    n_total = len(df)
    test_days_samples = int(7 * 24 * 60 / 5)    # 7 days at 5min intervals
    val_days_samples = int(7 * 24 * 60 / 5)     # 7 days
    
    # Chronological split (important for time series!)
    idx_train = n_total - test_days_samples - val_days_samples
    idx_val = n_total - test_days_samples
    
    df_train = df.iloc[:idx_train].copy()
    df_val = df.iloc[idx_train:idx_val].copy()
    df_test = df.iloc[idx_val:].copy()
    
    log.info(f"✓ Split data:")
    log.info(f"  Train: {len(df_train)} ({len(df_train)/n_total*100:.1f}%)")
    log.info(f"  Val:   {len(df_val)} ({len(df_val)/n_total*100:.1f}%)")
    log.info(f"  Test:  {len(df_test)} ({len(df_test)/n_total*100:.1f}%)")
    
    # Features and targets
    feature_cols = [col for col in df.columns 
                   if col not in ['timestamp', 'target_aks_cpu_ahead', 'target_queue_depth_ahead']]
    target_col = 'target_aks_cpu_ahead'
    
    X_train = df_train[feature_cols].values
    y_train = df_train[target_col].values
    X_val = df_val[feature_cols].values
    y_val = df_val[target_col].values
    X_test = df_test[feature_cols].values
    y_test = df_test[target_col].values
    
    log.info(f"✓ Features: {len(feature_cols)}")
    log.info(f"  Target: {target_col}")
    
    return (X_train, y_train), (X_val, y_val), (X_test, y_test), feature_cols

# ─────────────────────────────────────────────────────────────────────────────
# Train model with MLflow
# ─────────────────────────────────────────────────────────────────────────────

def train_with_mlflow():
    """Train LightGBM model and log everything to MLflow."""
    
    # Load params
    with open(PARAMS_FILE) as f:
        params_config = yaml.safe_load(f)
    
    model_params = params_config['model']['cpu_forecast']
    
    log.info("Starting training with MLflow logging...")
    
    # Load and split data
    (X_train, y_train), (X_val, y_val), (X_test, y_test), feature_cols = load_and_split_data()
    
    # ───────────────────────────────────────────────────────────────────────────
    # Start MLflow run
    # ───────────────────────────────────────────────────────────────────────────
    
    with mlflow.start_run(experiment_id=exp_id) as run:
        run_id = run.info.run_id
        log.info(f"MLflow run started: {run_id}")
        
        # Log parameters
        mlflow.log_params({
            'model_type': 'LightGBM',
            'n_estimators': model_params['n_estimators'],
            'learning_rate': model_params['learning_rate'],
            'max_depth': model_params['max_depth'],
            'num_leaves': model_params['num_leaves'],
            'metric': model_params['metric'],
        })
        
        # ───────────────────────────────────────────────────────────────────────
        # Create and train model
        # ───────────────────────────────────────────────────────────────────────
        
        log.info("Training LightGBM model...")
        
        train_data = lgb.Dataset(X_train, label=y_train, feature_name=feature_cols)
        val_data = lgb.Dataset(X_val, label=y_val, reference=train_data, feature_name=feature_cols)
        
        model = lgb.train(
            params=model_params,
            train_set=train_data,
            valid_sets=[train_data, val_data],
            num_boost_round=model_params['n_estimators'],
            callbacks=[
                lgb.log_evaluation(period=50),
                lgb.early_stopping(stopping_rounds=20),
            ]
        )
        
        log.info(f"✓ Model trained ({model.num_trees()} trees)")
        
        # ───────────────────────────────────────────────────────────────────────
        # Evaluate on all sets
        # ───────────────────────────────────────────────────────────────────────
        
        y_train_pred = model.predict(X_train)
        y_val_pred = model.predict(X_val)
        y_test_pred = model.predict(X_test)
        
        # Compute metrics
        def compute_metrics(y_true, y_pred, dataset_name):
            mae = mean_absolute_error(y_true, y_pred)
            mape = mean_absolute_percentage_error(y_true, y_pred)
            rmse = np.sqrt(mean_squared_error(y_true, y_pred))
            r2 = r2_score(y_true, y_pred)
            
            log.info(f"{dataset_name} metrics:")
            log.info(f"  MAE:  {mae:.4f}")
            log.info(f"  MAPE: {mape:.4f} ({mape*100:.2f}%)")
            log.info(f"  RMSE: {rmse:.4f}")
            log.info(f"  R²:   {r2:.4f}")
            
            return {'mae': mae, 'mape': mape, 'rmse': rmse, 'r2': r2}
        
        metrics_train = compute_metrics(y_train, y_train_pred, "Train")
        metrics_val = compute_metrics(y_val, y_val_pred, "Validation")
        metrics_test = compute_metrics(y_test, y_test_pred, "Test")
        
        # Log metrics to MLflow
        for suffix, metrics in [('_train', metrics_train), ('_val', metrics_val), ('_test', metrics_test)]:
            for key, val in metrics.items():
                mlflow.log_metric(f'{key}{suffix}', val)
        
        # ───────────────────────────────────────────────────────────────────────
        # Feature importance
        # ───────────────────────────────────────────────────────────────────────
        
        importance = model.feature_importance(importance_type='gain')
        feature_importance_df = pd.DataFrame({
            'feature': feature_cols,
            'importance': importance
        }).sort_values('importance', ascending=False).head(20)
        
        # Plot and log
        fig, ax = plt.subplots(figsize=(10, 6))
        ax.barh(range(len(feature_importance_df)), feature_importance_df['importance'])
        ax.set_yticks(range(len(feature_importance_df)))
        ax.set_yticklabels(feature_importance_df['feature'])
        ax.set_xlabel('Feature Importance (Gain)')
        ax.set_title('Top 20 Features for AKS CPU Forecast')
        plt.tight_layout()
        
        with tempfile.TemporaryDirectory() as tmpdir:
            fig_path = Path(tmpdir) / 'feature_importance.png'
            plt.savefig(fig_path, dpi=100)
            mlflow.log_artifact(str(fig_path), 'plots')
        plt.close()
        
        log.info(f"✓ Logged feature importance plot")
        
        # ───────────────────────────────────────────────────────────────────────
        # Save model
        # ───────────────────────────────────────────────────────────────────────
        
        MODEL_DIR.mkdir(parents=True, exist_ok=True)
        model_path = MODEL_DIR / 'demo_aks_cpu_forecast.pkl'
        model.save_model(str(model_path))
        
        mlflow.log_artifact(str(model_path), 'models')
        log.info(f"✓ Logged model artifact")
        
        # ───────────────────────────────────────────────────────────────────────
        # Log params file and evaluation report
        # ───────────────────────────────────────────────────────────────────────
        
        mlflow.log_artifact(str(PARAMS_FILE), 'config')
        
        eval_report = {
            'timestamp': datetime.now().isoformat(),
            'train_metrics': metrics_train,
            'val_metrics': metrics_val,
            'test_metrics': metrics_test,
            'quality_gate': {
                'test_mape_threshold': 0.20,  # 20% acceptable MAPE
                'passed': metrics_test['mape'] < 0.20,
                'actual_test_mape': metrics_test['mape'],
            }
        }
        
        with tempfile.TemporaryDirectory() as tmpdir:
            report_path = Path(tmpdir) / 'evaluation_report.json'
            with open(report_path, 'w') as f:
                json.dump(eval_report, f, indent=2)
            mlflow.log_artifact(str(report_path), 'metrics')
        
        log.info(f"✓ Logged evaluation report")
        
        # ───────────────────────────────────────────────────────────────────────
        # Register model in MLflow Registry
        # ───────────────────────────────────────────────────────────────────────
        
        quality_passed = eval_report['quality_gate']['passed']
        
        if quality_passed:
            log.info("✓ Quality gate passed!")
            
            model_uri = f"runs:{run_id}/models/demo_aks_cpu_forecast.pkl"
            
            try:
                registered_model = mlflow.register_model(model_uri, MODEL_NAME)
                log.info(f"✓ Registered model: {MODEL_NAME}")
                log.info(f"  Version: {registered_model.version}")
                
                # Transition to 'Staging'
                client = mlflow.tracking.MlflowClient()
                client.transition_model_version_stage(
                    name=MODEL_NAME,
                    version=registered_model.version,
                    stage='Staging'
                )
                log.info(f"✓ Transitioned to Staging")
                
            except Exception as e:
                log.warning(f"Model registration issue: {e}")
        else:
            log.warning("⚠ Quality gate failed - model not registered")
            log.warning(f"  Test MAPE: {metrics_test['mape']:.4f} (threshold: 0.20)")
        
        # ───────────────────────────────────────────────────────────────────────
        # Summary
        # ───────────────────────────────────────────────────────────────────────
        
        log.info("\n" + "="*70)
        log.info("TRAINING SUMMARY")
        log.info("="*70)
        log.info(f"Run ID:           {run_id}")
        log.info(f"Model name:       {MODEL_NAME}")
        log.info(f"Quality gate:     {'PASSED ✓' if quality_passed else 'FAILED ✗'}")
        log.info(f"Test MAPE:        {metrics_test['mape']*100:.2f}%")
        log.info(f"MLflow URI:       {MLFLOW_TRACKING_URI}")
        log.info(f"Model path:       {model_path}")
        log.info("="*70 + "\n")
        
        return run_id, model_path, quality_passed

if __name__ == "__main__":
    run_id, model_path, quality_passed = train_with_mlflow()
    
    # Print results for orchestrator to consume
    print(f"RUN_ID:{run_id}")
    print(f"MODEL_PATH:{model_path}")
    print(f"QUALITY_PASSED:{quality_passed}")
