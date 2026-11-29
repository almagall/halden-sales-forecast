"""Page background images (1920x1080) for the Sky theme: frame, panels, static titles and navigation.

Everything here is static: page titles, panel titles and KPI labels never change with the data.
Rendered with Playwright: uv run python -m powerbi_build.backgrounds <out_dir>
"""

from __future__ import annotations

import sys
from pathlib import Path

C = dict(bg="#C9D9EE", frame="#F3F7FC", ink="#15233B", muted="#6B7A92", line="#E2E9F3", blue="#2F7FEA", sky="#38BDF8",
         blob1="#AFC8EA", blob2="#B5DEF3")
ICONS = {
    "grid": '<rect x="3" y="3" width="7" height="7" rx="2"/><rect x="14" y="3" width="7" height="7" rx="2"/><rect x="3" y="14" width="7" height="7" rx="2"/><rect x="14" y="14" width="7" height="7" rx="2"/>',
    "risk": '<path d="M12 3l9 16H3z" fill="none" stroke-width="1.8"/><line x1="12" y1="10" x2="12" y2="14" stroke-width="1.8"/><circle cx="12" cy="17" r="1"/>',
    "funnel": '<path d="M3 4h18l-7 8v6l-4 2v-8z" fill="none" stroke-width="1.8"/>',
    "users": '<circle cx="9" cy="8" r="3.5" fill="none" stroke-width="1.8"/><path d="M2.5 20c.8-3.6 3.4-5.5 6.5-5.5s5.7 1.9 6.5 5.5" fill="none" stroke-width="1.8"/><circle cx="17" cy="9" r="2.6" fill="none" stroke-width="1.6"/><path d="M17 14.5c2.4 0 4 1.5 4.6 4" fill="none" stroke-width="1.6"/>',
    "shield": '<path d="M12 3l8 3v6c0 4.5-3.4 8-8 9-4.6-1-8-4.5-8-9V6z" fill="none" stroke-width="1.8"/><path d="M8.5 12l2.5 2.5 4.5-5" fill="none" stroke-width="1.8"/>',
    # KPI label icons
    "target": '<circle cx="12" cy="12" r="8.5" fill="none" stroke-width="2"/><circle cx="12" cy="12" r="4.5" fill="none" stroke-width="2"/><circle cx="12" cy="12" r="1.2"/>',
    "check": '<circle cx="12" cy="12" r="8.5" fill="none" stroke-width="2"/><path d="M8 12.3l2.7 2.7L16.2 9.5" fill="none" stroke-width="2.2"/>',
    "trend": '<path d="M3.5 16.5l5.5-5.5 4 4 7.5-7.5" fill="none" stroke-width="2.2"/><path d="M15 7.5h5.5V13" fill="none" stroke-width="2.2"/>',
    "range": '<path d="M4 12h16" fill="none" stroke-width="2.2"/><path d="M7.5 8.5L4 12l3.5 3.5M16.5 8.5L20 12l-3.5 3.5" fill="none" stroke-width="2.2"/>',
    "layers": '<path d="M12 4l8.5 4.5L12 13 3.5 8.5z" fill="none" stroke-width="2"/><path d="M3.5 12.5L12 17l8.5-4.5M3.5 16.5L12 21l8.5-4.5" fill="none" stroke-width="2"/>',
    "calendar": '<rect x="3.5" y="5" width="17" height="15" rx="3" fill="none" stroke-width="2"/><path d="M3.5 10h17M8 3v4M16 3v4" fill="none" stroke-width="2"/>',
    "spark": '<path d="M12 3v4M12 17v4M3 12h4M17 12h4M6 6l2.5 2.5M15.5 15.5L18 18M6 18l2.5-2.5M15.5 8.5L18 6" fill="none" stroke-width="2"/>',
    "alert": '<circle cx="12" cy="12" r="8.5" fill="none" stroke-width="2"/><path d="M12 7.5v5.5" fill="none" stroke-width="2.2"/><circle cx="12" cy="16.3" r="1.2"/>',
    "down": '<path d="M3.5 7.5l5.5 5.5 4-4 7.5 7.5" fill="none" stroke-width="2.2"/><path d="M15 16.5h5.5V11" fill="none" stroke-width="2.2"/>',
    "trophy": '<path d="M7 4h10v5a5 5 0 0 1-10 0z" fill="none" stroke-width="2"/><path d="M7 6H4a3 3 0 0 0 3 4M17 6h3a3 3 0 0 1-3 4M12 14v4M8 20h8" fill="none" stroke-width="2"/>',
    "clock": '<circle cx="12" cy="12" r="8.5" fill="none" stroke-width="2"/><path d="M12 7v5l3.5 2" fill="none" stroke-width="2"/>',
    "tag": '<path d="M3.5 12V4h8l9 9-8 8z" fill="none" stroke-width="2"/><circle cx="8" cy="8" r="1.5"/>',
    "plus": '<circle cx="12" cy="12" r="8.5" fill="none" stroke-width="2"/><path d="M12 8v8M8 12h8" fill="none" stroke-width="2.2"/>',
    "x": '<circle cx="12" cy="12" r="8.5" fill="none" stroke-width="2"/><path d="M9 9l6 6M15 9l-6 6" fill="none" stroke-width="2.2"/>',
    "flag": '<path d="M5 21V4M5 4h11l-2 4 2 4H5" fill="none" stroke-width="2"/>',
}
NAV = [("grid", "Forecast"), ("risk", "Deal Risk"), ("funnel", "Conversion"), ("shield", "Accuracy")]  # Rep coaching dropped (see docs)
NAV_X = [1564 + i * 64 for i in range(len(NAV))]  # icon buttons, 50 px circles, right-aligned to the frame


def icon(name, col, size=22):
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="{col}" stroke="{col}" '
            f'stroke-linecap="round" stroke-linejoin="round">{ICONS[name]}</svg>')


CSS = f"""*{{box-sizing:border-box;margin:0;padding:0}}
body{{width:1920px;height:1080px;background:{C['bg']};font-family:'Segoe UI','Inter',sans-serif;color:{C['ink']};position:relative;overflow:hidden}}
.a{{position:absolute}}
.blob1{{left:-160px;top:620px;width:620px;height:620px;border-radius:50%;background:{C['blob1']}}}
.blob2{{right:-120px;top:-200px;width:560px;height:560px;border-radius:50%;background:{C['blob2']}}}
.win{{left:48px;top:44px;width:1824px;height:992px;background:{C['frame']};border-radius:40px;box-shadow:0 30px 80px rgba(40,100,190,.18);border:1px solid #fff}}
.logo{{left:86px;top:74px;width:62px;height:62px;border-radius:50%;background:{C['blue']};display:grid;place-items:center;box-shadow:0 10px 24px rgba(40,100,190,.45)}}
.title{{left:168px;top:85px;font-size:30px;font-weight:600;line-height:40px}} .subt{{left:170px;top:120px;font-size:14px;color:{C['muted']}}}
.pill{{height:44px;border-radius:999px;background:#fff;box-shadow:0 6px 16px rgba(40,100,190,.12)}}
.nav{{width:50px;height:50px;border-radius:50%;background:#fff;display:grid;place-items:center;box-shadow:0 6px 16px rgba(40,100,190,.14)}}
.nav.on{{background:{C['sky']};box-shadow:0 8px 20px rgba(56,189,248,.6)}}
.card{{background:#fff;border-radius:28px;box-shadow:0 14px 40px rgba(40,100,190,.10)}}
.strip{{display:flex}} .cell{{flex:1;border-right:1px solid {C['line']};position:relative}} .cell:last-child{{border:none}}
.klab{{position:absolute;left:0;right:0;top:12px;display:flex;justify-content:center;align-items:center;gap:9px;font-size:12.5px;font-weight:600;letter-spacing:.09em;text-transform:uppercase;color:{C['muted']}}}
.chip{{width:24px;height:24px;border-radius:8px;background:#EAF2FD;display:grid;place-items:center}}
.rule{{position:absolute;left:56px;right:56px;top:98px;border-top:1px solid {C['line']}}}
.pt{{font-size:20px;font-weight:600}} .ps{{font-size:13px;color:{C['muted']};margin-top:4px}}
.sec{{font-size:15px;font-weight:600}}
.lg{{display:flex;gap:22px;font-size:13px;color:{C['muted']}}} .lg span{{display:flex;align-items:center;gap:8px}} .lg i{{display:inline-block}}
"""


def frame(page_icon, title, subtitle, active, pills):
    nav = "".join(
        f'<div class="a nav {"on" if n == active else ""}" style="left:{x}px;top:80px">{icon(k, "#fff" if n == active else C["blue"])}</div>'
        for (k, n), x in zip(NAV, NAV_X))
    pill_html = "".join(f'<div class="a pill" style="left:{x}px;top:86px;width:{w}px"></div>' for x, w in pills)
    # the first pill holds the as-of week dropdown: label it inside the pill
    pill_html += (f'<div class="a" style="left:{pills[0][0] + 20}px;top:99px;font-size:11.5px;font-weight:600;'
                  f'letter-spacing:.08em;text-transform:uppercase;color:{C["muted"]}">As of week</div>')
    return (f'<div class="a blob1"></div><div class="a blob2"></div><div class="a win"></div>'
            f'<div class="a logo">{icon(page_icon, "#fff", 26)}</div><div class="a title">{title}</div>'  # no page subtitle (removed Nov 2026)
            f'{pill_html}{nav}')


def kpi_strip(labels=None, n=5):
    """labels: [(icon, text)] draws the label row; labels=None leaves it to the cards' own titles (native)."""
    if labels is None:
        cells = "".join('<div class="cell"><div class="klab"></div><div class="rule"></div></div>' for _ in range(n))
        return f'<div class="a card strip" style="left:86px;top:176px;width:1748px;height:150px">{cells}</div>'
    cells = "".join(f'<div class="cell"><div class="klab"><div class="chip">{icon(ic, C["blue"], 14)}</div>{lab}</div>'
                    f'<div class="rule"></div></div>' for ic, lab in labels)
    return f'<div class="a card strip" style="left:86px;top:176px;width:1748px;height:150px">{cells}</div>'


def panel(x, y, w, h, title="", sub="", extra=""):
    t = f'<div class="pt">{title}</div><div class="ps">{sub}</div>' if title else ""
    return f'<div class="a card" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;padding:30px 36px">{t}{extra}</div>'


def forecast_bg():
    body = frame("grid", "Forecast", "Will we hit the quarter?", "Forecast", [(680, 270), (964, 116)])  # team buttons draw their own pills
    body += kpi_strip(n=4)  # KPI labels are the cards' own titles
    body += panel(86, 356, 1170, 642)  # titles are on the visuals
    body += panel(1288, 356, 546, 642)
    return body


def risk_bg():
    body = frame("risk", "Deal Risk", "Which deals need attention?", "Deal Risk", [(680, 270), (964, 116)])
    body += kpi_strip([("calendar", "Dated this quarter"), ("spark", "Model expects"), ("alert", "Late stage, low chance"),
                       ("down", "Slipped this week"), ("flag", "Hygiene flags")])
    body += panel(86, 356, 1170, 642, "Deals to review",
                  "Late-stage deals dated this quarter in the Low band (under 36% chance) · largest first")
    body += panel(1288, 356, 546, 642, "Dated vs expected", "This quarter, by stage",
                  '<div class="a pt" style="left:36px;top:376px">CRM hygiene</div>'
                  '<div class="a ps" style="left:36px;top:406px">Open deals dated this quarter with each flag</div>')
    return body


def conversion_bg():
    body = frame("funnel", "Conversion", "Where are deals leaking?", "Conversion", [(680, 270), (964, 116)])
    body += kpi_strip([("trophy", "Win rate (QTD)"), ("clock", "Median cycle (won)"), ("tag", "Avg won deal (QTD)"),
                       ("plus", "New pipeline (QTD)"), ("x", "Deals lost (QTD)")])
    body += panel(86, 356, 600, 642, "Stage conversion", "How many of every 100 qualified deals reach each stage, quarter to date",
                  '<div class="a pt" style="left:36px;top:400px">Sales cycle</div>'
                  '<div class="a ps" style="left:36px;top:430px">Days from created to won, won deals in the last 4 quarters</div>')
    body += panel(718, 356, 532, 642, "Why deals are lost", "Lost deals by reason and the stage they reached, quarter to date")
    body += panel(1282, 356, 552, 642, "Lead sources", "Where new deals come from, and how each converts",
                  '<div class="a pt" style="left:36px;top:386px">Win rate by segment</div>'
                  '<div class="a ps" style="left:36px;top:414px">Closed deals this quarter so far vs the same point, last 4 quarters</div>')
    return body


def accuracy_bg():
    body = frame("shield", "Accuracy", "Can we trust the forecast?", "Accuracy", [(680, 270), (964, 116)])
    body += kpi_strip([("target", "Typical model error"), ("check", "Weeks within ±10%"), ("layers", "Calibration gap (50%+)"),
                       ("alert", "Retrain due"), ("shield", "Model in use")])
    body += panel(86, 356, 1074, 334, "Forecast error by method",
                  "Average error by week of quarter, quarters finished before this week · lower is better")
    body += panel(1180, 356, 654, 334, "Calibration", "Model’s chance vs how often deals won, finished quarters · company-wide")
    body += panel(86, 706, 1074, 292, "Model health", "Weekly checks that trigger a retrain · company-wide")
    body += panel(1180, 706, 654, 292, "Rep commit bias", "Commit at this point vs what closed, last 4 quarters · red = 25%+ off")
    return body


def deal_bg():
    """Deal detail drill-through: back arrow in place of the page icon; the title is a visual (it depends on the deal)."""
    ICONS.setdefault("back", '<path d="M14.5 5l-7 7 7 7" fill="none" stroke-width="2.4"/>')
    body = frame("back", "", "", "", [(1010, 270), (1294, 116)])
    body += kpi_strip([("target", "Win this quarter"), ("down", "Chance it slips"), ("tag", "$ at risk"),
                       ("calendar", "Close date"), ("clock", "Days since last activity")])
    legend = ('<div class="a lg" style="right:36px;top:34px"><span><i style="width:22px;border-top:3px solid #2F7FEA"></i>Win this quarter</span>'
              '<span><i style="width:22px;border-top:2px dashed #E8607A"></i>Chance it slips to a later quarter</span></div>')
    body += panel(86, 356, 1148, 642, "Chance over time", "Each week up to the selected week · dashed line = entered current stage", legend)
    body += panel(1254, 356, 580, 192, "Why the model says so", "Top reasons behind this week’s score")
    body += panel(1254, 560, 580, 210, "Hygiene flags", "As of the selected week")
    body += panel(1254, 782, 580, 216, "Recent activity", "Last 5 touches up to the selected week")
    return body


PAGES = {"bg_deal.png": deal_bg, "bg_forecast.png": forecast_bg, "bg_risk.png": risk_bg, "bg_conversion.png": conversion_bg, "bg_accuracy.png": accuracy_bg}


def render(out_dir: Path):
    from playwright.sync_api import sync_playwright

    out_dir.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1920, "height": 1080}, device_scale_factor=2)  # 3840x2160: stays sharp on high-DPI screens
        for name, fn in PAGES.items():
            pg.set_content(f"<!doctype html><html><head><meta charset='utf-8'><style>{CSS}</style></head><body>{fn()}</body></html>")
            pg.wait_for_timeout(150)
            pg.screenshot(path=str(out_dir / name))
        b.close()


if __name__ == "__main__":
    render(Path(sys.argv[1] if len(sys.argv) > 1 else "outputs/backgrounds"))
