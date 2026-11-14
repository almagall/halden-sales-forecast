"""Check 2: Prefect Cloud runs a flow that reads one row from Neon.

Run `uv run prefect cloud login` once first, then `uv run python scripts/check_prefect.py`
and confirm the run shows up under Runs in Prefect Cloud.
"""

from _env import sqlalchemy_url
from prefect import flow, get_run_logger, task
from sqlalchemy import create_engine, text


@task(retries=1)
def read_one_row() -> str:
    engine = create_engine(sqlalchemy_url("HALDEN_DATABASE_URL"))
    with engine.connect() as conn:
        return conn.execute(text("select 'neon says hello at ' || now()::text")).scalar_one()


@flow(name="connection-check")
def connection_check() -> str:
    msg = read_one_row()
    get_run_logger().info(msg)
    return msg


if __name__ == "__main__":
    print("OK ", connection_check())
