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
add("Forecast", "Gap to Quota", "[Forecast P50] - [Quarter Quota]", MONEY_M)
add("Forecast", "Forecast % of Quota", "DIVIDE ( [Forecast P50], [Quarter Quota] )", PCT)
add("Forecast", "Usual Share Closed by Now", f"""
-- median share of the final total that had closed by this week of the quarter, across quarters that finished
-- before the selected one (no hindsight). Compares shares, not dollars, so bigger and smaller quarters line up.
VAR _q = [Selected Quarter]
VAR _wk = [Selected Week of Quarter]
VAR _team = [Selected Team]
VAR _past = CALCULATETABLE ( VALUES ( {F}[quarter] ), REMOVEFILTERS ( {F} ), {F}[quarter] < _q, {F}[team] = _team )
VAR _shares = ADDCOLUMNS ( _past, "@share",
    VAR _pq = {F}[quarter]
    VAR _won = CALCULATE ( MAX ( {F}[won_to_date] ), REMOVEFILTERS ( {F} ), {F}[quarter] = _pq, {F}[team] = _team, {F}[week_of_quarter] = _wk )
    VAR _final = CALCULATE ( MAX ( {F}[actual] ), REMOVEFILTERS ( {F} ), {F}[quarter] = _pq, {F}[team] = _team )
    RETURN DIVIDE ( _won, _final ) )
RETURN MEDIANX ( FILTER ( _shares, NOT ISBLANK ( [@share] ) ), [@share] )""", PCT)
add("Forecast", "Pace Target to Date", "[Quarter Quota] * [Usual Share Closed by Now]", MONEY_M)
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
-- what is still left to close this quarter (as of the selected week)
VAR _left = [Quarter Quota] - [Won to Date]
RETURN IF ( _left <= 0, "Quota reached", {money_text("_left")} & " remaining" )""")
add("Text", "Won vs Pace Text", f"""
VAR _v = [Won vs Pace]
RETURN IF ( ISBLANK ( [Usual Share Closed by Now] ), "No pace history yet",
    IF ( _v < 0, "▼ ", "▲ " ) & {money_text("_v")} & IF ( _v < 0, " behind usual pace", " ahead of usual pace" ) )""")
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
add("Text", "Gap to Quota Text", f"""
VAR _v = [Gap to Quota]
RETURN IF ( _v < 0, "−", "+" ) & {money_text("_v")}""")
add("Colors", "Color Won vs Pace", f'IF ( ISBLANK ( [Usual Share Closed by Now] ), "{NEUTRAL_HEX}", IF ( [Won vs Pace] < 0, "{BAD_HEX}", "{GOOD_HEX}" ) )')
add("Colors", "Color Forecast vs Quota", f'IF ( [Forecast % of Quota] < 1, "{BAD_HEX}", "{GOOD_HEX}" )')
add("Colors", "Color Range Change", f"""
VAR _d = ( [Forecast P90] - [Forecast P10] ) - ( [Forecast P90 Last Week] - [Forecast P10 Last Week] )
RETURN IF ( _d <= 0, "{GOOD_HEX}", "{BAD_HEX}" )""")

# ---------------------------------------------------------------- SVG visuals (dataCategory = ImageUrl)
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

# ---- Forecast page, quarter outlook panel (native visuals: gauge, bar chart, 100% stacked bar, card)
add("Visuals", "Gauge Min", "0", PCT)
add("Visuals", "Gauge Max", "1", PCT)
add("Visuals", "Outlook Note Text", '"As of week " & [Selected Week of Quarter] & "  ·  " & [Model Version Label]')
add("Visuals", "Team % of Quota", f"""
-- each team's model P50 as a share of its quota in the selected week (category = {F}[team]; the 'All' row stays blank)
VAR _week = [Selected Week]
VAR _t = SELECTEDVALUE ( {F}[team] )
RETURN
    IF ( _t <> "All",
        DIVIDE (
            CALCULATE ( MAX ( {F}[model_p50] ), REMOVEFILTERS ( {F}[snapshot_week] ), {F}[snapshot_week] = _week ),
            CALCULATE ( MAX ( {F}[quota] ), REMOVEFILTERS ( {F}[snapshot_week] ), {F}[snapshot_week] = _week ) ) )""", PCT)
add("Visuals", "Color Team Bar", f"""
-- green at or above quota, blue below; the team not selected in the header is greyed out
VAR _sel = [Selected Team]
VAR _t = SELECTEDVALUE ( {F}[team] )
VAR _p = [Team % of Quota]
RETURN SWITCH ( TRUE (), _sel <> "All" && _t <> _sel, "#C9D4E3", _p >= 1, "{GOOD_HEX}", "#2F7FEA" )""")


add("Visuals", "Forecast Part Value", """
-- Forecast mix: each part of the expected quarter total (category = 'Dimension - Forecast Part'[part])
SWITCH ( SELECTEDVALUE ( 'Dimension - Forecast Part'[part_order] ),
    1, [Won to Date], 2, [Expected from Open Deals], 3, [Expected from New Deals] )""", MONEY_M)
add("Visuals", "Color Forecast Part", """
SWITCH ( SELECTEDVALUE ( 'Dimension - Forecast Part'[part_order] ), 1, "#2F7FEA", 2, "#38BDF8", "#B9C6D8" )""")


# page modules register their measures into the same table
from . import measures_risk  # noqa: E402,F401
from . import measures_conv  # noqa: E402,F401
from . import measures_acc  # noqa: E402,F401
from . import measures_deal  # noqa: E402,F401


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


def hygiene_flag_tmdl() -> str:
    """'Dimension - Hygiene Flag': the five CRM hygiene checks as rows, for the Deal detail flags table."""
    t = lambda k: uuid.uuid5(uuid.NAMESPACE_URL, f"halden/HygieneFlag/{k}")
    rows = ", ".join(f'{{ {i}, "{n}" }}' for i, n in enumerate(
        ["No activity in 14+ days", "Close date passed", "Close date pushed 2+ times", "Stuck in stage", "No next step"], 1))
    dax = f'DATATABLE ( "flag_order", INTEGER, "flag", STRING, {{ {rows} }} )'
    return "\n".join([
        "table 'Dimension - Hygiene Flag'",
        f"\tlineageTag: {t('table')}",
        "",
        "\tcolumn flag_order",
        "\t\tdataType: int64",
        "\t\tisHidden",
        f"\t\tlineageTag: {t('flag_order')}",
        "\t\tsummarizeBy: none",
        "\t\tisNameInferred",
        "\t\tsourceColumn: [flag_order]",
        "",
        "\tcolumn flag",
        "\t\tdataType: string",
        f"\t\tlineageTag: {t('flag')}",
        "\t\tsummarizeBy: none",
        "\t\tisNameInferred",
        "\t\tsourceColumn: [flag]",
        "\t\tsortByColumn: flag_order",
        "",
        "\tpartition 'Dimension - Hygiene Flag' = calculated",
        "\t\tmode: import",
        f"\t\tsource = {dax}",
        "",
        "\tannotation PBI_Id = " + t("id").hex,
        "",
    ])


def calc_table_tmdl(table, cols, dax, sort_col=None):
    """Small calculated (DAX) table; cols = [(name, dataType, hidden)]."""
    t = lambda k: uuid.uuid5(uuid.NAMESPACE_URL, f"halden/{table}/{k}")
    lines = [f"table '{table}'", f"\tlineageTag: {t('table')}", ""]
    for name, dtype, hidden in cols:
        lines += [f"\tcolumn {name}", f"\t\tdataType: {dtype}"] + (["\t\tisHidden"] if hidden else []) + [
            f"\t\tlineageTag: {t(name)}", "\t\tsummarizeBy: none", "\t\tisNameInferred", f"\t\tsourceColumn: [{name}]"]
        if sort_col and not hidden:
            lines.append(f"\t\tsortByColumn: {sort_col}")
        lines.append("")
    lines += [f"\tpartition '{table}' = calculated", "\t\tmode: import", f"\t\tsource = {dax}", "",
              "\tannotation PBI_Id = " + t("id").hex, ""]
    return "\n".join(lines)


def forecast_part_tmdl() -> str:
    """'Dimension - Forecast Part': won / open deals / new deals as rows, so the Forecast mix bar chart gets axis labels."""
    return calc_table_tmdl("Dimension - Forecast Part", [("part_order", "int64", True), ("part", "string", False)],
                           'DATATABLE ( "part_order", INTEGER, "part", STRING, { { 1, "Won to date" }, { 2, "Open deals" }, { 3, "New deals" } } )',
                           sort_col="part_order")


def health_check_tmdl() -> str:
    """'Dimension - Health Check': the two weekly retrain checks as rows, for the Accuracy page's Model health table."""
    return calc_table_tmdl("Dimension - Health Check",
                           [("check_order", "int64", True), ("check_name", "string", False), ("description", "string", False)],
                           'DATATABLE ( "check_order", INTEGER, "check_name", STRING, "description", STRING, '
                           '{ { 1, "Data drift", "Share of the model\u2019s inputs drifting" }, '
                           '{ 2, "Accuracy drift", "Recent error vs error when trained" } } )',
                           sort_col="check_order")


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
