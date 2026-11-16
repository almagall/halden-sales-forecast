"""Quarter forecasts: the model's simulated range and the two stage-based methods it's compared with."""

from __future__ import annotations

import numpy as np
import pandas as pd

from .config import QUARTER_EFFECT_SD, SIMULATIONS

WEEKS_LEFT_BUCKETS = [-1, 4, 8, 14]  # 0-4, 5-8, 9-14 weeks left


def won_to_date(
    deals: pd.DataFrame, quarter_start: pd.Timestamp, quarter_end: pd.Timestamp, as_of: pd.Timestamp
) -> float:
    w = deals[
        deals.is_won
        & (deals.close_date >= quarter_start)
        & (deals.close_date <= quarter_end)
        & (deals.closed_at < as_of)
    ]
    return float(w.amount.sum())


def new_deal_rate(
    snapshots: pd.DataFrame, deals: pd.DataFrame, quotas: dict, cutoff: pd.Timestamp, quarters: int = 4
) -> float:
    """Bookings that come from deals not yet created at a snapshot (fast SMB deals), per day left, as a share of quota.

    Measured on the last few completed quarters before `cutoff`.
    """
    weeks = snapshots[
        ["snapshot_week", "snapshot_at", "quarter_start", "quarter_end", "snapshot_quarter"]
    ].drop_duplicates()
    weeks = weeks[weeks.quarter_end + pd.Timedelta(days=1) <= cutoff.tz_localize(None)]
    recent = sorted(weeks.snapshot_quarter.unique())[-quarters:]
    rates = []
    won = deals[deals.is_won]
    for _, w in weeks[weeks.snapshot_quarter.isin(recent)].iterrows():
        days_left = (w.quarter_end - w.snapshot_week).days
        if days_left < 7 or w.snapshot_quarter not in quotas:
            continue
        amt = won[
            (won.created_at >= w.snapshot_at) & (won.close_date >= w.quarter_start) & (won.close_date <= w.quarter_end)
        ].amount.sum()
        rates.append(amt / days_left / quotas[w.snapshot_quarter])
    return float(np.mean(rates)) if rates else 0.0


def stage_rate_table(train: pd.DataFrame, y: np.ndarray, w: np.ndarray) -> pd.Series:
    """Historical share of open deals won within the quarter, by stage and weeks left (the 'historical stage rates' method)."""
    t = pd.DataFrame(
        {
            "stage_id": train.stage_id.to_numpy(),
            "bucket": pd.cut(train.days_left_in_quarter.to_numpy() / 7, WEEKS_LEFT_BUCKETS, labels=False),
            "won": (y == 0).astype(float) * w,
            "w": w,
        }
    )
    g = t.groupby(["stage_id", "bucket"])[["won", "w"]].sum()
    return g.won / g.w


def simulate(
    p_this: np.ndarray, amounts: np.ndarray, fixed: float, seed: int = 0, sd: float = QUARTER_EFFECT_SD
) -> np.ndarray:
    """Simulated quarter totals. One shared shock per simulated quarter moves every deal together,
    because deals in the same quarter share the same market and the same end-of-quarter push."""
    rng = np.random.default_rng(seed)
    p = np.clip(p_this, 1e-4, 1 - 1e-4)
    logits = np.log(p / (1 - p))
    shock = rng.normal(0, sd, (SIMULATIONS, 1))
    probs = 1 / (1 + np.exp(-(logits[None, :] + shock)))
    wins = rng.random((SIMULATIONS, len(p))) < probs
    return fixed + wins.astype(float) @ amounts


def week_forecasts(
    week_rows: pd.DataFrame,
    p_this: np.ndarray,
    won_so_far: float,
    new_deal_expected: float,
    rates: pd.Series,
    seed: int = 0,
    quota: float | None = None,
) -> dict:
    """All three forecasts for one snapshot week. week_rows = open deals at that snapshot."""
    amounts = week_rows.amount.to_numpy(float)
    sims = simulate(p_this, amounts, won_so_far + new_deal_expected, seed=seed)
    in_q = week_rows.close_date_this_quarter.fillna(False).to_numpy(bool)
    crm = won_so_far + float((week_rows.crm_probability.to_numpy(float) * amounts)[in_q].sum())
    bucket = pd.cut(week_rows.days_left_in_quarter / 7, WEEKS_LEFT_BUCKETS, labels=False)
    hist_p = [rates.get((s, b), 0.0) for s, b in zip(week_rows.stage_id, bucket)]
    hist = won_so_far + new_deal_expected + float(np.dot(hist_p, amounts))
    return {
        "model": {
            "expected": float(sims.mean()),
            "p10": float(np.percentile(sims, 10)),
            "p50": float(np.percentile(sims, 50)),
            "p90": float(np.percentile(sims, 90)),
            "p_hit_quota": float((sims >= quota).mean()) if quota else None,
            # how the expected total splits: already won + open deals + deals not created yet
            "expected_open": float(np.clip(p_this, 0, 1) @ amounts),
            "expected_new": float(new_deal_expected),
        },
        "crm_stage_probability": {"expected": crm},
        "historical_stage_rates": {"expected": hist},
        "won_to_date": won_so_far,
        "new_deal_expected": new_deal_expected,
    }
