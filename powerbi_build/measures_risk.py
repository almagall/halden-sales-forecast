"""Deal risk page measures. Imported by measures.py, so they land in the same '_Measures' table.

Scope for the whole page: open deals the rep has dated to close in the selected quarter
('Fact - Deal Week'[closes_this_quarter]) as of the selected week, for the selected team.
Nothing uses later weeks: week-over-week changes compare against the prior week's own snapshot,
and "stuck in stage" comes from the view, which uses only stage exits before that week.
"""

from .measures import BAD_HEX, BLUE, DW, GOOD_HEX, INK, LINE, MONEY_M, MUTED, NEUTRAL_HEX, SKY, TEAL, CORAL, TEAM_FILTER, add

ST = "'Dimension - Stage'"
DF = "'Fact - Deal Factors'"
FOLDER = "Deal risk"
# Low band = chance under 35.5% (ml/config.py BANDS). Filter on the chance itself, not the stored score_band label:
# labels written by older model versions can predate the current cutoffs, and the dots are colored by the chance.
LOW_MAX = 0.355
AMBER = "rgb(233,162,59)"  # Fair band (Low = coral, High = teal)

# late stage = the last two open stages by stage order (Proposal, Negotiation today), read from the data
LATE = f"""VAR _lateFrom = CALCULATE ( MAX ( {ST}[stage_order] ), ALL ( {ST} ), {ST}[is_closed] = FALSE () ) - 1"""
LATE_FILTER = f"KEEPFILTERS ( FILTER ( ALL ( {ST}[stage_order], {ST}[is_closed] ), {ST}[stage_order] >= _lateFrom && NOT {ST}[is_closed] ) )"
FLAGS = ("flag_no_recent_activity", "flag_close_date_passed", "flag_pushed_2plus", "flag_stuck_in_stage", "flag_no_next_step")
ANY_FLAG = " || ".join(f"{DW}[{f}]" for f in FLAGS)


def dated(name, agg, extra="", fmt=MONEY_M, offset=0, pre=""):
    """agg over deals dated this quarter at the selected (or prior) week, for the selected team."""
    off = f" - {offset}" if offset else ""
    add(FOLDER, name, f"""
VAR _week = [Selected Week]{off}
VAR _team = [Selected Team]
{pre}
RETURN
    CALCULATE (
        {agg},
        {DW}[snapshot_week] = _week,
        {DW}[closes_this_quarter] = TRUE (),
        {TEAM_FILTER}{extra}
    )""".replace("\n\n", "\n"), fmt)


for sfx, off in (("", 0), (" Last Week", 7)):
    dated(f"Risk Dated Deals{sfx}", f"COUNTROWS ( {DW} )", fmt="#,0", offset=off)
    dated(f"Risk Model Expects{sfx}", f"SUMX ( {DW}, {DW}[amount] * {DW}[p_won_this_quarter] )", offset=off)
    dated(f"Risk Late Low{sfx}", f"SUM ( {DW}[amount] )", f",\n        {DW}[p_won_this_quarter] < {LOW_MAX},\n        {LATE_FILTER}", offset=off, pre=LATE)
    dated(f"Risk Late Low Deals{sfx}", f"COUNTROWS ( {DW} )", f",\n        {DW}[p_won_this_quarter] < {LOW_MAX},\n        {LATE_FILTER}", fmt="#,0", offset=off, pre=LATE)
    dated(f"Risk Flagged Deals{sfx}", f"COUNTROWS ( FILTER ( {DW}, {ANY_FLAG} ) )", fmt="#,0", offset=off)
dated("Risk Slipped", f"SUM ( {DW}[amount] )", f",\n        {DW}[p_change_wow] <= -0.05")
dated("Risk Slipped Deals", f"COUNTROWS ( {DW} )", f",\n        {DW}[p_change_wow] <= -0.05", fmt="#,0")

M_ = lambda e: f'FORMAT ( ABS ( {e} ) / 1000000, "$#,0.00" ) & "M"'
arrow = lambda e: f'IF ( {e} < 0, "▼ ", "▲ " )'
add(FOLDER, "Risk Dated Note", f"""
VAR _d = [Open Pipeline This Quarter] - [Open Pipeline This Quarter Last Week]
RETURN
    FORMAT ( [Risk Dated Deals], "#,0" ) & " deals"
        & IF ( ISBLANK ( [Open Pipeline This Quarter Last Week] ), "", "  ·  " & {arrow("_d")} & {M_("_d")} & " vs last wk" )""")
add(FOLDER, "Risk Expects Note", f"""
VAR _d = [Risk Model Expects] - [Risk Model Expects Last Week]
RETURN IF ( ISBLANK ( [Risk Model Expects Last Week] ), "First week of history", {arrow("_d")} & {M_("_d")} & " vs last wk" )""")
add(FOLDER, "Risk Late Low Note", f"""
VAR _n = [Risk Late Low Deals]
VAR _d = [Risk Late Low] - [Risk Late Low Last Week]
RETURN
    FORMAT ( _n, "#,0" ) & " deals"
        & IF ( ISBLANK ( [Risk Late Low Last Week] ), "", "  ·  " & IF ( _d < 0, "−", "+" ) & {M_("_d")} & " vs last wk" )""")
add(FOLDER, "Risk Slipped Note", """
VAR _n = [Risk Slipped Deals]
RETURN IF ( _n > 0, FORMAT ( _n, "#,0" ) & " deals lost 5+ pts of chance", "No deal lost 5+ pts this week" )""")
add(FOLDER, "Risk Flagged Note", f"""
VAR _d = [Risk Flagged Deals] - [Risk Flagged Deals Last Week]
RETURN "deals with a flag" & IF ( ISBLANK ( [Risk Flagged Deals Last Week] ), "", "  ·  " & {arrow("_d")} & FORMAT ( ABS ( _d ), "#,0" ) & " vs last wk" )""")
# colors: more risk is bad, more expected is good, small moves stay neutral
add(FOLDER, "Color Risk Expects", f"""
VAR _d = [Risk Model Expects] - [Risk Model Expects Last Week]
RETURN SWITCH ( TRUE (), ISBLANK ( [Risk Model Expects Last Week] ) || ABS ( _d ) < 5000, "{NEUTRAL_HEX}", _d < 0, "{BAD_HEX}", "{GOOD_HEX}" )""")
add(FOLDER, "Color Risk Late Low", f"""
VAR _d = [Risk Late Low] - [Risk Late Low Last Week]
RETURN SWITCH ( TRUE (), ISBLANK ( [Risk Late Low Last Week] ) || ABS ( _d ) < 5000, "{NEUTRAL_HEX}", _d > 0, "{BAD_HEX}", "{GOOD_HEX}" )""")
add(FOLDER, "Color Risk Slipped", f'IF ( [Risk Slipped Deals] > 0, "{BAD_HEX}", "{NEUTRAL_HEX}" )')
add(FOLDER, "Color Risk Flagged", f"""
VAR _d = [Risk Flagged Deals] - [Risk Flagged Deals Last Week]
RETURN SWITCH ( TRUE (), ISBLANK ( [Risk Flagged Deals Last Week] ) || _d = 0, "{NEUTRAL_HEX}", _d > 0, "{BAD_HEX}", "{GOOD_HEX}" )""")

# ---------------------------------------------------------------- deals to review (one row per deal in the table)
# A row shows only for late-stage, Low-band deals dated this quarter; every column is blank otherwise.
dated("Review Amount", f"SUM ( {DW}[amount] )", f",\n        {DW}[p_won_this_quarter] < {LOW_MAX},\n        {LATE_FILTER}", pre=LATE)
add(FOLDER, "Review Chance", f"""
VAR _week = [Selected Week]
RETURN IF ( NOT ISBLANK ( [Review Amount] ), CALCULATE ( MAX ( {DW}[p_won_this_quarter] ), {DW}[snapshot_week] = _week ) )""", "0%")
add(FOLDER, "Review Change", f"""
VAR _week = [Selected Week]
RETURN IF ( NOT ISBLANK ( [Review Amount] ), CALCULATE ( MAX ( {DW}[p_change_wow] ), {DW}[snapshot_week] = _week ) * 100 )""",
    '+0" pts";-0" pts";0')
add(FOLDER, "Review Slip", f"""
VAR _week = [Selected Week]
RETURN IF ( NOT ISBLANK ( [Review Amount] ), CALCULATE ( MAX ( {DW}[slip_risk] ), {DW}[snapshot_week] = _week ) )""", "0%")
add(FOLDER, "Review Reason", f"""
-- the strongest factor that LOWERS this deal's chance at the selected week
VAR _week = [Selected Week]
VAR _rank = CALCULATE ( MIN ( {DF}[rank] ), {DF}[snapshot_week] = _week, {DF}[direction] = "hurts" )
VAR _why = CALCULATE ( MAX ( {DF}[factor] ), {DF}[snapshot_week] = _week, {DF}[direction] = "hurts", {DF}[rank] = _rank )
RETURN IF ( NOT ISBLANK ( [Review Amount] ), COALESCE ( _why, "no single factor stands out" ) )""")
add(FOLDER, "Color Review Change", f"""
VAR _c = [Review Change]
RETURN SWITCH ( TRUE (), ISBLANK ( _c ) || ROUND ( _c, 0 ) = 0, "{NEUTRAL_HEX}", _c < 0, "{BAD_HEX}", "{GOOD_HEX}" )""")
add(FOLDER, "Color Review Chance", f"""
-- band colors: Low red, Fair orange-yellow, High green (cutoffs from ml/config.py BANDS)
VAR _p = [Review Chance]
RETURN IF ( _p < {LOW_MAX}, "{BAD_HEX}", IF ( _p < 0.745, "#E9A23B", "{GOOD_HEX}" ) )""")
add(FOLDER, "Color Review Reason", f'IF ( [Review Reason] = "no single factor stands out", "{NEUTRAL_HEX}", "#15233B" )')
add(FOLDER, "Review Chance Dots SVG", f"""
VAR _p = [Review Chance]
VAR _on = ROUND ( _p * 10, 0 )
VAR _col = "{BLUE}"  -- neutral: the band color is carried by the Win chance number next to it
VAR _dots =
    CONCATENATEX (
        GENERATESERIES ( 0, 9 ),
        "<circle cx='" & ( 6 + [Value] * 13 ) & "' cy='6' r='4.6' "
            & IF ( [Value] < _on, "fill='" & _col & "'", "fill='none' stroke='" & _col & "' stroke-width='1.4'" ) & "/>",
        "",
        [Value], ASC
    )
RETURN IF ( NOT ISBLANK ( _p ), "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 132 12'>" & _dots & "</svg>" )""",
    category="ImageUrl")

add(FOLDER, "Review Trend SVG", f"""
-- this deal's win chance over the last 6 weeks up to the selected week, within the selected quarter only
-- (before the quarter began, "chance to win this quarter" referred to a different quarter); never later weeks
VAR _week = [Selected Week]
VAR _qstart = CALCULATE ( MAX ( 'Dimension - Snapshot Week'[quarter_start] ), REMOVEFILTERS ( 'Dimension - Snapshot Week' ),
    'Dimension - Snapshot Week'[snapshot_week] = _week )
VAR _from = MAX ( _week - 35, _qstart )
VAR _pts =
    CALCULATETABLE (
        ADDCOLUMNS ( SUMMARIZE ( {DW}, {DW}[snapshot_week] ), "@p", CALCULATE ( MAX ( {DW}[p_won_this_quarter] ) ) ),
        REMOVEFILTERS ( {ST} ),  -- the deal may have been in an earlier stage in earlier weeks
        {DW}[snapshot_week] <= _week,
        {DW}[snapshot_week] >= _from
    )
VAR _lo0 = MINX ( _pts, [@p] )
VAR _hi0 = MAXX ( _pts, [@p] )
VAR _pad = MAX ( 0.05 - ( _hi0 - _lo0 ), 0 ) / 2
VAR _lo = _lo0 - _pad
VAR _hi = _hi0 + _pad
VAR _line =
    CONCATENATEX (
        _pts,
        FORMAT ( 6 + ( 94 * INT ( {DW}[snapshot_week] - ( _week - 35 ) ) / 35 ), "0.0" ) & ","
            & FORMAT ( 20 - 16 * DIVIDE ( [@p] - _lo, _hi - _lo ), "0.0" ),
        " ",
        {DW}[snapshot_week], ASC
    )
VAR _lastY = FORMAT ( 20 - 16 * DIVIDE ( MAXX ( FILTER ( _pts, {DW}[snapshot_week] = _week ), [@p] ) - _lo, _hi - _lo ), "0.0" )
RETURN
    IF (
        NOT ISBLANK ( [Review Amount] ),
        "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 110 24'>"
            & "<polyline points='" & _line & "' fill='none' stroke='{BLUE}' stroke-width='2' stroke-linejoin='round' stroke-linecap='round'/>"
            & "<circle cx='100' cy='" & _lastY & "' r='3.2' fill='{BLUE}'/></svg>"
    )""", category="ImageUrl")


# ---------------------------------------------------------------- right panel: dated vs expected by stage, CRM hygiene
add(FOLDER, "Stage Expect SVG", f"""
-- every open stage from 'Dimension - Stage' (no stage names written here), in stage order
VAR _week = [Selected Week]
VAR _team = [Selected Team]
VAR _rows =
    ADDCOLUMNS (
        FILTER ( ALL ( {ST}[stage], {ST}[stage_order], {ST}[is_closed] ), NOT {ST}[is_closed] ),
        "@dated", CALCULATE ( SUM ( {DW}[amount] ), {DW}[snapshot_week] = _week, {DW}[closes_this_quarter] = TRUE (), {TEAM_FILTER} ),
        "@exp", CALCULATE ( SUMX ( {DW}, {DW}[amount] * {DW}[p_won_this_quarter] ), {DW}[snapshot_week] = _week, {DW}[closes_this_quarter] = TRUE (), {TEAM_FILTER} )
    )
VAR _max = MAXX ( _rows, [@dated] )
VAR _n = COUNTROWS ( _rows )
VAR _track = 214
VAR _body =
    CONCATENATEX (
        _rows,
        VAR _o = {ST}[stage_order]
        VAR _i = COUNTROWS ( FILTER ( _rows, {ST}[stage_order] < _o ) )
        VAR _y = 4 + _i * 44
        VAR _wd = MAX ( _track * DIVIDE ( [@dated], _max ), 0 )
        VAR _we = MAX ( _track * DIVIDE ( [@exp], _max ), 0 )
        RETURN
            "<text x='0' y='" & ( _y + 18 ) & "' font-family='Segoe UI' font-size='14' fill='{INK}'>" & {ST}[stage] & "</text>"
                & "<rect x='110' y='" & _y & "' width='" & FORMAT ( _wd, "0.0" ) & "' height='26' rx='8' fill='rgb(227,236,248)'/>"
                & "<rect x='110' y='" & _y & "' width='" & FORMAT ( _we, "0.0" ) & "' height='26' rx='8' fill='{BLUE}'/>"
                & "<text x='474' y='" & ( _y + 18 ) & "' text-anchor='end' font-family='Segoe UI' font-size='13' fill='{MUTED}'>"
                & "<tspan font-weight='600' fill='{INK}'>" & FORMAT ( [@exp] / 1000000, "$#,0.00" ) & "M</tspan> of "
                & FORMAT ( [@dated] / 1000000, "$#,0.00" ) & "M</text>",
        "",
        {ST}[stage_order], ASC
    )
VAR _ly = 4 + _n * 44 + 8
RETURN
    IF (
        _max > 0,
        "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 474 " & ( _ly + 20 ) & "'>" & _body
            & "<rect x='0' y='" & _ly & "' width='12' height='12' rx='3' fill='{BLUE}'/>"
            & "<text x='19' y='" & ( _ly + 11 ) & "' font-family='Segoe UI' font-size='12.5' fill='{MUTED}'>Model expects</text>"
            & "<rect x='130' y='" & _ly & "' width='12' height='12' rx='3' fill='rgb(227,236,248)'/>"
            & "<text x='149' y='" & ( _ly + 11 ) & "' font-family='Segoe UI' font-size='12.5' fill='{MUTED}'>Dated this quarter</text></svg>"
    )""", category="ImageUrl")

flag_rows = ", ".join(
    f'( "{label}", CALCULATE ( COUNTROWS ( {DW} ), {DW}[{col}] = TRUE (), {base} ), {i} )'
    for i, (label, col) in enumerate((("No activity 14+ days", "flag_no_recent_activity"), ("Close date passed", "flag_close_date_passed"),
                                      ("Pushed 2+ times", "flag_pushed_2plus"), ("Stuck in stage", "flag_stuck_in_stage"),
                                      ("No next step", "flag_no_next_step")))
    for base in [f"{DW}[snapshot_week] = _week, {DW}[closes_this_quarter] = TRUE (), {TEAM_FILTER}"]
)
add(FOLDER, "Hygiene Bars SVG", f"""
-- one bar per hygiene flag, longest first
VAR _week = [Selected Week]
VAR _team = [Selected Team]
VAR _rows = {{ {flag_rows} }}
VAR _max = MAXX ( _rows, [Value2] )
VAR _body =
    CONCATENATEX (
        _rows,
        VAR _v = [Value2] + 0
        VAR _k = [Value3]
        VAR _i = COUNTROWS ( FILTER ( _rows, [Value2] + 0 > _v || ( [Value2] + 0 = _v && [Value3] < _k ) ) )
        VAR _y = 6 + _i * 34
        RETURN
            "<text x='0' y='" & ( _y + 9 ) & "' font-family='Segoe UI' font-size='14' fill='{INK}'>" & [Value1] & "</text>"
                & "<rect x='176' y='" & ( _y ) & "' width='254' height='10' rx='5' fill='rgb(227,236,248)'/>"
                & "<rect x='176' y='" & ( _y ) & "' width='" & FORMAT ( 254 * DIVIDE ( _v, _max ), "0.0" ) & "' height='10' rx='5' fill='{BLUE}'/>"
                & "<text x='474' y='" & ( _y + 10 ) & "' text-anchor='end' font-family='Segoe UI' font-size='14' font-weight='600' fill='{INK}'>"
                & FORMAT ( _v, "#,0" ) & "</text>",
        "",
        [Value2], DESC
    )
RETURN "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 474 176'>" & _body & "</svg>\"""",
    category="ImageUrl")
