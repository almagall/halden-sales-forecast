"""Advance the simulated CRM by whole weeks and load the changes into Neon.

    uv run python -m ingestion.load --weeks 1        # next week after the saved state
    uv run python -m ingestion.load --rerun 2026-10-25  # re-run the week ending that Sunday

The weekly Prefect flow calls `advance_one_week`; this CLI is for catch-up and testing.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json

from simulator.engine import TABLE_KEYS

from .db import connect, ensure_tables, upsert
from .source import SimulatorSource


def log_run(conn, kind: str, from_date, through_date, counts: dict):
    with conn.cursor() as cur:
        cur.execute(
            "insert into sim.runs (kind, from_date, through_date, row_counts) values (%s, %s, %s, %s)",
            (kind, from_date, through_date, json.dumps(counts)),
        )


def advance_one_week(conn, rerun_through: dt.date | None = None) -> dict:
    """Simulate the next week (or re-run one), upsert its changes and save state. Returns row counts."""
    if rerun_through:
        source = SimulatorSource.from_db(conn, before=rerun_through)
    else:
        source = SimulatorSource.from_db(conn)
    start = source.engine.today
    through = start + dt.timedelta(days=6 - start.weekday())
    if rerun_through and through != rerun_through:
        raise SystemExit(f"Saved state resumes on {start}; can't re-run the week ending {rerun_through}.")
    if through >= dt.date.today():
        raise SystemExit(f"The week ending {through} hasn't finished yet.")
    batch = source.changes(through)
    counts = {t: upsert(conn, t, batch.get(t, [])) for t in TABLE_KEYS}
    source.save(conn)
    log_run(conn, "weekly", start, through, counts)
    conn.commit()
    return {"from": str(start), "through": str(through), "rows": counts}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--weeks", type=int, default=1)
    ap.add_argument("--rerun", type=dt.date.fromisoformat, help="Sunday ending the week to re-run")
    args = ap.parse_args()
    with connect() as conn:
        ensure_tables(conn)
        if args.rerun:
            r = advance_one_week(conn, args.rerun)
            print(f"Re-ran {r['from']} → {r['through']}: {sum(r['rows'].values()):,} rows")
            return
        for _ in range(args.weeks):
            r = advance_one_week(conn)
            print(f"Week {r['from']} → {r['through']}: {sum(r['rows'].values()):,} rows upserted")


if __name__ == "__main__":
    main()
