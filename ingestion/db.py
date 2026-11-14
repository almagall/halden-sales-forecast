"""Neon connection and upsert helpers."""

from __future__ import annotations

import os
from contextlib import contextmanager
from pathlib import Path

import psycopg2
from dotenv import load_dotenv
from psycopg2.extras import execute_values

from .schema import TARGET, columns, create_statements, primary_key

load_dotenv(Path(__file__).resolve().parents[1] / ".env", override=True)


def database_url() -> str:
    url = os.getenv("HALDEN_DATABASE_URL", "").strip()
    if not url:
        raise SystemExit("Missing HALDEN_DATABASE_URL in .env (see .env.example)")
    return url


@contextmanager
def connect():
    conn = psycopg2.connect(database_url())
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def ensure_tables(conn):
    with conn.cursor() as cur:
        for stmt in create_statements():
            cur.execute(stmt)


def upsert(conn, sim_table: str, rows: list[dict], page_size: int = 2000) -> int:
    """Insert or update rows by primary key, the way an incremental CRM sync lands data."""
    if not rows:
        return 0
    table = TARGET[sim_table]
    cols = columns(table)
    pk = primary_key(table)
    updates = [c for c in cols if c not in pk]
    set_clause = ", ".join([f"{c} = excluded.{c}" for c in updates] + ["_synced_at = now()"])
    sql = f"insert into {table} ({', '.join(cols)}) values %s on conflict ({', '.join(pk)}) do update set {set_clause}"
    values = [tuple(r.get(c) for c in cols) for r in rows]
    with conn.cursor() as cur:
        execute_values(cur, sql, values, page_size=page_size)
    return len(values)
