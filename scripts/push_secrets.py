"""Copy the settings in .env into Prefect Cloud as Secret blocks, so cloud runs can reach Neon and B2.

    uv run python scripts/push_secrets.py

Creates (or updates):
  halden-env           every setting in .env, as one encrypted secret
  halden-github-token  a read-only GitHub token so Prefect can download the private repo
                       (you're asked for it; press Enter to keep the one already saved)

Values never print. Re-run this whenever you change .env or rotate a key.
"""

from __future__ import annotations

import getpass
from pathlib import Path

from dotenv import dotenv_values
from prefect.blocks.system import Secret

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = ["HALDEN_DATABASE_URL", "MLFLOW_DATABASE_URL", "AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY",
            "MLFLOW_S3_ENDPOINT_URL", "MLFLOW_ARTIFACT_ROOT"]


def main():
    values = {k: v for k, v in dotenv_values(ROOT / ".env").items() if v}
    missing = [k for k in REQUIRED if k not in values]
    if missing:
        raise SystemExit(f"Fill these in .env first: {', '.join(missing)}")
    Secret(value=values).save("halden-env", overwrite=True)
    print(f"Saved halden-env ({len(values)} settings: {', '.join(values)})")

    token = getpass.getpass("GitHub token (input hidden; Enter to keep the saved one): ").strip()
    if token:
        Secret(value=token).save("halden-github-token", overwrite=True)
        print("Saved halden-github-token")
    else:
        try:
            Secret.load("halden-github-token")
            print("Kept the saved halden-github-token")
        except ValueError:
            print("No GitHub token saved yet. That's fine only if the repo is public.")


if __name__ == "__main__":
    main()
