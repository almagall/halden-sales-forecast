"""Open MLflow's web dashboard on this project's runs (metadata in Neon, files in Backblaze).

    uv run python scripts/mlflow_ui.py     # then open http://127.0.0.1:5000  (Ctrl+C to stop)
"""

import subprocess
import sys

from _env import sqlalchemy_url

uri = sqlalchemy_url("MLFLOW_DATABASE_URL")
print("MLflow UI at http://127.0.0.1:5000  (Ctrl+C to stop)")
sys.exit(subprocess.call([sys.executable, "-m", "mlflow", "ui", "--backend-store-uri", uri, "--port", "5000"]))
