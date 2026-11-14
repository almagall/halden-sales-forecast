"""Turn weekly deal snapshots into model features.

Everything here is point-in-time: a snapshot only uses deals and stage exits that had happened
before that Monday, so the backtest can't peek at the future.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .config import BOOLEAN, CATEGORIES, CLASSES, NUMERIC, REP_BLEND_DEALS


def _rate_before(events: pd.DataFrame, keys: list[str], time_col: str, flag_col: str, rows: pd.DataFrame) -> tuple:
    """For each row, successes and trials among `events` with the same keys that happened before row.snapshot_at."""
    succ = np.zeros(len(rows))
    trials = np.zeros(len(rows))
    rows = rows.reset_index(drop=True)

    def key_of(df: pd.DataFrame) -> pd.Series:
        if not keys:
            return pd.Series("all", index=df.index)
        return df[keys].astype(str).agg("|".join, axis=1)

    row_keys = key_of(rows)
    grouped_events = {k: g for k, g in events.groupby(key_of(events))}
    for key, idx in row_keys.groupby(row_keys).indices.items():
        ev = grouped_events.get(key)
        if ev is None or ev.empty:
            continue
        ev = ev.sort_values(time_col)
        times = ev[time_col].to_numpy()
        cum = np.concatenate([[0], np.cumsum(ev[flag_col].to_numpy(dtype=float))])
        pos = np.searchsorted(times, rows.loc[idx, "snapshot_at"].to_numpy(), side="left")
        succ[idx] = cum[pos]
        trials[idx] = pos
    return succ, trials


def add_rep_rates(snap: pd.DataFrame, deals: pd.DataFrame, transitions: pd.DataFrame) -> pd.DataFrame:
    """Rep win rate and the rep's pass rate at the deal's current stage, each blended with the team rate."""
    out = snap.reset_index(drop=True).copy()
    closed = deals.loc[deals.is_closed, ["owner_id", "closed_at", "is_won"]].rename(columns={"is_won": "flag"})
    closed["flag"] = closed["flag"].astype(float)
    k = REP_BLEND_DEALS

    team_w, team_n = _rate_before(closed, [], "closed_at", "flag", out)
    team_rate = np.where(team_n > 0, team_w / np.maximum(team_n, 1), 0.24)
    rep_w, rep_n = _rate_before(closed, ["owner_id"], "closed_at", "flag", out)
    out["rep_win_rate"] = (rep_w + k * team_rate) / (rep_n + k)

    tr = transitions.rename(columns={"from_stage_id": "stage_id", "advanced": "flag"})[
        ["owner_id", "stage_id", "exited_at", "flag"]
    ]
    tr["flag"] = tr["flag"].astype(float)
    ts_w, ts_n = _rate_before(tr, ["stage_id"], "exited_at", "flag", out)
    team_stage = np.where(ts_n > 0, ts_w / np.maximum(ts_n, 1), 0.65)
    rs_w, rs_n = _rate_before(tr, ["owner_id", "stage_id"], "exited_at", "flag", out)
    out["rep_stage_pass_rate"] = (rs_w + k * team_stage) / (rs_n + k)
    return out


def feature_matrix(df: pd.DataFrame) -> pd.DataFrame:
    """Model inputs with a fixed column order (one-hot categories use the full category list)."""
    x = pd.DataFrame(index=df.index)
    x["log_amount"] = np.log1p(df["amount"].astype(float))
    for c in NUMERIC:
        if c != "log_amount":
            x[c] = df[c].astype(float)
    for c in BOOLEAN:
        x[c] = df[c].fillna(False).astype(float)
    for col, cats in CATEGORIES.items():
        for cat in cats:
            x[f"{col}={cat}"] = (df[col] == cat).astype(float)
    return x.fillna(0.0)


def labels(df: pd.DataFrame) -> np.ndarray:
    return df["outcome"].map({c: i for i, c in enumerate(CLASSES)}).to_numpy()


def training_rows(
    df: pd.DataFrame, cutoff: pd.Timestamp, include_current: bool = False
) -> tuple[pd.DataFrame, np.ndarray, np.ndarray]:
    """What a model trained at `cutoff` can learn from: snapshots from quarters that ended before it.

    Outcomes known by the cutoff are used as-is. A deal still open at the cutoff is known NOT to have
    been won in that snapshot's quarter, but whether it's later won or lost isn't known yet. Dropping
    those rows would make "won this quarter" look more common than it is, so each one is kept twice:
    as won_later and as lost, weighted by how often such deals end up won (from resolved history).

    include_current adds snapshots from the quarter still in progress whose deals have already closed,
    so a retrain can learn from the most recent weeks (used for production retraining, not the backtest).

    Returns (rows, class labels, sample weights); rows may repeat.
    """
    cutoff = pd.Timestamp(cutoff)
    cutoff = cutoff.tz_localize("UTC") if cutoff.tzinfo is None else cutoff
    done = df[df.quarter_end + pd.Timedelta(days=1) <= cutoff.tz_localize(None)]
    known = done.outcome.notna() & (done.outcome_known_at < cutoff)
    resolved, open_ = done[known], done[~known]
    not_this_q = resolved[resolved.outcome != "won_this_quarter"]
    share_later = float((not_this_q.outcome == "won_later").mean()) if len(not_this_q) else 0.1
    if include_current:
        current = df[(df.quarter_end + pd.Timedelta(days=1) > cutoff.tz_localize(None)) & (df.snapshot_at < cutoff)]
        resolved = pd.concat([resolved, current[current.outcome.notna() & (current.outcome_known_at < cutoff)]])
    rows = pd.concat([resolved, open_, open_])
    y = np.concatenate(
        [labels(resolved), np.full(len(open_), CLASSES.index("won_later")), np.full(len(open_), CLASSES.index("lost"))]
    )
    w = np.concatenate([np.ones(len(resolved)), np.full(len(open_), share_later), np.full(len(open_), 1 - share_later)])
    return rows, y, w
