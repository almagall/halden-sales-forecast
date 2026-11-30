"""Conversion page measures. Imported by measures.py, so they land in the same '_Measures' table.

No hindsight:
- only deals closed (or created) on or before the selected week count; outcomes come from deals already closed by then
- quarter-to-date numbers are compared with the SAME POINT in each of the last 4 quarters (same number of days in),
  never with full past quarters, because early in a quarter mostly fast losses have closed
- "usual" averages skip windows with no data (AVERAGEX ignores blanks)
- open deals are valued at their amount in that week's snapshot, not today's amount
"""

from .measures import BAD_HEX, BLUE, DW, GOOD_HEX, INK, LINE, MUTED, NEUTRAL_HEX, TEAL, CORAL, add

D = "'Dimension - Deal'"
SE = "'Fact - Stage Exits'"
ST = "'Dimension - Stage'"
SW = "'Dimension - Snapshot Week'"
FOLDER = "Conversion"
AMBER = "rgb(233,162,59)"
GRAY = "rgb(185,198,216)"

CTX = f"""VAR _week = [Selected Week]
VAR _team = [Selected Team]
VAR _qs = CALCULATE ( MAX ( {SW}[quarter_start] ), REMOVEFILTERS ( {SW} ), {SW}[snapshot_week] = _week )
VAR _days = INT ( _week - _qs )
VAR _s1 = EDATE ( _qs, -3 )
VAR _s2 = EDATE ( _qs, -6 )
VAR _s3 = EDATE ( _qs, -9 )
VAR _s4 = EDATE ( _qs, -12 )"""
TEAM_D = f"KEEPFILTERS ( FILTER ( ALL ( {D}[team] ), _team = \"All\" || {D}[team] = _team ) )"
TEAM_SE = f"KEEPFILTERS ( FILTER ( ALL ( {SE}[team] ), _team = \"All\" || {SE}[team] = _team ) )"


def usual(col):
    """True when a date falls in the first _days of any of the last 4 quarters."""
    return " || ".join(f"( {col} >= _s{k} && {col} <= _s{k} + _days )" for k in range(1, 5))


def usual_filter(col):
    return f"KEEPFILTERS ( FILTER ( ALL ( {col} ), {usual(col)} ) )"


QTD_CLOSED = f"{D}[is_closed] = TRUE (), {D}[closed_date] >= _qs, {D}[closed_date] <= _week, {TEAM_D}"
USUAL_CLOSED = f"{D}[is_closed] = TRUE (), {usual_filter(f'{D}[closed_date]')}, {TEAM_D}"
L4Q_CLOSED = f"{D}[is_closed] = TRUE (), {D}[closed_date] >= _s4, {D}[closed_date] < _qs, {TEAM_D}"  # last 4 completed quarters


def m(name, body, fmt="General", category=None):
    add(FOLDER, name, f"{CTX}\n{body}", fmt, category)


# ---------------------------------------------------------------- KPIs
m("Conv Win Rate QTD", f"""RETURN
    DIVIDE (
        CALCULATE ( COUNTROWS ( {D} ), {QTD_CLOSED}, {D}[is_won] = TRUE () ),
        CALCULATE ( COUNTROWS ( {D} ), {QTD_CLOSED} )
    )""", "0.0%")
m("Conv Win Rate Usual", f"""RETURN
    DIVIDE (
        CALCULATE ( COUNTROWS ( {D} ), {USUAL_CLOSED}, {D}[is_won] = TRUE () ),
        CALCULATE ( COUNTROWS ( {D} ), {USUAL_CLOSED} )
    )""", "0.0%")
m("Conv Median Cycle QTD", f"RETURN MEDIANX ( CALCULATETABLE ( {D}, {QTD_CLOSED}, {D}[is_won] = TRUE () ), {D}[cycle_days] )", "0")
m("Conv Median Cycle Usual", f"RETURN MEDIANX ( CALCULATETABLE ( {D}, {USUAL_CLOSED}, {D}[is_won] = TRUE () ), {D}[cycle_days] )", "0")
m("Conv Avg Won QTD", f"RETURN AVERAGEX ( CALCULATETABLE ( {D}, {QTD_CLOSED}, {D}[is_won] = TRUE () ), {D}[amount] )", "\\$#,0")
m("Conv Avg Won Usual", f"RETURN AVERAGEX ( CALCULATETABLE ( {D}, {USUAL_CLOSED}, {D}[is_won] = TRUE () ), {D}[amount] )", "\\$#,0")
m("Conv Lost QTD", f"RETURN CALCULATE ( COUNTROWS ( {D} ), {QTD_CLOSED}, {D}[is_won] = FALSE () ) + 0", "#,0")
m("Conv Lost Usual", f"""RETURN
    AVERAGEX (
        GENERATESERIES ( 1, 4 ),
        VAR _s = EDATE ( _qs, -3 * [Value] )
        RETURN CALCULATE ( COUNTROWS ( {D} ), {D}[is_closed] = TRUE (), {D}[is_won] = FALSE (),
            {D}[closed_date] >= _s, {D}[closed_date] <= _s + _days, {TEAM_D} )
    )""", "#,0")

NEW_PIPE = lambda s, e, wk: f"""SUMX (
            CALCULATETABLE ( {D}, {D}[created_date] >= {s}, {D}[created_date] <= {e}, {TEAM_D} ),
            IF (
                {D}[is_closed] && {D}[closed_date] <= {e},
                {D}[amount],
                COALESCE ( CALCULATE ( SUM ( {DW}[amount] ), {DW}[snapshot_week] = {wk} ), {D}[amount] )
            )
        )"""
m("Conv New Pipeline QTD", f"RETURN\n    {NEW_PIPE('_qs', '_week', '_week')}", "\\$#,0")
m("Conv New Pipeline Usual", f"""RETURN
    AVERAGEX (
        GENERATESERIES ( 1, 4 ),
        VAR _s = EDATE ( _qs, -3 * [Value] )
        VAR _e = _s + _days
        VAR _wk = CALCULATE ( MAX ( {SW}[snapshot_week] ), REMOVEFILTERS ( {SW} ), {SW}[snapshot_week] <= _e )
        RETURN {NEW_PIPE('_s', '_e', '_wk')}
    )""", "\\$#,0")

# notes + colors (all "vs same point, last 4 qtrs")
VS = '" vs same point, last 4 qtrs"'
add(FOLDER, "Conv Win Rate Note", f"""
VAR _d = ( [Conv Win Rate QTD] - [Conv Win Rate Usual] ) * 100
RETURN IF ( ISBLANK ( [Conv Win Rate Usual] ), "No earlier quarters to compare",
    IF ( _d < 0, "▼ ", "▲ " ) & FORMAT ( ABS ( _d ), "0.0" ) & " pts" & {VS} )""")
add(FOLDER, "Conv Cycle Note", f"""
VAR _d = [Conv Median Cycle QTD] - [Conv Median Cycle Usual]
RETURN IF ( ISBLANK ( [Conv Median Cycle Usual] ) || ISBLANK ( [Conv Median Cycle QTD] ), "No comparison yet",
    IF ( _d < 0, "▼ ", "▲ " ) & FORMAT ( ABS ( _d ), "0" ) & " days" & {VS} )""")
add(FOLDER, "Conv Avg Won Note", f"""
VAR _d = [Conv Avg Won QTD] - [Conv Avg Won Usual]
RETURN IF ( ISBLANK ( [Conv Avg Won Usual] ) || ISBLANK ( [Conv Avg Won QTD] ), "No comparison yet",
    IF ( _d < 0, "▼ ", "▲ " ) & FORMAT ( ABS ( _d ) / 1000, "$#,0.0" ) & "K" & {VS} )""")
add(FOLDER, "Conv New Pipeline Note", f"""
VAR _r = DIVIDE ( [Conv New Pipeline QTD], [Conv New Pipeline Usual] ) - 1
RETURN IF ( ISBLANK ( [Conv New Pipeline Usual] ), "No earlier quarters to compare",
    IF ( _r < 0, "▼ ", "▲ " ) & FORMAT ( ABS ( _r ), "0%" ) & {VS} )""")
add(FOLDER, "Conv Lost Note", f"""
VAR _d = [Conv Lost QTD] - [Conv Lost Usual]
RETURN IF ( ISBLANK ( [Conv Lost Usual] ), "No earlier quarters to compare",
    IF ( _d < 0, "▼ ", "▲ " ) & FORMAT ( ABS ( _d ), "#,0" ) & {VS} )""")
col = lambda cond_bad, cond_good, blank: (f'SWITCH ( TRUE (), {blank}, "{NEUTRAL_HEX}", {cond_bad}, "{BAD_HEX}", {cond_good}, "{GOOD_HEX}", "{NEUTRAL_HEX}" )')
add(FOLDER, "Color Conv Win Rate", "VAR _d = [Conv Win Rate QTD] - [Conv Win Rate Usual]\nRETURN "
    + col("_d <= -0.005", "_d >= 0.005", "ISBLANK ( [Conv Win Rate Usual] )"))
add(FOLDER, "Color Conv Cycle", "VAR _d = [Conv Median Cycle QTD] - [Conv Median Cycle Usual]\nRETURN "
    + col("_d >= 1", "_d <= -1", "ISBLANK ( [Conv Median Cycle Usual] ) || ISBLANK ( [Conv Median Cycle QTD] )"))
add(FOLDER, "Color Conv Avg Won", "VAR _d = [Conv Avg Won QTD] - [Conv Avg Won Usual]\nRETURN "
    + col("_d <= -500", "_d >= 500", "ISBLANK ( [Conv Avg Won Usual] ) || ISBLANK ( [Conv Avg Won QTD] )"))
add(FOLDER, "Color Conv New Pipeline", "VAR _r = DIVIDE ( [Conv New Pipeline QTD], [Conv New Pipeline Usual] ) - 1\nRETURN "
    + col("_r <= -0.01", "_r >= 0.01", "ISBLANK ( [Conv New Pipeline Usual] )"))
add(FOLDER, "Color Conv Lost", "VAR _d = [Conv Lost QTD] - [Conv Lost Usual]\nRETURN "
    + col("_d >= 1", "_d <= -1", "ISBLANK ( [Conv Lost Usual] )"))

# ---------------------------------------------------------------- stage conversion (native table over 'Dimension - Stage')
# One row per stage, Qualified -> Closed won (Closed lost has no value, so its row drops out).
# Reached per 100 = of every 100 qualified deals, how many get to the stage (product of this quarter's step pass rates);
# Moved on = share of the previous stage's exits this quarter that advanced into this stage; change vs the same point
# in the last 4 quarters. Pass rates come from 'Fact - Stage Exits' (exits on or before the selected week only).
BLUE_HEX = "#2F7FEA"
GRAY_HEX = "#B9C6D8"
PASS = f"AVERAGEX ( {SE}, IF ( {SE}[advanced], 1, 0 ) )"
NOW_SE = f"{SE}[exit_date] >= _qs, {SE}[exit_date] <= _week, {TEAM_SE}"
BASE_SE = f"{usual_filter(f'{SE}[exit_date]')}, {TEAM_SE}"
WON_ORDER = 4  # 'Closed won' in dim_stage; open stages are 0..3


def step(filters, order="_o - 1"):
    return f"CALCULATE ( {PASS}, REMOVEFILTERS ( {ST} ), {ST}[stage_order] = {order}, {filters} )"


m("Conv Reached per 100", f"""VAR _o = SELECTEDVALUE ( {ST}[stage_order] )
VAR _alive =
    PRODUCTX (
        FILTER ( ALL ( {ST}[stage_order] ), {ST}[stage_order] < _o ),
        VAR _k = {ST}[stage_order]
        RETURN {step(NOW_SE, "_k")}
    )
RETURN SWITCH ( TRUE (), ISBLANK ( _o ) || _o > {WON_ORDER}, BLANK (), _o = 0, 100, _alive * 100 )""", "0")
m("Conv Moved On", f"""VAR _o = SELECTEDVALUE ( {ST}[stage_order] )
RETURN IF ( _o >= 1 && _o <= {WON_ORDER}, {step(NOW_SE)} )""", "0%")
m("Conv Moved On Usual", f"""VAR _o = SELECTEDVALUE ( {ST}[stage_order] )
RETURN IF ( _o >= 1 && _o <= {WON_ORDER}, {step(BASE_SE)} )""", "0%")
add(FOLDER, "Conv Moved On Change", """VAR _now = [Conv Moved On]
VAR _base = [Conv Moved On Usual]
RETURN IF ( NOT ISBLANK ( _now ) && NOT ISBLANK ( _base ), ROUND ( ( _now - _base ) * 100, 0 ) )""", '+0" pts";-0" pts";0" pts"')
add(FOLDER, "Color Conv Moved On Change", f'IF ( [Conv Moved On Change] <= -5, "{BAD_HEX}", "{MUTED}" )')

# ---------------------------------------------------------------- sales cycle by segment (native bar over 'Dimension - Deal'[segment])
# won deals from the last 4 completed quarters; the bar is the median, the tooltip gives the middle half (25th-75th percentile)
WON_L4Q = f"CALCULATETABLE ( {D}, {L4Q_CLOSED}, {D}[is_won] = TRUE () )"
m("Conv Cycle Median", f"RETURN MEDIANX ( {WON_L4Q}, {D}[cycle_days] )", '0" days"')
m("Conv Cycle Range", f"""VAR _t = {WON_L4Q}
RETURN IF ( NOT ISEMPTY ( _t ),
    FORMAT ( PERCENTILEX.INC ( _t, {D}[cycle_days], 0.25 ), "0" ) & "–" & FORMAT ( PERCENTILEX.INC ( _t, {D}[cycle_days], 0.75 ), "0" ) & " days" )""")
m("Conv Cycle Won Deals", f"RETURN COUNTROWS ( {WON_L4Q} )", "#,0")

# ---------------------------------------------------------------- why deals are lost (native matrix: lost_reason x 'Dimension - Stage')
# columns come from 'Dimension - Stage' so they sort in stage order; the deal's own stage relationship is cleared so the
# column means "stage the deal reached before it was lost" (lost_at_stage). Totals work: no stage selected = all stages.
LOST_QTD = f"{QTD_CLOSED}, {D}[is_won] = FALSE ()"
m("Conv Lost Count", f"""VAR _stages = VALUES ( {ST}[stage] )
VAR _n = CALCULATE ( COUNTROWS ( {D} ), {LOST_QTD}, REMOVEFILTERS ( {ST} ), {D}[lost_at_stage] IN _stages )
RETURN IF ( _n > 0, _n )""", "#,0")
# cell shading: five steps from pale to the report blue, by the cell's share of the largest cell
SHADES = ["#EEF3FB", "#D3E1F6", "#A9C6F0", "#7AA7EC", "#2F7FEA"]
m("Conv Lost Max Cell", f"""RETURN
    MAXX (
        CROSSJOIN ( FILTER ( ALL ( {D}[lost_reason] ), NOT ISBLANK ( {D}[lost_reason] ) ),
                    FILTER ( ALL ( {ST}[stage], {ST}[is_closed] ), NOT {ST}[is_closed] ) ),
        VAR _r = {D}[lost_reason]
        VAR _s = {ST}[stage]
        RETURN CALCULATE ( COUNTROWS ( {D} ), {LOST_QTD}, REMOVEFILTERS ( {ST} ), {D}[lost_reason] = _r, {D}[lost_at_stage] = _s )
    )""", "#,0")
_cell = "ISINSCOPE ( " + D + "[lost_reason] ) && ISINSCOPE ( " + ST + "[stage] )"
add(FOLDER, "Color Conv Lost Cell", f"""VAR _t = DIVIDE ( [Conv Lost Count], [Conv Lost Max Cell] )
RETURN IF ( {_cell} && NOT ISBLANK ( _t ),
    SWITCH ( TRUE (), _t < 0.2, "{SHADES[0]}", _t < 0.4, "{SHADES[1]}", _t < 0.6, "{SHADES[2]}", _t < 0.8, "{SHADES[3]}", "{SHADES[4]}" ),
    "#FFFFFF" )""")
add(FOLDER, "Color Conv Lost Text", f"""VAR _t = DIVIDE ( [Conv Lost Count], [Conv Lost Max Cell] )
RETURN IF ( {_cell} && _t >= 0.8, "#FFFFFF", "{INK}" )""")

# ---------------------------------------------------------------- loss callouts (two native cards)
REASONS = f"""ADDCOLUMNS (
        FILTER ( ALL ( {D}[lost_reason] ), NOT ISBLANK ( {D}[lost_reason] ) ),
        "@now", CALCULATE ( COUNTROWS ( {D} ), {LOST_QTD} ),
        "@base", CALCULATE ( COUNTROWS ( {D} ), {USUAL_CLOSED}, {D}[is_won] = FALSE () )
    )"""
SHARES = f"""VAR _r = {REASONS}
VAR _tn = SUMX ( _r, [@now] )
VAR _tb = SUMX ( _r, [@base] )
VAR _sh = ADDCOLUMNS ( _r, "@sn", DIVIDE ( [@now], _tn ) + 0, "@sb", DIVIDE ( [@base], _tb ) )"""
TOP = "TOPN ( 1, _sh, [@sn], DESC, " + D + "[lost_reason], ASC )"
RISE = "TOPN ( 1, FILTER ( _sh, NOT ISBLANK ( [@sb] ) ), [@sn] - [@sb], DESC, " + D + "[lost_reason], ASC )"
m("Conv Top Loss Reason", f"""{SHARES}
RETURN IF ( _tn > 0, MAXX ( {TOP}, {D}[lost_reason] ), "No losses yet" )""")
m("Conv Top Loss Note", f"""{SHARES}
RETURN IF ( _tn > 0, FORMAT ( MAXX ( {TOP}, [@sn] ), "0%" ) & " of losses" )""")
m("Conv Rising Loss Reason", f"""{SHARES}
RETURN IF ( _tn > 0, COALESCE ( MAXX ( {RISE}, {D}[lost_reason] ), "–" ), "No losses yet" )""")
m("Conv Rising Loss Note", f"""{SHARES}
VAR _x = {RISE}
RETURN IF ( _tn > 0 && NOT ISEMPTY ( _x ),
    FORMAT ( MAXX ( _x, [@sn] ), "0%" ) & " of losses, usually " & FORMAT ( MAXX ( _x, [@sb] ), "0%" ) )""")

# ---------------------------------------------------------------- lead sources (native table over 'Dimension - Deal'[lead_source])
# share of deals created in the 4 weeks up to the selected week; win rate and avg won deal from the last 4 completed quarters
NEW_4W = f"CALCULATE ( COUNTROWS ( {D} ), {D}[created_date] > _week - 28, {D}[created_date] <= _week, {TEAM_D} )"
WR_L4Q = f"DIVIDE ( CALCULATE ( COUNTROWS ( {D} ), {L4Q_CLOSED}, {D}[is_won] = TRUE () ), CALCULATE ( COUNTROWS ( {D} ), {L4Q_CLOSED} ) )"
m("Conv Source New Share", f"""VAR _all = CALCULATE ( {NEW_4W}, REMOVEFILTERS ( {D}[lead_source] ) )
RETURN IF ( HASONEVALUE ( {D}[lead_source] ), DIVIDE ( {NEW_4W} + 0, _all ) )""", "0%")
m("Conv Source Win Rate", f"RETURN IF ( HASONEVALUE ( {D}[lead_source] ), {WR_L4Q} )", "0%")
# in $K: a "#,0," thousands format string doesn't scale in a table, so divide here
m("Conv Source Avg Won", f"RETURN IF ( HASONEVALUE ( {D}[lead_source] ), CALCULATE ( AVERAGE ( {D}[amount] ), {L4Q_CLOSED}, {D}[is_won] = TRUE () ) / 1000 )",
  '\\$#,0"K"')
m("Color Conv Source Win Rate", f"""VAR _all = CALCULATE ( {WR_L4Q}, REMOVEFILTERS ( {D}[lead_source] ) )
RETURN IF ( [Conv Source Win Rate] < _all - 0.05, "{BAD_HEX}", "{INK}" )""")

# ---------------------------------------------------------------- win rate by segment (native clustered bar over 'Dimension - Deal'[segment])
m("Conv Segment Win Rate", f"""RETURN DIVIDE ( CALCULATE ( COUNTROWS ( {D} ), {QTD_CLOSED}, {D}[is_won] = TRUE () ),
    CALCULATE ( COUNTROWS ( {D} ), {QTD_CLOSED} ) )""", "0%")
m("Conv Segment Win Rate Usual", f"""RETURN DIVIDE ( CALCULATE ( COUNTROWS ( {D} ), {USUAL_CLOSED}, {D}[is_won] = TRUE () ),
    CALCULATE ( COUNTROWS ( {D} ), {USUAL_CLOSED} ) )""", "0%")
m("Conv Segment Closed", f"RETURN CALCULATE ( COUNTROWS ( {D} ), {QTD_CLOSED} ) + 0", "#,0")
add(FOLDER, "Conv Segment Change", """VAR _now = [Conv Segment Win Rate]
VAR _base = [Conv Segment Win Rate Usual]
RETURN IF ( NOT ISBLANK ( _now ) && NOT ISBLANK ( _base ), ROUND ( ( _now - _base ) * 100, 0 ) )""", '+0" pts";-0" pts";0" pts"')
# this quarter's bar is gray when fewer than 30 deals have closed (too few to judge)
add(FOLDER, "Color Conv Segment", f'IF ( [Conv Segment Closed] < 30, "{GRAY_HEX}", "{BLUE_HEX}" )')
