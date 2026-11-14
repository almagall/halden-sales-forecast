import numpy as np
import pandas as pd

from ml.config import CLASSES
from ml.features import add_rep_rates, training_rows
from ml.pipeline import band

UTC = "UTC"


def _snap(week, quarter_end, outcome, known_at, owner=1, stage="proposal"):
    return {
        "snapshot_week": pd.Timestamp(week),
        "snapshot_at": pd.Timestamp(week, tz=UTC),
        "quarter_end": pd.Timestamp(quarter_end),
        "outcome": outcome,
        "outcome_known_at": pd.Timestamp(known_at, tz=UTC) if known_at else pd.NaT,
        "owner_id": owner,
        "stage_id": stage,
    }


def test_training_keeps_deals_still_open_as_not_won_this_quarter():
    df = pd.DataFrame(
        [
            _snap("2025-02-03", "2025-03-31", "won_this_quarter", "2025-03-01"),
            _snap("2025-02-03", "2025-03-31", "lost", "2025-05-01"),
            _snap("2025-02-03", "2025-03-31", None, None),  # still open at cutoff
            _snap("2025-05-05", "2025-06-30", "lost", "2025-05-20"),  # quarter not over at cutoff
        ]
    )
    rows, y, w = training_rows(df, pd.Timestamp("2025-04-07", tz=UTC))
    # the open deal and the lost-after-cutoff deal both stay, split across won_later / lost
    assert (y == CLASSES.index("won_this_quarter")).sum() == 1
    assert np.isclose(w.sum(), 3.0)  # three snapshots from the finished quarter, each weighing 1 in total
    assert "2025-05-05" not in rows.snapshot_week.astype(str).tolist()


def test_rep_rates_only_use_the_past():
    snaps = pd.DataFrame([_snap("2025-03-03", "2025-03-31", None, None, owner=7)])
    deals = pd.DataFrame(
        {
            "owner_id": [7, 7],
            "is_closed": [True, True],
            "is_won": [True, True],
            "closed_at": [
                pd.Timestamp("2025-02-01", tz=UTC),
                pd.Timestamp("2025-04-01", tz=UTC),
            ],  # second is in the future
        }
    )
    trans = pd.DataFrame(
        {
            "owner_id": [7],
            "from_stage_id": ["proposal"],
            "advanced": [True],
            "exited_at": [pd.Timestamp("2025-06-01", tz=UTC)],
        }
    )
    out = add_rep_rates(snaps, deals, trans)
    # one past win blended with a team rate of 1/1 -> 1.0; the future win and transition are ignored
    assert np.isclose(out.rep_win_rate.iloc[0], 1.0)
    assert np.isclose(out.rep_stage_pass_rate.iloc[0], 0.65)  # no past transitions: team default


def test_score_bands():
    assert band(pd.Series([0.10, 0.35, 0.36, 0.74, 0.75, 0.99])).tolist() == [
        "Low",
        "Low",
        "Fair",
        "Fair",
        "High",
        "High",
    ]
