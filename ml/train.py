"""Train both models on everything known now, compare with production, and promote if better.

    uv run python -m ml.train            # train, register, promote only if the rule passes
    uv run python -m ml.train --promote  # promote the better new model regardless (needs approval)

Promotion rule: each model type is graded by a copy trained only on data from before the last 8
weeks, then scored on those weeks' resolved deals (out of sample). Re-fitting production's own model
type on fresh data is a routine refresh. Switching to the other type needs a Brier score at least 2%
better without worse calibration; otherwise production's type is refreshed instead.
"""

from __future__ import annotations

import argparse
import tempfile
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import mlflow
import numpy as np
import pandas as pd
from mlflow.models import infer_signature

from .config import CLASSES, MODEL_NAME, PROMOTE_ECE_TOLERANCE, PROMOTE_MIN_BRIER_GAIN
from .data import replace_rows
from .explain import contributions
from .features import labels, training_rows
from .models import fit_calibrated, metrics, predict
from .pipeline import load_inputs
from .tracking import production_version, setup

KINDS = ["logistic", "lightgbm"]
HOLDOUT_WEEKS = 8


def calibration_plot(y_this: np.ndarray, p: np.ndarray, path: Path):
    bins = np.linspace(0, 1, 11)
    idx = np.clip(np.digitize(p, bins) - 1, 0, 9)
    xs = [p[idx == b].mean() for b in range(10) if (idx == b).any()]
    ys = [y_this[idx == b].mean() for b in range(10) if (idx == b).any()]
    plt.figure(figsize=(5, 5))
    plt.plot([0, 1], [0, 1], "--", color="grey")
    plt.plot(xs, ys, "o-")
    plt.xlabel("Predicted chance of winning this quarter")
    plt.ylabel("Share actually won this quarter")
    plt.title("Calibration (holdout)")
    plt.tight_layout()
    plt.savefig(path, dpi=120)
    plt.close()


def run(reason: str = "scheduled", force_promote: bool = False, auto_promote: bool = True, inputs=None) -> dict:
    """Train both models, register them, and promote the better one if it passes the rule.

    auto_promote=False registers the challenger but leaves production alone, so a person can review it
    in MLflow first and promote it with: uv run python -m ml.promote --version N
    """
    inputs = inputs or load_inputs()
    client = setup()
    snaps, x = inputs.snaps, inputs.x
    cutoff = snaps.snapshot_at.max()  # data through the Sunday before the latest snapshot
    hold_start = cutoff - pd.Timedelta(weeks=HOLDOUT_WEEKS)
    hold = snaps[(snaps.snapshot_at >= hold_start) & snaps.outcome.notna() & (snaps.outcome_known_at < cutoff)]
    y_hold = labels(hold).astype(float)
    print(
        f"Training through {cutoff.date()}; holdout = {len(hold):,} resolved snapshots from the last {HOLDOUT_WEEKS} weeks"
    )

    candidates = {}
    for kind in KINDS:
        tr_e, y_e, w_e = training_rows(snaps, hold_start, include_current=True)
        eval_model = fit_calibrated(kind, x.loc[tr_e.index], y_e, tr_e.snapshot_week, w_e)
        m = metrics(y_hold, predict(eval_model, x.loc[hold.index]))
        tr, y, w = training_rows(snaps, cutoff, include_current=True)
        model = fit_calibrated(kind, x.loc[tr.index], y, tr.snapshot_week, w)
        candidates[kind] = {
            "metrics": m,
            "model": model,
            "train_rows": int(tr.index.nunique()),
            "eval_model": eval_model,
        }
        print(
            f"  {kind:9s} holdout Brier {m['brier']:.4f}  ECE {m['ece_won_this_quarter']:.4f}  AUC(this quarter) {m['auc_won_this_quarter']:.3f}"
        )

    best = min(candidates, key=lambda k: candidates[k]["metrics"]["brier"])
    chal = candidates[best]
    prod = production_version(client)
    prod_metrics = None
    if prod is not None:
        # Fair comparison: the production model has already seen most of these holdout weeks, so it's
        # graded by its own recipe (same model type) re-fit on data from before the holdout. Retraining
        # that recipe on fresh data is a refresh; switching model type has to clear the 2% bar.
        prod_kind = prod.tags.get("model_type") or getattr(
            mlflow.sklearn.load_model(f"models:/{MODEL_NAME}@production"), "kind_", best
        )
        prod_metrics = candidates[prod_kind]["metrics"]
    if prod_metrics is None:
        passes, why = True, "no production model yet"
    elif best == prod_kind:
        passes, why = True, f"refresh of the production recipe ({best}) on data through {cutoff.date()}"
    else:
        gain = 1 - chal["metrics"]["brier"] / prod_metrics["brier"]
        ece_ok = chal["metrics"]["ece_won_this_quarter"] <= prod_metrics["ece_won_this_quarter"] + PROMOTE_ECE_TOLERANCE
        passes = gain >= PROMOTE_MIN_BRIER_GAIN and ece_ok
        why = f"{best} vs production's {prod_kind}: Brier {gain:+.1%}, calibration {'ok' if ece_ok else 'worse'}"
        if not passes:
            # the better recipe didn't clear the bar: refresh production's own recipe instead
            best, chal = prod_kind, candidates[prod_kind]
            passes, why = True, why + f"; refreshing {prod_kind} instead"
    promote = (passes and auto_promote) or force_promote
    if passes and not auto_promote:
        why += " (waiting for review)"

    versions = []
    for kind, c in candidates.items():
        with mlflow.start_run(run_name=f"train-{kind}") as run:
            mlflow.set_tags({"kind": "train", "model_type": kind, "reason": reason})
            mlflow.log_params(
                {
                    "model_type": kind,
                    "train_cutoff": str(cutoff.date()),
                    "train_rows": c["train_rows"],
                    "holdout_weeks": HOLDOUT_WEEKS,
                    "features": len(c["model"].feature_names_),
                }
            )
            mlflow.log_metrics({f"holdout_{k}": float(v) for k, v in c["metrics"].items() if k != "rows"})
            if prod_metrics:
                mlflow.log_metrics(
                    {f"production_holdout_{k}": float(v) for k, v in prod_metrics.items() if k != "rows"}
                )
            with tempfile.TemporaryDirectory() as tmp:
                tmp = Path(tmp)
                xh = x.loc[hold.index]
                p_hold = predict(c["eval_model"], xh)
                calibration_plot(
                    (y_hold == 0).astype(float), p_hold.won_this_quarter.to_numpy(), tmp / "calibration.png"
                )
                imp = contributions(c["model"], xh).abs().mean().sort_values(ascending=False)
                imp.rename("mean_abs_impact").to_csv(tmp / "feature_importance.csv")
                pd.Series(c["model"].feature_names_).to_csv(tmp / "features.csv", index=False, header=False)
                mlflow.log_artifacts(str(tmp))
            sample = x.loc[hold.index[:50], c["model"].feature_names_]
            # cloudpickle: the calibrated wrapper and LightGBM booster aren't skops-serializable
            info = mlflow.sklearn.log_model(
                c["model"],
                name="model",
                registered_model_name=MODEL_NAME,
                serialization_format="cloudpickle",
                signature=infer_signature(sample, c["model"].predict_proba(sample)),
            )
            version = info.registered_model_version
            client.set_model_version_tag(MODEL_NAME, version, "model_type", kind)
            versions.append({"kind": kind, "version": version, "run_id": run.info.run_id})

    chal_version = next(v["version"] for v in versions if v["kind"] == best)
    client.set_registered_model_alias(MODEL_NAME, "challenger", chal_version)
    if promote:
        client.set_registered_model_alias(MODEL_NAME, "production", chal_version)
    print(f"\nChallenger: {best} (v{chal_version}). {'PROMOTED to production' if promote else 'Not promoted'}: {why}")

    rows = []
    for v in versions:
        m = candidates[v["kind"]]["metrics"]
        rows.append(
            {
                "version": int(v["version"]),
                "model_type": v["kind"],
                "trained_at": pd.Timestamp.now(tz="UTC"),
                "train_cutoff": cutoff,
                "reason": reason,
                "holdout_brier": m["brier"],
                "holdout_ece": m["ece_won_this_quarter"],
                "holdout_auc_this_quarter": m["auc_won_this_quarter"],
                "holdout_auc_won": m.get("auc_won_ever"),
                "production_holdout_brier": prod_metrics["brier"] if prod_metrics else None,
                "is_challenger": v["kind"] == best,
                "promoted": bool(promote and v["kind"] == best),
                "decision": why,
                "run_id": v["run_id"],
            }
        )
    if promote:  # only one version is production at a time
        import sqlalchemy as sa

        from .data import engine

        with engine().begin() as conn:
            conn.execute(sa.text("update ml.model_versions set promoted = false where promoted"))
    replace_rows(
        pd.DataFrame(rows), "model_versions", "version = any(:v)", {"v": [int(v["version"]) for v in versions]}
    )
    assert CLASSES  # keeps the import for readers: models predict CLASSES in this order
    return {
        "challenger": best,
        "challenger_version": int(chal_version),
        "promoted": bool(promote),
        "decision": why,
        "train_cutoff": str(cutoff.date()),
        "holdout_brier": candidates[best]["metrics"]["brier"],
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--promote", action="store_true", help="promote the better new model even if the rule fails")
    ap.add_argument("--reason", default="manual", help="why this retrain ran (scheduled, drift, manual)")
    args = ap.parse_args()
    run(reason=args.reason, force_promote=args.promote)


if __name__ == "__main__":
    np.seterr(all="ignore")
    main()
