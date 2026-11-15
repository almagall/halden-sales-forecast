# Halden Sales Forecast

End-to-end B2B sales pipeline and forecast for a fictional equipment company, Halden Equipment Co.
HubSpot-shaped CRM data lands in Postgres, is modeled with dbt, scored by a calibrated
won-this-quarter / won-later / lost model, monitored for drift, and reported in Power BI.
Scores go back to the CRM as a HubSpot import file.

**Stack:** Neon Postgres · dbt · Prefect Cloud · scikit-learn / LightGBM / SHAP · MLflow (Neon + Backblaze B2) · Evidently · Power BI Desktop

## Layout

| Folder | What lives there |
|---|---|
| `simulator/` | Data engine, scenario file, planted-story checks |
| `ingestion/` | HubSpot interface + simulator adapter (incremental loads into `raw_hubspot`, `raw_sheets`) |
| `dbt/` | Staging, marts, weekly deal snapshots, tests |
| `ml/` | Features, training, backtest, scoring, forecast simulation, explanations |
| `monitoring/` | Evidently checks |
| `flows/` | Prefect flows (weekly run, retrain, catch-up) and the dbt runner |
| `powerbi/` | `.pbix` and theme |
| `docs/` | Spec and runbook |
| `scripts/` | Connection checks |

## Setup

```bash
brew install libomp          # macOS only: LightGBM needs OpenMP (install Homebrew first: https://brew.sh)
uv sync                      # creates .venv with Python 3.12 and all dependencies
cp .env.example .env         # then fill in the values
uv run python scripts/check_neon.py
uv run prefect cloud login
uv run python scripts/check_prefect.py
uv run python scripts/check_mlflow.py
```

## Simulated CRM data

`simulator/` generates the CRM history and each new week in HubSpot's object structure.
Everything it plants (rep behaviors, the Q4 2026 shortfall, the mid-November drift) is set in
`simulator/scenario.yaml`, and `simulator/checks.py` verifies each story is visible in the data.

```bash
uv run python -m ingestion.backfill        # create raw tables, load Jan 2025 - Oct 18 2026, run story checks
uv run python -m ingestion.load --weeks 1  # simulate and load the next week
uv run python -m flows.run_dbt build      # dbt models + tests (staging -> marts)
uv run python -m simulator.local_run && uv run python -m simulator.checks   # full calendar, no database
uv run pytest
```

## Machine learning

`ml/` predicts, for every open deal, the chance it's won this quarter, won later or lost (calibrated
logistic regression vs LightGBM), rolls that into a P10/P50/P90 quarter forecast, and explains each
score. Runs are tracked in MLflow (metadata in Neon, model files in Backblaze B2).

```bash
uv run python -m ml.backtest   # quarter-by-quarter backtest vs CRM stage % and historical stage rates
uv run python -m ml.train      # train both models, register, promote only if >=2% better Brier
uv run python -m ml.score      # score this week's deals, update the forecast, write the CRM import file
uv run python -m ml.promote --version 5  # point production at a reviewed version (or roll back)
uv run python scripts/mlflow_ui.py  # MLflow dashboard at http://127.0.0.1:5000 (see docs/mlflow-guide.md)
```

## Weekly pipeline (Prefect)

`flows/weekly.py` runs the week end to end: simulate and load the week, `dbt build` (a failed test
stops the run), score deals and update the forecast, monitor, then retrain when due and re-score if a
new model is promoted.

Monitoring (`monitoring/drift.py`, Evidently) compares this week's open deals with the same weeks of the
quarter from the year before training, checks the lead-source mix of new deals (PSI), and grades past
scores of deals that have since closed. Results land in `ml.monitoring_runs` and `ml.feature_drift`,
and each week's HTML report is logged to the `halden-monitoring` experiment in MLflow. A retrain is
due every 4 weeks, or sooner when drift and slipping accuracy show up together.

```bash
uv run python -m flows.weekly            # the next finished week
uv run python -m flows.weekly --weeks 3  # catch up, one flow run per week
uv run python -m flows.weekly --review   # retrain if due, but leave promotion to you
uv run python -m flows.weekly --serve    # or: schedule from this Mac (only while it's awake)
```

**In the cloud (free):** the deployment `halden-weekly-monday` runs every Monday at 7:13am Pacific on
Prefect's managed machines, using the code on GitHub `main` and the settings in the `halden-env`
Prefect secret. Set up once, then re-run `push_secrets` after changing `.env` and `deploy` after
changing packages or the schedule:

```bash
uv run python scripts/push_secrets.py   # .env -> Prefect secret blocks (asks for a read-only GitHub token)
uv run python -m flows.deploy           # create/update the managed work pool and Monday deployment
```

All data is synthetic, generated for a fictional company.
