"""Check 3: MLflow logs a dummy run with metadata in Neon and an artifact in Backblaze B2."""

import tempfile
from pathlib import Path

import mlflow
from _env import require, sqlalchemy_url

for var in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "MLFLOW_S3_ENDPOINT_URL"):
    require(var)

mlflow.set_tracking_uri(sqlalchemy_url("MLFLOW_DATABASE_URL"))
EXPERIMENT = "connection-check"
if mlflow.get_experiment_by_name(EXPERIMENT) is None:
    mlflow.create_experiment(EXPERIMENT, artifact_location=f"{require('MLFLOW_ARTIFACT_ROOT')}/{EXPERIMENT}")
mlflow.set_experiment(EXPERIMENT)

with mlflow.start_run(run_name="hello") as run:
    mlflow.log_param("purpose", "connection check")
    mlflow.log_metric("answer", 42)
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / "hello.txt"
        f.write_text("If you can read this in B2, artifacts work.\n")
        mlflow.log_artifact(str(f))
    print(f"OK  run {run.info.run_id}")
    print(f"    artifacts at {run.info.artifact_uri}")
