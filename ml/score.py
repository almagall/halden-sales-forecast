"""Score this week's open deals with the production model, update the forecast, and write the CRM file.

    uv run python -m ml.score

Writes ml.deal_scores, ml.deal_score_factors and ml.forecasts for the latest snapshot week, and
outputs/crm_exports/deal_scores_for_crm_<week>.csv in HubSpot's import format (keyed by Record ID).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .data import ROOT, replace_rows
from .features import training_rows
from .forecast import stage_rate_table
from .pipeline import forecasts_for, load_inputs, score_rows
from .tracking import load_production, setup

EXPORT_DIR = ROOT / "outputs" / "crm_exports"


def hygiene_flags(rows: pd.DataFrame) -> pd.Series:
    flags = pd.DataFrame(
        {
            "No next step": ~rows.has_next_step.fillna(False).astype(bool),
            "Close date passed": rows.close_date_past.fillna(False).astype(bool),
            "No activity 14+ days": rows.days_since_activity >= 14,
        }
    )
    return flags.apply(lambda r: "; ".join(k for k, v in r.items() if v), axis=1)


def crm_export(scores: pd.DataFrame, factors: pd.DataFrame, rows: pd.DataFrame, version: str) -> pd.DataFrame:
    top = factors[factors["rank"] == 1].set_index("deal_id")["factor"]
    out = pd.DataFrame(
        {
            "Record ID": scores.deal_id.to_numpy(),
            "win_this_quarter": scores.p_won_this_quarter.round(2).to_numpy(),
            "score_band": scores.score_band.to_numpy(),
            "slip_risk": scores.slip_risk.round(2).to_numpy(),
            "top_factor": scores.deal_id.map(top).to_numpy(),
            "hygiene_flags": hygiene_flags(rows).replace("", "-").to_numpy(),
            "score_date": scores.snapshot_week.astype(str).to_numpy(),
            "model_version": version,
        }
    )
    return out.sort_values("win_this_quarter", ascending=False)


def run(inputs=None) -> dict:
    """Score the latest snapshot week with the production model; returns the headline forecast."""
    inputs = inputs or load_inputs()
    client = setup()
    model, v = load_production(client)
    version = f"v{v.version}"
    week = inputs.data_end
    rows = inputs.snaps[inputs.snaps.snapshot_week == week]
    print(f"Scoring {len(rows)} open deals for the week of {week.date()} with production {version} ({model.kind_})")

    scores, factors = score_rows(model, inputs, rows, version, "production")
    w = {"w": week.date()}
    replace_rows(scores, "deal_scores", "snapshot_week = :w", w)
    replace_rows(factors, "deal_score_factors", "snapshot_week = :w", w)

    cutoff = rows.snapshot_at.iloc[0]
    train, y, wt = training_rows(inputs.snaps, cutoff)
    fc = forecasts_for(
        scores.set_index(rows.index).p_won_this_quarter,
        inputs,
        rows,
        stage_rate_table(train, y, wt),
        cutoff,
        "production",
        version,
    )
    replace_rows(fc, "forecasts", "snapshot_week = :w", w)

    export = crm_export(scores, factors, rows, version)
    replace_rows(
        export.rename(columns={"Record ID": "record_id"}).assign(week_of=week.date()), "crm_export", "week_of = :w", w
    )
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    path = EXPORT_DIR / f"deal_scores_for_crm_{week.date()}.csv"
    export.to_csv(path, index=False)

    model_fc = fc[(fc.method == "model") & (fc.team == "All")].iloc[0]
    print(
        f"Forecast {model_fc.quarter}: P50 ${model_fc.p50 / 1e6:.2f}M (P10 ${model_fc.p10 / 1e6:.2f}M - P90 ${model_fc.p90 / 1e6:.2f}M), "
        f"quota ${model_fc.quota / 1e6:.2f}M"
    )
    print(f"CRM import file: {path.relative_to(ROOT)}")
    return {
        "week": str(week.date()),
        "model_version": version,
        "deals_scored": int(len(rows)),
        "quarter": model_fc.quarter,
        "p10": float(model_fc.p10),
        "p50": float(model_fc.p50),
        "p90": float(model_fc.p90),
        "quota": float(model_fc.quota),
        "crm_file": str(path.relative_to(ROOT)),
    }


def main():
    run()


if __name__ == "__main__":
    np.seterr(all="ignore")
    main()
