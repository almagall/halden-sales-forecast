"""The weekly pipeline, as one Prefect flow (runs Mondays for the week that ended Sunday).

    uv run python -m flows.weekly                 # one week: the next unfinished one
    uv run python -m flows.weekly --weeks 3       # catch up three weeks, one flow run each
    uv run python -m flows.weekly --review        # retrain if due, but don't auto-promote
    uv run python -m flows.weekly --serve         # stay running and fire every Monday 7:13am (Prefect Cloud schedule)

Each run, in order:
  1. Simulate the week and load the changes into Neon (raw_hubspot).
  2. dbt build: staging, marts and tests. A failed test stops the run before anything is scored.
  3. Score open deals with the production model, update the forecast, write the CRM file.
  4. Monitor: Evidently drift, lead-source shift, accuracy on deals that have since closed.
  5. Retrain if due (every 4 weeks, or drift plus slipping accuracy); if a new model is promoted,
     score the week again with it so this week's numbers come from the model in production.
"""

from __future__ import annotations

import argparse
import sys
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # cloud runs load this file by path

import numpy as np
from prefect import flow, get_run_logger, task

from flows.cloud_env import load_settings
from flows.run_dbt import run_dbt


@task(name="simulate and load week", retries=2, retry_delay_seconds=60)
def load_week() -> dict | None:
    """Load the next finished week; None if every finished week is already loaded."""
    from ingestion.db import connect, ensure_tables
    from ingestion.load import advance_one_week

    with connect() as conn:
        ensure_tables(conn)
        try:
            return advance_one_week(conn)
        except SystemExit as e:
            if "hasn't finished" in str(e):
                return None
            raise RuntimeError(str(e)) from None


@task(name="dbt build")
def dbt_build():
    if not run_dbt(["build"]):
        raise RuntimeError("dbt build failed (a model or test). Nothing was scored; fix and re-run the flow.")


@task(name="score deals")
def score() -> dict:
    from ml.score import run

    return run()


@task(name="monitor drift and accuracy")
def monitor() -> dict:
    from monitoring.drift import run

    return run()


@task(name="retrain")
def retrain(reason: str, auto_promote: bool) -> dict:
    from ml.train import run

    return run(reason=reason, auto_promote=auto_promote)


@flow(name="halden-weekly", log_prints=True)
def weekly_pipeline(auto_promote: bool = True, force_retrain: bool = False) -> dict:
    log = get_run_logger()
    np.seterr(all="ignore")
    warnings.filterwarnings("ignore", category=FutureWarning)

    log.info(f"Settings from {load_settings()}")
    week = load_week()
    if week is None:
        log.info("Every finished week is already loaded and scored; nothing to do.")
        return {"week": None}
    log.info(f"Loaded {week['from']} to {week['through']}: {sum(week['rows'].values()):,} rows")
    dbt_build()
    scored = score()
    health = monitor()
    log.info(
        f"Drift: {health['features_drifted']}/{health['features_monitored']} features, "
        f"lead-source PSI {health['lead_source_psi']:.2f}; "
        + (f"retrain due ({health['retrain_reason']})" if health["retrain_due"] else f"no retrain due ({health['weeks_since_training']} weeks since training)")
    )

    trained = None
    if health["retrain_due"] or force_retrain:
        trained = retrain(health["retrain_reason"] or "manual", auto_promote)
        log.info(f"Retrained: {trained['challenger']} v{trained['challenger_version']}, {trained['decision']}")
        if trained["promoted"]:
            scored = score.with_options(name="re-score with new model")()

    log.info(
        f"{scored['quarter']} forecast P50 ${scored['p50'] / 1e6:.2f}M "
        f"(P10 ${scored['p10'] / 1e6:.2f}M to P90 ${scored['p90'] / 1e6:.2f}M) vs quota ${scored['quota'] / 1e6:.2f}M"
    )
    return {"week": week, "score": scored, "monitoring": health, "retrain": trained}


def _local_timezone() -> str:
    """This computer's time zone name (e.g. America/Los_Angeles), so Monday 7:13am means local time."""
    import os

    real = os.path.realpath("/etc/localtime")
    return real.split("zoneinfo/", 1)[1] if "zoneinfo/" in real else "UTC"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--weeks", type=int, default=1, help="how many finished weeks to run, oldest first")
    ap.add_argument("--review", action="store_true", help="don't auto-promote a retrained model")
    ap.add_argument("--retrain", action="store_true", help="retrain this run even if it isn't due")
    ap.add_argument("--serve", action="store_true", help="register a Monday schedule in Prefect and wait for runs")
    args = ap.parse_args()
    if args.serve:
        from prefect.schedules import Cron

        weekly_pipeline.serve(
            name="halden-weekly-monday",
            schedule=Cron("13 7 * * 1", timezone=_local_timezone()),
            parameters={"auto_promote": not args.review},
            tags=["halden"],
        )
        return
    for _ in range(args.weeks):
        weekly_pipeline(auto_promote=not args.review, force_retrain=args.retrain)


if __name__ == "__main__":
    main()
