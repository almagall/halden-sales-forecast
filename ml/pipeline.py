"""Shared steps: load everything the models need and score a set of snapshot rows."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .config import BANDS, CLASSES
from .data import load_deals, load_quotas, load_snapshots, load_team_quotas, load_transitions
from .explain import top_factors
from .features import add_rep_rates, feature_matrix
from .forecast import new_deal_rate, week_forecasts, won_to_date
from .models import predict


@dataclass
class Inputs:
    snaps: pd.DataFrame
    x: pd.DataFrame
    deals: pd.DataFrame
    quotas: dict
    data_end: pd.Timestamp  # last snapshot week
    team_quotas: dict = field(default_factory=dict)  # (quarter, team) -> quota


def load_inputs() -> Inputs:
    snaps = load_snapshots()
    deals = load_deals()
    snaps = add_rep_rates(snaps, deals, load_transitions())
    snaps["week_of_quarter"] = (snaps.snapshot_week - snaps.quarter_start).dt.days // 7 + 1
    quotas = dict(load_quotas().itertuples(index=False, name=None))
    tq = load_team_quotas()
    team_quotas = {(q, t): float(v) for q, t, v in tq.itertuples(index=False, name=None)}
    return Inputs(snaps, feature_matrix(snaps), deals, quotas, snaps.snapshot_week.max(), team_quotas)


def label_array(rows: pd.DataFrame) -> np.ndarray:
    """Class index per row; NaN where the outcome isn't known yet."""
    return rows.outcome.map({c: i for i, c in enumerate(CLASSES)}).to_numpy(dtype=float)


def band(p: pd.Series) -> pd.Series:
    edges = [b[0] for b in BANDS] + [1.01]
    return pd.cut(p, edges, labels=[b[1] for b in BANDS], right=False).astype(str)


def score_rows(model, inputs: Inputs, rows: pd.DataFrame, version: str, source: str, factors: bool = True):
    """Scores (and top factors) for snapshot rows."""
    x = inputs.x.loc[rows.index]
    p = predict(model, x)
    scores = pd.DataFrame(
        {
            "snapshot_week": rows.snapshot_week.dt.date,
            "deal_id": rows.deal_id,
            "owner_id": rows.owner_id,
            "stage_id": rows.stage_id,
            "amount": rows.amount.astype(float),
            "p_won_this_quarter": p.won_this_quarter.round(4),
            "p_won_later": p.won_later.round(4),
            "p_lost": p.lost.round(4),
            # of the chance this deal is won, how much lands next quarter or later
            "slip_risk": (p.won_later / (p.won_this_quarter + p.won_later)).round(4),
            "score_band": band(p.won_this_quarter),
            "model_version": version,
            "source": source,
        }
    )
    f = None
    if factors:
        f = top_factors(model, x, rows)
        f["snapshot_week"] = rows.loc[f.row, "snapshot_week"].dt.date.to_numpy()
        f["deal_id"] = rows.loc[f.row, "deal_id"].to_numpy()
        f["source"] = source
        f = f.drop(columns="row")[
            ["snapshot_week", "deal_id", "rank", "feature", "factor", "direction", "impact", "source"]
        ]
    return scores, f


def forecasts_for(
    model_p: pd.Series,
    inputs: Inputs,
    rows: pd.DataFrame,
    rates: pd.Series,
    cutoff: pd.Timestamp,
    source: str,
    version: str,
):
    """Forecast rows (model range + both stage methods) for every snapshot week in `rows`,
    for the whole company (team 'All') and for each team on its own quota."""
    out = []
    ndr = new_deal_rate(inputs.snaps, inputs.deals, inputs.quotas, cutoff)
    deals = inputs.deals
    teams = sorted(rows.team.dropna().unique())
    for wk, g_all in rows.groupby("snapshot_week"):
        first = g_all.iloc[0]
        q, qs, qe = first.snapshot_quarter, first.quarter_start, first.quarter_end
        days_left = int(first.days_left_in_quarter)
        complete = qe < inputs.data_end
        for i, team in enumerate(["All"] + teams):
            g = g_all if team == "All" else g_all[g_all.team == team]
            d = deals if team == "All" else deals[deals.team == team]
            quota = inputs.quotas.get(q) if team == "All" else inputs.team_quotas.get((q, team))
            won = won_to_date(d, qs, qe, first.snapshot_at)
            nd = ndr * (quota or 0) * max(days_left, 0)
            f = week_forecasts(g, model_p.loc[g.index].to_numpy(), won, nd, rates, seed=int(wk.toordinal()) + i, quota=quota)
            actual = (
                float(d[d.is_won & (d.close_date >= qs) & (d.close_date <= qe)].amount.sum()) if complete else None
            )
            base = {
                "snapshot_week": wk.date(),
                "quarter": q,
                "week_of_quarter": int(first.week_of_quarter),
                "team": team,
                "quota": quota,
                "won_to_date": won,
                "actual": actual,
                "source": source,
                "model_version": version,
            }
            for method in ("model", "crm_stage_probability", "historical_stage_rates"):
                keys = ("expected", "p10", "p50", "p90", "p_hit_quota", "expected_open", "expected_new")
                out.append({**base, "method": method, **{k: f[method].get(k) for k in keys}})
    df = pd.DataFrame(out)
    num = ["quota", "won_to_date", "actual", "expected", "p10", "p50", "p90", "p_hit_quota", "expected_open", "expected_new"]
    df[num] = df[num].apply(pd.to_numeric, errors="coerce").astype(float)
    return df
