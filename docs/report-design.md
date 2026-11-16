# Halden Sales Forecast: Power BI report design

**Status:** draft for review (Nov 2026)
**File:** `powerbi/Halden_Sales_Forecast.pbip` (PBIP: TMDL model + PBIR report)
**Canvas:** 1920 × 1080, "Sky" light theme (see `docs/design/sky-*.png`; page background #C9D9EE), free Power BI Desktop (no Fabric, no RLS)

## Who it's for and what it must do

**Users:** the VP of Sales (Monday forecast call) and the two regional managers (East, West) running deal reviews and 1:1s.

**Purpose:** a forecast they can trust, and the specific deals, stages and reps to act on before the quarter is lost.

**Rules for every page**
- Each page answers one question. A visual stays only if it changes a decision.
- **Native visuals first.** A custom visual (e.g. Deneb) is used only where a native one genuinely can't do the job, and the reason is noted in this doc.
- **Fully dynamic.** Every number, title, flag and highlight is computed from the data and the slicers. Nothing is typed in that would go stale when next week's data arrives.
- **No hindsight.** The report never encodes what we know happened. In particular:
  - Nothing names or targets a specific rep, stage, channel or quarter. Visuals compare everything against benchmarks computed from the data (team median, trailing quarters), so whatever stands out, stands out on its own.
  - Every value is point-in-time: a deal's score, flags and stage are as of the selected week, using only data known that week. Outcomes appear only for deals and quarters that had finished by then.
  - Thresholds are fixed business rules (e.g. 14 days without activity) or percentiles computed from history before the selected week, never tuned to make a known story appear.
  - Model accuracy is shown only from out-of-sample scores (backtest scores were made by models trained before each quarter began).
- Flags come from rules evaluated on the data, never from known outcomes or pre-written advice.
- No time-relative wording baked into text ("this week"); dates come from the data.
- The ML layer adds what rules can't: a calibrated win probability, slip risk, reasons, and a forecast range. Rules handle CRM hygiene. They never duplicate each other.
- Every number reconciles to a SQL check against Neon before sign-off.

**Global elements (every page)**
- Header: "Halden Equipment · Sales Forecast & Pipeline", page title, as-of week, model version (all from data).
- Slicers (synced): **As-of week** (defaults to the latest; any past week replays exactly what was known then), Team (East / West / All). The quarter follows from the as-of week. Deal scores exist for every week since July 2025, so replay works back that far.
- Left navigation between pages.

---

## Page 1. Forecast: will we hit the quarter?

**Decision:** what number to commit to leadership, and how big the gap is while there's time to act.

| Visual | What it shows | Why it earns its place |
|---|---|---|
| KPI cards | Quota · Won to date · Forecast P50 (P10–P90) · Gap to quota at P50 · Chance of hitting quota | The answer in five numbers |
| Forecast trend (line, by week of quarter) | Model P50 with P10–P90 band (native error bars), CRM stage-weighted, rep commit, quota line; the final actual appears only for finished quarters | Shows how each method's call moved through the quarter |
| Pacing (cumulative won vs straight-line quota pace) | Where bookings stand vs where they should be by now | Separates "behind" from "back-loaded" |
| Forecast composition (stacked bar) | Won to date + expected from open deals by stage + expected new deals | Shows how much of the forecast still depends on deals that don't exist yet |

**Key measures:** `Quota`, `Won to Date`, `Forecast P50/P10/P90`, `Gap to Quota`, `Chance to Hit Quota`, `Stage-Weighted Forecast`, `Rep Commit`, `Pace Target to Date`.

---

## Page 2. Deal risk: which deals need attention?

**Decision:** which deals each manager reviews with reps, and what to ask about.

| Visual | What it shows | Why |
|---|---|---|
| Deal table (sorted by $ at risk) | Deal, rep, stage, amount, close date, **win this quarter %**, change vs last week, **slip risk**, top reason, hygiene flags | The review list; one row = one conversation |
| Scatter: amount vs win-this-quarter % | Every open deal, sized by amount, colored by score band | Big deals at risk stand out in one glance |
| Hygiene flag counts (bar) | No activity 14+ days · close date passed · pushed 2+ times · stuck in stage (above the stage's 75th-percentile dwell, from deals that left that stage before the as-of week) · no next step | Rule-based CRM hygiene, clickable to filter the table |
| Score-band summary | Open pipeline $ by High / Fair / Low | How much of the pipeline is real |

**Drill-through (hidden page): Deal detail**
- Weekly win-probability and slip-risk history, stage and close-date changes, top 3 reasons (helps/hurts), activity timeline.

**Key measures:** `$ at Risk` (amount × (1 − P win this quarter)), `Win This Quarter %`, `WoW Change`, `Slip Risk`, flag measures, `Open Pipeline`.

---

## Page 3. Conversion & velocity: where are deals leaking?

**Decision:** which stage, segment or channel needs a process or budget change.

| Visual | What it shows | Why |
|---|---|---|
| Stage conversion, selected quarter to date vs trailing 4 quarters | Pass rate out of each stage, with the difference highlighted when it exceeds a set margin | Shows whichever stage is converting worse than usual |
| Lost reasons by stage (100% bar), selected quarter vs trailing | Why deals die, where | Separates price/competitor losses from "went dark", and shows when the mix shifts |
| Win rate and average deal by lead source | Per channel, with share of new deals over time | Shows whether the channel mix is moving toward better or worse converting sources |
| Sales cycle by segment (bar of median and 75th-percentile days; native, since box plots aren't) | Days from create to close | Sets realistic close-date expectations |

**Key measures:** `Stage Pass Rate`, `Pass Rate vs Trailing`, `Win Rate`, `Avg Won Deal`, `Median Cycle Days`, `Lost Deals`.

---

## Page 4. Rep coaching: who needs help, and with what?

**Decision:** the focus of each rep's 1:1, based on evidence rather than gut feel.

| Visual | What it shows | Why |
|---|---|---|
| Rep matrix (conditional formatting vs team median) | Attainment, win rate, avg deal, cycle days, pipeline coverage, **commit accuracy**, hygiene score | One row per rep; outliers light up |
| Weakest stage per rep | Each rep's pass rate by stage vs team | Makes coaching specific ("Proposal, not prospecting") |
| Commit vs actual by rep (finished quarters only) | Rep commit at a chosen week of quarter vs final won | Shows each rep's commit bias in either direction |

**Key measures:** `Attainment %`, `Rep Win Rate`, `Pipeline Coverage`, `Commit Accuracy`, `Hygiene Score`, `Stage Pass Rate vs Team`.

---

## Page 5. Model trust: why believe the forecast?

**Decision:** whether leadership should run the quarter on the model's number, and whether the model still deserves that trust.

| Visual | What it shows | Why |
|---|---|---|
| Backtest: forecast error by finished quarter and method, at a chosen week of quarter (parameter, default 6) | Model vs CRM stage % vs historical stage rates vs rep commit | The headline proof, without cherry-picking the week |
| Calibration (predicted vs actual win rate by probability bucket, out-of-sample scores of resolved deals) | Does "70%" mean 70%? | Trust in each deal score |
| Model health trend (by week) | Share of features drifting, lead-source PSI, accuracy on closed deals vs training | Shows the model watching itself |
| Model history (table) | Version, type, trained, reason (scheduled / drift), promoted, holdout Brier | Retraining is visible and audited |

**Key measures:** `Forecast Error %`, `Weeks Within 10% of Actual` (per method and finished quarter: how early each method's forecast came within ±10% and stayed there), `Calibration Gap`, `Drift Share`, `Lead Source PSI`, `Brier Ratio`.

---

## Data model (star schema)

**Dimensions:** `Date` (from `dim_date`), `Rep` (with team, manager), `Company`, `Stage`, `Lead Source`, `Segment`, `Product Line`, `Quarter`.

**Facts (from a new dbt `reporting` schema, rebuilt every Monday):**

| View | Grain | Feeds |
|---|---|---|
| `rpt_forecast_weekly` | quarter × week × method (+ team) | Page 1, 5 |
| `rpt_open_deals` | deal (latest week) with scores, top 3 reasons, flags, WoW change | Page 2 |
| `rpt_deal_history` | deal × week | Deal detail |
| `rpt_stage_transitions` | stage exit | Page 3, 4 |
| `rpt_deals` | deal (all, incl. closed) | Page 3, 4 |
| `rpt_rep_quarter` | rep × quarter × week (quota, won to date, commit) | Page 1, 4 |
| `rpt_backtest`, `rpt_calibration` | quarter × method; probability bucket | Page 5 |
| `rpt_model_health`, `rpt_model_versions` | week; version | Page 5 |

Import mode, refreshed manually in Desktop after the Monday run.

## Small pipeline additions needed

1. **Chance of hitting quota:** add `p_hit_quota` to `ml.forecasts` (already available from the 10,000 simulations).
2. **Forecast composition:** add `expected_open` and `expected_new` to `ml.forecasts`.
3. **Team-level forecast:** forecasts are company-level today; team slicing of the forecast needs per-team simulation (or the forecast cards ignore the Team slicer, labeled "company").

## Hindsight check (run before sign-off)

For every visual and measure: would it look and behave the same if the data told a different story? If any title, threshold, filter, sort or highlight only makes sense because we know what happened, it gets rewritten. Two practical tests:
1. **Replay a past week** with the as-of slicer: nothing on any page may reveal what happened after that week.
2. **Read every text element** (titles, labels, tooltips): all of it is built from measures, not typed.

## Visuals: native first

Planned visuals are all native (cards, line with error bars, clustered/stacked bar, scatter, table and matrix with conditional formatting). Custom visuals are reserved for cases a native one can't handle; candidates if needed: a fan chart for the forecast range, or a deal timeline on the drill-through page. Any custom visual added is noted here with the reason.

## What stays out

Lead-count vanity cards, pies, maps, industry breakdowns that don't drive a decision, and any AI-written narrative (out of scope).

## Open questions for review

1. Keep page 5 as its own page, or fold the backtest into page 1? (Recommended: its own page.)
2. Team-level forecast (option 3 above): build per-team simulation, or keep the forecast company-level?
3. ~~Theme~~ **Decided:** "Sky": light floating-window layout, blue `#2F7FEA` and sky `#38BDF8` accents, coral `#E8607A` for risk, teal `#1FB394` for good. Page frame is a background image; ring, dot meters, stepper and delta arrows are DAX SVG measures in native visuals. The dark "Glacier" design (`docs/design/glacier-*.png`) is kept for a future report.
