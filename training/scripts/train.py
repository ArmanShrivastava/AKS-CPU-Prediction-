'''
DVC → Processed Data
        ↓
train.py
        ↓
LightGBM Training
        ↓
Metrics + Artifacts → MLflow
        ↓
Quality Gate Check
        ↓
If Passed:
    Register Model in MLflow Registry
        ↓
Airflow Deploy/KServe

'''
import json
import logging
import sys
import os
import tempfile
from pathlib import Path

import lightgbm as lgb
import mlflow
import mlflow.lightgbm
import numpy as np
import pandas as pd
import yaml

from mlflow.tracking import MlflowClient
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

# ------------------------------------------------------------------------------
# Load configuration
# ------------------------------------------------------------------------------

with open("params.yaml") as f:
    config = yaml.safe_load(f)

CPU_MODEL_PARAMS = config["model"]["cpu_forecast"]

GATE_MAPE  = config["gating"]["mape_threshold"]
GATE_MAE   = config["gating"]["mae_threshold"]

# ------------------------------------------------------------------------------
# MLflow Configuration
# ------------------------------------------------------------------------------

MLFLOW_URI  = os.environ.get("MLFLOW_TRACKING_URI", "http://localhost:4000")
EXPERIMENT  = os.environ.get("MLFLOW_EXPERIMENT",   "cpu-forecast")
TARGET_COL  = "target_cpu_15m"
MODEL_NAME  = "cpu-forecast-model"

# ------------------------------------------------------------------------------
# Output directory — cross-platform
# Honour explicit MLFLOW_OUTPUT_DIR env var, otherwise:
#   Linux/Mac  → /tmp
#   Windows    → %TEMP%  (e.g. C:\Users\<user>\AppData\Local\Temp)
# ------------------------------------------------------------------------------

OUTPUT_DIR = Path(
    os.environ.get(
        "MLFLOW_OUTPUT_DIR",
        "/tmp" if os.name != "nt" else os.environ.get("TEMP", tempfile.gettempdir())
    )
)
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

log.info(f"Output directory: {OUTPUT_DIR}")

# Set tracking URI globally — must happen before ANY mlflow/MlflowClient call
mlflow.set_tracking_uri(MLFLOW_URI)

# ------------------------------------------------------------------------------
# Ensure experiment exists — single source of truth
#
# Use ONLY mlflow.set_experiment() which handles create-or-get internally
# and returns the authoritative Experiment object, avoiding the dual-client
# race condition that caused: RESOURCE_DOES_NOT_EXIST: No Experiment with id=1
# ------------------------------------------------------------------------------

def get_or_create_experiment(name: str) -> str:
    """
    Create or retrieve an MLflow experiment by name.
    Returns the experiment_id as a string.
    Raises RuntimeError if the server cannot be reached or the ID is invalid.
    """
    experiment = mlflow.set_experiment(name)
    exp_id     = experiment.experiment_id

    # Re-verify the ID actually exists on the server right now.
    # If this fails, the MLflow server is not persisting state.
    verify_client = MlflowClient(tracking_uri=MLFLOW_URI)
    verified      = verify_client.get_experiment(exp_id)

    if verified is None:
        raise RuntimeError(
            f"Experiment '{name}' was created with id={exp_id} but cannot "
            f"be fetched back from the server at {MLFLOW_URI}. "
            f"Ensure MLflow is started with a persistent backend, e.g.: "
            f"mlflow server "
            f"--backend-store-uri postgresql://mlflow:<pw>@localhost/mlflow "
            f"--default-artifact-root ./mlruns "
            f"--host 0.0.0.0 --port 4000"
        )

    log.info(f"MLflow tracking URI  : {MLFLOW_URI}")
    log.info(f"MLflow experiment    : {name}")
    log.info(f"MLflow experiment ID : {exp_id} (verified)")

    return exp_id


# Resolve experiment ID at module level — fails fast before any data loading
EXPERIMENT_ID = get_or_create_experiment(EXPERIMENT)

# Single shared MlflowClient for all registry operations
client = MlflowClient(tracking_uri=MLFLOW_URI)

# ------------------------------------------------------------------------------
# Data Loading
# ------------------------------------------------------------------------------

def load_splits():
    base   = Path("data/processed")
    splits = {}

    for name in ["train", "val", "test"]:
        path = base / f"{name}.parquet"

        if not path.exists():
            raise FileNotFoundError(
                f"{path} not found. Run: dvc repro"
            )

        splits[name] = pd.read_parquet(path)
        log.info(f"Loaded {name}: {len(splits[name]):,} rows")

    return splits["train"], splits["val"], splits["test"]

# ------------------------------------------------------------------------------
# Feature Selection
# ------------------------------------------------------------------------------

def get_feature_columns(df, target_col):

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

# ------------------------------------------------------------------------------
# Metrics
# ------------------------------------------------------------------------------

def compute_all_metrics(y_true, y_pred, prefix):

    mape = mean_absolute_percentage_error(y_true, y_pred)
    mae  = mean_absolute_error(y_true, y_pred)
    rmse = np.sqrt(mean_squared_error(y_true, y_pred))
    r2   = 1 - (
        np.sum((y_true - y_pred) ** 2)
        / np.sum((y_true - y_true.mean()) ** 2)
    )

    return {
        f"{prefix}_mape": float(mape),
        f"{prefix}_mae":  float(mae),
        f"{prefix}_rmse": float(rmse),
        f"{prefix}_r2":   float(r2),
    }

# ------------------------------------------------------------------------------
# Quality Gate
# ------------------------------------------------------------------------------

def check_model_gate(test_mape, test_mae):

    mape_pass = test_mape < GATE_MAPE
    mae_pass  = test_mae  < GATE_MAE

    log.info("Gate check:")
    log.info(
        f"  MAPE : {test_mape:.4f} < {GATE_MAPE} "
        f"→ {'PASS' if mape_pass else 'FAIL'}"
    )
    log.info(
        f"  MAE  : {test_mae:.4f}  < {GATE_MAE}  "
        f"→ {'PASS' if mae_pass else 'FAIL'}"
    )

    return mape_pass and mae_pass

# ------------------------------------------------------------------------------
# Output writer — cross-platform /tmp equivalent
# ------------------------------------------------------------------------------

def write_outputs(run_id: str, model_version: int, gate_passed: bool):
    """Write pipeline outputs to OUTPUT_DIR (cross-platform)."""

    (OUTPUT_DIR / "run_id.txt").write_text(run_id)
    (OUTPUT_DIR / "gate_passed.txt").write_text(str(gate_passed).lower())

    if gate_passed:
        (OUTPUT_DIR / "model_version.txt").write_text(str(model_version))
        (OUTPUT_DIR / "model_uri.txt").write_text(
            f"models:/{MODEL_NAME}/{model_version}"
        )

    log.info(f"Outputs written to {OUTPUT_DIR}")
    log.info(f"  run_id       : {run_id}")
    log.info(f"  gate_passed  : {gate_passed}")

    if gate_passed:
        log.info(f"  model_version: {model_version}")
        log.info(f"  model_uri    : models:/{MODEL_NAME}/{model_version}")

# ------------------------------------------------------------------------------
# Main Training
# ------------------------------------------------------------------------------

def main():

    train, val, test = load_splits()

    feature_cols = get_feature_columns(train, TARGET_COL)

    X_train, y_train = train[feature_cols], train[TARGET_COL]
    X_val,   y_val   = val[feature_cols],   val[TARGET_COL]
    X_test,  y_test  = test[feature_cols],  test[TARGET_COL]

    log.info(f"X_train shape: {X_train.shape}")

    # --------------------------------------------------------------------------
    # Start MLflow Run
    # experiment_id passed explicitly — never rely on ambient fluent state alone
    # --------------------------------------------------------------------------

    with mlflow.start_run(experiment_id=EXPERIMENT_ID) as run:

        run_id = run.info.run_id

        log.info(f"MLflow run ID : {run_id}")
        log.info(
            f"MLflow UI     : {MLFLOW_URI}/#/experiments/"
            f"{EXPERIMENT_ID}/runs/{run_id}"
        )

        # ----------------------------------------------------------------------
        # Log Parameters
        # ----------------------------------------------------------------------

        mlflow.log_params({
            **CPU_MODEL_PARAMS,
            "target_col": TARGET_COL,
            "n_features": len(feature_cols),
            "train_rows": len(train),
            "val_rows":   len(val),
            "test_rows":  len(test),
            "gate_mape":  GATE_MAPE,
            "gate_mae":   GATE_MAE,
            "git_sha":    os.environ.get("GIT_SHA", "local"),
        })

        mlflow.log_artifact("params.yaml", artifact_path="config")

        # ----------------------------------------------------------------------
        # Train Model
        # ----------------------------------------------------------------------

        log.info("Starting LightGBM training...")

        model = lgb.LGBMRegressor(**CPU_MODEL_PARAMS)

        model.fit(
            X_train,
            y_train,
            eval_set=[(X_val, y_val)],
            eval_metric="mape",
            callbacks=[
                lgb.early_stopping(stopping_rounds=50, verbose=False),
                lgb.log_evaluation(period=100),
            ],
        )

        log.info(
            f"Training complete. Best iteration: {model.best_iteration_}"
        )

        mlflow.log_param("best_iteration", model.best_iteration_)

        # ----------------------------------------------------------------------
        # Metrics
        # ----------------------------------------------------------------------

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

        # ----------------------------------------------------------------------
        # Feature Importance
        # ----------------------------------------------------------------------

        fi_df = pd.DataFrame({
            "feature":    feature_cols,
            "importance": model.feature_importances_,
        }).sort_values("importance", ascending=False)

        fi_df.to_csv("feature_importance.csv", index=False)
        mlflow.log_artifact("feature_importance.csv", artifact_path="analysis")

        # ----------------------------------------------------------------------
        # Feature Column Artifact
        # ----------------------------------------------------------------------

        with open("feature_cols.json", "w") as f:
            json.dump(feature_cols, f, indent=2)

        mlflow.log_artifact("feature_cols.json", artifact_path="config")

        # ----------------------------------------------------------------------
        # Quality Gate
        # ----------------------------------------------------------------------

        gate_pass = check_model_gate(test_mape, test_mae)

        mlflow.set_tags({
            "gate_passed": str(gate_pass),
            "target":      TARGET_COL,
            "framework":   "lightgbm",
            "environment": os.environ.get("ENVIRONMENT", "development"),
        })

        # ----------------------------------------------------------------------
        # Register Model
        # ----------------------------------------------------------------------

        if gate_pass:

            log.info("Gate PASSED — registering model...")

            signature = mlflow.models.infer_signature(
                X_train.iloc[:100],
                model.predict(X_train.iloc[:100])
            )

            mlflow.lightgbm.log_model(
                lgb_model=model,
                artifact_path="model",
                signature=signature,
                input_example=X_test.iloc[:5],
                registered_model_name=MODEL_NAME,
            )

            # get_latest_versions with stages=["None"] is deprecated in
            # MLflow 2.9+. Use search_model_versions instead.
            results = client.search_model_versions(
                filter_string=f"name='{MODEL_NAME}'",
                order_by=["version_number DESC"],
                max_results=1,
            )

            latest_version = int(results[0].version)

            # ----------------------------------------------------------------------
            # Move Newly Registered Model -> Staging
            # ----------------------------------------------------------------------
            
            client.transition_model_version_stage(
                name=MODEL_NAME,
                version=latest_version,
                stage="Staging",
            )
            
            log.info(
                f"Model version {latest_version} moved to Staging"
            )
            log.info(f"Registered as version {latest_version}")
            log.info(
                f"Model Registry UI: {MLFLOW_URI}/#/models/{MODEL_NAME}"
            )

            write_outputs(run_id, latest_version, gate_pass)

        else:

            log.error("Gate FAILED — model NOT registered")

            write_outputs(run_id, -1, gate_pass)

            sys.exit(1)

# ------------------------------------------------------------------------------
# Entry
# ------------------------------------------------------------------------------

if __name__ == "__main__":

    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass

    main()