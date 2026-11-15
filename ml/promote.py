"""Point the production alias at a registered model version (after reviewing it in MLflow).

    uv run python -m ml.promote --version 5
    uv run python -m ml.promote --version 2 --reason "roll back: v5 under-forecast Q4"

The next scoring run (or the next weekly flow) uses the new production model.
"""

from __future__ import annotations

import argparse

import pandas as pd
import sqlalchemy as sa

from .config import MODEL_NAME
from .data import engine
from .tracking import production_version, setup


def promote(version: int, reason: str = "manual promotion") -> str:
    client = setup()
    client.get_model_version(MODEL_NAME, str(version))  # fails clearly if it doesn't exist
    old = production_version(client)
    client.set_registered_model_alias(MODEL_NAME, "production", str(version))
    with engine().begin() as conn:
        conn.execute(sa.text("update ml.model_versions set promoted = (version = :v)"), {"v": version})
        conn.execute(
            sa.text("update ml.model_versions set decision = :d where version = :v"),
            {"v": version, "d": f"{reason} ({pd.Timestamp.now(tz='UTC'):%Y-%m-%d})"},
        )
    return f"production: v{old.version if old else '-'} -> v{version}"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", type=int, required=True)
    ap.add_argument("--reason", default="manual promotion")
    args = ap.parse_args()
    print(promote(args.version, args.reason))


if __name__ == "__main__":
    main()
