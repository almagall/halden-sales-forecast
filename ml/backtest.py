"""Time-based backtest: for each quarter, train only on what was known when it began, then score it.

Compares the calibrated logistic baseline and the LightGBM challenger on deal-level accuracy, and
compares the model's quarter forecast with the two stage methods (CRM default stage probabilities
and Halden's historical stage rates) on forecast error at week 6. Out-of-sample scores for every
past week are saved as the report's score history.

    uv run python -m ml.backtest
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

from .config import HEADLINE_WEEK
from .data import replace_rows
from .features import training_rows
from .forecast import stage_rate_table
from .models import fit_calibrated, metrics, predict
from .pipeline import Inputs, forecasts_for, label_array, load_inputs, score_rows
from .tracking import setup

KINDS = ["logistic", "lightgbm"]
FIRST_TEST_QUARTER = "2025Q3"  # two quarters of history before the first test


def run(inputs: Inputs) -> dict:
    snaps, x = inputs.snaps, inputs.x
    quarters = sorted(q for q in snaps.snapshot_quarter.unique() if q >= FIRST_TEST_QUARTER)
    metric_rows, forecast_rows, preds = [], [], {k: [] for k in KINDS}
    for q in quarters:
        test = snaps[snaps.snapshot_quarter == q]
        cutoff = test.quarter_start.iloc[0].tz_localize("UTC")
        train, y, w = training_rows(snaps, cutoff)
        rates = stage_rate_table(train, y, w)
        complete = test.quarter_end.iloc[0] < inputs.data_end
        for kind in KINDS:
            model = fit_calibrated(kind, x.loc[train.index], y, train.snapshot_week, w)
            p = predict(model, x.loc[test.index])
            preds[kind].append((model, test, p))
            if complete:
                m = metrics(label_array(test), p)
                metric_rows.append({"quarter": q, "model": kind, "train_rows": len(train), **m})
            fc = forecasts_for(p.won_this_quarter, inputs, test, rates, cutoff, "backtest", f"backtest-{kind}")
            fc.loc[fc.method == "model", "method"] = f"model_{kind}"
            forecast_rows.append(fc if kind == KINDS[0] else fc[fc.method.str.startswith("model_")])
        print(f"  {q}: trained on {train.index.nunique():,} snapshots, scored {len(test):,}")
    return {
        "metrics": pd.DataFrame(metric_rows),
        "forecasts": pd.concat(forecast_rows, ignore_index=True),
        "preds": preds,
    }


def forecast_error(fc: pd.DataFrame, week: int = HEADLINE_WEEK) -> pd.DataFrame:
    fc = fc[fc.team == "All"]
    done = fc[fc.actual.notna() & (fc.week_of_quarter == week)].copy()
    done["abs_pct_error"] = (done.expected - done.actual).abs() / done.actual
    return done.pivot_table(index="quarter", columns="method", values="abs_pct_error")


def first_warning_week(fc: pd.DataFrame) -> pd.DataFrame:
    """For quarters that missed quota: the first week each method's forecast fell below quota."""
    rows = []
    fc = fc[fc.team == "All"]
    for q, g in fc[fc.actual.notna()].groupby("quarter"):
        if g.actual.iloc[0] >= g.quota.iloc[0]:
            continue
        for method, m in g.groupby("method"):
            below = m[m.expected < m.quota].week_of_quarter
            rows.append(
                {"quarter": q, "method": method, "first_week_below_quota": int(below.min()) if len(below) else None}
            )
    return pd.DataFrame(rows)


def plot_error_by_week(fc: pd.DataFrame, path: Path):
    done = fc[fc.actual.notna() & (fc.team == "All")].copy()
    done["abs_pct_error"] = (done.expected - done.actual).abs() / done.actual
    t = done.groupby(["week_of_quarter", "method"]).abs_pct_error.mean().unstack()
    ax = t.plot(figsize=(8, 4.5), marker="o")
    ax.set_xlabel("Week of quarter")
    ax.set_ylabel("Mean absolute % error vs actual")
    ax.set_title("Quarter forecast error by week (backtest)")
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    plt.tight_layout()
    plt.savefig(path, dpi=120)
    plt.close()


def main():
    argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter).parse_args()
    print("Loading snapshots...")
    inputs = load_inputs()
    setup()
    print("Backtesting by quarter:")
    res = run(inputs)
    m, fc = res["metrics"], res["forecasts"]
    summary = m.groupby("model")[
        ["brier", "log_loss", "auc_won_this_quarter", "auc_won_ever", "ece_won_this_quarter"]
    ].mean()
    champion = summary.brier.idxmin()
    err = forecast_error(fc)
    warn = first_warning_week(fc)

    print("\nDeal-level accuracy (mean over test quarters):")
    print(summary.round(3).to_string())
    print(f"\nWeek-{HEADLINE_WEEK} forecast error by quarter:")
    print(err.round(3).to_string())
    print("\nMean week-6 error:", err.mean().round(3).to_dict())
    if len(warn):
        print("\nQuarters that missed quota - first week each method warned:")
        print(warn.to_string(index=False))

    # history of out-of-sample scores, from the champion's quarterly models
    print(f"\nSaving out-of-sample score history ({champion})...")
    scores, factors = [], []
    for model, test, _ in res["preds"][champion]:
        s, f = score_rows(model, inputs, test, f"backtest-{champion}", "backtest")
        scores.append(s)
        factors.append(f)
    scores, factors = pd.concat(scores), pd.concat(factors)
    replace_rows(scores, "deal_scores", "source = 'backtest'")
    replace_rows(factors, "deal_score_factors", "source = 'backtest'")
    m["is_champion"] = m.model == champion
    replace_rows(m, "backtest_metrics")
    keep = fc[fc.method.isin(["crm_stage_probability", "historical_stage_rates", f"model_{champion}"])].copy()
    keep.loc[keep.method == f"model_{champion}", "method"] = "model"
    replace_rows(keep, "forecasts", "source = 'backtest'")

    with mlflow.start_run(run_name="backtest") as run_:
        mlflow.set_tag("kind", "backtest")
        mlflow.log_param("test_quarters", ",".join(m.quarter.unique()))
        mlflow.log_param("champion", champion)
        for kind, row in summary.iterrows():
            for k, v in row.items():
                mlflow.log_metric(f"{kind}_{k}", float(v))
        for method, v in err.mean().items():
            mlflow.log_metric(f"week{HEADLINE_WEEK}_abs_pct_error_{method}", float(v))
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            m.to_csv(tmp / "backtest_metrics.csv", index=False)
            fc.to_csv(tmp / "backtest_forecasts.csv", index=False)
            plot_error_by_week(fc, tmp / "forecast_error_by_week.png")
            mlflow.log_artifacts(str(tmp))
        print(f"\nLogged MLflow run {run_.info.run_id}. Champion: {champion}.")


if __name__ == "__main__":
    np.seterr(all="ignore")
    main()
