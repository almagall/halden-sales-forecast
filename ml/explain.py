"""Per-deal reasons: which inputs moved a deal's chance of winning this quarter, in plain words."""

from __future__ import annotations

import numpy as np
import pandas as pd

from .models import base_estimator


def contributions(model, x: pd.DataFrame) -> pd.DataFrame:
    """Each feature's push toward the deal being won at all, this quarter or later, rather than lost
    (SHAP for LightGBM, coefficient x value for logistic). Timing is covered separately by slip risk."""
    base = base_estimator(model)
    x = x[model.feature_names_]
    lost = 2
    if model.kind_ == "lightgbm":
        import shap

        values = shap.TreeExplainer(base).shap_values(x)
        values = -(values[lost] if isinstance(values, list) else values[:, :, lost])
    else:
        scaler, lr = base.named_steps["scale"], base.named_steps["model"]
        z = (x.to_numpy() - scaler.mean_) / scaler.scale_
        values = -z * (lr.coef_[lost] - lr.coef_.mean(axis=0))
    out = pd.DataFrame(values, columns=x.columns, index=x.index)
    # one-hot columns ("stage_id=proposal") roll up to their field
    groups = {c: c.split("=")[0] for c in out.columns}
    return out.T.groupby(groups).sum().T


def _days(v) -> int:
    return round(float(v))


def describe(feature: str, row: pd.Series) -> str:
    """Plain-language reason for one feature, using the deal's actual value."""
    v = row.get(feature)
    stage = str(row.get("stage_id", "")).title()
    texts = {
        "close_date_pushes": lambda: (
            f"Close date pushed {_days(v)} time{'s' if _days(v) != 1 else ''}" if v else "Close date never pushed"
        ),
        "days_since_activity": lambda: (
            f"No activity in {_days(v)} days"
            if v >= 10
            else "Active in the last week"
            if v <= 7
            else f"Last activity {_days(v)} days ago"
        ),
        "contacts_engaged": lambda: "Only 1 contact engaged" if v <= 1 else f"{_days(v)} contacts engaged",
        "decision_maker_engaged": lambda: "Decision maker engaged" if v else "No decision maker engaged",
        "stage_id": lambda: f"In {stage}",
        "days_in_stage": lambda: f"{_days(v)} days in {stage}",
        "rep_win_rate": lambda: f"Rep's win rate {v:.0%}",
        "rep_stage_pass_rate": lambda: f"Rep's {stage} pass rate {v:.0%}",
        "log_amount": lambda: f"Deal size ${float(row.get('amount', 0)) / 1000:,.0f}K",
        "days_to_close_date": lambda: "Close date has passed" if v < 0 else f"Close date in {_days(v)} days",
        "close_date_past": lambda: "Close date has passed" if v else "Close date still ahead",
        "close_date_this_quarter": lambda: "Close date this quarter" if v else "Close date after this quarter",
        "days_left_in_quarter": lambda: f"{_days(v)} days left in the quarter",
        "meetings_30d": lambda: f"{_days(v)} meetings in last 30 days" if v else "No meetings in last 30 days",
        "inbound_emails_30d": lambda: (
            f"Buyer replied {_days(v)} times in 30 days" if v else "No buyer replies in 30 days"
        ),
        "outbound_emails_30d": lambda: f"{_days(v)} emails sent in 30 days",
        "activities_14d": lambda: f"{_days(v)} activities in last 14 days",
        "activities_30d": lambda: f"{_days(v)} activities in last 30 days",
        "has_next_step": lambda: "Next step logged" if v else "No next step logged",
        "deal_age_days": lambda: f"Open {_days(v)} days",
        "amount_changes": lambda: f"Amount changed {_days(v)} times" if v else "Amount unchanged",
        "is_existing_customer": lambda: "Existing customer" if v else "New customer",
        "segment": lambda: f"{row.get('segment')} deal",
        "lead_source": lambda: f"Lead source: {row.get('lead_source')}",
        "product_line": lambda: f"{row.get('product_line')}",
    }
    fn = texts.get(feature)
    try:
        return fn() if fn else feature
    except (TypeError, ValueError):
        return feature


# Stage and timing context: they shape the score but aren't worth naming as a reason
# (timing is what slip risk is for).
CONTEXT = {"stage_id", "days_left_in_quarter", "close_date_this_quarter", "days_to_close_date"}


def top_factors(model, x: pd.DataFrame, rows: pd.DataFrame, n: int = 3) -> pd.DataFrame:
    """Top n reasons per deal with direction (helps / hurts)."""
    contrib = contributions(model, x).drop(columns=list(CONTEXT), errors="ignore")
    feats = rows.assign(**{c: x[c] for c in x.columns if "=" not in c})
    records = []
    for i in contrib.index:
        c = contrib.loc[i]
        order = np.argsort(-c.abs().to_numpy())[:n]
        for rank, j in enumerate(order, start=1):
            f = c.index[j]
            records.append(
                {
                    "row": i,
                    "rank": rank,
                    "feature": f,
                    "factor": describe(f, feats.loc[i]),
                    "direction": "helps" if c.iloc[j] > 0 else "hurts",
                    "impact": float(c.iloc[j]),
                }
            )
    return pd.DataFrame(records)
