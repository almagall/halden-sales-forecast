"""Run dbt against Neon using the connection string in .env.

    uv run python -m flows.run_dbt build          # models + tests
    uv run python -m flows.run_dbt run -s marts   # any dbt command and arguments

Prefect flows call `run_dbt([...])` the same way.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
DBT_DIR = ROOT / "dbt"


def _set_dbt_env():
    load_dotenv(ROOT / ".env", override=True)
    url = os.getenv("HALDEN_DATABASE_URL", "").strip()
    if not url:
        raise SystemExit("Missing HALDEN_DATABASE_URL in .env")
    u = urlparse(url)
    query = parse_qs(u.query)
    os.environ.update(
        DBT_HOST=u.hostname or "localhost",
        DBT_PORT=str(u.port or 5432),
        DBT_USER=unquote(u.username or ""),
        DBT_PASSWORD=unquote(u.password or ""),
        DBT_DBNAME=u.path.lstrip("/"),
        DBT_SSLMODE=query.get("sslmode", ["prefer"])[0],
    )


def run_dbt(args: list[str]) -> bool:
    _set_dbt_env()
    from dbt.cli.main import dbtRunner

    result = dbtRunner().invoke([*args, "--project-dir", str(DBT_DIR), "--profiles-dir", str(DBT_DIR)])
    return bool(result.success)


if __name__ == "__main__":
    sys.exit(0 if run_dbt(sys.argv[1:] or ["build"]) else 1)
