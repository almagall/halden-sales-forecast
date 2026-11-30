"""Theme, page backgrounds and page/visual definitions (PBIR) for the Halden report.

Layout follows docs/design/sky-*.png on a 1920x1080 canvas. Each page's frame, panels and static
labels are a background image; every number, chart and selection is a native visual on top.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

VC_SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.4.0/schema.json"
PAGE_SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.1.0/schema.json"

INK, MUTED, BLUE, SKY, CORAL, TEAL = "#15233B", "#6B7A92", "#2F7FEA", "#38BDF8", "#E8607A", "#1FB394"

THEME = {
    "name": "Halden Sky",
    "dataColors": [BLUE, SKY, "#9AA9C0", "#B9C6D8", "#B9C6D8", CORAL, TEAL, "#E9A23B", "#7C8BA1", "#15233B"],
    "foreground": INK,
    "foregroundNeutralSecondary": MUTED,
    "foregroundNeutralTertiary": "#9AA9C0",
    "background": "#FFFFFF",
    "backgroundLight": "#F3F7FC",
    "backgroundNeutral": "#E2E9F3",
    "tableAccent": BLUE,
    "good": TEAL,
    "neutral": "#E9A23B",
    "bad": CORAL,
    "maximum": BLUE,
    "center": SKY,
    "minimum": "#E2E9F3",
    "textClasses": {
        "callout": {"fontSize": 28, "fontFace": "Segoe UI Semibold", "color": INK},
        "title": {"fontSize": 12, "fontFace": "Segoe UI Semibold", "color": INK},
        "header": {"fontSize": 11, "fontFace": "Segoe UI Semibold", "color": INK},
        "label": {"fontSize": 10, "fontFace": "Segoe UI", "color": MUTED},
    },
    "visualStyles": {
        "*": {
            "*": {
                # panels are drawn in the page background, so visuals sit transparent on top
                "background": [{"show": False}],
                "border": [{"show": False}],
                "dropShadow": [{"show": False}],
                "visualHeader": [{"show": False}],
                "title": [{"show": False}],
            }
        },
        "page": {"*": {"background": [{"transparency": 0}], "outspace": [{"color": {"solid": {"color": "#C9D9EE"}}}]}},
        "card": {"*": {"categoryLabels": [{"show": False}], "labels": [{"color": {"solid": {"color": INK}}, "fontSize": 28}]}},
        "lineChart": {
            "*": {
                "legend": [{"show": True, "position": "TopRight", "labelColor": {"solid": {"color": MUTED}}, "fontSize": 10}],
                "valueAxis": [{"gridlineStyle": "dotted", "gridlineColor": {"solid": {"color": "#E2E9F3"}}, "labelColor": {"solid": {"color": MUTED}}}],
                "categoryAxis": [{"labelColor": {"solid": {"color": MUTED}}, "gridlineShow": False}],
            }
        },
        "tableEx": {"*": {"grid": [{"gridHorizontal": False, "gridVertical": False, "rowPadding": 6}],
                          "columnHeaders": [{"fontColor": {"solid": {"color": MUTED}}, "backColor": {"solid": {"color": "#FFFFFF"}}}],
                          "values": [{"fontColorPrimary": {"solid": {"color": INK}}, "backColorPrimary": {"solid": {"color": "#FFFFFF"}},
                                      "backColorSecondary": {"solid": {"color": "#FFFFFF"}}}]}},
    },
}


# ------------------------------------------------------------------ expression helpers
def lit(v):
    if isinstance(v, bool):
        s = "true" if v else "false"
    elif isinstance(v, (int, float)):
        s = f"{v}D"
    else:
        s = "'" + str(v).replace("'", "''") + "'"
    return {"expr": {"Literal": {"Value": s}}}


def lint(v):
    return {"expr": {"Literal": {"Value": f"{int(v)}L"}}}


def color(hex_):
    return {"solid": {"color": lit(hex_)}}


def measure_ref(name, table="_Measures"):
    return {"Measure": {"Expression": {"SourceRef": {"Entity": table}}, "Property": name}}


def column_ref(table, name):
    return {"Column": {"Expression": {"SourceRef": {"Entity": table}}, "Property": name}}


def proj(field, table, name, display=None):
    p = {"field": field, "queryRef": f"{table}.{name}", "nativeQueryRef": display or name}
    if display:
        p["displayName"] = display
    return p


def m(name, display=None):
    return proj(measure_ref(name), "_Measures", name, display)


def c(table, name, display=None):
    p = proj(column_ref(table, name), table, name, display)
    p["active"] = True
    return p


def hidden_container(extra=None):
    o = {k: [{"properties": {"show": lit(False)}}] for k in ("title", "subTitle", "background", "border", "dropShadow", "visualHeader")}
    o.update(extra or {})
    return o


HEADER_ICONS_OFF = ("showVisualInformationButton", "showVisualWarningButton", "showVisualErrorButton", "showDrillRoleSelector",
                    "showDrillUpButton", "showDrillToggleButton", "showDrillDownLevelButton", "showDrillDownExpandButton",
                    "showPinButton", "showFocusModeButton", "showFilterRestatementButton", "showOptionsMenu",
                    "showSmartNarrativeButton", "showCopyVisualImageButton", "showSeeDataLayoutToggleButton",
                    "showPersonalizeVisualButton")


def info_tip(v, text):
    """Native ⓘ in the visual header: hover it to read a one-sentence definition. Every other header icon stays off."""
    o = v["visual"]["visualContainerObjects"]
    props = {"show": lit(True), "showTooltipButton": lit(True), "transparency": lit(100)}
    props.update({k: lit(False) for k in HEADER_ICONS_OFF})
    o["visualHeader"] = [{"properties": props}]
    # light popup with dark text (the default is a dark gray box, which made the dark text hard to read)
    o["visualHeaderTooltip"] = [{"properties": {"type": lit("Default"), "text": lit(text), "fontSize": lit(10),
                                                "fontFamily": lit("Segoe UI"), "titleFontColor": color(INK),
                                                "background": color("#FFFFFF"), "transparency": lit(0)}}]
    return v


def titled(v, title, sub=None, sub_measure=None, align="left", size=18, upper_kpi=False):
    """Put the title (and optional subtitle) on the visual itself, not the page background."""
    o = v["visual"]["visualContainerObjects"]
    if upper_kpi:  # KPI card label: small, muted, centered caps
        o["title"] = [{"properties": {"show": lit(True), "text": lit(title.upper()), "fontColor": color(MUTED), "fontSize": lit(9),
                                      "fontFamily": lit("Segoe UI Semibold"), "alignment": lit("center")}}]
        return v
    o["title"] = [{"properties": {"show": lit(True), "text": lit(title), "fontColor": color(INK), "fontSize": lit(size),
                                  "fontFamily": lit("Segoe UI Semibold"), "alignment": lit(align)}}]
    if sub or sub_measure:
        text = {"expr": measure_ref(sub_measure)} if sub_measure else lit(sub)
        o["subTitle"] = [{"properties": {"show": lit(True), "text": text, "fontColor": color(MUTED), "fontSize": lit(12),
                                         "fontFamily": lit("Segoe UI"), "alignment": lit(align)}}]
    return v


def vid(page, key):
    return hashlib.md5(f"{page}/{key}".encode()).hexdigest()[:20]


def visual(page, key, vtype, x, y, w, h, query=None, objects=None, container=None, z=1000):
    v = {"visualType": vtype, "drillFilterOtherVisuals": True}
    if query:
        v["query"] = {"queryState": query}
    if objects:
        v["objects"] = objects
    v["visualContainerObjects"] = hidden_container(container)
    return {
        "$schema": VC_SCHEMA,
        "name": vid(page, key),
        "position": {"x": x, "y": y, "z": z, "width": w, "height": h, "tabOrder": z},
        "visual": v,
    }


def card(page, key, x, y, w, h, measure, size=28, color_measure=None, bold=True, font="Segoe UI Semibold", millions=False,
         units=None):
    labels = {"fontSize": lit(size), "fontFamily": lit(font)}
    if millions or units:
        labels["labelDisplayUnits"] = lit(units or 1000000)
        labels["labelPrecision"] = lint(2 if (units or 1000000) == 1000000 else 1)
    if color_measure:
        labels["color"] = {"solid": {"color": {"expr": measure_ref(color_measure)}}}
    else:
        labels["color"] = color(INK if bold else MUTED)
    # word wrap on: the card then lays the value out with full line height, so descenders (the y in "days") aren't clipped
    objects = {"labels": [{"properties": labels}], "categoryLabels": [{"properties": {"show": lit(False)}}],
               "wordWrap": [{"properties": {"show": lit(True)}}]}
    return visual(page, key, "card", x, y, w, h, {"Values": {"projections": [m(measure)]}}, objects)


def image(page, key, x, y, w, h, measure):
    objects = {"image": [{"properties": {"sourceType": lit("imageData"), "sourceField": {"expr": measure_ref(measure)},
                                         "transparency": lit(0)}}]}
    return visual(page, key, "image", x, y, w, h, None, objects)


def slicer(page, key, x, y, w, h, table, col, mode="Dropdown", single=True, descending=False):
    objects = {
        "data": [{"properties": {"mode": lit(mode)}}],
        "selection": [{"properties": {"singleSelect": lit(single)}}],
        "header": [{"properties": {"show": lit(False)}}],
        # outlineStyle 0 = no outline (drops the dropdown's bottom accent line); white color as a fallback
        "items": [{"properties": {"textSize": lit(11), "fontColor": color(INK), "outlineStyle": lit(0),
                                  "outlineColor": color("#FFFFFF")}}],
    }
    if single:
        # always holds one value; with descending sort the default is the latest week
        objects["selection"][0]["properties"]["strictSingleSelect"] = lit(True)
    v = visual(page, key, "slicer", x, y, w, h, {"Values": {"projections": [c(table, col)]}}, objects, z=3000)
    if descending:
        v["visual"]["query"]["sortDefinition"] = {"sort": [{"field": column_ref(table, col), "direction": "Descending"}]}
    return v


def button_slicer(page, key, x, y, w, h, table, col):
    """Native button slicer (advancedSlicerVisual): pill buttons, one always selected."""
    st = lambda sid, props: {"properties": props, "selector": {"id": sid}}
    font = lambda c_: {"fontColor": color(c_), "fontSize": lit(11), "fontFamily": lit("Segoe UI"), "horizontalAlignment": lit("center")}
    objects = {
        "selection": [{"properties": {"singleSelect": lit(True), "strictSingleSelect": lit(True)}}],
        "layout": [{"properties": {"maxTiles": lit(3), "cellPadding": lit(12)}}],
        "padding": [{"properties": {"left": lit(4), "top": lit(4), "bottom": lit(4), "right": lit(4)}},
                    st("default", {"paddingSelection": lit("Custom"), "topMargin": lit(0), "bottomMargin": lit(0),
                                   "leftMargin": lit(8), "rightMargin": lit(8)})],
        "shapeCustomRectangle": [st("default", {"tileShape": lit("rectangleRoundedByPixel"), "rectangleRoundedCurve": lit(22)})],
        "fillCustom": [st("default", {"show": lit(True), "fillColor": color("#FFFFFF"), "transparency": lit(0)}),
                       st("interaction:hover", {"show": lit(True), "fillColor": color("#EAF2FD"), "transparency": lit(0)}),
                       st("selection:selected", {"show": lit(True), "fillColor": color(BLUE), "transparency": lit(0)})],
        "outline": [st("default", {"show": lit(False)}), st("selection:selected", {"show": lit(False)})],
        "value": [st("default", font(INK)), st("selection:selected", font("#FFFFFF"))],
        "label": [st("default", {"show": lit(False)})],
        "selectionIcon": [st("default", {"show": lit(False)})],
    }
    v = visual(page, key, "advancedSlicerVisual", x, y, w, h, {"Values": {"projections": [c(table, col)]}}, objects, z=3000)
    return v


def synced(v, group):
    """Same selection on every page (week, team)."""
    v["visual"]["syncGroup"] = {"groupName": group, "fieldChanges": True, "filterChanges": True}
    return v


def header(page):
    """Pill row shared by every page: as-of week, quarter, team buttons."""
    return [
        synced(slicer(page, "week", 790, 86, 152, 44, "Dimension - Snapshot Week", "week_label", descending=True), "AsOfWeek"),
        synced(button_slicer(page, "team", 1098, 82, 372, 52, "Dimension - Team Filter", "team_option"), "Team"),
        card(page, "quarter", 966, 84, 112, 48, "Selected Quarter", 12, bold=True, font="Segoe UI Semibold"),
    ]


def kpi_cells(page, cells, money, thousands=(), images=None, labels=None, tips=None):
    """Five KPI values + notes; cells = [(value measure, note measure, note color measure or None)].
    images = {value measure: SVG measure} draws that value as an image (same look) where the card would clip it."""
    vs = []
    images = images or {}
    step = 1748 / len(cells)  # the strip is 1748 px wide; cells share it evenly
    for i, (value, note, col) in enumerate(cells):
        x = 86 + i * step
        w = int(step - 40)
        if value in images:
            vs.append(image(page, f"kpi{i}", x + 20, 207, 309, 70, images[value]))
        elif labels:  # label is the card's own title
            kv = titled(card(page, f"kpi{i}", x + 20, 180, w, 98, value, 28, millions=value in money,
                             units=1000 if value in thousands else None), labels[i], upper_kpi=True)
            vs.append(info_tip(kv, tips[i]) if tips else kv)
        else:
            vs.append(card(page, f"kpi{i}", x + 20, 207, 309, 70, value, 28, millions=value in money,
                           units=1000 if value in thousands else None))
        vs.append(card(page, f"kpi{i}note", x + 20, 276, w, 48, note, 11, color_measure=col, bold=False, font="Segoe UI"))
    return vs


# ------------------------------------------------------------------ pages
def forecast_page(page):
    """Forecast: will we hit the quarter? Coordinates match the background drawn by backgrounds.py."""
    vs = header(page)
    # KPI strip: 4 cells, 437 px each, starting at x=86 (quota's note carries what's left to close)
    cells = [
        ("Quarter Quota", "Quota Note", None),
        ("Won to Date", "Won vs Pace Text", "Color Won vs Pace"),
        ("Forecast P50", "Forecast vs Quota Text", "Color Forecast vs Quota"),
        ("Forecast Range Text", "Range Change Text", "Color Range Change"),
    ]
    vs += kpi_cells(page, cells, {"Quarter Quota", "Won to Date", "Forecast P50"},
                    labels=["Quota", "Won to date", "Forecast P50", "Range P10–P90"],
                    tips=["This quarter's sales target for the selected team. The note shows how much is still left to close.",
                          "Deals won so far this quarter, as of the selected week. Pace compares it with the share usually "
                          "closed by this week (median of past quarters).",
                          "The model's middle estimate of the quarter's final total: as likely to land above it as below it.",
                          "The model's realistic spread for the final total: 80% of simulated outcomes fall in this range."])
    # forecast by week: model P50 with a shaded P10-P90 band (error band), CRM dashed, rep commit dotted,
    # quota as a labelled reference line, an "as of" marker, and the full quarter on the axis (future weeks empty)
    series = [("Trend Model P50", "Model P50", BLUE, "solid", 3), ("Trend CRM Stage-Weighted", "CRM stage-weighted", "#7C8BA1", "dashed", 2),
              ("Trend Rep Commit", "Rep commit", SKY, "dotted", 3)]
    query = {
        "Category": {"projections": [c("Fact - Forecast", "week_of_quarter", "Week")]},
        "Y": {"projections": [m(t, n) for t, n, *_ in series]},
    }
    sel = lambda t: {"metadata": f"_Measures.{t}"}
    mexpr = lambda name: {"expr": measure_ref(name)}
    p50 = "Trend Model P50"
    band_range = {"errorRange": {"kind": "ErrorRange", "explicit": {
        "isRelative": lit(False), "upperBound": mexpr("Trend P90"), "lowerBound": mexpr("Trend P10")}}}
    trend_obj = {
        "legend": [{"properties": {"show": lit(True), "position": lit("Top"), "showTitle": lit(False),
                                   "labelColor": color(MUTED), "fontSize": lit(10)}}],
        "valueAxis": [{"properties": {"labelDisplayUnits": lit(1000000), "labelPrecision": lint(0), "showAxisTitle": lit(False),
                                      "start": mexpr("Trend Axis Min"), "end": mexpr("Trend Axis Max"),
                                      "gridlineStyle": lit("dotted"), "gridlineColor": color("#E2E9F3")}}],
        "categoryAxis": [{"properties": {"axisType": lit("Scalar"), "start": lit(1), "end": mexpr("Weeks in Quarter"),
                                         "showAxisTitle": lit(False), "gridlineShow": lit(False), "labelColor": color(MUTED)}}],
        "dataPoint": [{"properties": {"fill": color(c_)}, "selector": sel(t)} for t, _, c_, _, _ in series],
        "lineStyles": [{"properties": {"showMarker": lit(False)}}]
                      + [{"properties": {"lineStyle": lit(ls), "strokeWidth": lit(w)}, "selector": sel(t)} for t, _, _, ls, w in series]
                      + [{"properties": {"showMarker": lit(True), "markerShape": lit("circle"), "markerSize": lit(5),
                                         "markerColor": color(BLUE)}, "selector": sel(p50)}],
        # only the model P50 line is labelled, sparsely (label density needs the continuous axis set above)
        "labels": [{"properties": {"show": lit(True), "labelDensity": lit("3")}}]
                  + [{"properties": {"showSeries": lit(False)}, "selector": sel(t)} for t, *_ in series if t != p50]
                  + [{"properties": {"color": color(INK), "fontSize": lit(10), "fontFamily": lit("Segoe UI Semibold"),
                                     "labelDisplayUnits": lit(1000000), "labelPrecision": lint(2), "labelPosition": lit("Above")},
                      "selector": sel(p50)}],
        "error": [
            {"properties": {"enabled": lit(True), "shadeShow": lit(True), "shadeMatchSeriesColor": lit(False),
                            "shadeColor": color(BLUE), "shadeTransparency": lit(86), "barShow": lit(False),
                            "markerShape": lit("none"), "tooltipShow": lit(True)}, "selector": sel(p50)},
            {"properties": band_range, "selector": {"data": [{"dataViewWildcard": {"matchingOption": 0}}],
                                                    "metadata": f"_Measures.{p50}", "highlightMatching": 1}},
        ],
        "y1AxisReferenceLine": [{"properties": {
            "show": lit(True), "displayName": lit("Quota"), "value": mexpr("Quarter Quota"), "lineColor": color(CORAL),
            "style": lit("dashed"), "transparency": lit(0), "position": lit("back"), "dataLabelShow": lit(True),
            "dataLabelText": lit("ValueAndName"), "dataLabelColor": color(CORAL), "dataLabelHorizontalPosition": lit("right"),
            "dataLabelVerticalPosition": lit("above"), "dataLabelDisplayUnits": lit(1000000)}, "selector": {"id": "1"}}],
        "xAxisReferenceLine": [{"properties": {
            "show": lit(True), "displayName": lit("As of"), "value": mexpr("Selected Week of Quarter"), "lineColor": color("#9AA9C0"),
            "style": lit("solid"), "transparency": lit(40), "position": lit("back"), "dataLabelShow": lit(True),
            "dataLabelText": lit("Name"), "dataLabelColor": color(MUTED), "dataLabelHorizontalPosition": lit("right"),
            "dataLabelVerticalPosition": lit("above")}, "selector": {"id": "1"}}],
    }
    vs.append(titled(visual(page, "trend", "lineChart", 110, 374, 1126, 610, query, trend_obj), "Forecast by week",
                     "How each method’s call has moved this quarter · shaded band = P10–P90 range"))
    # quarter outlook panel (all native): model note, gauge, team bars, forecast mix
    gauge_q = {"Y": {"projections": [m("Chance to Hit Quota", "Chance to hit quota")]},
               "MinValue": {"projections": [m("Gauge Min", "Min")]}, "MaxValue": {"projections": [m("Gauge Max", "Max")]}}
    gauge_obj = {
        "dataPoint": [{"properties": {"fill": color(BLUE)}}],
        "labels": [{"properties": {"show": lit(False)}}],          # hide the 0% / 100% end labels
        "calloutValue": [{"properties": {"show": lit(True), "color": color(INK), "fontSize": lit(34),
                                         "fontFamily": lit("Segoe UI Light")}}],
        "targetLabel": [{"properties": {"show": lit(False)}}],
    }
    vs.append(titled(visual(page, "gauge", "gauge", 1310, 374, 500, 214, gauge_q, gauge_obj), "Chance to hit quota",
                     sub_measure="Outlook Note Text"))
    each = {"data": [{"dataViewWildcard": {"matchingOption": 1}}]}
    team_q = {"Category": {"projections": [c("Fact - Forecast", "team", "Team")]},
              "Y": {"projections": [m("Team % of Quota", "Forecast % of quota")]}}
    team_obj = {
        "legend": [{"properties": {"show": lit(False)}}],
        "valueAxis": [{"properties": {"show": lit(False), "gridlineShow": lit(False), "start": lit(0)}}],
        "categoryAxis": [{"properties": {"showAxisTitle": lit(False), "labelColor": color(INK), "fontSize": lit(11),
                                         "innerPadding": lit(22)}}],
        "dataPoint": [{"properties": {"fill": {"solid": {"color": {"expr": measure_ref("Color Team Bar")}}}}, "selector": each}],
        "labels": [{"properties": {"show": lit(True), "color": color(INK), "fontSize": lit(11), "labelPosition": lit("OutsideEnd")}}],
    }
    team_obj["valueAxis"][0]["properties"]["end"] = lit(1.25)  # room for the % label past the bar
    tv = titled(visual(page, "teams", "clusteredBarChart", 1310, 594, 500, 176, team_q, team_obj), "Forecast vs quota by team")
    tv["visual"]["query"]["sortDefinition"] = {"sort": [{"field": column_ref("Fact - Forecast", "team"), "direction": "Ascending"}]}
    # the "All" row carries no bar; keep it out so only East/West take up the axis
    tv["filterConfig"] = {"filters": [{"name": vid(page, "teams-not-all"), "field": {"Column": {"Expression": {"SourceRef": {"Entity": "Fact - Forecast"}}, "Property": "team"}},
        "type": "Categorical", "howCreated": "User", "filter": {"Version": 2, "From": [{"Name": "f", "Entity": "Fact - Forecast", "Type": 0}],
        "Where": [{"Condition": {"Not": {"Expression": {"In": {"Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "f"}}, "Property": "team"}}],
                                                               "Values": [[{"Literal": {"Value": "'All'"}}]]}}}}}]}}]}
    vs.append(tv)
    # forecast mix: one labelled bar per part (won / open deals / new deals) so no hover is needed
    mix_q = {"Category": {"projections": [c("Dimension - Forecast Part", "part", "Part")]},
             "Y": {"projections": [m("Forecast Part Value", "Amount")]}}
    mix_obj = {
        "legend": [{"properties": {"show": lit(False)}}],
        "valueAxis": [{"properties": {"show": lit(False), "gridlineShow": lit(False), "start": lit(0)}}],
        "categoryAxis": [{"properties": {"showAxisTitle": lit(False), "labelColor": color(INK), "fontSize": lit(11), "innerPadding": lit(30)}}],
        "dataPoint": [{"properties": {"fill": {"solid": {"color": {"expr": measure_ref("Color Forecast Part")}}}}, "selector": each}],
        "labels": [{"properties": {"show": lit(True), "color": color(INK), "fontSize": lit(11), "labelPosition": lit("OutsideEnd"),
                                   "labelDisplayUnits": lit(1000000), "labelPrecision": lint(2)}}],
    }
    mv = titled(visual(page, "composition", "clusteredBarChart", 1310, 772, 500, 214, mix_q, mix_obj), "Forecast mix",
                "Parts of the expected quarter total")
    mv["visual"]["query"]["sortDefinition"] = {"sort": [{"field": column_ref("Dimension - Forecast Part", "part"), "direction": "Ascending"}]}
    vs.append(mv)
    return vs


def sparkline(measure, table, column, display):
    """Native table sparkline: the measure plotted over a column (the trend inside a table cell)."""
    ref = f"SparklineData({'_Measures'}.{measure}_[{table}.{column}])"
    return {"field": {"SparklineData": {"Measure": measure_ref(measure), "Groupings": [column_ref(table, column)]}},
            "queryRef": ref, "nativeQueryRef": display, "displayName": display}


def deals_table(page, key, x, y, w, h):
    """Native table (so it can drill through to Deal detail later): one row per deal to review."""
    cols = [  # (projection, header, width)
        # deal_label is unique per deal (a repeated deal name gets its record ID), so each row is one deal
        (c("Dimension - Deal", "deal_label", "Deal"), 262),
        (c("Dimension - Rep", "rep_name", "Owner"), 116),
        (c("Dimension - Stage", "stage", "Stage"), 100),
        (m("Review Amount", "Amount"), 86),
        (sparkline("Review Trend Point", "Fact - Deal Week", "snapshot_week", "Win chance (6 wks)"), 118),
        (m("Review Chance", "Win chance"), 84),
        (m("Review Change", "Δ wk"), 64),
        (m("Review Slip", "Slip risk"), 64),
        (m("Review Reason", "Top reason it's low"), 180),
    ]
    projections = []
    for p, _ in cols:
        p = dict(p)
        p.pop("active", None)  # 'active' is for chart axes; tables don't use it
        projections.append(p)
    qref = lambda i: projections[i]["queryRef"]
    each = lambda q: {"data": [{"dataViewWildcard": {"matchingOption": 1}}], "metadata": q}
    objects = {
        "grid": [{"properties": {"gridHorizontal": lit(True), "gridHorizontalColor": color("#E2E9F3"), "gridVertical": lit(False),
                                 "rowPadding": lit(9), "outlineStyle": lit(0)}}],
        "columnHeaders": [{"properties": {"fontColor": color(MUTED), "backColor": color("#FFFFFF"), "fontSize": lit(9),
                                          "fontFamily": lit("Segoe UI Semibold"), "wordWrap": lit(False)}}],
        "values": [{"properties": {"fontColor": color(INK), "backColorPrimary": color("#FFFFFF"), "backColorSecondary": color("#FFFFFF"),
                                   "fontSize": lit(10.5), "fontFamily": lit("Segoe UI"), "wordWrap": lit(True)}},
                   {"properties": {"fontFamily": lit("Segoe UI Semibold")}, "selector": {"metadata": qref(0)}},
                   {"properties": {"fontFamily": lit("Segoe UI Semibold")}, "selector": {"metadata": qref(5)}},
                   {"properties": {"fontColor": {"solid": {"color": {"expr": measure_ref("Color Review Chance")}}}}, "selector": each(qref(5))},
                   {"properties": {"fontColor": {"solid": {"color": {"expr": measure_ref("Color Review Change")}}}}, "selector": each(qref(6))},
                   {"properties": {"fontColor": {"solid": {"color": {"expr": measure_ref("Color Review Reason")}}}}, "selector": each(qref(8))}],
        "columnFormatting": [{"properties": {"labelDisplayUnits": lit(1000), "labelPrecision": lint(0)}, "selector": {"metadata": qref(3)}}],
        "columnWidth": [{"properties": {"value": lit(wd)}, "selector": {"metadata": qref(i)}} for i, (_, wd) in enumerate(cols)],
        # report convention: every column after the first is centered, header and values
        "columnFormatting": [{"properties": {"alignment": lit("Center"), "styleHeader": lit(True), "styleValues": lit(True)},
                              "selector": {"metadata": qref(i)}} for i in range(1, len(cols))],
        "total": [{"properties": {"totals": lit(False)}}],
    }
    v = visual(page, key, "tableEx", x, y, w, h, {"Values": {"projections": projections}}, objects)
    v["visual"]["query"]["sortDefinition"] = {"sort": [{"field": measure_ref("Review Amount"), "direction": "Descending"}]}
    return v


def risk_page(page):
    """Deal risk: which deals need attention? Coordinates match risk_bg() in backgrounds.py."""
    vs = header(page)
    cells = [
        ("Open Pipeline This Quarter", "Risk Dated Note", None),
        ("Risk Model Expects", "Risk Expects Note", "Color Risk Expects"),
        ("Risk Late Low", "Risk Late Low Note", "Color Risk Late Low"),
        ("Risk Slipped", "Risk Slipped Note", "Color Risk Slipped"),
        ("Risk Flagged Deals", "Risk Flagged Note", "Color Risk Flagged"),
    ]
    vs += kpi_cells(page, cells, {"Open Pipeline This Quarter", "Risk Model Expects", "Risk Late Low", "Risk Slipped"},
                    labels=["Scheduled to close (reps)", "Expected to close (model)", "Late-stage deals at risk", "Win chance dropped",
                            "Deals with CRM issues"],
                    tips=["Open deals whose CRM close date falls in this quarter, as of the selected week: what reps say will close.",
                          "What the model expects those scheduled deals to bring in: each deal's amount × its chance of "
                          "closing this quarter, summed.",
                          "Proposal and Negotiation deals the model gives under a 36% chance of closing this quarter.",
                          "Scheduled deals whose chance of closing this quarter fell by 5 or more points since last week.",
                          "Scheduled deals with at least one problem: no activity in 14+ days, stuck in stage, no next step, "
                          "close date pushed 2+ times, or close date passed."])
    vs.append(info_tip(titled(deals_table(page, "deals", 110, 374, 1126, 610), "Deals to review",
                              "Proposal and Negotiation deals scheduled to close this quarter with under a 36% chance"),
                       "Win chance: the model's chance this deal closes this quarter (the line shows the last 6 weeks). "
                       "Δ wk: change since last week. Slip risk: if the deal is won, the chance it lands in a later quarter "
                       "instead of this one. Top reason: the input pulling the chance down the most."))
    # dated vs expected: one stacked bar per open stage; Model expects + Not expected = everything dated this quarter
    stage_q = {"Category": {"projections": [c("Dimension - Stage", "stage", "Stage")]},
               "Y": {"projections": [m("Risk Model Expects", "Model expects"), m("Risk Not Expected", "Not expected")]}}
    ser = lambda t: {"metadata": f"_Measures.{t}"}
    stage_obj = {
        "legend": [{"properties": {"show": lit(True), "position": lit("Top"), "showTitle": lit(False),
                                   "labelColor": color(MUTED), "fontSize": lit(10)}}],
        "valueAxis": [{"properties": {"show": lit(False), "gridlineShow": lit(False), "start": lit(0)}}],
        "categoryAxis": [{"properties": {"showAxisTitle": lit(False), "labelColor": color(INK), "fontSize": lit(11), "innerPadding": lit(30)}}],
        "dataPoint": [{"properties": {"fill": color(BLUE)}, "selector": ser("Risk Model Expects")},
                      {"properties": {"fill": color("#DCE6F4")}, "selector": ser("Risk Not Expected")}],
        "labels": [{"properties": {"show": lit(True), "color": color(INK), "fontSize": lit(10), "labelPosition": lit("InsideBase"),
                                   "labelDisplayUnits": lit(1000000), "labelPrecision": lint(2)}},
                   {"properties": {"showSeries": lit(False)}, "selector": ser("Risk Not Expected")}],
        # total label at the bar end = everything dated this quarter at that stage
        "totals": [{"properties": {"show": lit(True), "color": color(MUTED), "fontSize": lit(10),
                                   "labelDisplayUnits": lit(1000000), "labelPrecision": lint(2)}}],
    }
    sv = titled(visual(page, "stages", "barChart", 1310, 374, 500, 300, stage_q, stage_obj), "Scheduled vs expected",
                "This quarter, by stage")
    sv["visual"]["query"]["sortDefinition"] = {"sort": [{"field": column_ref("Dimension - Stage", "stage"), "direction": "Ascending"}]}
    vs.append(sv)
    # CRM hygiene: one bar per flag ('Dimension - Hygiene Flag'), most common first
    hyg_q = {"Category": {"projections": [c("Dimension - Hygiene Flag", "flag", "Flag")]},
             "Y": {"projections": [m("Risk Flag Count", "Deals")]}}
    hyg_obj = {
        "legend": [{"properties": {"show": lit(False)}}],
        "valueAxis": [{"properties": {"show": lit(False), "gridlineShow": lit(False), "start": lit(0)}}],
        "categoryAxis": [{"properties": {"showAxisTitle": lit(False), "labelColor": color(INK), "fontSize": lit(11), "innerPadding": lit(35)}}],
        "dataPoint": [{"properties": {"fill": color(BLUE)}}],
        "labels": [{"properties": {"show": lit(True), "color": color(INK), "fontSize": lit(11), "labelPosition": lit("OutsideEnd")}}],
    }
    hv = titled(visual(page, "hygiene", "clusteredBarChart", 1310, 690, 500, 294, hyg_q, hyg_obj), "CRM hygiene",
                "Deals scheduled to close this quarter with each flag")
    hv["visual"]["query"]["sortDefinition"] = {"sort": [{"field": measure_ref("Risk Flag Count"), "direction": "Descending"}]}
    vs.append(hv)
    return vs


BLUE_HEX = "#2F7FEA"


def data_bar(lo=None, hi=None):
    """Native data bar, as Power BI Desktop saves it: it lives in the column's columnFormatting entry (not under values),
    with theme color tokens. lo/hi fix the scale (e.g. 0-1 for a share); without them Power BI uses the column's range."""
    tok = lambda t: {"solid": {"color": {"expr": {"Literal": {"Value": f"'{t}'"}}}}}
    bar = {}
    if lo is not None:
        bar["minValue"] = {"expr": {"Literal": {"Value": f"{lo}D"}}}
        bar["maxValue"] = {"expr": {"Literal": {"Value": f"{hi}D"}}}
    bar.update({"positiveColor": tok("maxColor"), "negativeColor": tok("minColor"), "axisColor": tok("foreground"),
                "reverseDirection": lit(False), "hideText": lit(False), "totalMatchingOption": {"expr": {"Literal": {"Value": "1L"}}}})
    return {"dataBars": bar}


def conv_table(page, key, x, y, w, h, cols, colors=None, bars=None, sort=None, size=11, pad=5, center=()):
    """Native table for the Conversion page: cols = [(projection, width)], colors = {column index: font color measure},
    bars = {column index: (min, max) or None} for data bars, sort = (measure, direction).
    Every column after the first is centered (report convention); `center` is kept for callers that pass it."""
    projections = []
    for p, _ in cols:
        p = dict(p)
        p.pop("active", None)
        projections.append(p)
    qref = lambda i: projections[i]["queryRef"]
    each = lambda q: {"data": [{"dataViewWildcard": {"matchingOption": 1}}], "metadata": q}
    values = [{"properties": {"fontColor": color(INK), "backColorPrimary": color("#FFFFFF"), "backColorSecondary": color("#FFFFFF"),
                              "fontSize": lit(size), "fontFamily": lit("Segoe UI"), "wordWrap": lit(False)}}]
    values += [{"properties": {"fontColor": {"solid": {"color": {"expr": measure_ref(mc)}}}}, "selector": each(qref(i))}
               for i, mc in (colors or {}).items()]
    objects = {
        "grid": [{"properties": {"gridHorizontal": lit(True), "gridHorizontalColor": color("#E2E9F3"), "gridVertical": lit(False),
                                 "rowPadding": lit(pad), "outlineStyle": lit(0)}}],
        "columnHeaders": [{"properties": {"fontColor": color(MUTED), "backColor": color("#FFFFFF"), "fontSize": lit(10),
                                          "fontFamily": lit("Segoe UI Semibold"), "wordWrap": lit(False), "outlineStyle": lit(0)}}],
        # specific-column formatting: every column after the first centered (header + values), plus any data bar
        # a column with a data bar is right-aligned instead, so its number sits clear of the bar
        "columnFormatting": [{"properties": {"alignment": lit("Right" if i in (bars or {}) else "Center"),
                                             "styleHeader": lit(True), "styleValues": lit(True),
                                             **(data_bar(*(bars[i] or ())) if i in (bars or {}) else {})},
                              "selector": {"metadata": qref(i)}} for i in range(1, len(cols))],
        "values": values,
        "columnWidth": [{"properties": {"value": lit(wd)}, "selector": {"metadata": qref(i)}} for i, (_, wd) in enumerate(cols)],
        "total": [{"properties": {"totals": lit(False)}}],
    }
    v = visual(page, key, "tableEx", x, y, w, h, {"Values": {"projections": projections}}, objects)
    if sort:
        v["visual"]["query"]["sortDefinition"] = {"sort": [{"field": measure_ref(sort[0]), "direction": sort[1]}]}
    return v


SAME_POINT = (" The note compares with the same point in each of the last 4 quarters: the same number of days into the quarter, "
              "so early-quarter numbers aren't judged against full quarters.")


def conversion_page(page):
    """Conversion: where are deals leaking? All native visuals; coordinates match conversion_bg() in backgrounds.py."""
    vs = header(page)
    cells = [
        ("Conv Win Rate QTD", "Conv Win Rate Note", "Color Conv Win Rate"),
        ("Conv Median Cycle QTD", "Conv Cycle Note", "Color Conv Cycle"),
        ("Conv Avg Won QTD", "Conv Avg Won Note", "Color Conv Avg Won"),
        ("Conv New Pipeline QTD", "Conv New Pipeline Note", "Color Conv New Pipeline"),
        ("Conv Lost QTD", "Conv Lost Note", "Color Conv Lost"),
    ]
    vs += kpi_cells(page, cells, {"Conv New Pipeline QTD"}, thousands={"Conv Avg Won QTD"},
                    labels=["Win rate", "Median days to win", "Avg deal won", "New pipeline", "Deals lost"],
                    tips=["Share of deals closed this quarter so far that were won." + SAME_POINT,
                          "Median days from created to won, for deals won this quarter so far. Lower is faster." + SAME_POINT,
                          "Average amount of the deals won this quarter so far." + SAME_POINT,
                          "Value of the deals created this quarter so far." + SAME_POINT,
                          "Deals closed as lost this quarter so far." + SAME_POINT])

    # stage conversion: native table, one row per stage; data bar = of every 100 qualified deals, how many reach it
    # widths total 510 of 560 so neither scrollbar appears
    stage_cols = [(c("Dimension - Stage", "stage", "Stage"), 120), (m("Conv Reached per 100", "Of 100 qualified"), 170),
                  (m("Conv Moved On", "Step conversion"), 110), (m("Conv Moved On Change", "vs last 4 qtrs"), 110)]
    st = conv_table(page, "funnel", 106, 374, 560, 330, stage_cols, size=12, pad=7, center=(1, 2, 3),
                    colors={3: "Color Conv Moved On Change"}, bars={1: None})
    st["visual"]["query"]["sortDefinition"] = {"sort": [{"field": column_ref("Dimension - Stage", "stage"), "direction": "Ascending"}]}
    vs.append(info_tip(titled(st, "Stage conversion", "Of every 100 qualified deals, how many reach each stage"),
                       "Of 100 qualified: of every 100 deals that enter Qualified, how many get to each stage at this quarter's rates. "
                       "Step conversion: the share of deals leaving the previous stage that advanced to this one. "
                       "vs last 4 qtrs: change from the same point in the last 4 quarters, in red when 5+ points below."))

    # sales cycle: median days to win by segment; the middle half of wins is in the tooltip
    cyc_q = {"Category": {"projections": [c("Dimension - Deal", "segment", "Segment")]},
             "Y": {"projections": [m("Conv Cycle Median", "Median days to win")]},
             "Tooltips": {"projections": [m("Conv Cycle Range", "Middle half of wins"), m("Conv Cycle Won Deals", "Won deals")]}}
    cyc_obj = {
        "legend": [{"properties": {"show": lit(False)}}],
        "valueAxis": [{"properties": {"show": lit(False), "gridlineShow": lit(False), "start": lit(0)}}],
        "categoryAxis": [{"properties": {"showAxisTitle": lit(False), "labelColor": color(INK), "fontSize": lit(11), "innerPadding": lit(35)}}],
        "dataPoint": [{"properties": {"fill": color(BLUE)}}],
        "labels": [{"properties": {"show": lit(True), "color": color(INK), "fontSize": lit(11), "labelPosition": lit("OutsideEnd")}}],
    }
    cv = visual(page, "cycle", "clusteredBarChart", 106, 716, 560, 268, cyc_q, cyc_obj)
    cv["visual"]["query"]["sortDefinition"] = {"sort": [{"field": measure_ref("Conv Cycle Median"), "direction": "Ascending"}]}
    vs.append(titled(cv, "Sales cycle", "Median days from created to won, last 4 quarters"))

    # why deals are lost: native matrix, reason x stage reached, shaded by count
    lost_q = {"Rows": {"projections": [c("Dimension - Deal", "lost_reason", "Reason")]},
              "Columns": {"projections": [c("Dimension - Stage", "stage", "Stage")]},
              "Values": {"projections": [m("Conv Lost Count", "Lost deals")]}}
    lq = "_Measures.Conv Lost Count"
    cell = {"data": [{"dataViewWildcard": {"matchingOption": 1}}], "metadata": lq}
    lost_obj = {
        "grid": [{"properties": {"gridHorizontal": lit(False), "gridVertical": lit(False), "rowPadding": lit(7), "outlineStyle": lit(0)}}],
        "columnHeaders": [{"properties": {"fontColor": color(MUTED), "backColor": color("#FFFFFF"), "fontSize": lit(9.5),
                                          "fontFamily": lit("Segoe UI Semibold"), "outlineStyle": lit(0), "alignment": lit("Center")}}],
        "rowHeaders": [{"properties": {"fontColor": color(INK), "backColor": color("#FFFFFF"), "fontSize": lit(10.5),
                                       "fontFamily": lit("Segoe UI"), "outlineStyle": lit(0)}}],
        "values": [{"properties": {"fontColor": color(INK), "backColorPrimary": color("#FFFFFF"), "backColorSecondary": color("#FFFFFF"),
                                   "fontSize": lit(10.5), "fontFamily": lit("Segoe UI Semibold")}},
                   {"properties": {"backColor": {"solid": {"color": {"expr": measure_ref("Color Conv Lost Cell")}}},
                                   "fontColor": {"solid": {"color": {"expr": measure_ref("Color Conv Lost Text")}}}}, "selector": cell}],
        "subTotals": [{"properties": {"rowSubtotals": lit(True), "columnSubtotals": lit(True)}}],
        # report convention: value columns centered, header and values (row headers stay left)
        "columnFormatting": [{"properties": {"alignment": lit("Center"), "styleHeader": lit(True), "styleValues": lit(True)},
                              "selector": {"metadata": lq}}],
        "total": [{"properties": {"fontColor": color(INK), "fontFamily": lit("Segoe UI Semibold"), "backColor": color("#FFFFFF")}}],
    }
    lv = visual(page, "lost", "pivotTable", 730, 374, 508, 380, lost_q, lost_obj)
    lv["visual"]["query"]["sortDefinition"] = {"sort": [{"field": measure_ref("Conv Lost Count"), "direction": "Descending"}]}
    vs.append(titled(lv, "Why deals are lost", "By reason and the stage the deal reached"))

    # loss callouts: two native cards (value = the reason, title = what it is, note = share of losses)
    for i, (key, title, value, note) in enumerate([("toploss", "Most common loss reason", "Conv Top Loss Reason", "Conv Top Loss Note"),
                                                    ("riseloss", "Rising fastest", "Conv Rising Loss Reason", "Conv Rising Loss Note")]):
        x = 730 + i * 258
        # 13pt fits the longest loss reason ("No decision / went dark") in the card's width without cutting it off
        vs.append(info_tip(titled(card(page, key, x, 772, 250, 120, value, 13), title, upper_kpi=True),
                           "The loss reason with the biggest share of this quarter's losses so far." if i == 0 else
                           "The loss reason whose share of losses grew most vs the same point in the last 4 quarters."))
        vs.append(card(page, key + "note", x, 888, 250, 44, note, 11, bold=False, font="Segoe UI"))

    # lead sources: native table; data bar = share of new deals in the last 4 weeks
    src_cols = [(c("Dimension - Deal", "lead_source", "Source"), 118), (m("Conv Source New Share", "New deals, last 4 wks"), 160),
                (m("Conv Source Win Rate", "Win rate"), 80), (m("Conv Source Avg Won", "Avg won"), 80)]
    sv = conv_table(page, "sources", 1302, 374, 512, 312, src_cols, size=12, pad=7, colors={2: "Color Conv Source Win Rate"}, bars={1: (0, 1)},
                    sort=("Conv Source New Share", "Descending"), center=(1, 2, 3))
    vs.append(info_tip(titled(sv, "Lead sources", "Where new deals come from, and how each converts"),
                       "New deals: each source's share of deals created in the 4 weeks up to the selected week. Win rate and avg "
                       "won: deals closed in the last 4 full quarters. Win rate is red when 5+ points below the overall rate."))

    # win rate by segment: this quarter vs usual at this point, native clustered bar
    seg_q = {"Category": {"projections": [c("Dimension - Deal", "segment", "Segment")]},
             "Y": {"projections": [m("Conv Segment Win Rate", "This quarter"), m("Conv Segment Win Rate Usual", "Usual at this point")]},
             "Tooltips": {"projections": [m("Conv Segment Change", "Change"), m("Conv Segment Closed", "Closed this quarter")]}}
    ser = lambda t: {"metadata": f"_Measures.{t}"}
    seg_obj = {
        "legend": [{"properties": {"show": lit(True), "position": lit("Top"), "showTitle": lit(False),
                                   "labelColor": color(MUTED), "fontSize": lit(10)}}],
        "valueAxis": [{"properties": {"show": lit(False), "gridlineShow": lit(False), "start": lit(0)}}],
        "categoryAxis": [{"properties": {"showAxisTitle": lit(False), "labelColor": color(INK), "fontSize": lit(11), "innerPadding": lit(30)}}],
        "dataPoint": [{"properties": {"fill": color(BLUE)}, "selector": ser("Conv Segment Win Rate")},
                      {"properties": {"fill": color("#B9C6D8")}, "selector": ser("Conv Segment Win Rate Usual")},
                      # gray when fewer than 30 deals have closed this quarter (too few to judge)
                      {"properties": {"fill": {"solid": {"color": {"expr": measure_ref("Color Conv Segment")}}}},
                       "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}], "metadata": "_Measures.Conv Segment Win Rate"}}],
        "labels": [{"properties": {"show": lit(True), "color": color(INK), "fontSize": lit(10), "labelPosition": lit("OutsideEnd")}}],
    }
    gv = visual(page, "trend", "clusteredBarChart", 1302, 696, 512, 290, seg_q, seg_obj)
    gv["visual"]["query"]["sortDefinition"] = {"sort": [{"field": measure_ref("Conv Segment Win Rate Usual"), "direction": "Descending"}]}
    vs.append(info_tip(titled(gv, "Win rate by segment", "Deals closed this quarter so far vs the same point, last 4 quarters"),
                       "This quarter: share of deals closed so far that were won (gray when fewer than 30 have closed). Usual: the "
                       "same number of days into each of the last 4 quarters. Hover a bar for the change and the deal count."))
    return vs


def accuracy_page(page):
    """Accuracy: can we trust the forecast? All native visuals; coordinates match accuracy_bg() in backgrounds.py."""
    vs = header(page)
    cells = [
        ("Acc Model Error", "Acc Model Error Note", None),
        ("Acc Within 10", "Acc Within 10 Note", None),
        ("Acc Calibration Gap", "Acc Calibration Note", None),
        ("Acc Retrain Due", "Acc Retrain Note", None),
        ("Acc Model In Use", "Acc Model Note", None),
    ]
    vs += kpi_cells(page, cells, set(),
                    labels=["Typical model error", "Weeks within ±10%", "Calibration gap (pts)", "Retrain due", "Model in use"],
                    tips=["The model's average miss on the final quarter total at this week of the quarter, across quarters "
                          "that finished before the selected week. The note ranks it against the other three methods.",
                          "Share of weeks, across finished quarters, where the model's call landed within 10% of the final total.",
                          "For deals the model scored 50% or higher: how many points more (or less) often they actually won than scored. "
                          "Positive = the model was too cautious on likely deals.",
                          "Whether this week's health checks call for a retrain. The model retrains when both checks fire, "
                          "or every 4 weeks on schedule.",
                          "The model version that scored deals in the selected week, its type and how long ago it was trained."])
    sel = lambda t: {"metadata": f"_Measures.{t}"}
    mexpr = lambda name: {"expr": measure_ref(name)}

    # forecast error by method: native line chart over week of quarter, one measure per method
    series = [("Acc Err Model", "Model", BLUE, "solid", 3), ("Acc Err Rep Commit", "Rep commit", "#E9A23B", "solid", 2),
              ("Acc Err CRM", "CRM stage %", "#7C8BA1", "solid", 2), ("Acc Err Historical", "Historical rates", "#C3CEDF", "dashed", 1.5)]
    err_q = {"Category": {"projections": [c("Fact - Forecast Accuracy", "week_of_quarter", "Week")]},
             "Y": {"projections": [m(t, n) for t, n, *_ in series]}}
    err_obj = {
        "legend": [{"properties": {"show": lit(True), "position": lit("Top"), "showTitle": lit(False),
                                   "labelColor": color(MUTED), "fontSize": lit(10)}}],
        "valueAxis": [{"properties": {"showAxisTitle": lit(False), "start": lit(0), "gridlineStyle": lit("dotted"),
                                      "gridlineColor": color("#E2E9F3"), "labelColor": color(MUTED)}}],
        "categoryAxis": [{"properties": {"axisType": lit("Scalar"), "start": lit(1), "end": mexpr("Weeks in Quarter"),
                                         "showAxisTitle": lit(False), "gridlineShow": lit(False), "labelColor": color(MUTED)}}],
        "dataPoint": [{"properties": {"fill": color(c_)}, "selector": sel(t)} for t, _, c_, _, _ in series],
        "lineStyles": [{"properties": {"showMarker": lit(False)}}]
                      + [{"properties": {"lineStyle": lit(ls), "strokeWidth": lit(w)}, "selector": sel(t)} for t, _, _, ls, w in series],
        "xAxisReferenceLine": [{"properties": {
            "show": lit(True), "displayName": lit("This week"), "value": mexpr("Selected Week of Quarter"), "lineColor": color(INK),
            "style": lit("dashed"), "transparency": lit(30), "position": lit("back"), "dataLabelShow": lit(True),
            "dataLabelText": lit("Name"), "dataLabelColor": color(INK), "dataLabelHorizontalPosition": lit("right"),
            "dataLabelVerticalPosition": lit("above")}, "selector": {"id": "1"}}],
    }
    vs.append(titled(visual(page, "methods", "lineChart", 106, 374, 714, 290, err_q, err_obj), "Forecast error by method",
                     "Average miss by week of quarter, quarters finished before this week · lower is better"))
    # widths total 270 of 310 and room for 4 rows, so no scrollbars
    meth_cols = [(c("Fact - Forecast Accuracy", "method", "Method"), 108), (m("Acc Method Error At Week", "Error now"), 72),
                 (m("Acc Method Within 10", "Within ±10%"), 100)]
    mt = conv_table(page, "methodtable", 828, 410, 320, 250, meth_cols, size=10.5, pad=5, sort=("Acc Method Error At Week", "Ascending"))
    vs.append(info_tip(titled(mt, "At this week", size=13),
                       "Error now: each method's average miss at this week of the quarter, in finished quarters. "
                       "Within ±10%: share of all weeks where the method landed within 10% of the final total."))

    # calibration: native scatter (one dot per 10-pt band, sized by deals) + the three called-out bands as a table
    cal_q = {"Category": {"projections": [c("Fact - Calibration", "band", "Band")]},
             "X": {"projections": [m("Acc Cal Scored", "Model's chance")]},
             "Y": {"projections": [m("Acc Cal Won", "Actually won")]},
             "Size": {"projections": [m("Acc Cal Deals", "Deals")]}}
    cal_obj = {
        "legend": [{"properties": {"show": lit(False)}}],
        # axes run a little past 0-100% so the biggest (lowest-band) dot isn't clipped at the corner
        "categoryAxis": [{"properties": {"start": lit(-0.05), "end": lit(1.05), "showAxisTitle": lit(True), "titleText": lit("Model's chance"),
                                         "titleColor": color(MUTED), "labelColor": color(MUTED), "gridlineShow": lit(False)}}],
        "valueAxis": [{"properties": {"start": lit(-0.05), "end": lit(1.05), "showAxisTitle": lit(True), "titleText": lit("Actually won"),
                                      "titleColor": color(MUTED), "labelColor": color(MUTED), "gridlineStyle": lit("dotted"),
                                      "gridlineColor": color("#E2E9F3")}}],
        "dataPoint": [{"properties": {"fill": color(BLUE)}}],
        "categoryLabels": [{"properties": {"show": lit(False)}}],
        # the diagonal (scored = won): dots above it won more often than the model said
        # symmetry shading, as Power BI Desktop saves it (object "plotAreaShading", theme colors): the y = x diagonal
        "plotAreaShading": [{"properties": {
            "show": lit(True), "displayName": lit("Symmetry shading 1"), "transparency": {"expr": {"Literal": {"Value": "80D"}}},
            "upperShadingColor": {"solid": {"color": {"expr": {"ThemeDataColor": {"ColorId": 2, "Percent": 0}}}}},
            "lowerShadingColor": {"solid": {"color": {"expr": {"ThemeDataColor": {"ColorId": 4, "Percent": 0}}}}}}}],
    }
    vs.append(info_tip(titled(visual(page, "calibration", "scatterChart", 1196, 374, 352, 290, cal_q, cal_obj), "Calibration",
                              "Model's chance vs how often deals won"),
                       "One dot per 10-point band of the model's chance, sized by deal count, from quarters that finished "
                       "before the selected week, company-wide. Dots above the diagonal won more often than the model said."))
# widths total 236 of 276; the table takes the room the narrower scatter frees up
    cal_cols = [(c("Fact - Calibration", "band", "Band"), 64), (m("Acc Cal Scored Callout", "Scored"), 58),
                (m("Acc Cal Won Callout", "Won"), 48), (m("Acc Cal Gap Callout", "Gap"), 66)]
    ct = conv_table(page, "caltable", 1554, 410, 276, 250, cal_cols, size=10.5, pad=5)
    vs.append(info_tip(titled(ct, "Scored vs won", size=13),
                       "Three bands called out by a fixed rule: the lowest, middle and highest band the model scored 20% or "
                       "higher. Gap = won minus scored; positive means deals won more often than the model said."))

    # model health: native table, one row per check, with a sparkline of the last 4 weekly values and a status pill
    hc = "Dimension - Health Check"
    health_cols = [(c(hc, "check_name", "Check"), 150), (c(hc, "description", "What it measures"), 290),
                   (sparkline("Acc Health Point", "Fact - Model Health", "snapshot_week", "Last 4 weeks"), 190),
                   (m("Acc Health Now", "Now"), 120), (m("Acc Health Threshold", "Retrains at"), 120),
                   (m("Acc Health Status", "Status"), 100)]
    ht = conv_table(page, "health", 106, 704, 1040, 282, health_cols, size=12, pad=12)
    status_q = ht["visual"]["query"]["queryState"]["Values"]["projections"][5]["queryRef"]
    ht["visual"]["objects"]["values"].append(
        {"properties": {"backColor": {"solid": {"color": {"expr": measure_ref("Color Acc Health Status")}}},
                        "fontColor": {"solid": {"color": {"expr": measure_ref("Color Acc Health Status Text")}}}},
         "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}], "metadata": status_q}})
    ht["visual"]["query"]["sortDefinition"] = {"sort": [{"field": column_ref(hc, "check_name"), "direction": "Ascending"}]}
    vs.append(info_tip(titled(ht, "Model health", "Weekly checks that trigger a retrain · company-wide"),
                       "The model retrains when both checks fire at once, or every 4 weeks on schedule. Data drift: share of "
                       "the model's inputs whose distribution has shifted. Accuracy drift: recent error divided by the error "
                       "when the model was trained (above 1.10x = getting worse)."))

    # rep commit bias: native bar chart, + = commits high, - = commits low; red at 25%+ off, gray = new rep
    rep_q = {"Category": {"projections": [c("Dimension - Rep", "rep_name", "Rep")]},
             "Y": {"projections": [m("Acc Rep Bias", "Commit vs closed")]},
             "Tooltips": {"projections": [m("Acc Rep Track Record", "Track record")]}}
    rep_obj = {
        "legend": [{"properties": {"show": lit(False)}}],
        "valueAxis": [{"properties": {"show": lit(False), "gridlineShow": lit(False)}}],
        "categoryAxis": [{"properties": {"showAxisTitle": lit(False), "labelColor": color(INK), "fontSize": lit(9.5), "innerPadding": lit(12)}}],
        "dataPoint": [{"properties": {"fill": {"solid": {"color": {"expr": measure_ref("Color Acc Rep Bias")}}}},
                       "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}]}}],
        "labels": [{"properties": {"show": lit(True), "color": color(INK), "fontSize": lit(9.5), "labelPosition": lit("OutsideEnd")}}],
    }
    rv = visual(page, "commits", "clusteredBarChart", 1196, 700, 620, 290, rep_q, rep_obj)
    rv["visual"]["query"]["sortDefinition"] = {"sort": [{"field": measure_ref("Acc Rep Bias"), "direction": "Descending"}]}
    vs.append(info_tip(titled(rv, "Rep commit bias", "Commit at this point vs what closed, last 4 quarters · right = commits high"),
                       "Each rep's commit at this week of the quarter compared with what they actually closed, over the last "
                       "4 finished quarters. +90% = committed nearly twice what closed. Red = 25%+ off either way; gray = new "
                       "rep with under 4 quarters of history."))
    return vs


def deal_page(page):
    """Deal detail (hidden drill-through page). Native visuals; coordinates match deal_bg() in backgrounds.py."""
    vs = [
        synced(slicer(page, "week", 1120, 86, 152, 44, "Dimension - Snapshot Week", "week_label", descending=True), "AsOfWeek"),
        card(page, "quarter", 1296, 84, 112, 48, "Selected Quarter", 12, bold=True, font="Segoe UI Semibold"),
        image(page, "title", 168, 70, 640, 66, "DD Header SVG"),
    ]
    vs += kpi_cells(page, [("DD Win Chance", "DD Win Note", "Color DD Win Note"),
                           ("DD Slip Risk", "DD Slip Note", "Color DD Slip Note"),
                           ("DD At Risk", "DD At Risk Note", None),
                           ("DD Close Date", "DD Close Note", "Color DD Close Note"),
                           ("DD Days Quiet", "DD Quiet Note", "Color DD Quiet Note")], set(), thousands={"DD At Risk"})
    sel = lambda t: {"metadata": f"_Measures.{t}"}
    mexpr = lambda name: {"expr": measure_ref(name)}
    each = {"data": [{"dataViewWildcard": {"matchingOption": 1}}]}
    # chance over time: native line chart on the weekly snapshots, stopping at the selected week
    line_q = {"Category": {"projections": [c("Fact - Deal Week", "snapshot_week", "Week")]},
              "Y": {"projections": [m("DD Win Line", "Win this quarter"), m("DD Slip Line", "Chance it slips")]},
              "Tooltips": {"projections": [m("DD Stage Tooltip", "Stage")]}}
    line_obj = {
        "legend": [{"properties": {"show": lit(False)}}],
        "valueAxis": [{"properties": {"start": lit(0), "end": lit(1), "showAxisTitle": lit(False), "gridlineStyle": lit("dotted"),
                                      "gridlineColor": color("#E2E9F3"), "labelColor": color(MUTED)}}],
        "categoryAxis": [{"properties": {"axisType": lit("Scalar"), "showAxisTitle": lit(False), "gridlineShow": lit(False),
                                         "labelColor": color(MUTED), "end": mexpr("Selected Week")}}],
        "dataPoint": [{"properties": {"fill": color(BLUE)}, "selector": sel("DD Win Line")},
                      {"properties": {"fill": color(CORAL)}, "selector": sel("DD Slip Line")}],
        "lineStyles": [{"properties": {"showMarker": lit(True), "markerShape": lit("circle"), "markerSize": lit(4)}},
                       {"properties": {"strokeWidth": lit(3)}, "selector": sel("DD Win Line")},
                       {"properties": {"strokeWidth": lit(2), "lineStyle": lit("dashed")}, "selector": sel("DD Slip Line")}],
        "xAxisReferenceLine": [{"properties": {
            "show": lit(True), "displayName": lit("Entered current stage"), "value": mexpr("DD Stage Entered"), "lineColor": color("#9AA9C0"),
            "style": lit("dashed"), "transparency": lit(20), "position": lit("back"), "dataLabelShow": lit(True),
            "dataLabelText": lit("Name"), "dataLabelColor": color(MUTED), "dataLabelHorizontalPosition": lit("right"),
            "dataLabelVerticalPosition": lit("above")}, "selector": {"id": "1"}}],
    }
    vs.append(visual(page, "history", "lineChart", 108, 440, 1110, 540, line_q, line_obj))
    # why the model says so: native bar chart, green = helps, red = hurts, strongest first
    bar_q = {"Category": {"projections": [c("Fact - Deal Factors", "factor", "Reason")]},
             "Y": {"projections": [m("DD Factor Impact", "Impact")]},
             "Tooltips": {"projections": [m("DD Factor Direction", "Effect"), m("DD Factor Strength", "Strength")]}}
    bar_obj = {
        "legend": [{"properties": {"show": lit(False)}}],
        "valueAxis": [{"properties": {"show": lit(False), "gridlineShow": lit(False)}}],
        "categoryAxis": [{"properties": {"showAxisTitle": lit(False), "labelColor": color(INK), "fontSize": lit(10)}}],
        "dataPoint": [{"properties": {"fill": {"solid": {"color": {"expr": measure_ref("Color DD Factor")}}}}, "selector": each}],
        "labels": [{"properties": {"show": lit(False)}}],
    }
    bar = visual(page, "factors", "clusteredBarChart", 1280, 440, 530, 104, bar_q, bar_obj)
    bar["visual"]["query"]["sortDefinition"] = {"sort": [{"field": measure_ref("DD Factor Strength"), "direction": "Descending"}]}
    vs.append(bar)
    # hygiene flags and recent activity: native tables
    vs.append(small_table(page, "flags", 1280, 640, 530, 128,
                          [(c("Dimension - Hygiene Flag", "flag", "Check"), 220), (m("DD Flag Mark", "Status"), 90), (m("DD Flag Detail", "This week"), 200)],
                          colors={1: "Color DD Flag", 2: "Color DD Flag"}))
    act = small_table(page, "activity", 1280, 862, 530, 130,
                      [(c("Fact - Activities", "activity_date", "Date"), 80), (c("Fact - Activities", "activity_type", "Type"), 90),
                       (m("DD Activity Subject", "Activity"), 340)])
    act["visual"]["query"]["sortDefinition"] = {"sort": [{"field": column_ref("Fact - Activities", "activity_date"), "direction": "Descending"}]}
    vs.append(act)
    return vs


def small_table(page, key, x, y, w, h, cols, colors=None):
    """Compact native table: cols = [(projection, width)], colors = {column index: font color measure}."""
    projections = []
    for p, _ in cols:
        p = dict(p)
        p.pop("active", None)
        projections.append(p)
    qref = lambda i: projections[i]["queryRef"]
    each = lambda q: {"data": [{"dataViewWildcard": {"matchingOption": 1}}], "metadata": q}
    values = [{"properties": {"fontColor": color(INK), "backColorPrimary": color("#FFFFFF"), "backColorSecondary": color("#FFFFFF"),
                              "fontSize": lit(10), "fontFamily": lit("Segoe UI"), "wordWrap": lit(False)}}]
    values += [{"properties": {"fontColor": {"solid": {"color": {"expr": measure_ref(mc)}}}}, "selector": each(qref(i))}
               for i, mc in (colors or {}).items()]
    objects = {
        "grid": [{"properties": {"gridHorizontal": lit(False), "gridVertical": lit(False), "rowPadding": lit(3), "outlineStyle": lit(0)}}],
        "columnHeaders": [{"properties": {"fontColor": color(MUTED), "backColor": color("#FFFFFF"), "fontSize": lit(8.5),
                                          "fontFamily": lit("Segoe UI Semibold"), "wordWrap": lit(False), "outlineStyle": lit(0)}}],
        "values": values,
        "columnWidth": [{"properties": {"value": lit(wd)}, "selector": {"metadata": qref(i)}} for i, (_, wd) in enumerate(cols)],
        "total": [{"properties": {"totals": lit(False)}}],
    }
    return visual(page, key, "tableEx", x, y, w, h, {"Values": {"projections": projections}}, objects)


PAGES = {
    "Forecast": {"builder": forecast_page, "bg": "bg_forecast.png"},
    "Deal Risk": {"builder": risk_page, "bg": "bg_risk.png", "id_key": "Deal risk"},  # id_key keeps the original page id
    "Conversion": {"builder": conversion_page, "bg": "bg_conversion.png"},
    "Accuracy": {"builder": accuracy_page, "bg": "bg_accuracy.png"},
    "Deal detail": {"builder": deal_page, "bg": "bg_deal.png", "drillthrough": True},
}


def page_json(page_id, display, bg_name):
    img = {"image": {"name": lit(bg_name), "url": {"expr": {"ResourcePackageItem": {"PackageName": "RegisteredResources",
                                                                                     "PackageType": 1, "ItemName": bg_name}}},
                     "scaling": lit("Fit")}}
    return {
        "$schema": PAGE_SCHEMA,
        "name": page_id,
        "displayName": display,
        "displayOption": "FitToPage",
        "height": 1080,
        "width": 1920,
        "objects": {
            "background": [{"properties": {"image": img, "transparency": lit(0)}}],
            "outspace": [{"properties": {"color": color("#C9D9EE")}}],
        },
    }


# nav icons drawn by backgrounds.py: 50 px circles at NAV_X, top 80, in PAGES order
NAV_X = [1564 + i * 64 for i in range(4)]


NAV_IMG = "nav_hit.png"  # 50x50, almost fully transparent: static images need no data query


def nav_button(page, key, x, target_id, target_name):
    """Transparent static image with a page-navigation action over a nav icon (Ctrl+click in Desktop, click in the Service).
    Not a button (buttons drew the theme fill as solid squares) and not a measure-driven image (an action on a
    data-bound image fails with 'QueryDefinition Select is missing')."""
    objects = {"general": [{"properties": {"imageUrl": {"expr": {"ResourcePackageItem": {
        "PackageName": "RegisteredResources", "PackageType": 1, "ItemName": NAV_IMG}}}}}],
               "imageScaling": [{"properties": {"imageScalingType": lit("Fit")}}]}
    link = {"visualLink": [{"properties": {"show": lit(True), "type": lit("PageNavigation"),
                                           "navigationSection": lit(target_id), "tooltip": lit(f"Go to {target_name}")}}]}
    return visual(page, key, "image", x, 80, 50, 50, None, objects, link, z=3000)


def back_button(page):
    """Back action over the drill-through page's arrow icon (returns to the page the user drilled from)."""
    v = nav_button(page, "back", 86, "", "")
    v["position"].update({"x": 86, "y": 74, "width": 62, "height": 62})
    v["visual"]["visualContainerObjects"]["visualLink"] = [{"properties": {"show": lit(True), "type": lit("Back"),
                                                                          "tooltip": lit("Back")}}]
    return v


def drillthrough_binding():
    """Hidden page that drills through on one deal (right-click a deal in a table that shows deal_label)."""
    field = {"Column": {"Expression": {"SourceRef": {"Entity": "Dimension - Deal"}}, "Property": "deal_label"}}
    return {
        "visibility": "HiddenInViewMode",
        "pageBinding": {"name": "DealDetailDrill", "type": "Drillthrough",
                        "parameters": [{"name": "DealDetailDeal", "boundFilter": "DealDetailFilter", "fieldExpr": field}]},
        "filterConfig": {"filters": [{"name": "DealDetailFilter", "field": field, "type": "Categorical", "howCreated": "Drillthrough"}]},
    }


def page_ids(pages_meta):
    return {display: (pages_meta["pageOrder"][0] if display == "Forecast" else vid("page", spec.get("id_key", display)))
            for display, spec in PAGES.items()}


def write(report_dir: Path, bg_dir: Path):
    d = report_dir / "definition"
    rr = report_dir / "StaticResources" / "RegisteredResources"
    rr.mkdir(parents=True, exist_ok=True)
    (rr / "HaldenSky.json").write_text(json.dumps(THEME, indent=2))
    report = json.loads((d / "report.json").read_text())
    report["themeCollection"]["customTheme"] = {
        "name": "HaldenSky.json",
        "reportVersionAtImport": report["themeCollection"]["baseTheme"]["reportVersionAtImport"],
        "type": "RegisteredResources",
    }
    pkgs = [p for p in report.get("resourcePackages", []) if p["type"] != "RegisteredResources"]
    items = [{"name": "HaldenSky.json", "path": "HaldenSky.json", "type": "CustomTheme"}]
    pages_meta = json.loads((d / "pages" / "pages.json").read_text())
    ids = page_ids(pages_meta)
    for display, spec in PAGES.items():
        bg = spec["bg"]
        (rr / bg).write_bytes((bg_dir / bg).read_bytes())
        items.append({"name": bg, "path": bg, "type": "Image"})
        # reuse Desktop's first page id for the Forecast page so nothing else breaks
        page_id = pages_meta["pageOrder"][0] if display == "Forecast" else vid("page", spec.get("id_key", display))
        pdir = d / "pages" / page_id
        (pdir / "visuals").mkdir(parents=True, exist_ok=True)
        pj = page_json(page_id, display, bg)
        if spec.get("drillthrough"):
            pj.update(drillthrough_binding())
        (pdir / "page.json").write_text(json.dumps(pj, indent=2))
        main = [n for n, sp in PAGES.items() if not sp.get("drillthrough")]
        navs = [nav_button(page_id, f"nav{i}", NAV_X[i], ids[name], name)
                for i, name in enumerate(main) if name != display]  # no button on the current page's own icon
        if spec.get("drillthrough"):
            navs.append(back_button(page_id))
        for vis in spec["builder"](page_id) + navs:
            vdir = pdir / "visuals" / vis["name"]
            vdir.mkdir(parents=True, exist_ok=True)
            (vdir / "visual.json").write_text(json.dumps(vis, indent=2))
        if page_id not in pages_meta["pageOrder"]:
            pages_meta["pageOrder"].append(page_id)
    from PIL import Image
    Image.new("RGBA", (50, 50), (255, 255, 255, 1)).save(rr / NAV_IMG)
    items.append({"name": NAV_IMG, "path": NAV_IMG, "type": "Image"})
    pkgs.append({"name": "RegisteredResources", "type": "RegisteredResources", "items": items})
    report["resourcePackages"] = pkgs
    (d / "report.json").write_text(json.dumps(report, indent=2))
    (d / "pages" / "pages.json").write_text(json.dumps(pages_meta, indent=2))
