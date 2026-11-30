"""Accuracy page measures: can we trust the forecast? Imported by measures.py (same '_Measures' table).

No hindsight:
- only quarters that FINISHED BEFORE the selected week count (backtest, calibration, rep commits)
- the backtest rows are out-of-sample: each past quarter was forecast by a model trained only on what was known
  when that quarter began (ml/backtest.py)
- health checks and the model in use are those of the selected week (latest check on or before it)
- every note is built from the data (rank, direction, counts); call-outs come from a fixed rule
Thresholds mirror monitoring/drift.py: drift share 50%, Brier ratio 1.10, scheduled retrain every 4 weeks.
"""

from .measures import BLUE, CORAL, INK, LINE, MUTED, TEAL, add

A = "'Fact - Forecast Accuracy'"
CAL = "'Fact - Calibration'"
H = "'Fact - Model Health'"
V = "'Fact - Model Versions'"
RC = "'Fact - Rep Commits'"
REP = "'Dimension - Rep'"
SW = "'Dimension - Snapshot Week'"
FOLDER = "Accuracy"
CORAL_HEX = "#E8607A"
TEAL_HEX = "#1FB394"
GRAY_HEX = "#B9C6D8"
DRIFT_SHARE, BRIER_RATIO, RETRAIN_EVERY = 0.5, 1.1, 4

CTX = f"""VAR _week = [Selected Week]
VAR _team = [Selected Team]
VAR _wq = [Selected Week of Quarter]
VAR _qs = CALCULATE ( MAX ( {SW}[quarter_start] ), REMOVEFILTERS ( {SW} ), {SW}[snapshot_week] = _week )"""


def q_end(col):
    """Last day of a 'YYYYQn' quarter string."""
    return f"EOMONTH ( DATE ( VALUE ( LEFT ( {col}, 4 ) ), VALUE ( RIGHT ( {col}, 1 ) ) * 3, 1 ), 0 )"


def q_start(col):
    return f"DATE ( VALUE ( LEFT ( {col}, 4 ) ), VALUE ( RIGHT ( {col}, 1 ) ) * 3 - 2, 1 )"


FIN_A = f"KEEPFILTERS ( FILTER ( ALL ( {A}[quarter] ), {q_end(f'{A}[quarter]')} < _week ) )"
TEAM_A = f"{A}[team] = _team"
# last 4 quarters that finished before the selected week
FIN4_RC = (f"KEEPFILTERS ( FILTER ( ALL ( {RC}[quarter] ), {q_end(f'{RC}[quarter]')} < _week "
           f"&& {q_start(f'{RC}[quarter]')} >= EDATE ( _qs, -12 ) ) )")
TEAM_RC = f"KEEPFILTERS ( FILTER ( ALL ( {RC}[team] ), _team = \"All\" || {RC}[team] = _team ) )"
FIN_CAL = f"KEEPFILTERS ( FILTER ( ALL ( {CAL}[quarter_end] ), {CAL}[quarter_end] < _week ) )"
# the health check of the selected week (latest on or before it)
HW = f"VAR _hw = CALCULATE ( MAX ( {H}[snapshot_week] ), REMOVEFILTERS ( {H} ), {H}[snapshot_week] <= _week )"


def hv(col):
    return f"CALCULATE ( MAX ( {H}[{col}] ), REMOVEFILTERS ( {H} ), {H}[snapshot_week] = _hw )"


def hvb(col):
    """Boolean column of the selected week's health check (MAX doesn't take booleans)."""
    return f"( CALCULATE ( MAXX ( {H}, IF ( {H}[{col}], 1, 0 ) ), REMOVEFILTERS ( {H} ), {H}[snapshot_week] = _hw ) = 1 )"


def m(name, body, fmt="General", category=None):
    add(FOLDER, name, f"{CTX}\n{body}", fmt, category)


def per_method(expr):
    """Table of methods with @v = expr evaluated per method (finished quarters, team)."""
    return f"""ADDCOLUMNS (
        ALL ( {A}[method] ),
        "@v", CALCULATE ( {expr}, {FIN_A}, {TEAM_A} )
    )"""


ERR_AT = f"CALCULATE ( AVERAGE ( {A}[abs_pct_error] ), {A}[week_of_quarter] = _wq )"
WITHIN = f"AVERAGEX ( {A}, IF ( {A}[within_10], 1, 0 ) )"

# ---------------------------------------------------------------- KPIs
m("Acc Model Error", f"RETURN CALCULATE ( AVERAGE ( {A}[abs_pct_error] ), {A}[method] = \"Model\", {A}[week_of_quarter] = _wq, {FIN_A}, {TEAM_A} )", "0.0%")
m("Acc Model Error Note", f"""VAR _t = FILTER ( {per_method(ERR_AT)}, NOT ISBLANK ( [@v] ) )
VAR _mine = MAXX ( FILTER ( _t, {A}[method] = "Model" ), [@v] )
VAR _pos = COUNTROWS ( FILTER ( _t, [@v] < _mine ) ) + 1
VAR _n = COUNTROWS ( _t )
VAR _other = TOPN ( 1, FILTER ( _t, {A}[method] <> "Model" ), [@v], ASC )
VAR _oname = MAXX ( _other, {A}[method] )
VAR _oval = MAXX ( _other, [@v] )
RETURN IF ( ISBLANK ( _mine ), "No finished quarters yet",
    "At W" & _wq & " · " & IF ( _pos = 1, "best", IF ( _pos = 2, "2nd best", IF ( _pos = 3, "3rd", "last" ) ) ) & " of " & _n
        & " · " & IF ( _pos = 1, "next: ", "" ) & LOWER ( _oname ) & " " & FORMAT ( _oval, "0.0%" ) )""")
m("Acc Within 10", f"RETURN CALCULATE ( {WITHIN}, {A}[method] = \"Model\", {FIN_A}, {TEAM_A} )", "0%")
m("Acc Within 10 Note", f"""VAR _t = FILTER ( {per_method(WITHIN)}, NOT ISBLANK ( [@v] ) )
VAR _mine = MAXX ( FILTER ( _t, {A}[method] = "Model" ), [@v] )
VAR _pos = COUNTROWS ( FILTER ( _t, [@v] > _mine ) ) + 1
VAR _n = COUNTROWS ( _t )
VAR _other = TOPN ( 1, FILTER ( _t, {A}[method] <> "Model" ), [@v], DESC )
RETURN IF ( ISBLANK ( _mine ), "No finished quarters yet",
    IF ( _pos = 1, "Best", IF ( _pos = 2, "2nd best", IF ( _pos = 3, "3rd", "Last" ) ) ) & " of " & _n & " · "
        & IF ( _pos = 1, "next: ", "best: " ) & LOWER ( MAXX ( _other, {A}[method] ) ) & " " & FORMAT ( MAXX ( _other, [@v] ), "0%" ) )""")
m("Acc Calibration Gap", f"""VAR _t = CALCULATETABLE ( {CAL}, {FIN_CAL}, {CAL}[avg_predicted] >= 0.5 )
VAR _n = SUMX ( _t, {CAL}[deals] )
RETURN IF ( _n > 0, DIVIDE ( SUMX ( _t, {CAL}[deals] * ( {CAL}[actual_rate] - {CAL}[avg_predicted] ) ), _n ) * 100 )""",
  "+0;-0;0")  # points; the card title says "pts" (a "p" in the value clips at 28pt)
m("Acc Calibration Note", """VAR _g = [Acc Calibration Gap]
RETURN SWITCH ( TRUE (), ISBLANK ( _g ), "No finished quarters yet",
    ROUND ( _g, 0 ) > 0, "Likely deals win more often than scored",
    ROUND ( _g, 0 ) < 0, "Likely deals win less often than scored",
    "Likely deals win as often as scored" )""")
m("Acc Retrain Due", f"""{HW}
RETURN IF ( ISBLANK ( _hw ), "–", IF ( {hvb('retrain_due')}, "Yes", "No" ) )""")
m("Acc Retrain Note", f"""{HW}
VAR _due = {hvb('retrain_due')}
VAR _left = {RETRAIN_EVERY} - {hv('weeks_since_training')}
RETURN SWITCH ( TRUE (), ISBLANK ( _hw ), "No health check yet",
    _due, "Reason: " & {hv('retrain_reason')},
    _left <= 1, "Next scheduled retrain in 1 week",
    "Next scheduled retrain in " & _left & " weeks" )""")
m("Acc Model In Use", f"""{HW}
RETURN IF ( ISBLANK ( _hw ), "–", "v" & {hv('production_version')} )""")
m("Acc Model Note", f"""{HW}
VAR _v = {hv('production_version')}
VAR _type = CALCULATE ( MAX ( {V}[model_type] ), REMOVEFILTERS ( {V} ), {V}[version] = _v )
VAR _age = {hv('weeks_since_training')}
RETURN IF ( ISBLANK ( _hw ), "No health check yet",
    SWITCH ( _type, "lightgbm", "LightGBM", "logistic", "Logistic regression", _type ) & " · "
        & IF ( _age = 0, "trained this week", _age & IF ( _age = 1, " week old", " weeks old" ) ) )""")

# ---------------------------------------------------------------- forecast error by method (native line chart over week_of_quarter)
# one measure per method so each line gets its own color and style; finished quarters before the selected week only
METHODS = [("Model", "Acc Err Model"), ("Rep commit", "Acc Err Rep Commit"), ("CRM stage %", "Acc Err CRM"),
           ("Historical rates", "Acc Err Historical")]
for meth, name in METHODS:
    m(name, f'RETURN CALCULATE ( AVERAGE ( {A}[abs_pct_error] ), {A}[method] = "{meth}", {FIN_A}, {TEAM_A} )', "0%")
# summary table (rows = method): error at the selected week, share of weeks within 10%
m("Acc Method Error At Week", f"RETURN IF ( HASONEVALUE ( {A}[method] ), CALCULATE ( AVERAGE ( {A}[abs_pct_error] ), {A}[week_of_quarter] = _wq, {FIN_A}, {TEAM_A} ) )", "0.0%")
m("Acc Method Within 10", f"RETURN IF ( HASONEVALUE ( {A}[method] ), CALCULATE ( {WITHIN}, {FIN_A}, {TEAM_A} ) )", "0%")

# ---------------------------------------------------------------- calibration (native scatter over 'Fact - Calibration'[band])
# per 10-pt band, weighted by deals; bands with under 100 deals are left out (too few to judge)
CAL_N = f"CALCULATE ( SUM ( {CAL}[deals] ), {FIN_CAL} )"
m("Acc Cal Deals", f"VAR _n = {CAL_N}\nRETURN IF ( _n >= 100, _n )", "#,0")
m("Acc Cal Scored", f"""VAR _n = {CAL_N}
RETURN IF ( _n >= 100, DIVIDE ( CALCULATE ( SUMX ( {CAL}, {CAL}[deals] * {CAL}[avg_predicted] ), {FIN_CAL} ), _n ) )""", "0%")
m("Acc Cal Won", f"""VAR _n = {CAL_N}
RETURN IF ( _n >= 100, DIVIDE ( CALCULATE ( SUMX ( {CAL}, {CAL}[deals] * {CAL}[actual_rate] ), {FIN_CAL} ), _n ) )""", "0%")
add(FOLDER, "Acc Cal Gap", """VAR _s = [Acc Cal Scored]
VAR _w = [Acc Cal Won]
RETURN IF ( NOT ISBLANK ( _s ) && NOT ISBLANK ( _w ), ROUND ( ( _w - _s ) * 100, 0 ) )""", '+0" pts";-0" pts";0" pts"')
# the three bands called out in the side table: lowest, middle and highest band scored 20%+ (fixed rule, unchanged)
m("Acc Cal Callout", f"""VAR _cand =
    FILTER (
        -- the row's band (and bucket, its sort-by column, which visuals group by too) is cleared to see every band
        ADDCOLUMNS ( CALCULATETABLE ( VALUES ( {CAL}[bucket] ), {FIN_CAL}, REMOVEFILTERS ( {CAL}[band], {CAL}[bucket] ) ),
            "@n", VAR _bk = {CAL}[bucket] RETURN CALCULATE ( SUM ( {CAL}[deals] ), {FIN_CAL}, REMOVEFILTERS ( {CAL}[band] ), {CAL}[bucket] = _bk ) ),
        [@n] >= 100 && {CAL}[bucket] >= 2 )
VAR _k = COUNTROWS ( _cand )
VAR _lo = MINX ( _cand, {CAL}[bucket] )
VAR _hi = MAXX ( _cand, {CAL}[bucket] )
VAR _mid = MINX ( FILTER ( _cand, VAR _bk = {CAL}[bucket] RETURN COUNTROWS ( FILTER ( _cand, {CAL}[bucket] < _bk ) ) = INT ( _k / 2 ) ), {CAL}[bucket] )
VAR _b = SELECTEDVALUE ( {CAL}[bucket] )
RETURN IF ( NOT ISBLANK ( _b ) && ( _b = _lo || _b = _mid || _b = _hi ), 1 )""", "0")
for nm, src in [("Acc Cal Scored Callout", "Acc Cal Scored"), ("Acc Cal Won Callout", "Acc Cal Won")]:
    add(FOLDER, nm, f"IF ( [Acc Cal Callout] = 1, [{src}] )", "0%")
add(FOLDER, "Acc Cal Gap Callout", "IF ( [Acc Cal Callout] = 1, [Acc Cal Gap] )", '+0" pts";-0" pts";0" pts"')

# ---------------------------------------------------------------- model health (native table over 'Dimension - Health Check')
# rows: 1 = data drift (share of inputs drifting, retrain signal above 50%), 2 = accuracy drift (Brier ratio, above 1.10x)
HC = "'Dimension - Health Check'"
CHECK_COL = f'SWITCH ( SELECTEDVALUE ( {HC}[check_order] ), 1, {H}[drift_share], 2, {H}[brier_ratio] )'
m("Acc Health Point", f"""-- sparkline point (axis = 'Fact - Model Health'[snapshot_week]): the check's value in that week, last 4 checks only
VAR _w = MAX ( {H}[snapshot_week] )
-- the 4th most recent check on or before the selected week: points before it stay blank
VAR _from = MINX ( TOPN ( 4, CALCULATETABLE ( VALUES ( {H}[snapshot_week] ), REMOVEFILTERS ( {H} ), {H}[snapshot_week] <= _week ),
    {H}[snapshot_week], DESC ), {H}[snapshot_week] )
VAR _c = MIN ( {HC}[check_order] )
VAR _v = SWITCH ( _c, 1, MAX ( {H}[drift_share] ), 2, MAX ( {H}[brier_ratio] ) )
RETURN IF ( _w >= _from && _w <= _week, _v )""", "0.00")
m("Acc Health Value", f"""{HW}
VAR _c = SELECTEDVALUE ( {HC}[check_order] )
RETURN IF ( NOT ISBLANK ( _hw ), SWITCH ( _c, 1, {hv('drift_share')}, 2, {hv('brier_ratio')} ) )""", "0.00")
add(FOLDER, "Acc Health Now", f"""VAR _v = [Acc Health Value]
RETURN SWITCH ( SELECTEDVALUE ( {HC}[check_order] ),
    1, IF ( ISBLANK ( _v ), "No check yet", FORMAT ( _v, "0%" ) ),
    2, IF ( ISBLANK ( _v ), "Too few graded deals", FORMAT ( _v, "0.00" ) & "x" ) )""")
add(FOLDER, "Acc Health Threshold", f"""SWITCH ( SELECTEDVALUE ( {HC}[check_order] ), 1, "Above {DRIFT_SHARE:.0%}", 2, "Above {BRIER_RATIO:.2f}x" )""")
add(FOLDER, "Acc Health Status", f"""VAR _v = [Acc Health Value]
VAR _thr = SWITCH ( SELECTEDVALUE ( {HC}[check_order] ), 1, {DRIFT_SHARE}, 2, {BRIER_RATIO} )
RETURN IF ( HASONEVALUE ( {HC}[check_order] ), IF ( ISBLANK ( _v ), "–", IF ( _v > _thr, "Signal", "OK" ) ) )""")
add(FOLDER, "Color Acc Health Status", f"""SWITCH ( [Acc Health Status], "Signal", "{CORAL_HEX}", "OK", "{TEAL_HEX}", "#FFFFFF" )""")
add(FOLDER, "Color Acc Health Status Text", """IF ( [Acc Health Status] IN { "OK", "Signal" }, "#FFFFFF", "#7C8BA1" )""")

# ---------------------------------------------------------------- rep commit bias (native bar over 'Dimension - Rep'[rep_name])
# bias = total commit at this week of quarter / total closed - 1, last 4 quarters that finished before the selected week
RC_F = f"{RC}[week_of_quarter] = _wq, {FIN4_RC}, {TEAM_RC}"
m("Acc Rep Bias", f"""VAR _c = CALCULATE ( SUM ( {RC}[commit_amount] ), {RC_F} )
VAR _f = CALCULATE ( SUM ( {RC}[final_won] ), {RC_F} )
RETURN IF ( _f > 0, _c / _f - 1 )""", '+0%;-0%;0%')
m("Acc Rep Quarters", f"RETURN IF ( NOT ISBLANK ( [Acc Rep Bias] ), CALCULATE ( DISTINCTCOUNT ( {RC}[quarter] ), {RC_F} ) )", "0")
# red when 25%+ off either way, light blue otherwise, gray for reps with under 4 finished quarters (too new to judge)
add(FOLDER, "Color Acc Rep Bias", f"""VAR _b = [Acc Rep Bias]
RETURN SWITCH ( TRUE (), [Acc Rep Quarters] < 4, "{GRAY_HEX}", ABS ( _b ) >= 0.25, "{CORAL_HEX}", "#96BEF5" )""")
add(FOLDER, "Acc Rep Track Record", """VAR _q = [Acc Rep Quarters]
RETURN IF ( NOT ISBLANK ( _q ), IF ( _q < 4, "New: " & _q & IF ( _q = 1, " quarter", " quarters" ) & " of history", _q & " quarters" ) )""")
