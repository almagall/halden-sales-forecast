"""Backfill the CRM history into Neon (January 2025 through the scenario's history end).

    uv run python -m ingestion.backfill            # create tables, generate history, load it
    uv run python -m ingestion.backfill --reset    # wipe raw + simulator tables first, then rebuild

Runs locally (not in Prefect) since it is a one-time, heavier load.
"""

from __future__ import annotations

import argparse
import time

import pandas as pd

from simulator.calendar import as_date
from simulator.checks import Data, print_results, run_checks
from simulator.engine import TABLE_KEYS

from .db import connect, ensure_tables, upsert
from .load import log_run
from .schema import TABLES
from .source import SimulatorSource


def reset(conn):
    with conn.cursor() as cur:
        for table in TABLES:
            cur.execute(f"drop table if exists {table} cascade")  # also drops dbt staging views; dbt rebuilds them
        cur.execute("drop schema if exists sim cascade")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--reset", action="store_true", help="drop and rebuild raw_hubspot, raw_sheets and sim tables")
    ap.add_argument("--yes", action="store_true", help="skip the confirmation prompt for --reset")
    ap.add_argument("--no-checks", action="store_true", help="skip the planted-story checks")
    args = ap.parse_args()

    source = SimulatorSource.fresh()
    through = as_date(source.engine.sc["calendar"]["history_end"])

    with connect() as conn:
        if args.reset:
            if (
                not args.yes
                and input("This deletes all raw CRM data and simulator state in Neon. Type RESET: ") != "RESET"
            ):
                raise SystemExit("Cancelled.")
            reset(conn)
            print("Dropped raw_hubspot, raw_sheets and sim tables (run dbt build afterwards).")
        ensure_tables(conn)
        with conn.cursor() as cur:
            cur.execute("select max(through_date) from sim.state")
            done = cur.fetchone()[0]
        if done:
            raise SystemExit(f"History is already loaded (through {done}). Use --reset to rebuild it.")

        t0 = time.time()
        print(f"Generating CRM history through {through}...")
        batch = source.changes(through)
        print(f"  done in {time.time() - t0:.0f}s. Loading into Neon:")
        counts = {}
        for table in TABLE_KEYS:
            rows = batch.get(table, [])
            t1 = time.time()
            counts[table] = upsert(conn, table, rows)
            print(f"  {table:24s} {counts[table]:>8,}  ({time.time() - t1:.0f}s)")
            conn.commit()
        source.save(conn)
        log_run(conn, "backfill", None, through, counts)
    print(f"Loaded {sum(counts.values()):,} rows in {time.time() - t0:.0f}s. Simulator state saved through {through}.")

    if not args.no_checks:
        frames = {t: pd.DataFrame(rows) for t, rows in batch.items() if rows}
        print("\nPlanted-story checks on the history (stories that land after the history end are checked later):")
        print_results(run_checks(Data(frames, source.engine.sc, as_of=through)))


if __name__ == "__main__":
    main()
