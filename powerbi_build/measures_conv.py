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
m("Conv Median Cycle QTD", f"RETURN MEDIANX ( CALCULATETABLE ( {D}, {QTD_CLOSED}, {D}[is_won] = TRUE () ), {D}[cycle_days] )", '0" days"')
m("Median Cycle Value SVG", f"""-- same look as the KPI cards (Segoe UI Semibold 28pt = 37.3px), drawn as an image so the y in "days" isn't clipped
VAR _v = [Conv Median Cycle QTD]
RETURN "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 309 70'>"
    & "<text x='154.5' y='48' text-anchor='middle' font-family='Segoe UI' font-size='37.3' font-weight='600' fill='{INK}'>"
    & IF ( ISBLANK ( _v ), "–", FORMAT ( _v, "0" ) & " days" ) & "</text></svg>\"""", category="ImageUrl")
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

# ---------------------------------------------------------------- stage funnel (V2: bars + ghost of what was lost)
PASS = f"AVERAGEX ( {SE}, IF ( {SE}[advanced], 1, 0 ) )"
m("Stage Funnel SVG", f"""-- open stages from 'Dimension - Stage' in order, then Won. Bar = of every 100 qualified deals, how many reach the stage
-- (product of this quarter's step pass rates); the faint ghost behind a bar is the previous stage, so the gap is what was lost.
-- Only the step rate turns red for a leak; bars and ghosts stay neutral.
VAR _rows =
    ADDCOLUMNS (
        FILTER ( ALL ( {ST}[stage], {ST}[stage_order], {ST}[is_closed] ), NOT {ST}[is_closed] ),
        "@now", CALCULATE ( {PASS}, {SE}[exit_date] >= _qs, {SE}[exit_date] <= _week, {TEAM_SE} ),
        "@base", CALCULATE ( {PASS}, {usual_filter(f'{SE}[exit_date]')}, {TEAM_SE} )
    )
VAR _n = COUNTROWS ( _rows )
VAR _W = 300
VAR _bh = 26
VAR _gap = 22
VAR _wonAlive = PRODUCTX ( _rows, [@now] )
VAR _stageRows =
    CONCATENATEX (
        _rows,
        VAR _o = {ST}[stage_order]
        VAR _i = COUNTROWS ( FILTER ( _rows, {ST}[stage_order] < _o ) )
        VAR _y = 20 + _i * ( _bh + _gap )
        VAR _alive = IF ( _i = 0, 1, PRODUCTX ( FILTER ( _rows, {ST}[stage_order] < _o ), [@now] ) )
        VAR _prevO = MAXX ( FILTER ( _rows, {ST}[stage_order] < _o ), {ST}[stage_order] )
        VAR _prevAlive = IF ( _i <= 1, 1, PRODUCTX ( FILTER ( _rows, {ST}[stage_order] < _prevO ), [@now] ) )
        VAR _rate = MAXX ( FILTER ( _rows, {ST}[stage_order] = _prevO ), [@now] )
        VAR _base = MAXX ( FILTER ( _rows, {ST}[stage_order] = _prevO ), [@base] )
        VAR _bad = _i > 0 && ( _rate - _base ) <= -0.05
        VAR _col = "{BLUE}"
        RETURN
            "<text x='0' y='" & ( _y + 18 ) & "' font-family='Segoe UI' font-size='14' fill='{INK}'>" & {ST}[stage] & "</text>"
                & IF ( _i > 0, "<rect x='100' y='" & _y & "' width='" & FORMAT ( _W * _prevAlive, "0.0" ) & "' height='" & _bh
                    & "' rx='8' fill='rgb(227,236,248)'/>" )  -- neutral ghost: the red step rate already calls out a leak
                & "<rect x='100' y='" & _y & "' width='" & FORMAT ( _W * _alive, "0.0" ) & "' height='" & _bh & "' rx='8' fill='" & _col & "'/>"
                & "<text x='" & FORMAT ( 100 + _W * _alive - 10, "0.0" ) & "' y='" & ( _y + 18 )
                & "' text-anchor='end' font-family='Segoe UI' font-size='13' font-weight='600' fill='white'>" & FORMAT ( _alive * 100, "0" ) & "</text>"
                & IF ( _i > 0,
                    "<text x='478' y='" & ( _y + 18 ) & "' text-anchor='end' font-family='Segoe UI' font-size='15' font-weight='600' fill='"
                        & IF ( _bad, "{CORAL}", "{INK}" ) & "'>" & FORMAT ( _rate, "0%" ) & "</text>"
                        & "<text x='528' y='" & ( _y + 18 ) & "' text-anchor='end' font-family='Segoe UI' font-size='12.5' fill='"
                        & IF ( _bad, "{CORAL}", "{MUTED}" ) & "'>" & IF ( ISBLANK ( _base ), "", FORMAT ( ( _rate - _base ) * 100, "+0;-0;0" ) & " pts" ) & "</text>" ),
        "",
        {ST}[stage_order], ASC
    )
VAR _lastO = MAXX ( _rows, {ST}[stage_order] )
VAR _lastAlive = PRODUCTX ( FILTER ( _rows, {ST}[stage_order] < _lastO ), [@now] )
VAR _lastRate = MAXX ( FILTER ( _rows, {ST}[stage_order] = _lastO ), [@now] )
VAR _lastBase = MAXX ( FILTER ( _rows, {ST}[stage_order] = _lastO ), [@base] )
VAR _wBad = ( _lastRate - _lastBase ) <= -0.05
VAR _wy = 20 + _n * ( _bh + _gap )
VAR _won =
    "<text x='0' y='" & ( _wy + 18 ) & "' font-family='Segoe UI' font-size='14' fill='{INK}'>Won</text>"
        & "<rect x='100' y='" & _wy & "' width='" & FORMAT ( _W * _lastAlive, "0.0" ) & "' height='" & _bh & "' rx='8' fill='rgb(227,236,248)'/>"
        & "<rect x='100' y='" & _wy & "' width='" & FORMAT ( _W * _wonAlive, "0.0" ) & "' height='" & _bh & "' rx='8' fill='{TEAL}'/>"
        & "<text x='" & FORMAT ( 100 + _W * _wonAlive - 10, "0.0" ) & "' y='" & ( _wy + 18 )
        & "' text-anchor='end' font-family='Segoe UI' font-size='13' font-weight='600' fill='white'>" & FORMAT ( _wonAlive * 100, "0" ) & "</text>"
        & "<text x='478' y='" & ( _wy + 18 ) & "' text-anchor='end' font-family='Segoe UI' font-size='15' font-weight='600' fill='"
        & IF ( _wBad, "{CORAL}", "{INK}" ) & "'>" & FORMAT ( _lastRate, "0%" ) & "</text>"
        & "<text x='528' y='" & ( _wy + 18 ) & "' text-anchor='end' font-family='Segoe UI' font-size='12.5' fill='"
        & IF ( _wBad, "{CORAL}", "{MUTED}" ) & "'>" & IF ( ISBLANK ( _lastBase ), "", FORMAT ( ( _lastRate - _lastBase ) * 100, "+0;-0;0" ) & " pts" ) & "</text>"
VAR _H = _wy + _bh + 34
RETURN
    IF (
        NOT ISBLANK ( _wonAlive ),
        "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 528 " & _H & "'>"
            & "<text x='528' y='8' text-anchor='end' font-family='Segoe UI' font-size='11' font-weight='600' letter-spacing='1' fill='{MUTED}'>MOVE ON</text>"
            & _stageRows & _won
            & "<text x='0' y='" & ( _H - 4 ) & "' font-family='Segoe UI' font-size='12' fill='{MUTED}'>"
            & "Faint = lost at that step · change vs the same point in the last 4 quarters · red when 5+ points below</text></svg>"
    )""", category="ImageUrl")

# ---------------------------------------------------------------- sales cycle by segment (won deals, last 4 completed quarters)
m("Sales Cycle SVG", f"""-- histogram per segment: won deals from the last 4 completed quarters in 10-day buckets (last bucket = 230 days and up),
-- median line + median days on the right; legend top right. This quarter vs usual lives in the Median cycle KPI, not here.
VAR _segs =
    ADDCOLUMNS (
        FILTER ( ALL ( {D}[segment] ), NOT ISBLANK ( {D}[segment] ) ),
        "@n", CALCULATE ( COUNTROWS ( {D} ), {L4Q_CLOSED}, {D}[is_won] = TRUE () ),
        "@med", CALCULATE ( MEDIANX ( {D}, {D}[cycle_days] ), {L4Q_CLOSED}, {D}[is_won] = TRUE () )
    )
VAR _ok = FILTER ( _segs, [@n] > 0 )
VAR _x0 = 104
VAR _w = 300
VAR _rowH = 50
VAR _hh = 34
VAR _body =
    CONCATENATEX (
        _ok,
        VAR _s = {D}[segment]
        VAR _m = [@med]
        VAR _i = COUNTROWS ( FILTER ( _ok, [@med] < _m || ( [@med] = _m && {D}[segment] < _s ) ) )
        VAR _y0 = 24 + _i * _rowH + _hh
        VAR _bins =
            ADDCOLUMNS (
                GENERATESERIES ( 0, 23 ),
                "@c",
                    VAR _lo = [Value] * 10
                    VAR _last = [Value] = 23
                    RETURN CALCULATE ( COUNTROWS ( {D} ), {L4Q_CLOSED}, {D}[is_won] = TRUE (), {D}[segment] = _s,
                        {D}[cycle_days] >= _lo, _last || {D}[cycle_days] < _lo + 10 ) + 0
            )
        VAR _mx = MAXX ( _bins, [@c] )
        VAR _bars =
            CONCATENATEX (
                FILTER ( _bins, [@c] > 0 ),
                VAR _h = _hh * DIVIDE ( [@c], _mx )
                RETURN "<rect x='" & FORMAT ( _x0 + _w * [Value] / 24 + 0.8, "0.0" ) & "' y='" & FORMAT ( _y0 - _h, "0.0" )
                    & "' width='" & FORMAT ( _w / 24 - 1.6, "0.0" ) & "' height='" & FORMAT ( _h, "0.0" ) & "' rx='2' fill='rgb(150,190,245)'/>",
                "", [Value], ASC
            )
        VAR _xm = _x0 + _w * MIN ( _m, 240 ) / 240
        RETURN
            "<text x='0' y='" & ( _y0 - 10 ) & "' font-family='Segoe UI' font-size='14' fill='{INK}'>" & _s & "</text>" & _bars
                & "<rect x='" & FORMAT ( _xm - 1.25, "0.0" ) & "' y='" & ( _y0 - _hh - 4 ) & "' width='2.5' height='" & ( _hh + 6 ) & "' fill='{BLUE}'/>"
                & "<text x='528' y='" & ( _y0 - 10 ) & "' text-anchor='end' font-family='Segoe UI' font-size='15' font-weight='600' fill='{INK}'>"
                & FORMAT ( _m, "0" ) & " days</text>",
        "", [@med], ASC
    )
VAR _n = COUNTROWS ( _ok )
VAR _ay = 24 + _n * _rowH
VAR _axis =
    CONCATENATEX (
        GENERATESERIES ( 0, 4 ),
        "<text x='" & ( _x0 + _w * [Value] / 4 ) & "' y='" & ( _ay + 6 ) & "' text-anchor='middle' font-family='Segoe UI' font-size='11' fill='{MUTED}'>"
            & ( [Value] * 60 ) & IF ( [Value] = 4, "d+", "d" ) & "</text>",
        "", [Value], ASC
    )
RETURN
    IF ( _n > 0, "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 528 " & ( _ay + 14 ) & "'>"
        & "<rect x='200' y='3' width='14' height='9' rx='2' fill='rgb(150,190,245)'/>"
        & "<text x='220' y='12' font-family='Segoe UI' font-size='11.5' fill='{MUTED}'>Won deals per 10-day bucket</text>"
        & "<rect x='404' y='1' width='2.5' height='13' fill='{BLUE}'/>"
        & "<text x='528' y='12' text-anchor='end' font-family='Segoe UI' font-size='11.5' fill='{MUTED}'>Median days to win</text>"
        & _body & _axis & "</svg>" )""", category="ImageUrl")

PALETTE = ["rgb(47,127,234)", "rgb(154,169,192)", "rgb(232,96,122)", "rgb(233,162,59)", "rgb(245,201,122)", "rgb(213,222,234)"]
pal = lambda r: "SWITCH ( " + r + ", " + ", ".join(f'{i + 1}, "{c}"' for i, c in enumerate(PALETTE)) + ', "rgb(185,198,216)" )'
LOST_QTD = f"{QTD_CLOSED}, {D}[is_won] = FALSE ()"
m("Lost Reasons SVG", f"""-- heatmap: rows = loss reasons (largest total first), columns = stage reached (open stages in order); count in every cell,
-- darker = more; row, column and grand totals. Quarter to date, selected team.
VAR _reasons =
    ADDCOLUMNS (
        FILTER ( ALL ( {D}[lost_reason] ), NOT ISBLANK ( {D}[lost_reason] ) ),
        "@n", CALCULATE ( COUNTROWS ( {D} ), {LOST_QTD} ) + 0
    )
VAR _ranked =
    ADDCOLUMNS ( _reasons, "@rank",
        VAR _v = [@n] VAR _r = {D}[lost_reason]
        RETURN COUNTROWS ( FILTER ( _reasons, [@n] > _v || ( [@n] = _v && {D}[lost_reason] < _r ) ) ) + 1 )
VAR _stages =
    ADDCOLUMNS (
        FILTER ( ALL ( {ST}[stage], {ST}[stage_order], {ST}[is_closed] ), NOT {ST}[is_closed] ),
        "@t", VAR _s = {ST}[stage] RETURN CALCULATE ( COUNTROWS ( {D} ), {LOST_QTD}, {D}[lost_at_stage] = _s ) + 0
    )
VAR _nc = COUNTROWS ( _stages )
VAR _lab = 168
VAR _cw = ( 464 - _lab - 50 - ( _nc - 1 ) * 4 ) / _nc
VAR _ch = 34
VAR _cells =
    GENERATE (
        SELECTCOLUMNS ( _ranked, "@reason", {D}[lost_reason], "@rank", [@rank], "@rt", [@n] ),
        SELECTCOLUMNS ( _stages, "@stage", {ST}[stage], "@order", {ST}[stage_order] )
    )
VAR _vals =
    ADDCOLUMNS ( _cells, "@v",
        VAR _r = [@reason] VAR _s = [@stage]
        RETURN CALCULATE ( COUNTROWS ( {D} ), {LOST_QTD}, {D}[lost_reason] = _r, {D}[lost_at_stage] = _s ) + 0 )
VAR _mx = MAXX ( _vals, [@v] )
VAR _head =
    CONCATENATEX (
        _stages,
        VAR _o = {ST}[stage_order]
        VAR _j = COUNTROWS ( FILTER ( _stages, {ST}[stage_order] < _o ) )
        RETURN "<text x='" & FORMAT ( _lab + _j * ( _cw + 4 ) + _cw / 2, "0.0" ) & "' y='12' text-anchor='middle' font-family='Segoe UI' font-size='12' fill='{MUTED}'>"
            & {ST}[stage] & "</text>",
        "", {ST}[stage_order], ASC
    )
VAR _grid =
    CONCATENATEX (
        _vals,
        VAR _j = COUNTROWS ( FILTER ( _stages, {ST}[stage_order] < [@order] ) )
        VAR _y = 24 + ( [@rank] - 1 ) * ( _ch + 4 )
        VAR _x = _lab + _j * ( _cw + 4 )
        VAR _t = IF ( [@v] = 0, 0, 0.12 + 0.88 * DIVIDE ( [@v], _mx ) )
        VAR _fill = IF ( [@v] = 0, "rgb(246,248,252)",
            "rgb(" & ROUND ( 255 + ( 47 - 255 ) * _t, 0 ) & "," & ROUND ( 255 + ( 127 - 255 ) * _t, 0 ) & "," & ROUND ( 255 + ( 234 - 255 ) * _t, 0 ) & ")" )
        RETURN
            "<rect x='" & FORMAT ( _x, "0.0" ) & "' y='" & _y & "' width='" & FORMAT ( _cw, "0.0" ) & "' height='" & _ch & "' rx='7' fill='" & _fill & "'/>"
                & "<text x='" & FORMAT ( _x + _cw / 2, "0.0" ) & "' y='" & ( _y + 22 ) & "' text-anchor='middle' font-family='Segoe UI' font-size='13.5' font-weight='600' fill='"
                & IF ( [@v] = 0, "{MUTED}", IF ( _t > 0.55, "white", "{INK}" ) ) & "'>" & IF ( [@v] = 0, "–", FORMAT ( [@v], "#,0" ) ) & "</text>",
        "", [@rank], ASC, [@order], ASC
    )
VAR _rowsLab =
    CONCATENATEX (
        _ranked,
        VAR _y = 24 + ( [@rank] - 1 ) * ( _ch + 4 )
        RETURN "<text x='0' y='" & ( _y + 22 ) & "' font-family='Segoe UI' font-size='13.5' fill='{INK}'>" & {D}[lost_reason] & "</text>"
            & "<text x='464' y='" & ( _y + 22 ) & "' text-anchor='end' font-family='Segoe UI' font-size='13.5' font-weight='600' fill='{INK}'>" & FORMAT ( [@n], "#,0" ) & "</text>",
        "", [@rank], ASC
    )
VAR _yt = 24 + COUNTROWS ( _ranked ) * ( _ch + 4 ) + 6
VAR _totals =
    CONCATENATEX (
        _stages,
        VAR _o = {ST}[stage_order]
        VAR _j = COUNTROWS ( FILTER ( _stages, {ST}[stage_order] < _o ) )
        RETURN "<text x='" & FORMAT ( _lab + _j * ( _cw + 4 ) + _cw / 2, "0.0" ) & "' y='" & ( _yt + 16 ) & "' text-anchor='middle' font-family='Segoe UI' font-size='13' font-weight='600' fill='{INK}'>"
            & FORMAT ( [@t], "#,0" ) & "</text>",
        "", {ST}[stage_order], ASC
    )
VAR _grand = SUMX ( _ranked, [@n] )
RETURN
    IF (
        _grand > 0,
        "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 464 " & ( _yt + 24 ) & "'>"
            & _head & "<text x='464' y='12' text-anchor='end' font-family='Segoe UI' font-size='12' font-weight='600' fill='{MUTED}'>Total</text>"
            & _rowsLab & _grid
            & "<rect x='0' y='" & ( _yt - 4 ) & "' width='464' height='1' fill='rgb(226,233,243)'/>"
            & "<text x='0' y='" & ( _yt + 16 ) & "' font-family='Segoe UI' font-size='13' font-weight='600' fill='{MUTED}'>Total</text>" & _totals
            & "<text x='464' y='" & ( _yt + 16 ) & "' text-anchor='end' font-family='Segoe UI' font-size='13' font-weight='700' fill='{INK}'>"
            & FORMAT ( _grand, "#,0" ) & "</text></svg>"
    )""", category="ImageUrl")

m("Loss Callout SVG", f"""VAR _r =
    ADDCOLUMNS (
        FILTER ( ALL ( {D}[lost_reason] ), NOT ISBLANK ( {D}[lost_reason] ) ),
        "@now", CALCULATE ( COUNTROWS ( {D} ), {LOST_QTD} ),
        "@base", CALCULATE ( COUNTROWS ( {D} ), {USUAL_CLOSED}, {D}[is_won] = FALSE () )
    )
VAR _tn = SUMX ( _r, [@now] )
VAR _tb = SUMX ( _r, [@base] )
VAR _sh = ADDCOLUMNS ( _r, "@sn", DIVIDE ( [@now], _tn ) + 0, "@sb", DIVIDE ( [@base], _tb ) )
VAR _top = TOPN ( 1, _sh, [@sn], DESC, {D}[lost_reason], ASC )
VAR _rise = TOPN ( 1, FILTER ( _sh, NOT ISBLANK ( [@sb] ) ), [@sn] - [@sb], DESC, {D}[lost_reason], ASC )
VAR _topName = MAXX ( _top, {D}[lost_reason] )
VAR _topSn = MAXX ( _top, [@sn] )
VAR _riseName = MAXX ( _rise, {D}[lost_reason] )
VAR _riseSn = MAXX ( _rise, [@sn] )
VAR _lab = "font-family='Segoe UI' font-size='11.5' font-weight='600' letter-spacing='0.8' fill='{MUTED}'"
RETURN
    IF (
        _tn > 0,
        "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 464 200'>"
            & "<rect x='0' y='0' width='464' height='200' rx='16' fill='rgb(243,247,252)'/>"
            & "<text x='20' y='30' " & _lab & ">MOST COMMON LOSS REASON (QTD)</text>"
            & "<text x='20' y='58' font-family='Segoe UI' font-size='21' font-weight='600' fill='{INK}'>" & _topName & "</text>"
            & "<text x='20' y='80' font-family='Segoe UI' font-size='13' fill='{MUTED}'>" & FORMAT ( _topSn, "0%" ) & " of losses</text>"
            & "<text x='20' y='112' " & _lab & ">RISING FASTEST</text>"
            & "<text x='20' y='140' font-family='Segoe UI' font-size='21' font-weight='600' fill='{INK}'>" & COALESCE ( _riseName, "–" ) & "</text>"
            & "<text x='20' y='162' font-family='Segoe UI' font-size='13' fill='{MUTED}'>" & FORMAT ( _riseSn, "0%" ) & " of losses</text>"
            & "</svg>"
    )""", category="ImageUrl")

# ---------------------------------------------------------------- lead sources
m("Lead Sources SVG", f"""-- share of deals created in the 4 weeks up to the selected week; win rate and avg won deal from the last 4 completed quarters
VAR _src =
    ADDCOLUMNS (
        FILTER ( ALL ( {D}[lead_source] ), NOT ISBLANK ( {D}[lead_source] ) ),
        "@new", CALCULATE ( COUNTROWS ( {D} ), {D}[created_date] > _week - 28, {D}[created_date] <= _week, {TEAM_D} ) + 0,
        "@wr", DIVIDE ( CALCULATE ( COUNTROWS ( {D} ), {L4Q_CLOSED}, {D}[is_won] = TRUE () ), CALCULATE ( COUNTROWS ( {D} ), {L4Q_CLOSED} ) ),
        "@avg", CALCULATE ( AVERAGE ( {D}[amount] ), {L4Q_CLOSED}, {D}[is_won] = TRUE () )
    )
VAR _tot = SUMX ( _src, [@new] )
VAR _all = DIVIDE ( CALCULATE ( COUNTROWS ( {D} ), {L4Q_CLOSED}, {D}[is_won] = TRUE () ), CALCULATE ( COUNTROWS ( {D} ), {L4Q_CLOSED} ) )
VAR _hdr = "font-family='Segoe UI' font-size='11' font-weight='600' letter-spacing='0.8' fill='{MUTED}'"
VAR _rows =
    CONCATENATEX (
        _src,
        VAR _v = [@new]
        VAR _s = {D}[lead_source]
        VAR _i = COUNTROWS ( FILTER ( _src, [@new] > _v || ( [@new] = _v && {D}[lead_source] < _s ) ) )
        VAR _y = 30 + _i * 48
        VAR _sh = DIVIDE ( _v, _tot )
        VAR _bw = 150 * _sh
        VAR _dots =
            "<rect x='141' y='" & ( _y + 18 ) & "' width='150' height='12' rx='6' fill='rgb(226,231,239)'/>"
                & IF ( _bw > 0, "<rect x='141' y='" & ( _y + 18 ) & "' width='" & FORMAT ( MAX ( _bw, 6 ), "0.0" ) & "' height='12' rx='6' fill='{BLUE}'/>" )
                & "<text x='299' y='" & ( _y + 29 ) & "' font-family='Segoe UI' font-size='13' font-weight='600' fill='{INK}'>" & FORMAT ( _sh, "0%" ) & "</text>"
        VAR _low = [@wr] < _all - 0.05
        RETURN
            "<text x='0' y='" & ( _y + 29 ) & "' font-family='Segoe UI' font-size='14' font-weight='600' fill='{INK}'>" & _s & "</text>" & _dots
                & "<text x='390' y='" & ( _y + 30 ) & "' text-anchor='end' font-family='Segoe UI' font-size='18' font-weight='600' fill='"
                & IF ( _low, "{CORAL}", "{INK}" ) & "'>" & IF ( ISBLANK ( [@wr] ), "–", FORMAT ( [@wr], "0%" ) ) & "</text>"
                & "<text x='480' y='" & ( _y + 29 ) & "' text-anchor='end' font-family='Segoe UI' font-size='14' fill='{INK}'>"
                & IF ( ISBLANK ( [@avg] ), "–", FORMAT ( [@avg] / 1000, "$#,0" ) & "K" ) & "</text>"
                & "<rect x='0' y='" & ( _y + 47 ) & "' width='480' height='1' fill='rgb(226,233,243)'/>",
        "", [@new], DESC
    )
RETURN
    "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 480 " & ( 30 + COUNTROWS ( _src ) * 48 ) & "'>"
        & "<text x='0' y='12' " & _hdr & ">SOURCE</text><text x='141' y='12' " & _hdr & ">NEW DEALS, LAST 4 WKS</text>"
        & "<text x='390' y='12' text-anchor='end' " & _hdr & ">WIN RATE</text><text x='480' y='12' text-anchor='end' " & _hdr & ">AVG WON</text>"
        & "<rect x='0' y='22' width='480' height='1' fill='rgb(226,233,243)'/>" & _rows & "</svg>\"""", category="ImageUrl")

m("Segment Win Rate SVG", f"""-- win rate by segment, this quarter so far vs the same point in the last 4 quarters (dumbbell)
-- this-quarter dot is always blue (gray when under 30 closed deals = too few to judge); both dots are labelled;
-- the change on the right turns red when 5+ pts below usual
VAR _seg =
    ADDCOLUMNS (
        FILTER ( ALL ( {D}[segment] ), NOT ISBLANK ( {D}[segment] ) ),
        "@now", DIVIDE ( CALCULATE ( COUNTROWS ( {D} ), {QTD_CLOSED}, {D}[is_won] = TRUE () ), CALCULATE ( COUNTROWS ( {D} ), {QTD_CLOSED} ) ),
        "@n", CALCULATE ( COUNTROWS ( {D} ), {QTD_CLOSED} ) + 0,
        "@usual", DIVIDE ( CALCULATE ( COUNTROWS ( {D} ), {USUAL_CLOSED}, {D}[is_won] = TRUE () ), CALCULATE ( COUNTROWS ( {D} ), {USUAL_CLOSED} ) )
    )
VAR _ok = FILTER ( _seg, NOT ISBLANK ( [@usual] ) || [@n] > 0 )
VAR _mx = MAX ( 0.1, ROUNDUP ( MAXX ( _ok, MAX ( [@now] + 0, [@usual] + 0 ) ) * 10, 0 ) / 10 )
VAR _x0 = 112
VAR _w = 250
VAR _grid =
    CONCATENATEX ( GENERATESERIES ( 0, ROUND ( _mx * 10, 0 ) ),
        "<line x1='" & FORMAT ( _x0 + _w * [Value] / 10 / _mx, "0.0" ) & "' x2='" & FORMAT ( _x0 + _w * [Value] / 10 / _mx, "0.0" )
            & "' y1='22' y2='" & ( 26 + COUNTROWS ( _ok ) * 42 ) & "' stroke='{LINE}' stroke-dasharray='2 3'/>", "" )
VAR _rows =
    CONCATENATEX (
        _ok,
        VAR _s = {D}[segment]
        VAR _u = [@usual] + 0
        VAR _v = [@now] + 0
        VAR _n = [@n]
        VAR _i = COUNTROWS ( FILTER ( _ok, [@usual] + 0 > _u || ( [@usual] + 0 = _u && {D}[segment] < _s ) ) )
        VAR _y = 44 + _i * 42
        VAR _few = _n < 30
        VAR _d = ROUND ( ( _v - _u ) * 100, 0 )
        VAR _col = IF ( _few, "{MUTED}", "{BLUE}" )
        VAR _xu = _x0 + _w * _u / _mx
        VAR _xv = _x0 + _w * _v / _mx
        VAR _left = _v < _u
        RETURN
            "<text x='0' y='" & ( _y + 5 ) & "' font-family='Segoe UI' font-size='14' fill='{INK}'>" & _s & "</text>"
                & IF ( _n > 0,
                    "<line x1='" & FORMAT ( MIN ( _xu, _xv ), "0.0" ) & "' x2='" & FORMAT ( MAX ( _xu, _xv ), "0.0" ) & "' y1='" & _y & "' y2='" & _y & "' stroke='{GRAY}' stroke-width='3'/>"
                        & "<circle cx='" & FORMAT ( _xu, "0.0" ) & "' cy='" & _y & "' r='6.5' fill='{GRAY}'/>"
                        & "<circle cx='" & FORMAT ( _xv, "0.0" ) & "' cy='" & _y & "' r='6.5' fill='" & IF ( _few, "{GRAY}", "{BLUE}" ) & "'/>"
                        & "<text x='" & FORMAT ( IF ( _left, _xu + 12, _xu - 12 ), "0.0" ) & "' y='" & ( _y + 4.5 ) & "' text-anchor='" & IF ( _left, "start", "end" )
                        & "' font-family='Segoe UI' font-size='12' fill='{MUTED}'>" & FORMAT ( _u, "0%" ) & "</text>"
                        & "<text x='" & FORMAT ( IF ( _left, _xv - 12, _xv + 12 ), "0.0" ) & "' y='" & ( _y + 4.5 ) & "' text-anchor='" & IF ( _left, "end", "start" )
                        & "' font-family='Segoe UI' font-size='12.5' font-weight='600' fill='" & _col & "'>" & FORMAT ( _v, "0%" ) & "</text>",
                    "<circle cx='" & FORMAT ( _xu, "0.0" ) & "' cy='" & _y & "' r='6.5' fill='{GRAY}'/>"
                        & "<text x='" & FORMAT ( _xu + 12, "0.0" ) & "' y='" & ( _y + 4.5 ) & "' font-family='Segoe UI' font-size='12' fill='{MUTED}'>" & FORMAT ( _u, "0%" ) & "</text>" )
                & "<text x='480' y='" & ( _y + 1 ) & "' text-anchor='end' font-family='Segoe UI' font-size='14' font-weight='600' fill='"
                & IF ( _few, "{MUTED}", IF ( _d <= -5, "{CORAL}", "{INK}" ) ) & "'>"
                & IF ( _few, "few deals", FORMAT ( _d, "+0;-0;0" ) & " pts" ) & "</text>"
                & "<text x='480' y='" & ( _y + 17 ) & "' text-anchor='end' font-family='Segoe UI' font-size='11.5' fill='{MUTED}'>" & _n & " closed</text>",
        "", [@usual], DESC
    )
VAR _legend =
    "<circle cx='5' cy='6' r='5' fill='{BLUE}'/><text x='15' y='10' font-family='Segoe UI' font-size='12' fill='{MUTED}'>This quarter</text>"
        & "<circle cx='112' cy='6' r='5' fill='{GRAY}'/><text x='122' y='10' font-family='Segoe UI' font-size='12' fill='{MUTED}'>Usual at this point</text>"
        & "<text x='480' y='10' text-anchor='end' font-family='Segoe UI' font-size='12' fill='{MUTED}'>change in red when 5+ pts below</text>"
RETURN IF ( NOT ISEMPTY ( _ok ),
    "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 480 " & ( 30 + COUNTROWS ( _ok ) * 42 ) & "'>"
        & _legend & _grid & _rows & "</svg>" )""",
  category="ImageUrl")
