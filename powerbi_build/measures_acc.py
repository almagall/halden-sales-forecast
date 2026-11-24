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
AMBER = "rgb(233,162,59)"
GRAY = "rgb(185,198,216)"
FAINT = "rgb(205,214,228)"
SLATE = "rgb(124,139,161)"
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
  '+0" pts";-0" pts";0" pts"')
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

# ---------------------------------------------------------------- forecast error by method
m("Acc Method Error SVG", f"""-- average abs % error by week of quarter per method, finished quarters before the selected week
VAR _pts =
    ADDCOLUMNS (
        CALCULATETABLE ( SUMMARIZE ( {A}, {A}[method], {A}[week_of_quarter] ), {FIN_A}, {TEAM_A} ),
        "@e", CALCULATE ( AVERAGE ( {A}[abs_pct_error] ), {FIN_A}, {TEAM_A} )
    )
VAR _maxwk = MAXX ( _pts, {A}[week_of_quarter] )
VAR _ymax = MIN ( 0.6, MAX ( 0.2, ROUNDUP ( MAXX ( _pts, [@e] ) * 10, 0 ) / 10 ) )
VAR _x0 = 50
VAR _w = 740
VAR _h = 200
VAR _grid =
    CONCATENATEX ( GENERATESERIES ( 0, ROUND ( _ymax * 10, 0 ) ),
        VAR _y = 10 + _h * ( 1 - [Value] / 10 / _ymax )
        RETURN "<line x1='" & _x0 & "' x2='" & ( _x0 + _w ) & "' y1='" & FORMAT ( _y, "0.0" ) & "' y2='" & FORMAT ( _y, "0.0" ) & "' stroke='{LINE}'/>"
            & "<text x='" & ( _x0 - 8 ) & "' y='" & FORMAT ( _y + 4, "0.0" ) & "' text-anchor='end' font-family='Segoe UI' font-size='11' fill='{MUTED}'>" & [Value] * 10 & "%</text>", "" )
VAR _xlab =
    CONCATENATEX ( FILTER ( GENERATESERIES ( 1, _maxwk ), MOD ( [Value], 2 ) = 1 ),
        "<text x='" & FORMAT ( _x0 + _w * ( [Value] - 1 ) / ( _maxwk - 1 ), "0.0" ) & "' y='" & ( 10 + _h + 18 ) & "' text-anchor='middle' font-family='Segoe UI' font-size='11' fill='{MUTED}'>W" & [Value] & "</text>", "" )
VAR _xw = _x0 + _w * ( _wq - 1 ) / ( _maxwk - 1 )
VAR _mark =
    "<line x1='" & FORMAT ( _xw, "0.0" ) & "' x2='" & FORMAT ( _xw, "0.0" ) & "' y1='4' y2='" & ( 10 + _h ) & "' stroke='{INK}' stroke-dasharray='3 3'/>"
        & "<text x='" & FORMAT ( _xw + 6, "0.0" ) & "' y='14' font-family='Segoe UI' font-size='11.5' font-weight='600' fill='{INK}'>This week (W" & _wq & ")</text>"
VAR _methods = ADDCOLUMNS ( DISTINCT ( SELECTCOLUMNS ( _pts, "@m", {A}[method] ) ),
    "@ord", SWITCH ( [@m], "Historical rates", 1, "CRM stage %", 2, "Rep commit", 3, "Model", 4, 0 ),
    "@col", SWITCH ( [@m], "Model", "{BLUE}", "Rep commit", "{AMBER}", "CRM stage %", "{SLATE}", "{FAINT}" ) )
VAR _lines =
    CONCATENATEX ( _methods,
        VAR _m = [@m]
        VAR _c = [@col]
        VAR _mine = FILTER ( _pts, {A}[method] = _m )
        VAR _ev = MAXX ( FILTER ( _mine, {A}[week_of_quarter] = _wq ), [@e] )
        RETURN
            "<polyline points='"
                & CONCATENATEX ( _mine, FORMAT ( _x0 + _w * ( {A}[week_of_quarter] - 1 ) / ( _maxwk - 1 ), "0.0" ) & "," & FORMAT ( 10 + _h * ( 1 - [@e] / _ymax ), "0.0" ), " ", {A}[week_of_quarter], ASC )
                & "' fill='none' stroke='" & _c & "' stroke-width='" & SWITCH ( _m, "Model", "3.5", "Historical rates", "1.5", "2.2" ) & "'"
                & IF ( _m = "Historical rates", " stroke-dasharray='4 4'", "" ) & " stroke-linejoin='round' stroke-linecap='round'/>"
                & IF ( NOT ISBLANK ( _ev ), "<circle cx='" & FORMAT ( _xw, "0.0" ) & "' cy='" & FORMAT ( 10 + _h * ( 1 - _ev / _ymax ), "0.0" ) & "' r='" & IF ( _m = "Model", 5, 4 ) & "' fill='" & _c & "'/>" ),
        "", [@ord], ASC )
VAR _rank = ADDCOLUMNS ( _methods,
    "@ev", VAR _mm = [@m] RETURN MAXX ( FILTER ( _pts, {A}[method] = _mm && {A}[week_of_quarter] = _wq ), [@e] ),
    "@wi", VAR _mm = [@m] RETURN CALCULATE ( {WITHIN}, {A}[method] = _mm, {FIN_A}, {TEAM_A} ) )
VAR _list =
    CONCATENATEX ( _rank,
        VAR _ev = [@ev]
        VAR _o = [@ord]
        VAR _i = COUNTROWS ( FILTER ( _rank, [@ev] < _ev || ( [@ev] = _ev && [@ord] > _o ) ) )
        VAR _y = 22 + _i * 46
        RETURN
            "<rect x='830' y='" & ( _y - 9 ) & "' width='10' height='10' rx='3' fill='" & [@col] & "'/>"
                & "<text x='846' y='" & _y & "' font-family='Segoe UI' font-size='13' fill='{INK}'>" & [@m] & "</text>"
                & "<text x='1000' y='" & _y & "' text-anchor='end' font-family='Segoe UI' font-size='15' font-weight='600' fill='{INK}'>" & IF ( ISBLANK ( _ev ), "–", FORMAT ( _ev, "0.0%" ) ) & "</text>"
                & "<text x='846' y='" & ( _y + 17 ) & "' font-family='Segoe UI' font-size='11.5' fill='{MUTED}'>within ±10% in " & FORMAT ( [@wi], "0%" ) & " of weeks</text>",
        "" )
RETURN IF ( NOT ISEMPTY ( _pts ) && _maxwk > 1,
    "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 -14 1040 254'>"
        & "<text x='830' y='-4' font-family='Segoe UI' font-size='11' font-weight='600' letter-spacing='0.8' fill='{MUTED}'>ERROR AT W" & _wq & "</text>"
        & _grid & _xlab & _mark & _lines & _list & "</svg>",
    "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 1040 254'><text x='520' y='120' text-anchor='middle' font-family='Segoe UI' font-size='14' fill='{MUTED}'>No finished quarters before this week</text></svg>" )""",
  category="ImageUrl")

# ---------------------------------------------------------------- calibration
m("Acc Calibration SVG", f"""-- model's chance vs actual win rate by 10-pt bucket, out-of-sample scores, quarters finished before the selected week
-- buckets with under 100 deals are left out; call-outs = lowest, middle and highest bucket scored 20%+ (fixed rule)
VAR _b =
    FILTER (
        ADDCOLUMNS (
            CALCULATETABLE ( VALUES ( {CAL}[bucket] ), {FIN_CAL} ),
            "@n", CALCULATE ( SUM ( {CAL}[deals] ), {FIN_CAL} ),
            "@p", DIVIDE ( CALCULATE ( SUMX ( {CAL}, {CAL}[deals] * {CAL}[avg_predicted] ), {FIN_CAL} ), CALCULATE ( SUM ( {CAL}[deals] ), {FIN_CAL} ) ),
            "@a", DIVIDE ( CALCULATE ( SUMX ( {CAL}, {CAL}[deals] * {CAL}[actual_rate] ), {FIN_CAL} ), CALCULATE ( SUM ( {CAL}[deals] ), {FIN_CAL} ) )
        ),
        [@n] >= 100
    )
VAR _x0 = 46
VAR _s = 190
VAR _dots =
    CONCATENATEX ( _b,
        "<circle cx='" & FORMAT ( _x0 + _s * [@p], "0.0" ) & "' cy='" & FORMAT ( _s * ( 1 - [@a] ), "0.0" )
            & "' r='" & FORMAT ( 3 + 6 * SQRT ( MIN ( [@n], 6000 ) / 6000 ), "0.0" ) & "' fill='{BLUE}' fill-opacity='0.85'/>", "" )
VAR _axes =
    "<rect x='" & _x0 & "' y='0' width='" & _s & "' height='" & _s & "' fill='none' stroke='{LINE}'/>"
        & "<line x1='" & _x0 & "' y1='" & _s & "' x2='" & ( _x0 + _s ) & "' y2='0' stroke='{GRAY}' stroke-dasharray='4 4'/>"
        & CONCATENATEX ( {{ 0, 0.5, 1 }},
            "<text x='" & ( _x0 - 6 ) & "' y='" & FORMAT ( _s * ( 1 - [Value] ) + 4, "0" ) & "' text-anchor='end' font-family='Segoe UI' font-size='11' fill='{MUTED}'>" & FORMAT ( [Value], "0%" ) & "</text>"
            & "<text x='" & FORMAT ( _x0 + _s * [Value], "0" ) & "' y='" & ( _s + 16 ) & "' text-anchor='middle' font-family='Segoe UI' font-size='11' fill='{MUTED}'>" & FORMAT ( [Value], "0%" ) & "</text>", "" )
        & "<text x='" & ( _x0 + _s / 2 ) & "' y='" & ( _s + 34 ) & "' text-anchor='middle' font-family='Segoe UI' font-size='11.5' fill='{MUTED}'>Model's chance →</text>"
        & "<text x='12' y='" & ( _s / 2 ) & "' transform='rotate(-90 12 " & ( _s / 2 ) & ")' text-anchor='middle' font-family='Segoe UI' font-size='11.5' fill='{MUTED}'>Actually won →</text>"
VAR _cand = FILTER ( _b, {CAL}[bucket] >= 2 )
VAR _k = COUNTROWS ( _cand )
VAR _lo = MINX ( _cand, {CAL}[bucket] )
VAR _hi = MAXX ( _cand, {CAL}[bucket] )
VAR _mid = MINX ( FILTER ( _cand, VAR _bk = {CAL}[bucket] RETURN COUNTROWS ( FILTER ( _cand, {CAL}[bucket] < _bk ) ) = INT ( _k / 2 ) ), {CAL}[bucket] )
VAR _picks = FILTER ( _cand, {CAL}[bucket] = _lo || {CAL}[bucket] = _mid || {CAL}[bucket] = _hi )
VAR _calls =
    CONCATENATEX ( _picks,
        VAR _bk = {CAL}[bucket]
        VAR _i = COUNTROWS ( FILTER ( _picks, {CAL}[bucket] < _bk ) )
        VAR _g = ROUND ( ( [@a] - [@p] ) * 100, 0 )
        RETURN
            "<text x='" & ( _x0 + _s + 34 ) & "' y='" & ( 30 + _i * 50 ) & "' font-family='Segoe UI' font-size='13.5' fill='{INK}'>Scored <tspan font-weight='600'>"
                & FORMAT ( [@p], "0%" ) & "</tspan> → won <tspan font-weight='600'>" & FORMAT ( [@a], "0%" ) & "</tspan></text>"
                & "<text x='" & ( _x0 + _s + 34 ) & "' y='" & ( 48 + _i * 50 ) & "' font-family='Segoe UI' font-size='11.5' fill='{MUTED}'>" & FORMAT ( _g, "+0;-0;0" ) & " pts</text>",
        "", {CAL}[bucket], ASC )
VAR _note =
    "<text x='" & ( _x0 + _s + 34 ) & "' y='182' font-family='Segoe UI' font-size='12' fill='{MUTED}'>Dots above the line = deals won</text>"
        & "<text x='" & ( _x0 + _s + 34 ) & "' y='198' font-family='Segoe UI' font-size='12' fill='{MUTED}'>more often than the model said</text>"
RETURN IF ( NOT ISEMPTY ( _b ),
    "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='-4 -8 600 250'>" & _axes & _dots & _calls & _note & "</svg>",
    "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 600 250'><text x='300' y='120' text-anchor='middle' font-family='Segoe UI' font-size='14' fill='{MUTED}'>No finished quarters before this week</text></svg>" )""",
  category="ImageUrl")

# ---------------------------------------------------------------- model health
SPARK = """VAR _w = 220
VAR _sh = 40
VAR _xs = 300
VAR _thrY = 4 + ( _sh - 8 ) * ( 1 - ( _thr - _lo ) / ( _hi - _lo ) )
VAR _pts = FILTER ( _last, NOT ISBLANK ( [@v] ) )
VAR _cnt = COUNTROWS ( _pts )
VAR _lastV = MAXX ( TOPN ( 1, _pts, {H}[snapshot_week], DESC ), [@v] )
VAR _bad = _lastV > _thr
VAR _line =
    CONCATENATEX ( _pts,
        VAR _sw = {H}[snapshot_week]
        VAR _i = COUNTROWS ( FILTER ( _pts, {H}[snapshot_week] < _sw ) )
        RETURN FORMAT ( _xs + 4 + ( _w - 8 ) * DIVIDE ( _i, MAX ( _cnt - 1, 1 ) ), "0.0" ) & "," & FORMAT ( _y0 + 4 + ( _sh - 8 ) * ( 1 - ( MIN ( MAX ( [@v], _lo ), _hi ) - _lo ) / ( _hi - _lo ) ), "0.0" ),
        " ", {H}[snapshot_week], ASC )"""


def health_row(label, sub, col, thr, lo, hi, fmt, suffix, y0, missing):
    spark = SPARK.replace("{H}", H)
    return f"""VAR _row{y0} =
    VAR _y0 = {y0}
    VAR _thr = {thr}
    VAR _lo = {lo}
    VAR _hi = {hi}
    VAR _last = ADDCOLUMNS ( _weeks, "@v", CALCULATE ( MAX ( {H}[{col}] ) ) )
    {spark.replace(chr(10), chr(10) + '    ')}
    RETURN
        "<text x='0' y='" & ( _y0 + 18 ) & "' font-family='Segoe UI' font-size='14.5' font-weight='600' fill='{INK}'>{label}</text>"
            & "<text x='0' y='" & ( _y0 + 36 ) & "' font-family='Segoe UI' font-size='12' fill='{MUTED}'>{sub}</text>"
            & "<line x1='" & _xs & "' x2='" & ( _xs + _w ) & "' y1='" & FORMAT ( _y0 + _thrY, "0.0" ) & "' y2='" & FORMAT ( _y0 + _thrY, "0.0" ) & "' stroke='{CORAL}' stroke-dasharray='4 3'/>"
            & "<text x='" & ( _xs + _w + 4 ) & "' y='" & FORMAT ( _y0 + _thrY + 4, "0.0" ) & "' font-family='Segoe UI' font-size='10.5' fill='{CORAL}'>" & FORMAT ( _thr, "{fmt}" ) & "{suffix}</text>"
            & IF ( _cnt > 1, "<polyline points='" & _line & "' fill='none' stroke='{BLUE}' stroke-width='2.2'/>", "" )
            & "<text x='590' y='" & ( _y0 + 26 ) & "' font-family='Segoe UI' font-size='17' font-weight='600' fill='{INK}'>" & IF ( ISBLANK ( _lastV ), "–", FORMAT ( _lastV, "{fmt}" ) & "{suffix}" ) & "</text>"
            & IF ( ISBLANK ( _lastV ),
                "<text x='680' y='" & ( _y0 + 25 ) & "' font-family='Segoe UI' font-size='12' fill='{MUTED}'>{missing}</text>",
                "<rect x='680' y='" & ( _y0 + 11 ) & "' width='" & IF ( _bad, 60, 40 ) & "' height='20' rx='10' fill='" & IF ( _bad, "{CORAL}", "{TEAL}" ) & "'/>"
                    & "<text x='" & IF ( _bad, 710, 700 ) & "' y='" & ( _y0 + 25 ) & "' text-anchor='middle' font-family='Segoe UI' font-size='12' font-weight='600' fill='white'>" & IF ( _bad, "Signal", "OK" ) & "</text>" )"""


m("Acc Health SVG", f"""-- the two weekly retrain checks (monitoring/drift.py), last 4 checks up to the selected week, company-wide
VAR _weeks = TOPN ( 4, CALCULATETABLE ( VALUES ( {H}[snapshot_week] ), REMOVEFILTERS ( {H} ), {H}[snapshot_week] <= _week ), {H}[snapshot_week], DESC )
{health_row("Data drift", "Share of the model’s inputs drifting", "drift_share", DRIFT_SHARE, 0, 0.8, "0%", "", 0, "No check yet")}
{health_row("Accuracy drift", "Recent error vs error when trained", "brier_ratio", BRIER_RATIO, 0.7, 1.3, "0.00", "x", 66, "Too few graded deals")}
RETURN IF ( NOT ISEMPTY ( _weeks ),
    "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 1000 170'>"
        & _row0 & "<line x1='0' x2='1000' y1='56' y2='56' stroke='{LINE}'/>" & _row66 & "<line x1='0' x2='1000' y1='122' y2='122' stroke='{LINE}'/>"
        & "<text x='0' y='150' font-family='Segoe UI' font-size='12' fill='{MUTED}'>Retrains when both checks fire, or every {RETRAIN_EVERY} weeks · last 4 weekly checks shown</text></svg>",
    "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 1000 170'><text x='500' y='80' text-anchor='middle' font-family='Segoe UI' font-size='14' fill='{MUTED}'>No health checks before this week</text></svg>" )""",
  category="ImageUrl")

# ---------------------------------------------------------------- rep commit bias
m("Acc Rep Commit SVG", f"""-- commit at this week of quarter vs what closed, last 4 quarters that finished before the selected week
-- bias = total commit / total closed - 1; red when 25%+ off either way; reps with under 4 such quarters shown as new (gray)
VAR _r =
    FILTER (
        ADDCOLUMNS (
            VALUES ( {REP}[rep_name] ),
            "@c", CALCULATE ( SUM ( {RC}[commit_amount] ), {RC}[week_of_quarter] = _wq, {FIN4_RC}, {TEAM_RC} ),
            "@f", CALCULATE ( SUM ( {RC}[final_won] ), {RC}[week_of_quarter] = _wq, {FIN4_RC}, {TEAM_RC} ),
            "@q", CALCULATE ( DISTINCTCOUNT ( {RC}[quarter] ), {RC}[week_of_quarter] = _wq, {FIN4_RC}, {TEAM_RC} )
        ),
        [@f] > 0
    )
VAR _rb = ADDCOLUMNS ( _r, "@b", [@c] / [@f] - 1, "@new", [@q] < 4 )
VAR _cx0 = 120
VAR _cw = 330
VAR _rh = 17
VAR _n = COUNTROWS ( _rb )
VAR _zero = _cx0 + _cw * 0.6 / 1.8
VAR _rows =
    CONCATENATEX ( _rb,
        VAR _b = [@b]
        VAR _new = [@new]
        VAR _nm = {REP}[rep_name]
        VAR _i = COUNTROWS ( FILTER ( _rb, ( [@new] = FALSE () && _new ) || ( [@new] = _new && ( [@b] > _b || ( [@b] = _b && {REP}[rep_name] < _nm ) ) ) ) )
        VAR _y = _i * _rh
        VAR _xb = _cx0 + _cw * ( MIN ( MAX ( _b, -0.6 ), 1.2 ) + 0.6 ) / 1.8
        VAR _col = IF ( _new, "{GRAY}", IF ( ABS ( _b ) >= 0.25, "{CORAL}", "rgb(150,190,245)" ) )
        RETURN
            "<text x='0' y='" & ( _y + 12 ) & "' font-family='Segoe UI' font-size='12' fill='" & IF ( _new, "{GRAY}", "{INK}" ) & "'>" & _nm & IF ( _new, " (new)", "" ) & "</text>"
                & "<rect x='" & FORMAT ( MIN ( _zero, _xb ), "0.0" ) & "' y='" & ( _y + 3 ) & "' width='" & FORMAT ( MAX ( ABS ( _xb - _zero ), 2 ), "0.0" ) & "' height='10' rx='3' fill='" & _col & "'/>"
                & "<text x='520' y='" & ( _y + 12 ) & "' text-anchor='end' font-family='Segoe UI' font-size='12' font-weight='600' fill='"
                & IF ( _new, "{GRAY}", IF ( ABS ( _b ) >= 0.25, "{CORAL}", "{INK}" ) ) & "'>" & FORMAT ( _b, "+0%;-0%;0%" ) & "</text>",
        "" )
RETURN IF ( _n > 0,
    "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 540 " & ( _n * _rh + 18 ) & "'>"
        & "<line x1='" & FORMAT ( _zero, "0.0" ) & "' x2='" & FORMAT ( _zero, "0.0" ) & "' y1='0' y2='" & ( _n * _rh ) & "' stroke='{INK}' stroke-width='1.2'/>"
        & _rows
        & "<text x='" & FORMAT ( _cx0 + _cw * 0.1 / 1.8, "0.0" ) & "' y='" & ( _n * _rh + 13 ) & "' text-anchor='middle' font-family='Segoe UI' font-size='10.5' fill='{MUTED}'>commits low</text>"
        & "<text x='" & FORMAT ( _cx0 + _cw * 1.5 / 1.8, "0.0" ) & "' y='" & ( _n * _rh + 13 ) & "' text-anchor='middle' font-family='Segoe UI' font-size='10.5' fill='{MUTED}'>commits high</text></svg>",
    "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 540 190'><text x='270' y='90' text-anchor='middle' font-family='Segoe UI' font-size='14' fill='{MUTED}'>No finished quarters before this week</text></svg>" )""",
  category="ImageUrl")
