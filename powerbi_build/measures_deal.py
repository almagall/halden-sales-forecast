"""Deal detail (drill-through) measures. Imported by measures.py (same '_Measures' table).

The page is filtered to one deal by the drill-through filter on 'Dimension - Deal'[deal_label].
No hindsight: every value is the deal's state in the selected week's snapshot; the history stops at that week;
activities are those on or before it; the outcome shows only if the deal had closed by then.
Visuals are native (cards, line chart, bar chart, tables); only the two-line header text is an image, because a
native card can't left-align a title.
"""

from .measures import BAD_HEX, GOOD_HEX, INK, MUTED, NEUTRAL_HEX, add

D = "'Dimension - Deal'"
W = "'Fact - Deal Week'"
FX = "'Fact - Deal Factors'"
A = "'Fact - Activities'"
ST = "'Dimension - Stage'"
REP = "'Dimension - Rep'"
FL = "'Dimension - Hygiene Flag'"
FOLDER = "Deal detail"
QUIET_DAYS = 14

CTX = "VAR _week = [Selected Week]"


def m(name, body, fmt="General", category=None):
    add(FOLDER, name, f"{CTX}\n{body}", fmt, category)


def at(col, week="_week"):
    """The deal's value in a given week's snapshot."""
    return f"CALCULATE ( MAX ( {W}[{col}] ), REMOVEFILTERS ( {W}[snapshot_week] ), {W}[snapshot_week] = {week} )"


def at_bool(col):
    return f"( CALCULATE ( MAXX ( {W}, IF ( {W}[{col}], 1, 0 ) ), REMOVEFILTERS ( {W}[snapshot_week] ), {W}[snapshot_week] = _week ) = 1 )"


def pts_note(name, col, up_is_bad):
    m(name, f"""VAR _now = {at(col)}
VAR _prev = {at(col, '_week - 7')}
VAR _d = ROUND ( ( _now - _prev ) * 100, 0 )
RETURN SWITCH ( TRUE (), ISBLANK ( _now ), "Not open this week", ISBLANK ( _prev ), "First week scored",
    _d = 0, "No change vs last week",
    IF ( _d < 0, "▼ ", "▲ " ) & ABS ( _d ) & " pts vs last week" )""")
    bad, good = ("_d > 0", "_d < 0") if up_is_bad else ("_d < 0", "_d > 0")
    m(f"Color {name}", f"""VAR _now = {at(col)}
VAR _prev = {at(col, '_week - 7')}
VAR _d = ROUND ( ( _now - _prev ) * 100, 0 )
RETURN SWITCH ( TRUE (), ISBLANK ( _now ) || ISBLANK ( _prev ), "{NEUTRAL_HEX}", {bad}, "{BAD_HEX}", {good}, "{GOOD_HEX}", "{NEUTRAL_HEX}" )""")


STAGE_AT = f"""VAR _sid = {at('stage_id')}
VAR _stage = LOOKUPVALUE ( {ST}[stage], {ST}[stage_id], _sid )"""

# ---------------------------------------------------------------- header
m("DD Header SVG", f"""-- two-line title: company, then product line · owner · team · segment · status as of the selected week
VAR _company = SELECTEDVALUE ( {D}[company_name] )
VAR _product = SELECTEDVALUE ( {D}[product_line] )
VAR _rep = CALCULATE ( MAX ( {REP}[rep_name] ), TREATAS ( VALUES ( {D}[owner_id] ), {REP}[owner_id] ) )
VAR _closed = SELECTEDVALUE ( {D}[closed_date] )
VAR _won = SELECTEDVALUE ( {D}[is_won] )
{STAGE_AT}
VAR _status = SWITCH ( TRUE (),
    NOT ISBLANK ( _closed ) && _closed <= _week, IF ( _won, "Won ", "Lost " ) & FORMAT ( _closed, "mmm d" ),
    SELECTEDVALUE ( {D}[created_date] ) > _week, "Not created yet",
    "Open · " & _stage )
VAR _sub = _product & " · " & _rep & " · " & SELECTEDVALUE ( {D}[team] ) & " · " & SELECTEDVALUE ( {D}[segment] ) & " · " & _status
RETURN IF ( HASONEVALUE ( {D}[deal_id] ),
    "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 600 62'>"
        & "<text x='0' y='28' font-family='Segoe UI Semibold' font-size='26' fill='{INK}'>" & SUBSTITUTE ( _company, "&", "and" ) & "</text>"
        & "<text x='1' y='54' font-family='Segoe UI' font-size='14' fill='{MUTED}'>" & SUBSTITUTE ( _sub, "&", "and" ) & "</text></svg>",
    "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 600 62'>"
        & "<text x='0' y='28' font-family='Segoe UI Semibold' font-size='26' fill='{INK}'>Deal detail</text>"
        & "<text x='1' y='54' font-family='Segoe UI' font-size='14' fill='{MUTED}'>Right-click a deal on Deal Risk and drill through to see it here</text></svg>" )""",
  category="ImageUrl")

# ---------------------------------------------------------------- KPIs
m("DD Win Chance", f"RETURN {at('p_won_this_quarter')}", "0%")
pts_note("DD Win Note", "p_won_this_quarter", up_is_bad=False)
m("DD Slip Risk", f"RETURN {at('slip_risk')}", "0%")
pts_note("DD Slip Note", "slip_risk", up_is_bad=True)
m("DD At Risk", f"RETURN {at('amount_at_risk')}", "\\$#,0")
m("DD At Risk Note", f"""VAR _amt = {at('amount')}
{STAGE_AT}
RETURN IF ( ISBLANK ( _amt ), "Not open this week", "of " & FORMAT ( _amt / 1000, "$#,0" ) & "K · " & _stage )""")
m("DD Close Date", f"""VAR _cd = {at('close_date')}
RETURN IF ( ISBLANK ( _cd ), "–", FORMAT ( _cd, "mmm d" ) )""")
m("DD Close Note", f"""VAR _cd = {at('close_date')}
VAR _push = {at('close_date_pushes')}
VAR _days = INT ( _cd - _week )
RETURN IF ( ISBLANK ( _cd ), "Not open this week",
    IF ( _days >= 0, _days & IF ( _days = 1, " day away", " days away" ), -_days & " days overdue" ) & " · "
        & SWITCH ( _push, 0, "never pushed", 1, "pushed once", "pushed " & _push & " times" ) )""")
m("Color DD Close Note", f"""VAR _cd = {at('close_date')}
VAR _push = {at('close_date_pushes')}
RETURN IF ( NOT ISBLANK ( _cd ) && ( _cd < _week || _push >= 2 ), "{BAD_HEX}", "{NEUTRAL_HEX}" )""")
m("DD Days Quiet", f"RETURN {at('days_since_activity')}", "0")
m("DD Quiet Note", f"""VAR _last = CALCULATE ( MAX ( {A}[activity_date] ), {A}[activity_date] <= _week )
VAR _type = CALCULATE ( MAX ( {A}[activity_type] ), {A}[activity_date] = _last )
RETURN IF ( ISBLANK ( _last ), "No activity logged yet", "Last: " & _type & " on " & FORMAT ( _last, "mmm d" ) )""")
m("Color DD Quiet Note", f"""VAR _q = {at('days_since_activity')}
RETURN IF ( _q >= {QUIET_DAYS}, "{BAD_HEX}", "{NEUTRAL_HEX}" )""")

# ---------------------------------------------------------------- chance over time (native line chart, axis = snapshot week)
m("DD Win Line", f"RETURN IF ( MAX ( {W}[snapshot_week] ) <= _week, AVERAGE ( {W}[p_won_this_quarter] ) )", "0%")
m("DD Slip Line", f"RETURN IF ( MAX ( {W}[snapshot_week] ) <= _week, AVERAGE ( {W}[slip_risk] ) )", "0%")
m("DD Stage Tooltip", f"""VAR _sid = IF ( MAX ( {W}[snapshot_week] ) <= _week, MAX ( {W}[stage_id] ) )
RETURN LOOKUPVALUE ( {ST}[stage], {ST}[stage_id], _sid )""")
m("DD Stage Entered", f"""-- date the deal entered its stage as of the selected week (x-axis reference line)
VAR _days = {at('days_in_stage')}
RETURN IF ( NOT ISBLANK ( _days ), _week - INT ( _days ) )""", "mmm d")
m("DD History Start", f"RETURN CALCULATE ( MIN ( {W}[snapshot_week] ), REMOVEFILTERS ( {W}[snapshot_week] ) )", "mmm d")

# ---------------------------------------------------------------- why the model says so (native bar chart, category = factor)
m("DD Factor Impact", f"RETURN CALCULATE ( SUM ( {FX}[impact] ), {FX}[snapshot_week] = _week )", "0.00")
m("DD Factor Strength", f"RETURN ABS ( [DD Factor Impact] )", "0.00")
m("DD Factor Direction", f"""VAR _v = [DD Factor Impact]
RETURN IF ( NOT ISBLANK ( _v ), IF ( _v >= 0, "helps", "hurts" ) )""")
m("Color DD Factor", f"""VAR _v = [DD Factor Impact]
RETURN IF ( _v >= 0, "{GOOD_HEX}", "{BAD_HEX}" )""")

# ---------------------------------------------------------------- hygiene flags (native table over 'Dimension - Hygiene Flag')
FLAG_COLS = {1: "flag_no_recent_activity", 2: "flag_close_date_passed", 3: "flag_pushed_2plus", 4: "flag_stuck_in_stage", 5: "flag_no_next_step"}
FLAG_ON = "SWITCH ( SELECTEDVALUE ( " + FL + "[flag_order] ), " + ", ".join(f"{k}, {at_bool(c)}" for k, c in FLAG_COLS.items()) + " )"
m("DD Flag Mark", f"""VAR _open = NOT ISBLANK ( {at('amount')} )
RETURN IF ( _open && HASONEVALUE ( {FL}[flag_order] ), IF ( {FLAG_ON}, "● On", "○ Off" ) )""")
m("DD Flag Detail", f"""VAR _open = NOT ISBLANK ( {at('amount')} )
{STAGE_AT}
VAR _q = {at('days_since_activity')}
VAR _cd = {at('close_date')}
VAR _push = {at('close_date_pushes')}
VAR _dis = {at('days_in_stage')}
VAR _ns = {at_bool('has_next_step')}
RETURN IF ( _open && HASONEVALUE ( {FL}[flag_order] ),
    SWITCH ( SELECTEDVALUE ( {FL}[flag_order] ),
        1, _q & " days since last touch",
        2, "Close date " & FORMAT ( _cd, "mmm d" ),
        3, SWITCH ( _push, 0, "Never pushed", 1, "Pushed once", "Pushed " & _push & " times" ),
        4, INT ( _dis ) & " days in " & _stage,
        5, IF ( _ns, "Next step set", "No next step" ) ) )""")
m("Color DD Flag", f"""RETURN IF ( HASONEVALUE ( {FL}[flag_order] ) && {FLAG_ON}, "{BAD_HEX}", "{NEUTRAL_HEX}" )""")

# ---------------------------------------------------------------- recent activity (native table; rows with a blank measure drop out)
# note: REMOVEFILTERS on the fact table itself would also clear the drill-through deal filter (expanded table), so columns only
m("DD Activity Subject", f"""-- the 5 most recent activities on or before the selected week
VAR _t = MAX ( {A}[occurred_at] )
VAR _d = MAX ( {A}[activity_date] )
VAR _newer = CALCULATE ( COUNTROWS ( {A} ), REMOVEFILTERS ( {A}[activity_date], {A}[activity_type], {A}[subject], {A}[occurred_at], {A}[activity_id] ), {A}[activity_date] <= _week, {A}[occurred_at] > _t )
RETURN IF ( _d <= _week && _newer < 5, COALESCE ( MAX ( {A}[subject] ), "–" ) )""")
