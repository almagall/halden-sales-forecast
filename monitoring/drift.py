"""Weekly model monitoring: is the data still like what the model learned from, and is it still accurate?

Three signals, saved to Neon (ml.monitoring_runs, ml.feature_drift) for the Model health page:
  1. Feature drift (Evidently): this week's open deals vs the production model's training weeks.
  2. Prediction drift (Evidently) and lead-source shift (PSI) on newly created deals.
  3. Accuracy on deals that have since closed, graded against the scores they got at the time.

A retrain is due every 4 weeks, or sooner when two signals agree: the data has drifted AND accuracy
has slipped. One signal alone usually reflects a normal swing, not a changed market.

    uv run python -m monitoring.drift
"""

from __future__ import annotations

import warnings
from pathlib import Path

import numpy as np
import pandas as pd

from ml.config import CLASSES, MODEL_NAME
from ml.data import ROOT, read, replace_rows
from ml.models import predict
from ml.pipeline import Inputs, load_inputs

REPORT_DIR = ROOT / "outputs" / "monitoring"
REFERENCE_QUARTERS = 4  # reference = the same point in each of the 4 quarters before training ended
GRADE_WEEKS = 8  # closed deals scored within this many weeks are graded
RETRAIN_EVERY_WEEKS = 4
DRIFT_SHARE_THRESHOLD = 0.50  # share of monitored features drifting (Evidently's dataset-drift default)
PSI_THRESHOLD = 0.20  # lead-source mix of new deals
BRIER_DEGRADATION = 0.10  # recent Brier worse than the model's holdout Brier by 10%

# Calendar-driven fields move every week by design (days left in quarter), so they aren't monitored.
NUMERIC = [
    "amount",
    "days_in_stage",
    "deal_age_days",
    "close_date_pushes",
    "activities_30d",
    "meetings_30d",
    "inbound_emails_30d",
    "contacts_engaged",
    "days_since_activity",
    "rep_win_rate",
]
CATEGORICAL = ["stage_id", "segment", "lead_source", "product_line", "has_next_step", "decision_maker_engaged"]


def psi(reference: pd.Series, current: pd.Series) -> float:
    """Population stability index between two category mixes (above 0.2 is a meaningful shift)."""
    cats = reference.index.union(current.index)
    r = reference.reindex(cats).fillna(0).clip(lower=1e-4)
    c = current.reindex(cats).fillna(0).clip(lower=1e-4)
    return float(((c - r) * np.log(c / r)).sum())


def evidently_drift(reference: pd.DataFrame, current: pd.DataFrame, html_path: Path | None = None) -> pd.DataFrame:
    """Per-column drift from Evidently's DataDriftPreset (it picks the statistical test per column)."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        from evidently import DataDefinition, Dataset, Report
        from evidently.presets import DataDriftPreset

    numeric = [c for c in NUMERIC + ["score"] if c in current]
    categorical = [c for c in CATEGORICAL if c in current]
    cols = numeric + categorical
    ref, cur = reference[cols].copy(), current[cols].copy()
    for c in categorical:
        ref[c], cur[c] = ref[c].astype(str), cur[c].astype(str)
    definition = DataDefinition(numerical_columns=numeric, categorical_columns=categorical)
    snapshot = Report([DataDriftPreset()]).run(
        Dataset.from_pandas(cur, data_definition=definition), Dataset.from_pandas(ref, data_definition=definition)
    )
    if html_path is not None:
        html_path.parent.mkdir(parents=True, exist_ok=True)
        snapshot.save_html(str(html_path))
    rows = []
    for m in snapshot.dict()["metrics"]:
        cfg = m.get("config", {})
        if not cfg.get("type", "").endswith("ValueDrift"):
            continue
        method, threshold, value = cfg["method"], float(cfg["threshold"]), float(m["value"])
        drifted = value < threshold if "p_value" in method else value > threshold
        rows.append({"feature": cfg["column"], "method": method, "score": value, "threshold": threshold, "drifted": drifted})
    return pd.DataFrame(rows)


def production_info() -> dict:
    v = read(
        "select version, train_cutoff, holdout_brier from ml.model_versions where promoted order by version desc limit 1"
    )
    if v.empty:
        raise SystemExit("No production model recorded in ml.model_versions. Run: uv run python -m ml.train")
    row = v.iloc[0]
    return {"version": int(row.version), "train_cutoff": pd.Timestamp(row.train_cutoff), "holdout_brier": float(row.holdout_brier)}


def grade_recent(inputs: Inputs, week: pd.Timestamp) -> dict:
    """3-class Brier of the scores deals actually received, for deals scored in recent weeks that have since closed."""
    scores = read(
        "select distinct on (snapshot_week, deal_id) snapshot_week, deal_id, p_won_this_quarter, p_won_later, p_lost "
        "from ml.deal_scores "
        "where snapshot_week >= :start and snapshot_week < :week "
        "order by snapshot_week, deal_id, (source = 'production') desc",  # production scores over backtest ones
        start=(week - pd.Timedelta(weeks=GRADE_WEEKS)).date(),
        week=week.date(),
    )
    if scores.empty:
        return {"graded_n": 0, "recent_brier": None}
    scores["snapshot_week"] = pd.to_datetime(scores.snapshot_week)
    snaps = inputs.snaps[["snapshot_week", "deal_id", "outcome", "outcome_known_at"]]
    g = scores.merge(snaps, on=["snapshot_week", "deal_id"])
    g = g[g.outcome.notna() & (g.outcome_known_at < week.tz_localize("UTC"))]
    if g.empty:
        return {"graded_n": 0, "recent_brier": None}
    y = np.eye(len(CLASSES))[g.outcome.map({c: i for i, c in enumerate(CLASSES)}).to_numpy()]
    p = g[["p_won_this_quarter", "p_won_later", "p_lost"]].to_numpy()
    return {"graded_n": int(len(g)), "recent_brier": float(np.mean(np.sum((p - y) ** 2, axis=1)))}


def run(inputs: Inputs | None = None, model=None) -> dict:
    """Monitor the latest snapshot week. Returns the summary, including whether a retrain is due and why."""
    import mlflow

    from ml.tracking import setup

    inputs = inputs or load_inputs()
    setup()
    if model is None:
        model = mlflow.sklearn.load_model(f"models:/{MODEL_NAME}@production")
    prod = production_info()
    week = inputs.data_end
    snaps, x = inputs.snaps, inputs.x

    cutoff = prod["train_cutoff"]
    cutoff = cutoff.tz_convert("UTC").tz_localize(None) if cutoff.tzinfo else cutoff
    cur_rows = snaps[snaps.snapshot_week == week]
    # Compare like with like: deal ages, stage mix and scores all move with the point in the quarter,
    # so the reference is the same weeks of the quarter (+/- 1) from the year before training ended.
    woq = int(cur_rows.week_of_quarter.iloc[0])
    ref_rows = snaps[
        (snaps.snapshot_week < cutoff)
        & (snaps.snapshot_week >= cutoff - pd.DateOffset(months=3 * REFERENCE_QUARTERS))
        & snaps.week_of_quarter.between(woq - 1, woq + 1)
    ]
    reference = ref_rows.assign(score=predict(model, x.loc[ref_rows.index]).won_this_quarter.to_numpy())
    current = cur_rows.assign(score=predict(model, x.loc[cur_rows.index]).won_this_quarter.to_numpy())

    html = REPORT_DIR / f"drift_{week.date()}.html"
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # Evidently's internal numpy deprecation notices
        drift = evidently_drift(reference, current, html)
    features = drift[drift.feature != "score"]
    share = float(features.drifted.mean()) if len(features) else 0.0
    pred = drift[drift.feature == "score"]
    prediction_drift = bool(pred.drifted.iloc[0]) if len(pred) else False

    deals = inputs.deals
    created = deals.created_at.dt.tz_convert(None)
    ref_new = deals[(created >= cutoff - pd.DateOffset(months=3)) & (created < cutoff)]
    cur_new = deals[(created >= week - pd.Timedelta(days=14)) & (created < week)]
    lead_psi = psi(ref_new.lead_source.value_counts(normalize=True), cur_new.lead_source.value_counts(normalize=True))

    graded = grade_recent(inputs, week)
    ratio = graded["recent_brier"] / prod["holdout_brier"] if graded["recent_brier"] else None
    weeks_since = int((week - cutoff).days // 7)

    data_signal = share >= DRIFT_SHARE_THRESHOLD or prediction_drift or lead_psi > PSI_THRESHOLD
    perf_signal = ratio is not None and graded["graded_n"] >= 100 and ratio > 1 + BRIER_DEGRADATION
    if data_signal and perf_signal:
        due, reason = True, "drift"
    elif weeks_since >= RETRAIN_EVERY_WEEKS:
        due, reason = True, "scheduled"
    else:
        due, reason = False, None

    summary = {
        "snapshot_week": week.date(),
        "production_version": prod["version"],
        "weeks_since_training": weeks_since,
        "open_deals": int(len(current)),
        "reference_rows": int(len(reference)),
        "features_monitored": int(len(features)),
        "features_drifted": int(features.drifted.sum()),
        "drift_share": round(share, 4),
        "prediction_drift": prediction_drift,
        "prediction_drift_score": float(pred.score.iloc[0]) if len(pred) else None,
        "new_deals_14d": int(len(cur_new)),
        "paid_social_share_new": round(float((cur_new.lead_source == "Paid social").mean()), 4) if len(cur_new) else None,
        "lead_source_psi": round(lead_psi, 4),
        "graded_deals": graded["graded_n"],
        "recent_brier": graded["recent_brier"],
        "reference_brier": prod["holdout_brier"],
        "brier_ratio": ratio,
        "data_drift_signal": bool(data_signal),
        "performance_signal": bool(perf_signal),
        "retrain_due": due,
        "retrain_reason": reason,
        "report_path": str(html.relative_to(ROOT)),
    }
    w = {"w": week.date()}
    replace_rows(pd.DataFrame([summary]), "monitoring_runs", "snapshot_week = :w", w)
    replace_rows(drift.assign(snapshot_week=week.date()), "feature_drift", "snapshot_week = :w", w)
    _log_report(summary, html)
    return summary


def _log_report(summary: dict, html: Path):
    """Keep each week's Evidently report in MLflow (experiment halden-monitoring), next to its numbers."""
    import os

    import mlflow

    exp = "halden-monitoring"
    if mlflow.get_experiment_by_name(exp) is None:
        root = os.getenv("MLFLOW_ARTIFACT_ROOT", "").rstrip("/")
        mlflow.create_experiment(exp, artifact_location=f"{root}/{exp}" if root else None)
    with mlflow.start_run(experiment_id=mlflow.get_experiment_by_name(exp).experiment_id, run_name=f"monitor-{summary['snapshot_week']}"):
        mlflow.set_tags({"kind": "monitoring", "retrain_due": str(summary["retrain_due"]), "reason": str(summary["retrain_reason"])})
        mlflow.log_metrics({k: float(v) for k, v in summary.items() if isinstance(v, (int, float)) and not isinstance(v, bool) and v is not None})
        mlflow.log_artifact(str(html))
        # cloud machines are wiped after each run, so the week's CRM import file is kept here too
        crm = ROOT / "outputs" / "crm_exports" / f"deal_scores_for_crm_{summary['snapshot_week']}.csv"
        if crm.exists():
            mlflow.log_artifact(str(crm))


def main():
    s = run()
    print(f"Week of {s['snapshot_week']}: {s['features_drifted']}/{s['features_monitored']} features drifted "
          f"({s['drift_share']:.0%}), prediction drift {'yes' if s['prediction_drift'] else 'no'}, "
          f"lead-source PSI {s['lead_source_psi']:.2f}")
    if s["recent_brier"] is not None:
        print(f"Accuracy on {s['graded_deals']:,} weekly scores of deals that have since closed: Brier {s['recent_brier']:.3f} vs {s['reference_brier']:.3f} at training")
    print(f"Retrain due: {s['retrain_due']}{' (' + s['retrain_reason'] + ')' if s['retrain_due'] else ''}. Report: {s['report_path']}")


if __name__ == "__main__":
    main()
