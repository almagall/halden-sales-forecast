"""Read marts from Neon and write model outputs to the ml schema."""

from __future__ import annotations

import os
from pathlib import Path

import pandas as pd
import sqlalchemy as sa
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env", override=True)

_engine = None


def engine() -> sa.Engine:
    global _engine
    if _engine is None:
        url = os.getenv("HALDEN_DATABASE_URL", "").strip()
        if not url:
            raise SystemExit("Missing HALDEN_DATABASE_URL in .env")
        _engine = sa.create_engine(url.replace("postgresql://", "postgresql+psycopg2://", 1), pool_pre_ping=True)
    return _engine


def read(sql: str, **params) -> pd.DataFrame:
    with engine().connect() as conn:
        return pd.read_sql(sa.text(sql), conn, params=params)


def load_snapshots() -> pd.DataFrame:
    df = read("select * from marts.fct_deal_snapshots")
    for c in ("snapshot_week", "quarter_start", "quarter_end", "close_date"):
        df[c] = pd.to_datetime(df[c])
    df["outcome_known_at"] = pd.to_datetime(df["outcome_known_at"], utc=True)
    df["snapshot_at"] = df["snapshot_week"].dt.tz_localize("UTC")
    return df


def load_deals() -> pd.DataFrame:
    df = read("select * from marts.fct_deals")
    df["created_at"] = pd.to_datetime(df["created_at"], utc=True)
    df["closed_at"] = pd.to_datetime(df["closed_at"], utc=True)
    df["close_date"] = pd.to_datetime(df["close_date"])
    return df


def load_transitions() -> pd.DataFrame:
    df = read("select deal_id, owner_id, from_stage_id, advanced, exited_at from marts.fct_stage_transitions")
    df["exited_at"] = pd.to_datetime(df["exited_at"], utc=True)
    return df


def load_quotas() -> pd.DataFrame:
    return read("select quarter, sum(quota_amount) as quota from marts.fct_quota_attainment group by quarter")


def load_team_quotas() -> pd.DataFrame:
    return read("select quarter, team, sum(quota_amount) as quota from marts.fct_quota_attainment group by quarter, team")


def _sql_type(series: pd.Series) -> str:
    if pd.api.types.is_bool_dtype(series):
        return "boolean"
    if pd.api.types.is_integer_dtype(series):
        return "bigint"
    if pd.api.types.is_float_dtype(series):
        return "double precision"
    if pd.api.types.is_datetime64_any_dtype(series):
        return "timestamptz"
    return "text"


def replace_rows(df: pd.DataFrame, table: str, where: str | None = None, params: dict | None = None):
    """Delete matching rows (or all rows) from ml.<table>, then append df. Creates the table if needed,
    and adds any new columns (so adding a column in Python doesn't break existing tables)."""
    eng = engine()
    with eng.begin() as conn:
        conn.execute(sa.text("create schema if not exists ml"))
        exists = conn.execute(sa.text("select to_regclass(:t) is not null"), {"t": f"ml.{table}"}).scalar()
        if exists:
            have = set(
                conn.execute(
                    sa.text("select column_name from information_schema.columns where table_schema = 'ml' and table_name = :t"),
                    {"t": table},
                ).scalars()
            )
            for col in df.columns:
                if col not in have:
                    conn.execute(sa.text(f'alter table ml.{table} add column "{col}" {_sql_type(df[col])}'))
            conn.execute(sa.text(f"delete from ml.{table}" + (f" where {where}" if where else "")), params or {})
        df.to_sql(table, conn, schema="ml", if_exists="append", index=False, chunksize=5000, method="multi")
