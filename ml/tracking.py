"""MLflow setup: run metadata in Neon (mlflow database), model files in Backblaze B2."""

from __future__ import annotations

import os

os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")
os.environ.setdefault("MLFLOW_DISABLE_TELEMETRY", "true")

import mlflow
from mlflow import MlflowClient

from .config import EXPERIMENT, MODEL_NAME
from .data import ROOT  # noqa: F401  (loads .env)


def setup() -> MlflowClient:
    uri = os.getenv("MLFLOW_TRACKING_URI")  # override (e.g. local sqlite for tests)
    if not uri:
        db = os.getenv("MLFLOW_DATABASE_URL", "").strip()
        if not db:
            raise SystemExit("Missing MLFLOW_DATABASE_URL in .env")
        uri = db.replace("postgresql://", "postgresql+psycopg2://", 1)
    mlflow.set_tracking_uri(uri)
    mlflow.set_registry_uri(uri)
    if mlflow.get_experiment_by_name(EXPERIMENT) is None:
        root = os.getenv("MLFLOW_ARTIFACT_ROOT", "").rstrip("/")
        mlflow.create_experiment(EXPERIMENT, artifact_location=f"{root}/{EXPERIMENT}" if root else None)
    mlflow.set_experiment(EXPERIMENT)
    return MlflowClient()


def production_version(client: MlflowClient):
    try:
        return client.get_model_version_by_alias(MODEL_NAME, "production")
    except mlflow.exceptions.MlflowException:  # no registered model or alias yet
        return None


def load_production(client: MlflowClient):
    v = production_version(client)
    if v is None:
        raise SystemExit("No production model yet. Run: uv run python -m ml.train")
    return mlflow.sklearn.load_model(f"models:/{MODEL_NAME}@production"), v
