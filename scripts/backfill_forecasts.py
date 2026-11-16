"""Fill in forecast columns that were added after a week was scored (chance to hit quota, open/new split,
per-team rows), using the deal scores saved for that week.

    uv run python scripts/backfill_forecasts.py            # weeks missing those values
    uv run python scripts/backfill_forecasts.py --check    # only report, change nothing

No hindsight: each week is rebuilt from the scores its production model wrote that week, with stage
rates, new-deal rates and won-to-date all cut off at that week's snapshot. The simulation uses the same
seed as the original run, so P10/P50/P90 come out identical (the script checks this before writing).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ml.data import read, replace_rows  # noqa: E402
from ml.features import training_rows  # noqa: E402
from ml.forecast import stage_rate_table  # noqa: E402
from ml.pipeline import forecasts_for, load_inputs  # noqa: E402


def weeks_to_fix(force: list[str]) -> pd.DataFrame:
    if force:
        return read(
            "select snapshot_week, max(model_version) as model_version from ml.forecasts "
            "where source = 'production' and snapshot_week = any(cast(:w as date[])) group by 1 order by 1",
            w=force,
        )
    return read(
        """
        select snapshot_week, max(model_version) as model_version
        from ml.forecasts
        where source = 'production' and method = 'model'
        group by 1
        having bool_or(p_hit_quota is null) or bool_or(team is null) or count(distinct team) < 2
        order by 1
        """
    )


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="report what would change, write nothing")
    ap.add_argument("--week", action="append", default=[], help="rebuild this week even if complete (YYYY-MM-DD)")
    args = ap.parse_args()

    todo = weeks_to_fix(args.week)
    if todo.empty:
        print("Every production week already has the full set of forecast values. Nothing to do.")
        return
    print("Weeks to rebuild:", ", ".join(str(w) for w in todo.snapshot_week))

    inputs = load_inputs()
    for wk, version in zip(pd.to_datetime(todo.snapshot_week), todo.model_version):
        w = {"w": wk.date()}
        rows = inputs.snaps[inputs.snaps.snapshot_week == wk]
        scores = read(
            "select deal_id, p_won_this_quarter from ml.deal_scores where source = 'production' and snapshot_week = :w", **w
        ).set_index("deal_id").p_won_this_quarter
        missing = (~rows.deal_id.isin(scores.index)).sum()
        if rows.empty or missing:
            print(f"  {wk.date()}: skipped ({missing} of {len(rows)} deals have no saved score)")
            continue
        p = pd.Series(rows.deal_id.map(scores).to_numpy(float), index=rows.index)
        cutoff = rows.snapshot_at.iloc[0]
        train, y, wt = training_rows(inputs.snaps, cutoff)
        fc = forecasts_for(p, inputs, rows, stage_rate_table(train, y, wt), cutoff, "production", version)

        # older rows stored the company total with a blank team and/or a longer method name (e.g. 'model_...'),
        # which the reporting view reads as team 'All' / method 'model' -- compare the same way
        before = read(
            "select p50 from ml.forecasts where source = 'production' and method like 'model%' "
            "and coalesce(team, 'All') = 'All' and snapshot_week = :w", **w
        ).p50.dropna()
        after = fc[(fc.method == "model") & (fc.team == "All")].p50.iloc[0]
        same = len(before) >= 1 and all(abs(float(b) - after) < 1 for b in before)
        new = fc[(fc.method == "model") & (fc.team == "All")].iloc[0]
        stored = ", ".join(f"${float(b) / 1e6:.2f}M" for b in before) or "none found"
        print(
            f"  {wk.date()} ({version}): rebuilt P50 ${after / 1e6:.2f}M vs stored {stored} -> "
            f"{'matches' if same else 'DIFFERS'}; chance to hit quota {new.p_hit_quota:.0%}; teams: {', '.join(sorted(fc.team.unique()))}"
        )
        if not same:
            print("    not written: the rebuilt P50 should equal the one scored that week")
            continue
        if not args.check:
            replace_rows(fc, "forecasts", "snapshot_week = :w and source = 'production'", w)
    print("Check only, nothing written." if args.check else "Done. The reporting views read these tables directly, so just refresh Power BI.")


if __name__ == "__main__":
    main()
