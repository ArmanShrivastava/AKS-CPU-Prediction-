"""
Production-grade MLflow model promotion script.

Purpose:
- Promote latest validated Staging model to Production
- Archive previous Production versions
- Add validations, logging, retries, and safety checks

Usage:
    python training/scripts/promote_model.py

Environment Variables:
    MLFLOW_TRACKING_URI=http://localhost:5000
    MODEL_NAME=cpu-forecast

Recommended Flow:
    Train -> Register -> Staging -> Validation -> Production
"""

import logging
import os
import sys
import time
from typing import Optional

import mlflow
from mlflow.entities.model_registry import ModelVersion
from mlflow.exceptions import MlflowException
from mlflow.tracking import MlflowClient


# -----------------------------------------------------------------------------
# Configuration
# -----------------------------------------------------------------------------

MLFLOW_URI = os.getenv("MLFLOW_TRACKING_URI", "http://localhost:4000")
MODEL_NAME = os.getenv("MODEL_NAME", "cpu-forecast-model")

MAX_RETRIES = 3
RETRY_DELAY_SECONDS = 5


# -----------------------------------------------------------------------------
# Logging
# -----------------------------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)

logger = logging.getLogger(__name__)


# -----------------------------------------------------------------------------
# MLflow Client Setup
# -----------------------------------------------------------------------------

mlflow.set_tracking_uri(MLFLOW_URI)
client = MlflowClient()


# -----------------------------------------------------------------------------
# Helper Functions
# -----------------------------------------------------------------------------

def retry(operation_name):
    """
    Retry decorator for transient MLflow/API failures.
    """

    def decorator(func):
        def wrapper(*args, **kwargs):
            for attempt in range(1, MAX_RETRIES + 1):
                try:
                    return func(*args, **kwargs)

                except Exception as ex:
                    logger.warning(
                        f"{operation_name} failed "
                        f"(attempt {attempt}/{MAX_RETRIES}): {ex}"
                    )

                    if attempt == MAX_RETRIES:
                        logger.error(
                            f"{operation_name} failed after retries."
                        )
                        raise

                    time.sleep(RETRY_DELAY_SECONDS)

        return wrapper

    return decorator


@retry("Fetch Staging Model")
def get_latest_staging_model() -> Optional[ModelVersion]:
    """
    Fetch latest model version in Staging.
    """

    versions = client.get_latest_versions(
        MODEL_NAME,
        stages=["Staging"],
    )

    if not versions:
        return None

    return versions[0]


@retry("Fetch Production Models")
def get_production_models():
    """
    Fetch current Production models.
    """

    return client.get_latest_versions(
        MODEL_NAME,
        stages=["Production"],
    )


@retry("Archive Production Model")
def archive_model(version: str):
    """
    Archive an existing Production model.
    """

    client.transition_model_version_stage(
        name=MODEL_NAME,
        version=version,
        stage="Archived",
    )


@retry("Promote Model")
def promote_model(version: str):
    """
    Promote model version to Production.
    """

    client.transition_model_version_stage(
        name=MODEL_NAME,
        version=version,
        stage="Production",
        archive_existing_versions=False,
    )


# -----------------------------------------------------------------------------
# Main Execution
# -----------------------------------------------------------------------------

def main():
    logger.info("Starting model promotion workflow")

    logger.info(f"MLflow Tracking URI: {MLFLOW_URI}")
    logger.info(f"Model Name: {MODEL_NAME}")

    # -------------------------------------------------------------------------
    # Validate Model Exists
    # -------------------------------------------------------------------------

    try:
        client.get_registered_model(MODEL_NAME)

    except MlflowException:
        logger.error(f"Registered model '{MODEL_NAME}' does not exist.")
        sys.exit(1)

    # -------------------------------------------------------------------------
    # Fetch Latest Staging Version
    # -------------------------------------------------------------------------

    staging_model = get_latest_staging_model()

    if staging_model is None:
        logger.warning("No model found in Staging.")
        logger.info("Nothing to promote.")
        sys.exit(0)

    logger.info(
        f"Latest Staging model found | "
        f"Version={staging_model.version} | "
        f"RunID={staging_model.run_id}"
    )

    # -------------------------------------------------------------------------
    # Archive Existing Production Versions
    # -------------------------------------------------------------------------

    production_models = get_production_models()

    if production_models:
        logger.info(
            f"Found {len(production_models)} "
            f"existing Production model(s)"
        )

    for model in production_models:
        logger.info(
            f"Archiving Production model version "
            f"{model.version}"
        )

        archive_model(model.version)

        logger.info(
            f"Archived Production version {model.version}"
        )

    # -------------------------------------------------------------------------
    # Promote Staging -> Production
    # -------------------------------------------------------------------------

    logger.info(
        f"Promoting Staging version "
        f"{staging_model.version} to Production"
    )

    promote_model(staging_model.version)

    logger.info(
        f"SUCCESS: Version {staging_model.version} "
        f"is now in Production"
    )


# -----------------------------------------------------------------------------
# Entry Point
# -----------------------------------------------------------------------------

if __name__ == "__main__":
    main()