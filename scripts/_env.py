"""Shared helper: load .env and build SQLAlchemy URLs from Neon connection strings."""

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env", override=True)  # .env wins over stale terminal variables


def require(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise SystemExit(f"Missing {name} in .env (see .env.example)")
    return value


def sqlalchemy_url(name: str) -> str:
    """Neon gives postgresql://...; SQLAlchemy wants postgresql+psycopg2://..."""
    return require(name).replace("postgresql://", "postgresql+psycopg2://", 1)
