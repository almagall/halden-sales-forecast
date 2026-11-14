"""Run the simulator locally (no database) and write every table to parquet.

uv run python -m simulator.local_run --until 2027-02-28 --out outputs/sim
"""

from __future__ import annotations

import argparse
import time
from pathlib import Path

import pandas as pd

from .calendar import as_date
from .engine import Engine


def collect(engine: Engine, until, step_weeks: int = 0) -> dict[str, pd.DataFrame]:
    """Run to `until`, merging batches into one latest-version table each."""
    import datetime as dt

    until = as_date(until)
    batches = []
    if step_weeks:
        d = engine.today
        while d <= until:
            stop = min(until, d + dt.timedelta(days=7 * step_weeks - 1 - d.weekday()))
            batches.append(engine.run_until(stop))
            d = stop + dt.timedelta(days=1)
    else:
        batches.append(engine.run_until(until))
    from .engine import TABLE_KEYS

    out = {}
    for t, keys in TABLE_KEYS.items():
        rows = [r for b in batches for r in b.get(t, [])]
        if rows:
            df = pd.DataFrame(rows)
            out[t] = df.drop_duplicates(list(keys), keep="last").reset_index(drop=True)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--until", default=None)
    ap.add_argument("--out", default="outputs/sim")
    args = ap.parse_args()
    eng = Engine.new()
    until = args.until or eng.sc["calendar"]["sim_end"]
    t0 = time.time()
    tables = collect(eng, until)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for t, df in tables.items():
        df.to_parquet(out / f"{t}.parquet", index=False)
    print(f"Simulated through {until} in {time.time() - t0:.0f}s")
    for t, df in tables.items():
        print(f"  {t:24s} {len(df):>8,}")


if __name__ == "__main__":
    main()
