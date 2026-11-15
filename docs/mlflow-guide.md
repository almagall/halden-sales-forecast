# MLflow guide: where to look and how to read it

MLflow keeps a record of every model training and backtest run: the scores, the charts, and the
saved models. Run metadata lives in Neon (`mlflow` database); files live in Backblaze B2.

## Open it

```bash
uv run python scripts/mlflow_ui.py
```

Then go to http://127.0.0.1:5000. Press `Ctrl+C` in the terminal to stop it.

## Step 0: Switch to the right view

**Where:** top-left corner, two buttons: **GenAI** and **Model training**.
**Do:** click **Model training**. GenAI is for chatbots and prompts and won't show these runs properly.

## Step 1: The list of runs

**Where:** left sidebar → **halden-outcome-model** → **Runs**.

| Run name | What it is | When it appears |
|---|---|---|
| `backtest` | Tests the approach on past quarters | Each `ml.backtest` |
| `train-logistic` | The simpler baseline model | Each `ml.train` |
| `train-lightgbm` | The more complex challenger model | Each `ml.train` |

The **Created** column shows when each run happened (newest on top). The **Models** column shows
which runs produced a saved model.

## Step 2: One run's scores

**Where:** click a run name (e.g. **train-lightgbm**) → **Overview** tab.

**Metrics box** (top left). "Holdout" means scored on recent deals the model did not train on.

| Metric | Plain meaning | Good looks like |
|---|---|---|
| `holdout_auc_won_this_quarter` | How well it ranks deals likely to close this quarter above unlikely ones | 0.75–0.85 (above 0.90 is suspicious: likely leakage) |
| `holdout_auc_won_ever` | Same, for winning at all | 0.75–0.85 |
| `holdout_ece_won_this_quarter` | Average gap between predicted % and actual % (0.05 ≈ 5 points off) | Under 0.05 |
| `holdout_brier` | Overall error score; lower is better. Only meaningful compared between models | Lower than the other model |
| `holdout_brier_won_this_quarter` | Same, for "this quarter" only | Lower than the other model |
| `holdout_log_loss` | Error score that punishes confident wrong answers | Lower than the other model |
| `production_holdout_*` | The current production model's scores on the same holdout | What the new model must beat |

**Parameters box:** `train_cutoff` (last date of data learned from), `train_rows` (weekly deal
snapshots learned from), `features` (number of inputs), `model_type`.

**Right panel:** the `reason` tag says why it trained (`scheduled`, `drift`, `manual`).
**Registered models** shows which model version this run produced.

## Step 3: One run's charts and files

**Where:** same run → **Artifacts** tab → click a file to preview it.

Training runs:

| File | What it shows | How to read it |
|---|---|---|
| `calibration.png` | Predicted % vs actual % | Dots near the dashed diagonal = trustworthy percentages. Above the line = model too cautious there; below = too optimistic. |
| `feature_importance.csv` | Which inputs moved scores the most | Should make business sense (pushes, days in stage, activity, rep history). A strange input at the top = investigate. |
| `features.csv` | The exact list of inputs | Reference |
| `model/` | The saved model | Loaded by scoring; not for reading |

Backtest run:

| File | What it shows |
|---|---|
| `forecast_error_by_week.png` | **Key case-study chart.** One line per forecasting method; lower = more accurate. The model should sit below the CRM stage method, especially early in the quarter. |
| `backtest_metrics.csv` | Scores per quarter for both models |
| `backtest_forecasts.csv` | Every week's forecast from every method, next to what actually closed |

The backtest **Overview** also has `week6_abs_pct_error_<method>`: average forecast error at
week 6 of the quarter, as a fraction (0.147 = 14.7%).

## Step 4: Compare two models side by side

**Where:** **Runs** page → tick the checkboxes next to two runs → **Compare** (appears at the top).
Lower Brier and lower ECE win. This is the comparison the promotion rule makes automatically.

## Step 5: Which model is live

**Where:** left sidebar → **Model registry** → **halden-outcome-model**.

| Column | Meaning |
|---|---|
| **Version** | Each trained model gets a new number |
| **Aliases** | **production** = the model scoring deals each week (Power BI, CRM export). **challenger** = best candidate from the latest training |
| **Source run** | Click to jump back to that run's scores |

After a retrain, check whether **production** moved to the new version (promoted) or stayed
(not good enough). The reason is also in Neon: `select * from ml.model_versions order by version`.

## How to interpret it, in one line each

- **AUC:** can you trust the ranking of deals?
- **Calibration (chart + ECE):** can you trust the percentages? This matters most for the dollar forecast.
- **Brier:** which model to keep (promotion rule: at least 2% better, calibration no worse).
- **Backtest:** does any of it beat how the team forecasts today?

Easy to misread:
- The backtest champion (average of past quarters) and the production model (best on the most
  recent 8 weeks) can differ. Recent performance decides what goes live.
- Holdout scores use recent deals that have already closed, which favors fast-closing deals,
  so live performance is usually a little lower.

## Routine after each retrain

1. **Runs:** find the new `train-…` runs and check the `reason` tag.
2. **Compare:** new challenger vs production. Brier at least 2% lower and ECE no worse?
3. **Artifacts → calibration.png:** do the dots still follow the diagonal?
4. **Model registry:** did the **production** alias move? If not, the old model stays, which is fine.

Red flags: AUC above 0.90, calibration dots far from the diagonal, a promotion with worse
calibration, or holdout row counts dropping sharply (a data problem upstream).
