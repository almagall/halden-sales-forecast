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


def kpi_cells(page, cells, money, thousands=(), images=None):
    """Five KPI values + notes; cells = [(value measure, note measure, note color measure or None)].
    images = {value measure: SVG measure} draws that value as an image (same look) where the card would clip it."""
    vs = []
    images = images or {}
    for i, (value, note, col) in enumerate(cells):
        x = 86 + i * 349.6
        if value in images:
            vs.append(image(page, f"kpi{i}", x + 20, 207, 309, 70, images[value]))
        else:
            vs.append(card(page, f"kpi{i}", x + 20, 207, 309, 70, value, 28, millions=value in money,
                           units=1000 if value in thousands else None))
        vs.append(card(page, f"kpi{i}note", x + 20, 276, 309, 48, note, 11, color_measure=col, bold=False, font="Segoe UI"))
    return vs


# ------------------------------------------------------------------ pages
def forecast_page(page):
    """Forecast: will we hit the quarter? Coordinates match the background drawn by backgrounds.py."""
    vs = header(page)
    vs.append(image(page, "model", 1508, 382, 300, 30, "Outlook Note SVG"))
    # KPI strip: 5 cells, 349.6 px each, starting at x=86
    cells = [
        ("Quarter Quota", "Quota Note", None),
        ("Won to Date", "Won vs Pace Text", "Color Won vs Pace"),
        ("Forecast P50", "Forecast vs Quota Text", "Color Forecast vs Quota"),
        ("Forecast Range Text", "Range Change Text", "Color Range Change"),
        ("Pipeline Coverage", "Coverage Change Text", "Color Coverage Change"),
    ]
    vs += kpi_cells(page, cells, {"Quarter Quota", "Won to Date", "Forecast P50"})
    # forecast by week: model P50 with a shaded P10-P90 band (error band), CRM dashed, rep commit dotted,
    # quota as a labelled reference line, an "as of" marker, and the full quarter on the axis (future weeks empty)
    series = [("Trend Model P50", "Model P50", BLUE, "solid", 3), ("Trend CRM Stage-Weighted", "CRM stage-weighted", "#7C8BA1", "dashed", 2),
              ("Trend Rep Commit", "Rep commit", SKY, "dotted", 3), ("Trend P50 Latest", "Latest P50", BLUE, "solid", 3)]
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
        "legend": [{"properties": {"show": lit(False)}}],  # legend is drawn in the panel header
        "valueAxis": [{"properties": {"labelDisplayUnits": lit(1000000), "labelPrecision": lint(0), "showAxisTitle": lit(False),
                                      "start": mexpr("Trend Axis Min"), "end": mexpr("Trend Axis Max"),
                                      "gridlineStyle": lit("dotted"), "gridlineColor": color("#E2E9F3")}}],
        "categoryAxis": [{"properties": {"axisType": lit("Scalar"), "start": lit(1), "end": mexpr("Weeks in Quarter"),
                                         "showAxisTitle": lit(False), "gridlineShow": lit(False), "labelColor": color(MUTED)}}],
        "dataPoint": [{"properties": {"fill": color(c_)}, "selector": sel(t)} for t, _, c_, _, _ in series],
        "lineStyles": [{"properties": {"showMarker": lit(False)}}]
                      + [{"properties": {"lineStyle": lit(ls), "strokeWidth": lit(w)}, "selector": sel(t)} for t, _, _, ls, w in series]
                      + [{"properties": {"showMarker": lit(True), "markerShape": lit("circle"), "markerSize": lit(5),
                                         "markerColor": color(BLUE)}, "selector": sel(p50)},
                         {"properties": {"showMarker": lit(True), "markerShape": lit("circle"), "markerSize": lit(9),
                                         "markerColor": color(BLUE)}, "selector": sel("Trend P50 Latest")}],
        # only the latest P50 point gets a data label
        "labels": [{"properties": {"show": lit(True)}}]
                  + [{"properties": {"showSeries": lit(False)}, "selector": sel(t)} for t, *_ in series if t != "Trend P50 Latest"]
                  + [{"properties": {"color": color(INK), "fontSize": lit(14), "fontFamily": lit("Segoe UI Semibold"),
                                     "labelDisplayUnits": lit(1000000), "labelPrecision": lint(2), "labelPosition": lit("Right")},
                      "selector": sel("Trend P50 Latest")}],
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
    vs.append(visual(page, "trend", "lineChart", 108, 436, 1126, 548, query, trend_obj))
    # quarter outlook panel
    vs.append(image(page, "ring", 1318, 420, 220, 220, "Chance Ring SVG"))
    vs.append(image(page, "range", 1556, 452, 250, 150, "Range Ladder SVG"))
    vs.append(image(page, "stepper", 1318, 650, 486, 64, "Quarter Stepper SVG"))
    vs.append(image(page, "teams", 1318, 744, 486, 100, "Team Bars SVG"))
    vs.append(image(page, "composition", 1318, 892, 486, 80, "Forecast Mix SVG"))
    return vs


def deals_table(page, key, x, y, w, h):
    """Native table (so it can drill through to Deal detail later): one row per deal to review."""
    cols = [  # (projection, header, width)
        # deal_label is unique per deal (a repeated deal name gets its record ID), so each row is one deal
        (c("Dimension - Deal", "deal_label", "Deal"), 276),
        (c("Dimension - Rep", "rep_name", "Owner"), 116),
        (c("Dimension - Stage", "stage", "Stage"), 100),
        (m("Review Amount", "Amount"), 86),
        (m("Review Trend SVG", "Trend (6 wks)"), 118),
        (m("Review Chance", "Win chance"), 84),
        (m("Review Change", "Δ wk"), 64),
        (m("Review Slip", "Slip"), 50),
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
                                 "rowPadding": lit(9), "outlineStyle": lit(0), "imageHeight": lit(24), "imageWidth": lit(110)}}],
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
    vs += kpi_cells(page, cells, {"Open Pipeline This Quarter", "Risk Model Expects", "Risk Late Low", "Risk Slipped"})
    vs.append(deals_table(page, "deals", 110, 452, 1124, 528))
    vs.append(image(page, "stages", 1324, 466, 474, 208, "Stage Expect SVG"))
    vs.append(image(page, "hygiene", 1324, 800, 474, 176, "Hygiene Bars SVG"))
    return vs


def conversion_page(page):
    """Conversion: where are deals leaking? Coordinates match conversion_bg() in backgrounds.py."""
    vs = header(page)
    cells = [
        ("Conv Win Rate QTD", "Conv Win Rate Note", "Color Conv Win Rate"),
        ("Conv Median Cycle QTD", "Conv Cycle Note", "Color Conv Cycle"),
        ("Conv Avg Won QTD", "Conv Avg Won Note", "Color Conv Avg Won"),
        ("Conv New Pipeline QTD", "Conv New Pipeline Note", "Color Conv New Pipeline"),
        ("Conv Lost QTD", "Conv Lost Note", "Color Conv Lost"),
    ]
    vs += kpi_cells(page, cells, {"Conv New Pipeline QTD"}, thousands={"Conv Avg Won QTD"},
                    images={"Conv Median Cycle QTD": "Median Cycle Value SVG"})  # the card clips the y in "days"
    vs.append(image(page, "funnel", 122, 460, 528, 272, "Stage Funnel SVG"))
    vs.append(image(page, "cycle", 122, 806, 528, 190, "Sales Cycle SVG"))
    vs.append(image(page, "lost", 752, 462, 464, 282, "Lost Reasons SVG"))
    vs.append(image(page, "callout", 752, 764, 464, 200, "Loss Callout SVG"))
    vs.append(image(page, "sources", 1318, 462, 480, 254, "Lead Sources SVG"))
    vs.append(image(page, "trend", 1318, 808, 480, 156, "Segment Win Rate SVG"))
    return vs


def accuracy_page(page):
    """Accuracy: can we trust the forecast? Coordinates match accuracy_bg() in backgrounds.py."""
    vs = header(page)
    cells = [
        ("Acc Model Error", "Acc Model Error Note", None),
        ("Acc Within 10", "Acc Within 10 Note", None),
        ("Acc Calibration Gap", "Acc Calibration Note", None),
        ("Acc Retrain Due", "Acc Retrain Note", None),
        ("Acc Model In Use", "Acc Model Note", None),
    ]
    vs += kpi_cells(page, cells, set())
    vs.append(image(page, "methods", 122, 444, 1004, 245, "Acc Method Error SVG"))
    vs.append(image(page, "calibration", 1214, 440, 600, 250, "Acc Calibration SVG"))
    vs.append(image(page, "health", 122, 790, 1000, 170, "Acc Health SVG"))
    vs.append(image(page, "commits", 1216, 796, 540, 188, "Acc Rep Commit SVG"))
    return vs


PAGES = {
    "Forecast": {"builder": forecast_page, "bg": "bg_forecast.png"},
    "Deal Risk": {"builder": risk_page, "bg": "bg_risk.png", "id_key": "Deal risk"},  # id_key keeps the original page id
    "Conversion": {"builder": conversion_page, "bg": "bg_conversion.png"},
    "Accuracy": {"builder": accuracy_page, "bg": "bg_accuracy.png"},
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
        (pdir / "page.json").write_text(json.dumps(page_json(page_id, display, bg), indent=2))
        navs = [nav_button(page_id, f"nav{i}", NAV_X[i], ids[name], name)
                for i, name in enumerate(PAGES) if name != display]  # no button on the current page's own icon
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
