
'''
training/scripts/train.py

Trains LightGBM models for CPU saturation and queue depth forecasting.
Logs EVERYTHING to MLflow: params, metrics, model, artifacts.
Registers the model only if it passes the quality gate.

How to run locally (with MLflow port-forwarded):
    export MLFLOW_TRACKING_URI=http://localhost:5000
    python training/scripts/train.py

How it runs in Airflow (inside AKS pod):
    MLFLOW_TRACKING_URI is set via Kubernetes secret
    No port-forwarding needed — direct cluster DNS
'''

import json
import logging
import os
import sys
from pathlib import Path

import lightgbm as lgb
import mlflow
import mlflow.lightgbm
import numpy as np
import pandas as pd
import yaml
from sklearn.metrics import (
    mean_absolute_error,
    mean_absolute_percentage_error,
    mean_squared_error,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
log = logging.getLogger(__name__)

# ── Load all configuration from params.yaml ────────────────────────────────────
with open("params.yaml") as f:
    config = yaml.safe_load(f)

CPU_MODEL_PARAMS = config["model"]["cpu_forecast"]
GATE_MAPE        = config["gating"]["mape_threshold"]
GATE_MAE         = config["gating"]["mae_threshold"]

# ── MLflow configuration ───────────────────────────────────────────────────────
MLFLOW_URI   = os.environ.get("MLFLOW_TRACKING_URI", "http://localhost:5000")
EXPERIMENT   = os.environ.get("MLFLOW_EXPERIMENT_NAME", "sms-aiop-cpu-forecast")
MODEL_NAME   = "sms-aiop-cpu-forecast"
TARGET_COL   = "target_cpu_15m"

mlflow.set_tracking_uri(MLFLOW_URI)
mlflow.set_experiment(EXPERIMENT)

log.info(f"MLflow tracking URI: {MLFLOW_URI}")
log.info(f"MLflow experiment: {EXPERIMENT}")


def load_splits():
    """Load all three splits from DVC-managed Parquet files."""
    base = Path("data/processed")
    splits = {}
    for name in ["train", "val", "test"]:
        path = base / f"{name}.parquet"
        if not path.exists():
            raise FileNotFoundError(
                f"{path} not found. Run the DVC pipeline first: dvc repro"
            )
        splits[name] = pd.read_parquet(path)
        log.info(f"Loaded {name}: {len(splits[name]):,} rows")
    return splits["train"], splits["val"], splits["test"]


def get_feature_columns(df, target_col):
    """
    Get all feature columns excluding targets and timestamp.

    This list must be IDENTICAL between training and serving.
    We save it as an artifact so the serving code can load it.
    """
    exclude = {
        target_col,
        "target_queue_depth_30m",
        "timestamp",
    }
    feature_cols = [
        col for col in df.columns
        if col not in exclude
        and df[col].dtype not in [object]
    ]
    log.info(f"Feature count: {len(feature_cols)}")
    return feature_cols


def compute_all_metrics(y_true, y_pred, prefix):
    """Compute multiple metrics at once. Prefix avoids name collisions."""
    mape = mean_absolute_percentage_error(y_true, y_pred)
    mae  = mean_absolute_error(y_true, y_pred)
    rmse = np.sqrt(mean_squared_error(y_true, y_pred))
    r2   = 1 - (np.sum((y_true - y_pred)**2) / np.sum((y_true - y_true.mean())**2))

    return {
        f"{prefix}_mape": float(mape),
        f"{prefix}_mae":  float(mae),
        f"{prefix}_rmse": float(rmse),
        f"{prefix}_r2":   float(r2),
    }


def check_model_gate(test_mape, test_mae):
    """
    Quality gate: should we register this model?

    Gate logic:
    - MAPE (Mean Absolute Percentage Error): primary metric
      Example: MAPE=0.12 means predictions are off by 12% on average
    - MAE (Mean Absolute Error): secondary metric
      Example: MAE=3.5 means predictions are off by 3.5 CPU percentage points

    Both must pass. Either failing rejects the model.
    """
    mape_pass = test_mape < GATE_MAPE
    mae_pass  = test_mae  < GATE_MAE

    log.info(f"Gate check:")
    log.info(f"  MAPE: {test_mape:.4f} < {GATE_MAPE} → {'PASS' if mape_pass else 'FAIL'}")
    log.info(f"  MAE:  {test_mae:.4f} < {GATE_MAE}  → {'PASS' if mae_pass else 'FAIL'}")

    return mape_pass and mae_pass


def main():
    train, val, test = load_splits()
    feature_cols = get_feature_columns(train, TARGET_COL)

    X_train, y_train = train[feature_cols], train[TARGET_COL]
    X_val,   y_val   = val[feature_cols],   val[TARGET_COL]
    X_test,  y_test  = test[feature_cols],  test[TARGET_COL]

    log.info(f"X_train shape: {X_train.shape}")

    # ── Start MLflow run ────────────────────────────────────────────────────────
    with mlflow.start_run() as run:
        run_id = run.info.run_id
        log.info(f"MLflow run ID: {run_id}")
        log.info(f"MLflow UI: {MLFLOW_URI}/#/experiments/1/runs/{run_id}")

        # ── Log all hyperparameters ─────────────────────────────────────────────
        # mlflow.log_params takes a dict — logs all at once
        mlflow.log_params({
            **CPU_MODEL_PARAMS,                          # all LightGBM params
            "target_col":       TARGET_COL,
            "n_features":       len(feature_cols),
            "train_rows":       len(train),
            "val_rows":         len(val),
            "test_rows":        len(test),
            "gate_mape":        GATE_MAPE,
            "gate_mae":         GATE_MAE,
            "git_sha":          os.environ.get("GIT_SHA", "local"),
        })

        # Log params.yaml as an artifact — ensures full reproducibility
        # Anyone with this run_id can download params.yaml and reproduce exactly
        mlflow.log_artifact("params.yaml", artifact_path="config")

        # ── Train model with early stopping ────────────────────────────────────
        # early_stopping: stop if validation MAPE doesn't improve for 50 rounds
        # This prevents overfitting and saves compute
        log.info("Starting LightGBM training...")

        model = lgb.LGBMRegressor(**CPU_MODEL_PARAMS)
        model.fit(
            X_train, y_train,
            eval_set=[(X_val, y_val)],
            eval_metric="mape",
            callbacks=[
                lgb.early_stopping(stopping_rounds=50, verbose=False),
                lgb.log_evaluation(period=100),
            ],
        )

        log.info(f"Training complete. Best iteration: {model.best_iteration_}")
        mlflow.log_param("best_iteration", model.best_iteration_)

        # ── Evaluate on all splits and log metrics ─────────────────────────────
        all_metrics = {}
        for split_name, X, y in [
            ("train", X_train, y_train),
            ("val",   X_val,   y_val),
            ("test",  X_test,  y_test),
        ]:
            preds   = model.predict(X)
            metrics = compute_all_metrics(y, preds, split_name)
            all_metrics.update(metrics)
            log.info(f"{split_name} metrics: {metrics}")

        mlflow.log_metrics(all_metrics)

        test_mape = all_metrics["test_mape"]
        test_mae  = all_metrics["test_mae"]

        # ── Feature importance artifact ────────────────────────────────────────
        fi_df = pd.DataFrame({
            "feature":    feature_cols,
            "importance": model.feature_importances_,
        }).sort_values("importance", ascending=False)

        fi_df.to_csv("feature_importance.csv", index=False)
        mlflow.log_artifact("feature_importance.csv", artifact_path="analysis")

        top10 = fi_df.head(10).to_dict(orient="records")
        log.info(f"Top 10 features: {[f['feature'] for f in top10]}")

        # ── Feature column list artifact ───────────────────────────────────────
        # CRITICAL: serving code must use the EXACT same feature list
        # Save it here so serving code loads it from the model artifact
        with open("feature_cols.json", "w") as f:
            json.dump(feature_cols, f, indent=2)
        mlflow.log_artifact("feature_cols.json", artifact_path="config")

        # ── Set tags for filtering in MLflow UI ───────────────────────────────
        gate_pass = check_model_gate(test_mape, test_mae)
        mlflow.set_tags({
            "gate_passed":    str(gate_pass),
            "target":         TARGET_COL,
            "framework":      "lightgbm",
            "environment":    os.environ.get("ENVIRONMENT", "development"),
        })

        # ── Register model if gate passes ──────────────────────────────────────
        if gate_pass:
            log.info("Gate PASSED — registering model...")

            # Log the model with signature and input example
            # Signature captures input/output schema — used by KServe for validation
            signature = mlflow.models.infer_signature(
                X_train.iloc[:100],
                model.predict(X_train.iloc[:100])
            )

            # log_model uploads the model to artifact store AND creates a run artifact
            mlflow.lightgbm.log_model(
                lgb_model=model,
                artifact_path="model",
                signature=signature,
                input_example=X_test.iloc[:5],
                registered_model_name=MODEL_NAME,
            )

            # Get the registered version number
            from mlflow.tracking import MlflowClient
            client = MlflowClient()
            versions = client.get_latest_versions(MODEL_NAME, stages=["None"])
            latest_version = max(int(v.version) for v in versions)

            log.info(f"Registered as version {latest_version}")
            log.info(f"MLflow UI: {MLFLOW_URI}/#/models/{MODEL_NAME}")

            # Write outputs for downstream Airflow tasks
            Path("/tmp/run_id.txt").write_text(run_id)
            Path("/tmp/model_version.txt").write_text(str(latest_version))
            Path("/tmp/model_uri.txt").write_text(f"models:/{MODEL_NAME}/{latest_version}")
            Path("/tmp/gate_passed.txt").write_text("true")

            log.info(f"Outputs written to /tmp/")

        else:
            log.error("Gate FAILED — model NOT registered")
            Path("/tmp/gate_passed.txt").write_text("false")
            # Exit with code 1 — this causes Airflow to mark the task as failed
            sys.exit(1)


if __name__ == "__main__":
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass
    main()
