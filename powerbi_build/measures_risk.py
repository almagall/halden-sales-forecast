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
VAR _share = FORMAT ( DIVIDE ( [Risk Model Expects], [Open Pipeline This Quarter] ), "0%" ) & " of scheduled"
RETURN _share & IF ( ISBLANK ( [Risk Model Expects Last Week] ), "", "  ·  " & {arrow("_d")} & {M_("_d")} & " vs last wk" )""")
add(FOLDER, "Risk Late Low Note", f"""
VAR _n = [Risk Late Low Deals]
VAR _d = [Risk Late Low] - [Risk Late Low Last Week]
RETURN
    FORMAT ( _n, "#,0" ) & " deals"
        & IF ( ISBLANK ( [Risk Late Low Last Week] ), "", "  ·  " & IF ( _d < 0, "−", "+" ) & {M_("_d")} & " vs last wk" )""")
add(FOLDER, "Risk Slipped Note", """
VAR _n = [Risk Slipped Deals]
RETURN IF ( _n > 0, FORMAT ( _n, "#,0" ) & " deals fell 5+ pts this week", "No deal fell 5+ pts this week" )""")
add(FOLDER, "Risk Flagged Note", f"""
VAR _d = [Risk Flagged Deals] - [Risk Flagged Deals Last Week]
RETURN FORMAT ( DIVIDE ( [Risk Flagged Deals], [Risk Dated Deals] ), "0%" ) & " of scheduled deals" & IF ( ISBLANK ( [Risk Flagged Deals Last Week] ), "", "  ·  " & {arrow("_d")} & FORMAT ( ABS ( _d ), "#,0" ) & " vs last wk" )""")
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

add(FOLDER, "Review Trend Point", f"""
-- one point of the native sparkline (axis = 'Fact - Deal Week'[snapshot_week]): this deal's win chance in that week,
-- only for the last 6 weeks up to the selected week and within the selected quarter (before the quarter began,
-- "chance to win this quarter" referred to a different quarter); later weeks stay blank, so no hindsight
VAR _week = [Selected Week]
VAR _qstart = CALCULATE ( MAX ( 'Dimension - Snapshot Week'[quarter_start] ), REMOVEFILTERS ( 'Dimension - Snapshot Week' ),
    'Dimension - Snapshot Week'[snapshot_week] = _week )
VAR _from = MAX ( _week - 35, _qstart )
VAR _w = CALCULATE ( MAX ( {DW}[snapshot_week] ), REMOVEFILTERS ( {ST} ) )  -- the deal may have been in an earlier stage then
-- only for deals on the review list (Review Amount pins the selected week and the row's stage); without this gate every
-- deal x stage pairing with any history would add an empty row to the table
VAR _listed = NOT ISBLANK ( [Review Amount] )
RETURN IF ( _listed && _w >= _from && _w <= _week, CALCULATE ( MAX ( {DW}[p_won_this_quarter] ), REMOVEFILTERS ( {ST} ) ) )""", "0%")


# ---------------------------------------------------------------- right panel: dated vs expected by stage, CRM hygiene
add(FOLDER, "Risk Not Expected", """
-- the part of the dated amount the model does not expect to close; stacked after Model expects, the bar's length is the dated total
VAR _rest = [Open Pipeline This Quarter] - [Risk Model Expects]
RETURN IF ( NOT ISBLANK ( [Open Pipeline This Quarter] ), MAX ( _rest, 0 ) )""", MONEY_M)

FLAG_ORDER = ( "flag_no_recent_activity", "flag_close_date_passed", "flag_pushed_2plus", "flag_stuck_in_stage", "flag_no_next_step" )  # = flag_order 1..5
dated("Risk Flag Count", f"COUNTROWS ( {DW} )",
      f",\n        FILTER ( {DW}, SWITCH ( _flag, " + ", ".join(f"{i}, {DW}[{c}]" for i, c in enumerate(FLAG_ORDER, 1)) + ", FALSE () ) )",
      fmt="#,0", pre="VAR _flag = SELECTEDVALUE ( 'Dimension - Hygiene Flag'[flag_order] )  -- one bar per flag")
