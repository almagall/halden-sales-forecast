import datetime as dt

import pandas as pd

from simulator.engine import TABLE_KEYS, Engine


def _frames(batches):
    out = {}
    for t, keys in TABLE_KEYS.items():
        rows = [r for b in batches for r in b.get(t, [])]
        if rows:
            out[t] = (
                pd.DataFrame(rows)
                .drop_duplicates(list(keys), keep="last")
                .sort_values(list(keys))
                .reset_index(drop=True)
            )
    return out


def test_weekly_runs_match_one_run():
    end = dt.date(2025, 2, 23)  # a Sunday, ~8 weeks after go-live
    one = _frames([Engine.new().run_until(end)])

    eng = Engine.new()
    batches = [eng.run_until(dt.date(2025, 1, 5))]
    d = dt.date(2025, 1, 12)
    while d <= end:
        eng = Engine.loads(eng.dumps())  # save and restore state between runs, as the weekly flow does
        batches.append(eng.run_until(d))
        d += dt.timedelta(days=7)
    weekly = _frames(batches)

    assert one.keys() == weekly.keys()
    for t in one:
        pd.testing.assert_frame_equal(one[t], weekly[t], check_like=True)


def test_rerunning_a_week_is_identical():
    eng = Engine.new()
    eng.run_until(dt.date(2025, 1, 26))
    saved = eng.dumps()
    first = _frames([Engine.loads(saved).run_until(dt.date(2025, 2, 1 + 1))])
    again = _frames([Engine.loads(saved).run_until(dt.date(2025, 2, 2))])
    for t in first:
        pd.testing.assert_frame_equal(first[t], again[t])


def test_batches_only_hold_records_up_to_run_end():
    eng = Engine.new()
    batch = eng.run_until(dt.date(2025, 3, 2))
    cutoff = pd.Timestamp("2025-03-03", tz="UTC")
    for t in ("deals", "emails", "calls", "deal_property_history"):
        col = "timestamp" if t == "deal_property_history" else "hs_lastmodifieddate"
        assert pd.to_datetime(pd.DataFrame(batch[t])[col], utc=True).max() < cutoff
