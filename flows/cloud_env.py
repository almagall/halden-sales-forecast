"""Connection settings for cloud runs.

On your Mac the pipeline reads .env. Prefect's cloud machines have no .env, so the same settings live
in one Prefect Secret block ("halden-env"), created from your .env by scripts/push_secrets.py.
"""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SECRET_BLOCK = "halden-env"


def load_settings():
    """Use .env when it exists; otherwise fill missing environment variables from the Secret block."""
    if (ROOT / ".env").exists() or os.getenv("HALDEN_DATABASE_URL"):
        return "env"
    from prefect.blocks.system import Secret

    values = Secret.load(SECRET_BLOCK).get()
    for key, value in values.items():
        os.environ.setdefault(key, str(value))
    return "prefect-secret"
