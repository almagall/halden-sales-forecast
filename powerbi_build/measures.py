"""DAX measures for the Halden report, written to the '_Measures' table (TMDL).

Conventions
- 'Dimension - Snapshot Week' is a disconnected as-of slicer: [Selected Week] reads it (latest week if none picked).
- 'Fact - Forecast' rows exist per week x team ('All', 'East', 'West'); [Selected Team] picks the row.
- Nothing after the selected week is ever shown: trend measures stop at [Selected Week], and actual results
  appear only for quarters that had ended by then.
- SVG measures use rgb() colors (a '#' would break the data URI) and single-quoted SVG attributes.
"""

from __future__ import annotations

import uuid

F = "'Fact - Forecast'"
SW = "'Dimension - Snapshot Week'"
DW = "'Fact - Deal Week'"
TF = "'Dimension - Team Filter'"
# disconnected team buttons -> pass the picked team to tables that reach 'Dimension - Team' through relationships
TEAM_FILTER = "KEEPFILTERS ( FILTER ( ALL ( 'Dimension - Team'[team] ), _team = \"All\" || 'Dimension - Team'[team] = _team ) )"
MONEY_M = "\\$#,0"  # visuals scale to millions (format-string ",," scaling isn't honored in visuals)
PCT = "0%"
PCT1 = "0.0%"

INK, MUTED, LINE = "rgb(21,35,59)", "rgb(107,122,146)", "rgb(226,233,243)"
BLUE, SKY, CORAL, TEAL = "rgb(47,127,234)", "rgb(56,189,248)", "rgb(232,96,122)", "rgb(31,179,148)"
GOOD_HEX, BAD_HEX, NEUTRAL_HEX = "#1FB394", "#E8607A", "#6B7A92"

M: list[tuple[str, str, str, str, str | None]] = []  # (folder, name, dax, format, dataCategory)


def add(folder, name, dax, fmt="General", category=None):
    M.append((folder, name, dax.strip("\n"), fmt, category))


def forecast_lookup(name, col, fmt=MONEY_M, week_offset=0):
    off = f" - {week_offset}" if week_offset else ""
    add("Forecast", name, f"""
VAR _week = [Selected Week]{off}
VAR _team = [Selected Team]
RETURN
    CALCULATE (
        MAX ( {F}[{col}] ),
        REMOVEFILTERS ( {F} ),
        {F}[snapshot_week] = _week,
        {F}[team] = _team
    )""", fmt)


def trend(name, col, through_selected=True):
    cond = f",\n        {F}[snapshot_week] <= _week" if through_selected else ""
    add("Forecast trend", name, f"""
VAR _week = [Selected Week]
VAR _quarter = [Selected Quarter]
VAR _team = [Selected Team]
RETURN
    CALCULATE (
        MAX ( {F}[{col}] ),
        {F}[quarter] = _quarter,
        {F}[team] = _team{cond}
    )""", MONEY_M)


# ---------------------------------------------------------------- context
add("Context", "Selected Week", f"""
VAR _picked = SELECTEDVALUE ( {SW}[snapshot_week] )
RETURN
    COALESCE ( _picked, CALCULATE ( MAX ( {SW}[snapshot_week] ), REMOVEFILTERS ( {SW} ) ) )""", "mmm d, yyyy")
add("Context", "Selected Quarter", f"""
VAR _week = [Selected Week]
RETURN CALCULATE ( MAX ( {SW}[quarter] ), REMOVEFILTERS ( {SW} ), {SW}[snapshot_week] = _week )""")
add("Context", "Selected Week of Quarter", f"""
VAR _week = [Selected Week]
RETURN CALCULATE ( MAX ( {SW}[week_of_quarter] ), REMOVEFILTERS ( {SW} ), {SW}[snapshot_week] = _week )""", "0")
add("Context", "Weeks in Quarter", f"""
VAR _week = [Selected Week]
VAR _start = CALCULATE ( MAX ( {SW}[quarter_start] ), REMOVEFILTERS ( {SW} ), {SW}[snapshot_week] = _week )
VAR _end = CALCULATE ( MAX ( {SW}[quarter_end] ), REMOVEFILTERS ( {SW} ), {SW}[snapshot_week] = _week )
VAR _firstMonday = _start + MOD ( 8 - WEEKDAY ( _start, 2 ), 7 )
RETURN INT ( ( _end - _firstMonday ) / 7 ) + 1""", "0")
add("Context", "Selected Team", f"""
VAR _opt = SELECTEDVALUE ( {TF}[team_option], "All teams" )
RETURN IF ( _opt = "All teams", "All", _opt )""")
add("Context", "As Of Label", '"Week of " & FORMAT ( [Selected Week], "mmm d, yyyy" )')
add("Context", "Quarter Label", '[Selected Quarter] & "  ·  week " & [Selected Week of Quarter] & " of " & [Weeks in Quarter]')
add("Context", "Model Version Label", f"""
VAR _week = [Selected Week]
VAR _v = CALCULATE ( MAX ( {F}[model_version] ), REMOVEFILTERS ( {F} ), {F}[snapshot_week] = _week, {F}[team] = "All" )
VAR _src = CALCULATE ( MAX ( {F}[source] ), REMOVEFILTERS ( {F} ), {F}[snapshot_week] = _week, {F}[team] = "All" )
RETURN IF ( _src = "backtest", "Out-of-sample backtest score", "Model " & _v )""")

# ---------------------------------------------------------------- forecast KPIs
forecast_lookup("Quarter Quota", "quota")
forecast_lookup("Won to Date", "won_to_date")
forecast_lookup("Forecast P50", "model_p50")
forecast_lookup("Forecast P10", "model_p10")
forecast_lookup("Forecast P90", "model_p90")
forecast_lookup("Chance to Hit Quota", "p_hit_quota", PCT)
forecast_lookup("Expected from Open Deals", "expected_open")
forecast_lookup("Expected from New Deals", "expected_new")
forecast_lookup("CRM Stage-Weighted Forecast", "crm_expected")
forecast_lookup("Rep Commit", "rep_commit")
forecast_lookup("Forecast P50 Last Week", "model_p50", week_offset=7)
forecast_lookup("Forecast P10 Last Week", "model_p10", week_offset=7)
forecast_lookup("Forecast P90 Last Week", "model_p90", week_offset=7)
forecast_lookup("Quota Last Week", "quota", week_offset=7)
forecast_lookup("Won to Date Last Week", "won_to_date", week_offset=7)
add("Forecast", "Gap to Quota", "[Forecast P50] - [Quarter Quota]", MONEY_M)
add("Forecast", "Forecast % of Quota", "DIVIDE ( [Forecast P50], [Quarter Quota] )", PCT)
add("Forecast", "Pace Target to Date", "[Quarter Quota] * DIVIDE ( [Selected Week of Quarter] - 1, [Weeks in Quarter] )", MONEY_M)
add("Forecast", "Won vs Pace", "[Won to Date] - [Pace Target to Date]", MONEY_M)
add("Forecast", "Open Pipeline This Quarter", f"""
VAR _week = [Selected Week]
VAR _team = [Selected Team]
RETURN
    CALCULATE (
        SUM ( {DW}[amount] ),
        {DW}[snapshot_week] = _week,
        {DW}[closes_this_quarter] = TRUE (),
        {TEAM_FILTER}
    )""", MONEY_M)
add("Forecast", "Open Pipeline This Quarter Last Week", f"""
VAR _week = [Selected Week] - 7
VAR _team = [Selected Team]
RETURN
    CALCULATE (
        SUM ( {DW}[amount] ),
        {DW}[snapshot_week] = _week,
        {DW}[closes_this_quarter] = TRUE (),
        {TEAM_FILTER}
    )""", MONEY_M)
add("Forecast", "Pipeline Coverage", "DIVIDE ( [Open Pipeline This Quarter], [Quarter Quota] - [Won to Date] )", '0.0"×"')
add("Forecast", "Pipeline Coverage Last Week",
    "DIVIDE ( [Open Pipeline This Quarter Last Week], [Quota Last Week] - [Won to Date Last Week] )", '0.0"×"')

# ---------------------------------------------------------------- trend (axis: 'Fact - Forecast'[week_of_quarter])
trend("Trend Model P50", "model_p50")
trend("Trend Rep Commit", "rep_commit")
trend("Trend CRM Stage-Weighted", "crm_expected")
trend("Trend P10", "model_p10")
trend("Trend P90", "model_p90")
trend("Trend Quota", "quota", through_selected=False)
add("Forecast trend", "Trend Actual", f"""
VAR _week = [Selected Week]
VAR _quarter = [Selected Quarter]
VAR _team = [Selected Team]
VAR _quarterEnd = CALCULATE ( MAX ( {SW}[quarter_end] ), REMOVEFILTERS ( {SW} ), {SW}[snapshot_week] = _week )
RETURN
    -- the final result only exists once the quarter is over (never shown while replaying a week inside it)
    IF (
        _quarterEnd < _week,
        CALCULATE ( MAX ( {F}[actual] ), {F}[quarter] = _quarter, {F}[team] = _team )
    )""", MONEY_M)

add("Forecast trend", "Trend P50 Latest", f"""
-- one point at the selected week: carries the end-of-line marker and label
VAR _w = SELECTEDVALUE ( {F}[week_of_quarter] )
RETURN IF ( _w = [Selected Week of Quarter], [Trend Model P50] )""", MONEY_M)
for nm, agg, fn, cols in (
    ("Trend Axis Min", "MINX", "FLOOR ( _v - 250000, 1000000 )", ("model_p10", "crm_expected", "rep_commit", "quota")),
    ("Trend Axis Max", "MAXX", "CEILING ( _v + 250000, 1000000 )", ("model_p90", "crm_expected", "rep_commit", "quota")),
):
    pick = "MIN" if agg == "MINX" else "MAX"
    expr = f"{pick} ( {pick} ( {F}[{cols[0]}], COALESCE ( {F}[{cols[1]}], {F}[{cols[0]}] ) ), {pick} ( COALESCE ( {F}[{cols[2]}], {F}[{cols[0]}] ), {F}[{cols[3]}] ) )"
    add("Forecast trend", nm, f"""
-- y-axis range from the weeks shown so far (never from later weeks)
VAR _week = [Selected Week]
VAR _quarter = [Selected Quarter]
VAR _team = [Selected Team]
VAR _v =
    CALCULATE (
        {agg} ( {F}, {expr} ),
        REMOVEFILTERS ( {F} ),
        {F}[quarter] = _quarter,
        {F}[team] = _team,
        {F}[snapshot_week] <= _week
    )
RETURN {fn}""", MONEY_M)


# ---------------------------------------------------------------- text and colors for the KPI strip
def money_text(expr):
    return f'FORMAT ( ABS ( {expr} ) / 1000000, "$#,0.00" ) & "M"'


add("Text", "Quota Note", f"""
VAR _quarter = [Selected Quarter]
VAR _team = [Selected Team]
VAR _reps = CALCULATE ( DISTINCTCOUNT ( 'Fact - Rep Quarter'[owner_id] ), 'Fact - Rep Quarter'[quarter] = _quarter, {TEAM_FILTER} )
RETURN _quarter & "  ·  " & _reps & " reps\"""")
add("Text", "Won vs Pace Text", f"""
VAR _v = [Won vs Pace]
RETURN IF ( _v < 0, "▼ ", "▲ " ) & {money_text("_v")} & IF ( _v < 0, " behind pace", " ahead of pace" )""")
add("Text", "Forecast vs Quota Text", """
VAR _v = [Forecast % of Quota] - 1
RETURN IF ( _v < 0, "▼ ", "▲ " ) & FORMAT ( ABS ( _v ), "0.0%" ) & IF ( _v < 0, " below quota", " above quota" )""")
add("Text", "Forecast Range Text",
    'FORMAT ( [Forecast P10] / 1000000, "$0.0" ) & " – " & FORMAT ( [Forecast P90] / 1000000, "$0.0" ) & "M"')
add("Text", "Range Change Text", """
VAR _now = [Forecast P90] - [Forecast P10]
VAR _before = [Forecast P90 Last Week] - [Forecast P10 Last Week]
VAR _d = _now - _before
RETURN
    IF (
        ISBLANK ( _before ), "First week of history",
        IF ( _d <= 0, "▼ narrower by ", "▲ wider by " ) & FORMAT ( ABS ( _d ) / 1000000, "$0.00" ) & "M vs last wk"
    )""")
add("Text", "Coverage Change Text", """
VAR _d = [Pipeline Coverage] - [Pipeline Coverage Last Week]
RETURN
    SWITCH (
        TRUE (),
        ISBLANK ( [Pipeline Coverage Last Week] ), "First week of history",
        ROUND ( _d, 1 ) = 0, "– flat vs last wk",
        IF ( _d < 0, "▼ ", "▲ " ) & FORMAT ( ABS ( _d ), "0.0" ) & "× vs last wk"
    )""")
add("Text", "Gap to Quota Text", f"""
VAR _v = [Gap to Quota]
RETURN IF ( _v < 0, "−", "+" ) & {money_text("_v")}""")
add("Colors", "Color Won vs Pace", f'IF ( [Won vs Pace] < 0, "{BAD_HEX}", "{GOOD_HEX}" )')
add("Colors", "Color Forecast vs Quota", f'IF ( [Forecast % of Quota] < 1, "{BAD_HEX}", "{GOOD_HEX}" )')
add("Colors", "Color Range Change", f"""
VAR _d = ( [Forecast P90] - [Forecast P10] ) - ( [Forecast P90 Last Week] - [Forecast P10 Last Week] )
RETURN IF ( _d <= 0, "{GOOD_HEX}", "{BAD_HEX}" )""")
add("Colors", "Color Coverage Change", f"""
VAR _d = [Pipeline Coverage] - [Pipeline Coverage Last Week]
RETURN SWITCH ( TRUE (), ISBLANK ( [Pipeline Coverage Last Week] ) || ROUND ( _d, 1 ) = 0, "{NEUTRAL_HEX}", _d < 0, "{BAD_HEX}", "{GOOD_HEX}" )""")

# ---------------------------------------------------------------- SVG visuals (dataCategory = ImageUrl)
add("Visuals", "Chance Ring SVG", f"""
-- 48 ticks drawn as ONE dashed circle (pathLength 480: 4 on, 6 off), so spacing is exact at any size;
-- the blue circle repeats the dash pattern only for the share of ticks earned
VAR _p = [Chance to Hit Quota]
VAR _k = IF ( ISBLANK ( _p ), 0, ROUND ( _p * 48, 0 ) )
VAR _blue = REPT ( "4 6 ", _k ) & "0 480"
VAR _ring = "<circle cx='100' cy='100' r='80' fill='none' stroke-width='18' pathLength='480' transform='rotate(-91.5 100 100)' "
VAR _big = IF ( ISBLANK ( _p ), "–", FORMAT ( _p, "0%" ) )
VAR _cap = IF ( ISBLANK ( _p ), "not scored this week", "chance to hit quota" )
RETURN
    -- a week without a score shows an empty dial instead of disappearing
    "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 200 200'>"
        & _ring & "stroke='rgb(210,222,239)' stroke-dasharray='4 6'/>"
        & _ring & "stroke='{BLUE}' stroke-dasharray='" & _blue & "'/>"
        & "<text x='100' y='108' text-anchor='middle' font-family='Segoe UI' font-weight='300' font-size='44' fill='{INK}'>"
        & _big & "</text>"
        & "<text x='100' y='132' text-anchor='middle' font-family='Segoe UI' font-size='12' fill='{MUTED}'>" & _cap & "</text></svg>\"""", category="ImageUrl")
add("Visuals", "Quarter Stepper SVG", f"""
VAR _current = [Selected Week of Quarter]
VAR _total = [Weeks in Quarter]
VAR _w = 480
VAR _dots =
    CONCATENATEX (
        GENERATESERIES ( 1, _total ),
        VAR _cx = 14 + ( _w - 28 ) * ( [Value] - 1 ) / ( _total - 1 )
        RETURN
            SWITCH (
                TRUE (),
                [Value] < _current, "<circle cx='" & FORMAT ( _cx, "0.0" ) & "' cy='22' r='7' fill='{BLUE}'/>",
                [Value] = _current,
                    "<circle cx='" & FORMAT ( _cx, "0.0" ) & "' cy='22' r='13' fill='{BLUE}' fill-opacity='0.2'/>"
                        & "<circle cx='" & FORMAT ( _cx, "0.0" ) & "' cy='22' r='9' fill='{BLUE}'/>",
                "<circle cx='" & FORMAT ( _cx, "0.0" ) & "' cy='22' r='7' fill='white' stroke='{LINE}' stroke-width='2'/>"
            ),
        "",
        [Value], ASC
    )
VAR _xNow = 14 + ( _w - 28 ) * ( _current - 1 ) / ( _total - 1 )
RETURN
    "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 480 60'>"
        & "<line x1='14' x2='466' y1='22' y2='22' stroke='{LINE}' stroke-width='3'/>"
        & "<line x1='14' x2='" & FORMAT ( _xNow, "0.0" ) & "' y1='22' y2='22' stroke='{BLUE}' stroke-width='3'/>"
        & _dots
        & "<text x='14' y='54' font-family='Segoe UI' font-size='12' fill='{MUTED}' text-anchor='start'>W1</text>"
        & "<text x='" & FORMAT ( _xNow, "0.0" ) & "' y='54' font-family='Segoe UI' font-size='12' fill='{INK}' text-anchor='middle'>W" & _current & "</text>"
        & "<text x='466' y='54' font-family='Segoe UI' font-size='12' fill='{MUTED}' text-anchor='end'>W" & _total & "</text></svg>\"""",
    category="ImageUrl")
add("Visuals", "Team Dots SVG", f"""
VAR _p = [Forecast % of Quota]
VAR _n = 12
VAR _filled = ROUND ( MIN ( _p, 1 ) * _n, 0 )
VAR _color = IF ( _p >= 1, "{TEAL}", "{BLUE}" )
VAR _dots =
    CONCATENATEX (
        GENERATESERIES ( 1, _n ),
        "<ellipse cx='" & ( 10 + ( [Value] - 1 ) * 24 ) & "' cy='10' rx='9' ry='7' "
            & IF ( [Value] <= _filled, "fill='" & _color & "'", "fill='none' stroke='" & _color & "' stroke-width='1.6'" ) & "/>",
        "",
        [Value], ASC
    )
RETURN
    IF ( NOT ISBLANK ( _p ), "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 290 20'>" & _dots & "</svg>" )""",
    category="ImageUrl")

add("Visuals", "Outlook Note SVG", f"""
VAR _txt = "as of week " & [Selected Week of Quarter] & "  ·  " & [Model Version Label]
RETURN
    "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 300 30'>"
        & "<text x='298' y='20' text-anchor='end' font-family='Segoe UI' font-style='italic' font-size='13' fill='{MUTED}'>"
        & _txt & "</text></svg>\"""", category="ImageUrl")
add("Visuals", "Forecast Mix SVG", f"""
-- where the expected total comes from: already won + open deals + deals not created yet.
-- Layered rounded bars give rounded outer ends with square joins between segments.
VAR _won = [Won to Date]
VAR _open = [Expected from Open Deals]
VAR _new = [Expected from New Deals]
VAR _tot = _won + _open + _new
VAR _x1 = 486 * DIVIDE ( _won, _tot )
VAR _x2 = 486 * DIVIDE ( _won + _open, _tot )
VAR _s1 = FORMAT ( _x1, "0.0" )
VAR _s2 = FORMAT ( _x2, "0.0" )
VAR _mid = FORMAT ( MIN ( MAX ( ( _x1 + _x2 ) / 2, 150 ), 336 ), "0.0" )
RETURN
    IF (
        _tot > 0 && NOT ISBLANK ( _open ),
        "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 486 80'>"
            & "<rect x='0' y='14' width='486' height='22' rx='11' fill='rgb(185,198,216)'/>"
            & "<rect x='0' y='14' width='" & _s2 & "' height='22' rx='11' fill='{SKY}'/>"
            & "<rect x='" & FORMAT ( MAX ( _x2 - 11, 0 ), "0.0" ) & "' y='14' width='11' height='22' fill='{SKY}'/>"
            & "<rect x='0' y='14' width='" & _s1 & "' height='22' rx='11' fill='{BLUE}'/>"
            & "<rect x='" & FORMAT ( MAX ( _x1 - 11, 0 ), "0.0" ) & "' y='14' width='11' height='22' fill='{BLUE}'/>"
            & "<rect x='" & FORMAT ( _x1 - 1.5, "0.0" ) & "' y='12' width='3' height='26' fill='white'/>"
            & "<rect x='" & FORMAT ( _x2 - 1.5, "0.0" ) & "' y='12' width='3' height='26' fill='white'/>"
            & "<text x='" & "0" & "' y='64' text-anchor='start' font-family='Segoe UI' font-size='14' fill='{MUTED}'>Won "
            & "<tspan font-weight='600' fill='{INK}'>" & FORMAT ( _won / 1000000, "$#,0.00" ) & "M</tspan></text>"
            & "<text x='" & _mid & "' y='64' text-anchor='middle' font-family='Segoe UI' font-size='14' fill='{MUTED}'>Open "
            & "<tspan font-weight='600' fill='{INK}'>" & FORMAT ( _open / 1000000, "$#,0.00" ) & "M</tspan></text>"
            & "<text x='" & "486" & "' y='64' text-anchor='end' font-family='Segoe UI' font-size='14' fill='{MUTED}'>New "
            & "<tspan font-weight='600' fill='{INK}'>" & FORMAT ( _new / 1000000, "$#,0.00" ) & "M</tspan></text>"
            & "</svg>"
    )""", category="ImageUrl")
add("Visuals", "Range Ladder SVG", f"""
VAR _rows = {{ ( "P90", [Forecast P90], 0 ), ( "P50", [Forecast P50], 1 ), ( "P10", [Forecast P10], 2 ) }}
VAR _body =
    CONCATENATEX (
        _rows,
        VAR _y = 26 + 46 * [Value3]
        VAR _mid = [Value1] = "P50"
        RETURN
            "<circle cx='12' cy='" & _y & "' r='" & IF ( _mid, "7", "5" ) & "' fill='" & IF ( _mid, "{BLUE}", "{SKY}" ) & "'/>"
                & "<text x='34' y='" & ( _y + 5 ) & "' font-family='Segoe UI' font-size='14' fill='{MUTED}'>" & [Value1] & "</text>"
                & "<text x='246' y='" & ( _y + 7 ) & "' text-anchor='end' font-family='Segoe UI' font-size='" & IF ( _mid, "22", "17" )
                & "' font-weight='" & IF ( _mid, "600", "400" ) & "' fill='{INK}'>" & FORMAT ( [Value2] / 1000000, "$#,0.00" ) & "M</text>",
        "",
        [Value3], ASC
    )
RETURN
    IF (
        NOT ISBLANK ( [Forecast P50] ),
        "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 250 150'>"
            & "<line x1='12' x2='12' y1='26' y2='118' stroke='{LINE}' stroke-width='3'/>" & _body & "</svg>"
    )""", category="ImageUrl")
add("Visuals", "Team Bars SVG", f"""
VAR _week = [Selected Week]
VAR _sel = [Selected Team]
VAR _teams =
    CALCULATETABLE (
        ADDCOLUMNS (
            SUMMARIZE ( {F}, {F}[team] ),
            "@p", DIVIDE ( CALCULATE ( MAX ( {F}[model_p50] ) ), CALCULATE ( MAX ( {F}[quota] ) ) )
        ),
        REMOVEFILTERS ( {F} ),
        {F}[snapshot_week] = _week,
        {F}[team] <> "All"
    )
VAR _body =
    CONCATENATEX (
        _teams,
        VAR _t = {F}[team]
        VAR _i = COUNTROWS ( FILTER ( _teams, {F}[team] < _t ) )
        VAR _y = 20 + 42 * _i
        VAR _p = [@p]
        VAR _filled = ROUND ( MIN ( _p, 1 ) * 12, 0 )
        VAR _color = IF ( _p >= 1, "{TEAL}", "{BLUE}" )
        VAR _dots =
            CONCATENATEX (
                GENERATESERIES ( 1, 12 ),
                "<ellipse cx='" & ( 92 + ( [Value] - 1 ) * 24 ) & "' cy='" & _y & "' rx='9' ry='7' "
                    & IF ( [Value] <= _filled, "fill='" & _color & "'", "fill='none' stroke='" & _color & "' stroke-width='1.6'" ) & "/>",
                "",
                [Value], ASC
            )
        RETURN
            "<g opacity='" & IF ( _sel = "All" || _sel = _t, "1", "0.35" ) & "'>"
                & "<text x='0' y='" & ( _y + 5 ) & "' font-family='Segoe UI' font-size='14' fill='{INK}'>" & _t & "</text>" & _dots
                & "<text x='486' y='" & ( _y + 5 ) & "' text-anchor='end' font-family='Segoe UI' font-size='14' font-weight='600' fill='{INK}'>"
                & FORMAT ( _p, "0%" ) & "</text></g>",
        "",
        {F}[team], ASC
    )
RETURN IF ( NOT ISEMPTY ( _teams ), "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 486 100'>" & _body & "</svg>" )""",
    category="ImageUrl")


# page modules register their measures into the same table
from . import measures_risk  # noqa: E402,F401
from . import measures_conv  # noqa: E402,F401
from . import measures_acc  # noqa: E402,F401


def tmdl() -> str:
    def q(n):
        return f"'{n}'" if any(c in n for c in " -.'%") else n

    out = ["table _Measures", f"\tlineageTag: {uuid.uuid5(uuid.NAMESPACE_URL, 'halden/Measures')}", ""]
    for folder, name, dax, fmt, cat in M:
        lines = dax.splitlines()
        if len(lines) == 1:
            out.append(f"\tmeasure {q(name)} = {lines[0]}")
        else:
            out.append(f"\tmeasure {q(name)} =")
            out += [f"\t\t\t{ln}" if ln.strip() else "" for ln in lines]
        out.append(f"\t\tformatString: {fmt}")
        if cat:
            out.append(f"\t\tdataCategory: {cat}")
        out.append(f"\t\tdisplayFolder: {folder}")
        out.append(f"\t\tlineageTag: {uuid.uuid5(uuid.NAMESPACE_URL, 'halden/measure/' + name)}")
        out.append("")
    out += [
        "\tcolumn Column1",
        "\t\tdataType: string",
        "\t\tisHidden",
        f"\t\tlineageTag: {uuid.uuid5(uuid.NAMESPACE_URL, 'halden/Measures/Column1')}",
        "\t\tsummarizeBy: none",
        "\t\tsourceColumn: Column1",
        "",
        "\tpartition _Measures = m",
        "\t\tmode: import",
        "\t\tsource =",
        "\t\t\t\tlet",
        "\t\t\t\t    Source = #table ( type table [ Column1 = text ], {} )",
        "\t\t\t\tin",
        "\t\t\t\t    Source",
        "",
        "\tannotation PBI_ResultType = Table",
        "",
    ]
    return "\n".join(out)


def team_filter_tmdl() -> str:
    """'Dimension - Team Filter': disconnected table for the All teams / East / West buttons.

    Built from 'Dimension - Team', so a new team in the data becomes a new button with no edits here.
    """
    t = lambda k: uuid.uuid5(uuid.NAMESPACE_URL, f"halden/TeamFilter/{k}")
    dax = ('UNION ( ROW ( "team_option", "All teams", "sort_key", "0" ), '
           "SELECTCOLUMNS ( 'Dimension - Team', \"team_option\", 'Dimension - Team'[team], "
           "\"sort_key\", \"1\" & 'Dimension - Team'[team] ) )")
    return "\n".join([
        "table 'Dimension - Team Filter'",
        f"\tlineageTag: {t('table')}",
        "",
        "\tcolumn team_option",
        "\t\tdataType: string",
        f"\t\tlineageTag: {t('team_option')}",
        "\t\tsummarizeBy: none",
        "\t\tisNameInferred",
        "\t\tsourceColumn: [team_option]",
        "\t\tsortByColumn: sort_key",
        "",
        "\tcolumn sort_key",
        "\t\tdataType: string",
        "\t\tisHidden",
        f"\t\tlineageTag: {t('sort_key')}",
        "\t\tsummarizeBy: none",
        "\t\tisNameInferred",
        "\t\tsourceColumn: [sort_key]",
        "",
        "\tpartition 'Dimension - Team Filter' = calculated",
        "\t\tmode: import",
        f"\t\tsource = {dax}",
        "",
        "\tannotation PBI_Id = " + t("id").hex,
        "",
    ])
