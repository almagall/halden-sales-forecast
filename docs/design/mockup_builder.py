"""Second round: 'designed' Power BI mockups (frame background + layered panels + SVG-measure visuals)."""
import random
from pathlib import Path

OUT = Path(__file__).parent
W, H = 1920, 1080

T = {
    "glacier": dict(
        bg="#0F1115", frame="#1C1E24", rail="#25272E", card="#2A2C34", deep="#0A0B0D", text="#F1F4F7", muted="#8D93A1",
        line="#363945", accent="#BDEFF4", accent2="#A9C3FF", alert="#F48FD6", good="#93F0CC", warn="#F7D58B", slab="#CDEFF3",
        on_accent="#0F1115", radius=28, font="Inter", light=True),
    "lavender": dict(
        bg="#E7E5F6", frame="#F6F5FC", rail="#FFFFFF", card="#FFFFFF", deep="#FFFFFF", text="#22213A", muted="#7E7B98",
        line="#E7E4F4", accent="#7A6AF0", accent2="#79B4F6", alert="#E46CB4", good="#2EC4A0", warn="#E9A23B", slab="#D9D3FB",
        on_accent="#FFFFFF", radius=26, font="Inter", light=False, blob1="#D7D0FB", blob2="#D3E6FC", shadow="90,70,200", glow2="121,180,246"),
    "sky": dict(
        bg="#C9D9EE", frame="#F3F7FC", rail="#FFFFFF", card="#FFFFFF", deep="#FFFFFF", text="#15233B", muted="#6B7A92",
        line="#E2E9F3", accent="#2F7FEA", accent2="#38BDF8", alert="#E8607A", good="#1FB394", warn="#E9A23B", slab="#D3E4F8",
        on_accent="#FFFFFF", radius=26, font="Inter", light=False, blob1="#AFC8EA", blob2="#B5DEF3", shadow="40,100,190", glow2="56,189,248"),
    "indigo": dict(
        bg="#0B0C20", frame="#11132B", rail="#0E1026", card="#181A38", deep="#14163199", text="#ECEBFF", muted="#8A89B4",
        line="#26285099", accent="#8E7CFF", accent2="#5EEAD4", alert="#FF6F9C", good="#5EEAD4", warn="#FFC46B", slab="#1D1F45",
        on_accent="#0B0C20", radius=22, font="Inter", light=True),
}

ICONS = {
    "grid": '<rect x="3" y="3" width="7" height="7" rx="2"/><rect x="14" y="3" width="7" height="7" rx="2"/><rect x="3" y="14" width="7" height="7" rx="2"/><rect x="14" y="14" width="7" height="7" rx="2"/>',
    "risk": '<path d="M12 3l9 16H3z" fill="none" stroke-width="1.8"/><line x1="12" y1="10" x2="12" y2="14" stroke-width="1.8"/><circle cx="12" cy="17" r="1"/>',
    "funnel": '<path d="M3 4h18l-7 8v6l-4 2v-8z" fill="none" stroke-width="1.8"/>',
    "users": '<circle cx="9" cy="8" r="3.5" fill="none" stroke-width="1.8"/><path d="M2.5 20c.8-3.6 3.4-5.5 6.5-5.5s5.7 1.9 6.5 5.5" fill="none" stroke-width="1.8"/><circle cx="17" cy="9" r="2.6" fill="none" stroke-width="1.6"/><path d="M17 14.5c2.4 0 4 1.5 4.6 4" fill="none" stroke-width="1.6"/>',
    "shield": '<path d="M12 3l8 3v6c0 4.5-3.4 8-8 9-4.6-1-8-4.5-8-9V6z" fill="none" stroke-width="1.8"/><path d="M8.5 12l2.5 2.5 4.5-5" fill="none" stroke-width="1.8"/>',
}
EXTRA = {}
PAGE_INFO = {"Forecast": ("grid", "Will we hit the quarter?"), "Deal risk": ("risk", "Which deals need attention?"), "Conversion": ("funnel", "Where are deals leaking?"), "Rep coaching": ("users", "Who needs help, and with what?"), "Model trust": ("shield", "Why believe the forecast?"), "Deal detail": ("risk", "Why is this deal scored this way?")}
PAGES = [("grid", "Forecast"), ("risk", "Deal risk"), ("funnel", "Conversion"), ("users", "Rep coaching"), ("shield", "Model trust")]


def icon(name, color, size=26):
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="{color}" stroke="{color}" '
            f'stroke-linecap="round" stroke-linejoin="round">{ICONS[name]}</svg>')


# ------------------------------------------------------------- small "SVG measure" visuals
def dots(t, frac, color, n=10, r=8, gap=6):
    out = [f'<svg width="{n*(2*r+gap)}" height="{2*r+4}">']
    for i in range(n):
        cx = r + 2 + i * (2 * r + gap)
        full = i < round(frac * n)
        out.append(f'<ellipse cx="{cx}" cy="{r+2}" rx="{r+1}" ry="{r-1.5}" fill="{color if full else "none"}" stroke="{color}" stroke-width="1.6"/>')
    return "".join(out) + "</svg>"


def ring(t, frac, size=210, segs=40, label="58%", sub="chance to hit quota"):
    import math
    c = size / 2
    out = [f'<svg width="{size}" height="{size}">']
    if not t["light"] is False:
        out.append('<defs><filter id="rg" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="2.4" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter></defs>')
    for i in range(segs):
        a = -math.pi / 2 + 2 * math.pi * i / segs
        r1, r2 = c - 22, c - 6
        on = i < frac * segs
        col = t["accent"] if on else t["line"]
        f = 'filter="url(#rg)"' if on and t["light"] else ""
        out.append(f'<line x1="{c+r1*math.cos(a):.1f}" y1="{c+r1*math.sin(a):.1f}" x2="{c+r2*math.cos(a):.1f}" y2="{c+r2*math.sin(a):.1f}" '
                   f'stroke="{col}" stroke-width="5" stroke-linecap="round" {f}/>')
    out.append(f'<text x="{c}" y="{c+8}" text-anchor="middle" fill="{t["text"]}" font-family="Inter" font-weight="300" font-size="48">{label}</text>')
    out.append(f'<text x="{c}" y="{c+34}" text-anchor="middle" fill="{t["muted"]}" font-family="Inter" font-size="13">{sub}</text>')
    return "".join(out) + "</svg>"


def tri(up, good, t):
    col = t["good"] if good else t["alert"]
    pts = "0,9 6,0 12,9" if up else "0,0 12,0 6,9"
    return f'<svg width="12" height="10" style="margin-left:10px"><polygon points="{pts}" fill="{col}"/></svg>'


def trend(t, w, h, glow=True):
    weeks, cur = 13, 7
    pl, pr, pt, pb = 58, 20, 18, 36
    iw, ih = w - pl - pr, h - pt - pb
    lo, hi = 6.5, 12.5
    sx = lambda i: pl + iw * i / (weeks - 1)
    sy = lambda v: pt + ih * (1 - (v - lo) / (hi - lo))
    p50 = [9.9, 9.7, 9.6, 9.5, 9.4, 9.3, 9.28]
    p10 = [7.2, 7.25, 7.3, 7.35, 7.4, 7.43, 7.46]
    p90 = [12.2, 12.0, 11.85, 11.7, 11.55, 11.45, 11.38]
    crm = [10.9, 10.85, 10.8, 10.7, 10.75, 10.7, 10.65]
    com = [9.6, 9.8, 9.9, 10.1, 10.0, 10.2, 10.3]
    xs = [sx(i) for i in range(cur)]

    def smooth(ys):
        pts = list(zip(xs, ys))
        d = f"M{pts[0][0]:.1f},{pts[0][1]:.1f}"
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            mx = (x0 + x1) / 2
            d += f" C{mx:.1f},{y0:.1f} {mx:.1f},{y1:.1f} {x1:.1f},{y1:.1f}"
        return d

    o = [f'<svg width="{w}" height="{h}" font-family="Inter">',
         '<defs><filter id="gl" x="-20%" y="-50%" width="140%" height="200%"><feGaussianBlur stdDeviation="4" result="b"/>'
         '<feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter></defs>']
    for v in [7, 8, 9, 10, 11, 12]:
        o.append(f'<line x1="{pl}" x2="{w-pr}" y1="{sy(v)}" y2="{sy(v)}" stroke="{t["line"]}" stroke-dasharray="2 6"/>')
        o.append(f'<text x="{pl-14}" y="{sy(v)+4}" fill="{t["muted"]}" font-size="13" text-anchor="end">${v}M</text>')
    for i in range(weeks):
        o.append(f'<text x="{sx(i)}" y="{h-10}" fill="{t["muted"] if i < cur else t["line"]}" font-size="13" text-anchor="middle">W{i+1}</text>')
    hi_d = " ".join(f"L{x:.1f},{sy(v):.1f}" for x, v in zip(xs, p90))
    lo_d = " ".join(f"L{x:.1f},{sy(v):.1f}" for x, v in zip(reversed(xs), reversed(p10)))
    o.append(f'<path d="M{xs[0]},{sy(p90[0])} {hi_d} {lo_d} Z" fill="{t["accent"]}" opacity="{0.10 if t["light"] else 0.14}"/>')
    q = sy(8.91)
    o.append(f'<line x1="{pl}" x2="{w-pr}" y1="{q}" y2="{q}" stroke="{t["alert"]}" stroke-width="1.5" stroke-dasharray="6 6" opacity=".8"/>')
    o.append(f'<text x="{w-pr}" y="{q-10}" fill="{t["alert"]}" font-size="13" text-anchor="end">Quota $8.91M</text>')
    o.append(f'<path d="{smooth([sy(v) for v in crm])}" fill="none" stroke="{t["muted"]}" stroke-width="2" stroke-dasharray="7 6"/>')
    o.append(f'<path d="{smooth([sy(v) for v in com])}" fill="none" stroke="{t["accent2"]}" stroke-width="2" stroke-dasharray="1 6" stroke-linecap="round"/>')
    f = 'filter="url(#gl)"' if glow and t["light"] else ""
    o.append(f'<path d="{smooth([sy(v) for v in p50])}" fill="none" stroke="{t["accent"]}" stroke-width="3.5" {f}/>')
    for x, v in zip(xs, p50):
        o.append(f'<circle cx="{x}" cy="{sy(v)}" r="6" fill="{t["card"]}" stroke="{t["accent"]}" stroke-width="2.5" {f}/>')
    lx, ly = xs[-1], sy(p50[-1])
    o.append(f'<circle cx="{lx}" cy="{ly}" r="14" fill="{t["accent"]}" opacity=".18"/>')
    o.append(f'<text x="{lx+22}" y="{ly+6}" fill="{t["text"]}" font-size="18" font-weight="600">$9.28M</text>')
    o.append(f'<line x1="{xs[-1]}" x2="{xs[-1]}" y1="{pt}" y2="{h-pb}" stroke="{t["line"]}"/>')
    o.append(f'<text x="{xs[-1]+12}" y="{pt+14}" fill="{t["muted"]}" font-size="12">Today</text>')
    return "".join(o) + "</svg>"


def stepper(t, w, cur=7, total=13):
    o = [f'<svg width="{w}" height="70" font-family="Inter">',
         '<defs><filter id="sg" x="-100%" y="-100%" width="300%" height="300%"><feGaussianBlur stdDeviation="5" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter></defs>']
    pad = 16
    sx = lambda i: pad + (w - 2 * pad) * i / (total - 1)
    o.append(f'<line x1="{sx(0)}" x2="{sx(total-1)}" y1="26" y2="26" stroke="{t["line"]}" stroke-width="3"/>')
    o.append(f'<line x1="{sx(0)}" x2="{sx(cur-1)}" y1="26" y2="26" stroke="{t["accent"]}" stroke-width="3"/>')
    for i in range(total):
        x = sx(i)
        if i < cur - 1:
            o.append(f'<circle cx="{x}" cy="26" r="7" fill="{t["accent"]}"/>')
        elif i == cur - 1:
            o.append(f'<circle cx="{x}" cy="26" r="13" fill="{t["accent"]}" opacity=".25" filter="url(#sg)"/><circle cx="{x}" cy="26" r="9" fill="{t["accent"]}" filter="url(#sg)"/>')
        else:
            o.append(f'<circle cx="{x}" cy="26" r="7" fill="{t["card"]}" stroke="{t["line"]}" stroke-width="2"/>')
        if i in (0, cur - 1, total - 1):
            o.append(f'<text x="{x}" y="62" text-anchor="middle" fill="{t["text"] if i==cur-1 else t["muted"]}" font-size="13">W{i+1}</text>')
    return "".join(o) + "</svg>"


def scatter(t, w, h):
    random.seed(4)
    pl, pr, pt, pb = 58, 16, 14, 34
    iw, ih = w - pl - pr, h - pt - pb
    o = [f'<svg width="{w}" height="{h}" font-family="Inter">']
    for v in [0, .25, .5, .75, 1]:
        x = pl + iw * v
        o.append(f'<line x1="{x}" x2="{x}" y1="{pt}" y2="{pt+ih}" stroke="{t["line"]}" stroke-dasharray="2 6"/>')
        o.append(f'<text x="{x}" y="{h-8}" fill="{t["muted"]}" font-size="12" text-anchor="middle">{int(v*100)}%</text>')
    for v, lab in [(0, "$0"), (.5, "$150K"), (1, "$300K")]:
        o.append(f'<text x="{pl-10}" y="{pt+ih*(1-v)+4}" fill="{t["muted"]}" font-size="12" text-anchor="end">{lab}</text>')
    for _ in range(80):
        p = min(.97, max(.03, random.betavariate(1.6, 2.0)))
        a = min(random.lognormvariate(10.6, .75), 290000)
        x, y = pl + iw * p, pt + ih * (1 - a / 300000)
        c = t["alert"] if p < .355 else (t["accent2"] if p < .745 else t["good"])
        r = 4 + 9 * (a / 300000) ** .5
        o.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" fill="{c}" fill-opacity=".35" stroke="{c}" stroke-width="1.4"/>')
    return "".join(o) + "</svg>"


DEALS = [("Brightline Logistics", "Forklift fleet", "J. Ortiz", "Negotiation", 286, .31, -9, .62, "No decision maker engaged"),
         ("Corvane Foods", "Conveyor line", "P. Walsh", "Proposal", 242, .22, -4, .48, "No activity in 19 days"),
         ("Mesa Cold Storage", "Fleet lease", "D. Okafor", "Proposal", 164, .27, 3, .41, "Close date pushed twice"),
         ("Tidewater Supply", "Pallet racking", "A. Patel", "Negotiation", 151, .58, 6, .22, "3 contacts engaged"),
         ("Granite Peak Mfg", "Reach trucks", "R. Novak", "Proposal", 138, .34, -11, .55, "Only 1 contact engaged"),
         ("Harbor Point Retail", "Dock levelers", "S. Kim", "Discovery", 122, .12, -2, .71, "Close date passed"),
         ("Orchid Lane Dist.", "Service plan", "L. Chen", "Negotiation", 96, .66, 4, .18, "Buyer replied 6× in 30 days"),
         ("Summit Ridge Co", "Telematics retrofit", "M. Reyes", "Proposal", 88, .29, -6, .45, "No buyer replies in 30 days"),
         ("Westgate Foods", "Lithium upgrade", "T. Brooks", "Discovery", 74, .17, 0, .66, "No next step logged")]


def band(t, p):
    return t["alert"] if p < .355 else (t["accent2"] if p < .745 else t["good"])


# ------------------------------------------------------------- shared css
def base_css(t):
    return f"""*{{box-sizing:border-box;margin:0;padding:0}}
body{{width:{W}px;height:{H}px;background:{t['bg']};color:{t['text']};font-family:'{t['font']}';overflow:hidden;position:relative}}
.abs{{position:absolute}}
.lbl{{font-size:13px;color:{t['muted']}}}
.thin{{font-weight:300;letter-spacing:-1px}}
.pos{{color:{t['good']}}} .neg{{color:{t['alert']}}}
table{{border-collapse:collapse;width:100%;table-layout:fixed}}
th{{font-size:12px;color:{t['muted']};font-weight:500;text-align:left;padding:0 8px 12px;letter-spacing:.6px;text-transform:uppercase;white-space:nowrap}}
td{{padding:12px 8px;border-top:1px solid {t['line']};font-size:14px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
.r{{text-align:right}} .tight td{{padding:13px 8px}}
"""


# ============================================================= theme 1: GLACIER (ref: dark frame + ice slab)
def glacier(page):
    t = T["glacier"]
    css = base_css(t) + f"""
.frame{{left:36px;top:36px;width:1848px;height:1008px;background:{t['frame']};border-radius:44px;overflow:hidden}}
.slab{{right:0;top:0;width:560px;height:1008px;background:{t['slab']};border-radius:0 44px 44px 150px}}
.rail{{left:64px;top:76px;width:86px;height:928px;background:{t['rail']};border-radius:30px;display:flex;flex-direction:column;align-items:center;padding-top:44px;gap:44px}}
.rail .on{{position:relative}} .rail .on:before{{content:'';position:absolute;left:-30px;top:-8px;width:4px;height:42px;background:{t['accent']};border-radius:4px;box-shadow:0 0 12px {t['accent']}}}
.title{{left:200px;top:96px;font-size:46px;font-weight:600;letter-spacing:-.5px}}
.subt{{left:202px;top:158px;font-size:16px;color:{t['muted']}}}
.slc{{top:110px;display:flex;gap:30px;left:820px}}
.slc div{{border-left:2px solid {t['text']};padding:2px 0 2px 12px;font-size:14px;color:{t['muted']}}} .slc div b{{display:block;color:{t['text']};font-size:15px;font-weight:600;margin-top:2px}}
.kpi{{background:{t['deep']};border-radius:24px;padding:24px 26px;width:261px;height:178px}}
.kpi .h{{text-align:center;font-size:14px;color:{t['muted']}}} .kpi .v{{text-align:center;font-size:34px;font-weight:600;margin:6px 0 14px;padding-bottom:12px;border-bottom:1px solid #2B2E36}}
.kpi .d{{display:flex;justify-content:space-between;font-size:13px;color:{t['muted']};margin-top:8px;align-items:center}} .kpi .d b{{font-weight:500;color:{t['text']};margin-left:auto}}
.panel{{background:{t['card']};border-radius:32px}}
.ptitle{{font-size:22px;font-weight:600}} .psub{{font-size:13px;color:{t['muted']};font-style:italic;margin-top:4px}}
.tile{{width:154px;height:128px;border-radius:20px;background:{t['rail']};border:3px solid #8FB9BF55;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:10px;font-size:14px;color:{t['muted']}}}
.tile b{{font-size:26px;color:{t['text']};font-weight:500}} .tile.on{{background:{t['deep']};border-color:{t['accent']};color:{t['accent']}}}
.chip{{border-left:2px solid {t['text']};padding:0 0 0 10px;font-size:13px;color:{t['muted']};display:flex;align-items:center;gap:8px}}
.row{{display:flex;align-items:center;justify-content:space-between}}
"""
    rail = "".join(f'<div class="{"on" if n == page else ""}">{icon(k, t["accent"] if n == page else t["muted"])}</div>' for k, n in PAGES)
    rail += f'<div style="margin-top:auto;margin-bottom:40px;color:{t["muted"]};font-size:22px;letter-spacing:3px">•••</div>'
    head = (f'<div class="abs frame"><div class="abs slab"></div></div><div class="abs rail">{rail}</div>'
            f'<div class="abs" style="left:1600px;top:58px;width:200px;height:20px"></div>')
    slc = ('<div class="abs slc"><div>As of week<b>Nov 16, 2026</b></div><div>Quarter<b>Q4 2026</b></div>'
           '<div>Week<b>7 of 13</b></div></div>')
    tiles = (f'<div class="abs" style="left:1376px;top:84px;display:flex;gap:14px">'
             f'<div class="tile on">{icon("grid", t["accent"], 22)}<b>All</b></div>'
             f'<div class="tile">{icon("users", t["muted"], 22)}<b>East</b></div>'
             f'<div class="tile">{icon("users", t["muted"], 22)}<b>West</b></div></div>')
    if page == "Forecast":
        k = [("Won to date", "$3.38M", [("vs pace", "−$1.08M", False, False), ("vs last wk", "+$0.42M", True, True)]),
             ("Forecast P50", "$9.28M", [("vs quota", "+4.2%", True, True), ("vs last wk", "−0.2%", False, False)]),
             ("Range P10–P90", "$7.5–11.4M", [("width", "±21%", False, True), ("vs last wk", "−3.1%", False, True)]),
             ("Pipeline coverage", "2.6×", [("of gap", "$5.53M", True, True), ("vs last wk", "−0.1×", False, False)])]
        kp = "".join(
            f'<div class="kpi"><div class="h">{h}</div><div class="v">{v}</div>' +
            "".join(f'<div class="d"><span>{a}</span><b>{b}</b>{tri(up, good, t)}</div>' for a, b, up, good in d) + "</div>"
            for h, v, d in k)
        body = f"""
<div class="abs" style="left:200px;top:226px;display:flex;gap:18px">{kp}</div>
<div class="abs panel" style="left:200px;top:432px;width:1098px;height:574px;padding:34px 40px">
 <div class="row"><div><div class="ptitle">Forecast by week</div><div class="psub">Model vs CRM stage-weighted vs rep commit</div></div>
 <div style="display:flex;gap:34px"><span class="chip"><i style="width:18px;border-top:3px solid {t['accent']}"></i>Model P50</span>
 <span class="chip"><i style="width:18px;border-top:2px dashed {t['muted']}"></i>CRM</span><span class="chip"><i style="width:18px;border-top:2px dotted {t['accent2']}"></i>Commit</span></div></div>
 <div style="margin-top:22px">{trend(t, 1018, 440)}</div></div>
<div class="abs panel" style="left:1376px;top:250px;width:478px;height:756px;padding:34px 36px;box-shadow:-18px 18px 0 #A8C6CB55">
 <div class="row"><div class="ptitle">Quarter outlook</div><div class="psub">as of week 7</div></div>
 <div style="display:flex;justify-content:center;margin:20px 0 6px">{ring(t, .58, 230)}</div>
 <div style="margin-top:8px">{stepper(t, 404)}</div>
 <div style="margin-top:16px;font-size:16px;font-weight:600">Forecast by team</div>
 {"".join(f'<div style="margin-top:20px"><div class="row" style="font-size:15px;margin-bottom:10px"><span>{n}</span><span class="lbl">{a} / {b}</span><b style="color:{c};font-size:20px;font-weight:500">{p:.0%}</b></div>{dots(t, p if p<1 else 1, c, 12, 9, 7)}</div>' for n,a,b,p,c in [("East","$4.4M","$4.0M",1.10,t["accent"]),("West","$4.9M","$4.9M",0.99,t["accent"])])}
 <div style="margin-top:30px;font-size:16px;font-weight:600">Where P50 comes from</div>
 <div style="display:flex;height:14px;gap:3px;margin-top:14px;border-radius:7px;overflow:hidden"><i style="flex:3.38;background:{t['accent']}"></i><i style="flex:5.01;background:{t['accent2']}"></i><i style="flex:.89;background:{t['line']}"></i></div>
 <div class="row lbl" style="margin-top:10px"><span>Won $3.38M</span><span>Open $5.01M</span><span>New $0.89M</span></div>
</div>"""
    else:
        rows = "".join(
            f'<tr><td><b style="font-weight:600">{c}</b><div class="lbl" style="margin-top:2px">{p} · {r}</div></td><td>{s}</td><td class="r">${a}K</td>'
            f'<td>{dots(t, pr, band(t, pr), 10, 6, 4)}</td><td class="r" style="color:{band(t, pr)};font-size:18px">{pr:.0%}</td>'
            f'<td class="r {"pos" if w > 0 else "neg" if w < 0 else ""}">{w:+d}</td><td class="r">{sl:.0%}</td><td class="lbl" style="font-size:14px">{why}</td></tr>'
            for c, p, r, s, a, pr, w, sl, why in DEALS[:7])
        k = [("Open pipeline", "$18.4M", [("deals", "302", True, True), ("vs last wk", "+$0.6M", True, True)]),
             ("$ at risk this qtr", "$6.12M", [("of pipeline", "33%", True, False), ("vs last wk", "+$0.41M", True, False)]),
             ("Low-band deals", "94", [("value", "$5.7M", True, False), ("vs last wk", "+7", True, False)]),
             ("Hygiene flags", "47", [("of deals", "16%", True, False), ("vs last wk", "−5", False, True)])]
        kp = "".join(
            f'<div class="kpi"><div class="h">{h}</div><div class="v">{v}</div>' +
            "".join(f'<div class="d"><span>{a}</span><b>{b}</b>{tri(up, good, t)}</div>' for a, b, up, good in d) + "</div>"
            for h, v, d in k)
        flags = [("No activity 14+ days", 21), ("Close date passed", 14), ("Pushed 2+ times", 12), ("Stuck in stage", 9), ("No next step", 18)]
        fl = "".join(f'<div style="margin-top:16px"><div class="row" style="font-size:14px;margin-bottom:8px"><span>{n}</span><b style="font-weight:500">{v}</b></div>{dots(t, v/21, t["alert"], 14, 6, 6)}</div>' for n, v in flags)
        body = f"""
<div class="abs" style="left:200px;top:226px;display:flex;gap:18px">{kp}</div>
<div class="abs panel" style="left:200px;top:432px;width:1098px;height:574px;padding:30px 34px">
 <div class="row" style="margin-bottom:18px"><div><div class="ptitle">Deals to review</div><div class="psub">sorted by $ at risk this quarter</div></div></div>
 <table><colgroup><col style="width:24%"><col style="width:11%"><col style="width:8%"><col style="width:15%"><col style="width:7%"><col style="width:6%"><col style="width:6%"><col style="width:23%"></colgroup>
 <tr><th>Deal</th><th>Stage</th><th class="r">Amount</th><th>Win this quarter</th><th></th><th class="r">Δ wk</th><th class="r">Slip</th><th>Top reason</th></tr>{rows}</table></div>
<div class="abs panel" style="left:1376px;top:250px;width:478px;height:756px;padding:34px 36px;box-shadow:-18px 18px 0 #A8C6CB55">
 <div class="ptitle">Size vs chance</div><div class="psub">open deals by score band</div>
 <div style="margin:14px 0 6px">{scatter(t, 406, 300)}</div>
 <div class="ptitle" style="font-size:18px;margin-top:10px">CRM hygiene</div>{fl}</div>"""
    title = page
    sub = "Will we hit the quarter?" if page == "Forecast" else "Which deals need attention?"
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>{css}</style></head><body>{head}
<div class="abs title">{title}</div><div class="abs subt">{sub}</div>{slc}{tiles}{body}
<div class="abs lbl" style="left:1000px;top:1016px;font-size:12px;font-style:italic">Halden Equipment · data as of Nov 16, 2026 · model v8</div></body></html>"""


# ============================================================= theme 2: LAVENDER (ref: light floating window, pills)
def lavender(page, key="lavender"):
    t = T[key]
    css = base_css(t) + f"""
.blob1{{left:-160px;top:620px;width:620px;height:620px;border-radius:50%;background:{t['blob1']}}}
.blob2{{right:-120px;top:-200px;width:560px;height:560px;border-radius:50%;background:{t['blob2']}}}
.win{{left:48px;top:44px;width:1824px;height:992px;background:{t['frame']};border-radius:40px;box-shadow:0 30px 80px rgba({t['shadow']},.18);border:1px solid #FFFFFF}}
.logo{{left:86px;top:74px;width:62px;height:62px;border-radius:50%;background:{t['accent']};display:grid;place-items:center;box-shadow:0 10px 24px rgba({t['shadow']},.45)}}
.title{{left:168px;top:84px;font-size:30px;font-weight:600}} .subt{{left:170px;top:122px;font-size:14px;color:{t['muted']}}}
.pill{{padding:10px 20px;border-radius:999px;background:#FFFFFF;box-shadow:0 6px 16px rgba({t['shadow']},.12);font-size:13px;color:{t['muted']}}} .pill.on{{background:{t['accent']};color:#fff}}
.nav{{display:flex;gap:14px}} .nav div{{width:50px;height:50px;border-radius:50%;background:#fff;display:grid;place-items:center;box-shadow:0 6px 16px rgba({t['shadow']},.14)}} .nav div.on{{background:{t['accent2']};box-shadow:0 8px 20px rgba({t['glow2']},.6)}}
.strip{{left:86px;top:176px;width:1748px;height:150px;background:#fff;border-radius:28px;box-shadow:0 14px 40px rgba({t['shadow']},.10);display:flex}}
.k{{flex:1;padding:26px 34px;border-right:1px solid {t['line']}}} .k:last-child{{border:none}}
.k .h{{font-size:13px;color:{t['muted']};text-align:center;background:{t['frame']};margin:-40px auto 12px;width:150px;padding:6px 0;border-radius:12px 12px 0 0}}
.k .v{{text-align:center;font-size:36px;font-weight:600;padding-bottom:12px;border-bottom:1px solid {t['line']}}}
.k .d{{display:flex;font-size:13px;color:{t['muted']};margin-top:9px;align-items:center}} .k .d b{{margin-left:auto;font-weight:500;color:{t['text']}}}
.card{{background:#fff;border-radius:28px;box-shadow:0 14px 40px rgba({t['shadow']},.10)}}
.ptitle{{font-size:20px;font-weight:600}} .psub{{font-size:13px;color:{t['muted']};margin-top:4px}}
.row{{display:flex;align-items:center;justify-content:space-between}}
.lg{{display:flex;gap:26px;font-size:13px;color:{t['muted']};align-items:center}} .lg i{{display:inline-block;width:18px;margin-right:8px;vertical-align:middle}}
"""
    navp = "Deal risk" if page == "Deal detail" else page
    navi = "".join(f'<div class="{"on" if n == navp else ""}">{icon(k, "#fff" if n == navp else t["accent"], 22)}</div>' for k, n in PAGES)
    head = (f'<div class="abs blob1"></div><div class="abs blob2"></div><div class="abs win"></div>'
            f'<div class="abs logo">{icon(PAGE_INFO[page][0], "#fff", 26)}</div>'
            f'<div class="abs title">{page}</div><div class="abs subt">{PAGE_INFO[page][1]}</div>'
            f'<div class="abs" style="left:760px;top:90px;display:flex;gap:12px"><span class="pill">Week of Nov 16</span><span class="pill">Q4 2026</span>'
            f'<span class="pill" style="margin-left:14px" >All teams</span><span class="pill on">East</span><span class="pill">West</span></div>'
            f'<div class="abs nav" style="left:1500px;top:80px">{navi}</div>')
    def strip(items):
        return '<div class="abs strip">' + "".join(
            f'<div class="k"><div class="h">{h}</div><div class="v">{v}</div>' +
            "".join(f'<div class="d"><span>{a}</span><b>{b}</b>{tri(up, good, t)}</div>' for a, b, up, good in d) + "</div>"
            for h, v, d in items) + "</div>"
    if page in EXTRA:
        body = EXTRA[page](t, strip)
    elif page == "Forecast":
        body = strip([("Quota", "$8.91M", [("10 reps", "", True, True)][:0] + [("vs last qtr", "+16%", True, True)]),
                      ("Won to date", "$3.38M", [("vs pace", "−$1.08M", False, False)]),
                      ("Forecast P50", "$9.28M", [("vs quota", "+4.2%", True, True)]),
                      ("Range", "$7.5–11.4M", [("vs last wk", "narrower", False, True)]),
                      ("Coverage", "2.6×", [("vs last wk", "−0.1×", False, False)])])
        body += f"""
<div class="abs card" style="left:86px;top:356px;width:1170px;height:642px;padding:30px 36px">
 <div class="row"><div><div class="ptitle">Forecast by week</div><div class="psub">How each method's call has moved</div></div>
 <div class="lg"><span><i style="border-top:3px solid {t['accent']}"></i>Model P50</span><span><i style="border-top:2px dashed {t['muted']}"></i>CRM stage-weighted</span><span><i style="border-top:2px dotted {t['accent2']}"></i>Rep commit</span></div></div>
 <div style="margin-top:20px">{trend(t, 1098, 500, glow=False)}</div></div>
<div class="abs card" style="left:1288px;top:356px;width:546px;height:642px;padding:30px 36px">
 <div class="row"><div class="ptitle">Quarter outlook</div><div class="psub" style="font-style:italic">(as of week 7)</div></div>
 <div style="display:flex;align-items:center;gap:24px;margin-top:16px">{ring(t, .58, 200)}
 <div style="font-size:14px;color:{t['muted']};line-height:1.9">P90 <b style="color:{t['text']}">$11.4M</b><br>P50 <b style="color:{t['text']}">$9.3M</b><br>P10 <b style="color:{t['text']}">$7.5M</b></div></div>
 <div style="margin-top:8px">{stepper(t, 474)}</div>
 {"".join(f'<div style="margin-top:18px"><div class="row" style="font-size:15px;margin-bottom:8px"><span><b style="font-weight:600">{n}</b> <span class="lbl" style="margin-left:8px">{a} / {b}</span></span><b style="color:{c};font-weight:600">{p:.0%}</b></div>{dots(t, min(p,1), c, 12, 8, 8)}</div>' for n,a,b,p,c in [("East","$4.4M","$4.0M",1.10,t["good"]),("West","$4.9M","$4.9M",.99,t["accent"])])}
 <div style="margin-top:30px;font-size:15px;font-weight:600">Where P50 comes from</div>
 <div style="display:flex;height:14px;gap:3px;margin-top:12px;border-radius:7px;overflow:hidden"><i style="flex:3.38;background:{t['accent']}"></i><i style="flex:5.01;background:{t['accent2']}"></i><i style="flex:.89;background:{t['line']}"></i></div>
 <div class="row lbl" style="margin-top:10px"><span>Won $3.38M</span><span>Open $5.01M</span><span>New $0.89M</span></div>
</div>"""
    else:
        body = strip([("Open pipeline", "$18.4M", [("vs last wk", "+$0.6M", True, True)]),
                      ("$ at risk", "$6.12M", [("vs last wk", "+$0.41M", True, False)]),
                      ("High band", "$5.2M", [("vs last wk", "+$0.2M", True, True)]),
                      ("Low band", "$5.7M", [("vs last wk", "+$0.3M", True, False)]),
                      ("Hygiene flags", "47", [("vs last wk", "−5", False, True)])])
        rows = "".join(
            f'<tr><td><b style="font-weight:600">{c}</b><div class="lbl" style="margin-top:2px">{p} · {r}</div></td><td>{s}</td><td class="r">${a}K</td>'
            f'<td>{dots(t, pr, band(t, pr), 10, 6, 4)}</td><td class="r" style="color:{band(t, pr)};font-weight:600">{pr:.0%}</td>'
            f'<td class="r {"pos" if w > 0 else "neg" if w < 0 else ""}">{w:+d}</td><td class="r">{sl:.0%}</td><td class="lbl" style="font-size:14px">{why}</td></tr>'
            for c, p, r, s, a, pr, w, sl, why in DEALS[:8])
        flags = [("No activity 14+ days", 21), ("Close date passed", 14), ("Pushed 2+ times", 12), ("Stuck in stage", 9), ("No next step", 18)]
        fl = "".join(f'<div class="row" style="margin-top:14px;font-size:14px"><span style="width:170px;color:{t["muted"]}">{n}</span><span style="flex:1;height:10px;border-radius:5px;background:{t["line"]};margin:0 14px;overflow:hidden"><span style="display:block;height:100%;width:{v/21*100:.0f}%;background:{t["accent"]};border-radius:5px"></span></span><b style="font-weight:600;width:24px;text-align:right">{v}</b></div>' for n, v in flags)
        body += f"""
<div class="abs card" style="left:86px;top:356px;width:1170px;height:642px;padding:30px 34px">
 <div class="ptitle">Deals to review</div><div class="psub" style="margin-bottom:18px">sorted by $ at risk this quarter</div>
 <table><colgroup><col style="width:24%"><col style="width:11%"><col style="width:8%"><col style="width:14%"><col style="width:7%"><col style="width:6%"><col style="width:6%"><col style="width:24%"></colgroup>
 <tr><th>Deal</th><th>Stage</th><th class="r">Amount</th><th>Win this quarter</th><th></th><th class="r">Δ wk</th><th class="r">Slip</th><th>Top reason</th></tr>{rows}</table></div>
<div class="abs card" style="left:1288px;top:356px;width:546px;height:642px;padding:30px 34px">
 <div class="ptitle">Size vs chance</div><div class="psub">open deals by score band</div>
 <div style="margin-top:12px">{scatter(t, 478, 300)}</div>
 <div class="ptitle" style="font-size:17px;margin-top:6px">CRM hygiene</div>{fl}</div>"""
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>{css}</style></head><body>{head}{body}</body></html>"""


# ============================================================= theme 3: INDIGO (ref: labeled sidebar, spaced caps, glow)
def indigo(page):
    t = T["indigo"]
    css = base_css(t) + f"""
.frame{{left:28px;top:28px;width:1864px;height:1024px;background:{t['frame']};border-radius:30px;border:1px solid #23254A}}
.side{{left:28px;top:28px;width:292px;height:1024px;background:{t['rail']};border-radius:30px 0 0 30px;border-right:1px solid #23254A;padding:40px 30px}}
.side .item{{display:flex;align-items:center;gap:16px;padding:14px 18px;border-radius:999px;font-size:13px;letter-spacing:2.6px;text-transform:uppercase;color:{t['muted']};margin-bottom:10px}}
.side .item.on{{background:{t['accent']};color:{t['on_accent']};font-weight:600;box-shadow:0 0 26px rgba(142,124,255,.55)}}
.htitle{{left:370px;top:62px;font-size:30px;font-weight:300;letter-spacing:8px;text-transform:uppercase}}
.hsub{{left:372px;top:108px;font-size:13px;letter-spacing:3px;color:{t['muted']};text-transform:uppercase}}
.card{{background:{t['card']};border-radius:{t['radius']}px;border:1px solid #26285066}}
.ct{{font-size:14px;font-weight:600;letter-spacing:2.4px;text-transform:uppercase}} .cs{{font-size:11px;letter-spacing:2px;color:{t['muted']};text-transform:uppercase;margin-top:4px}}
.big{{font-size:64px;font-weight:200;letter-spacing:-2px}}
.ib{{width:56px;height:56px;border-radius:50%;background:#26285099;display:grid;place-items:center}}
.row{{display:flex;align-items:center;justify-content:space-between}}
.btn{{padding:11px 22px;border-radius:999px;background:{t['accent']};color:{t['on_accent']};font-size:13px;font-weight:600;box-shadow:0 0 22px rgba(142,124,255,.5)}}
.ghost{{padding:11px 20px;border-radius:999px;border:1px solid #33366A;color:{t['muted']};font-size:13px}}
"""
    side = (f'<div class="abs side"><div style="display:flex;gap:7px;margin:4px 0 6px 18px">'
            f'<span style="width:16px;height:16px;border-radius:50%;background:#fff"></span><span style="width:16px;height:16px;border-radius:50%;background:{t["accent"]}"></span><span style="width:16px;height:16px;border-radius:50%;background:#fff"></span></div>'
            f'<div style="margin:0 0 50px 18px;font-size:12px;letter-spacing:3px;color:{t["muted"]}">HALDEN EQUIPMENT</div>'
            + "".join(f'<div class="item {"on" if n == page else ""}">{icon(k, t["on_accent"] if n == page else t["muted"], 20)}{n}</div>' for k, n in PAGES)
            + f'<div style="position:absolute;bottom:40px;left:48px;font-size:11px;letter-spacing:2px;color:{t["muted"]};line-height:2">DATA AS OF<br><b style="color:{t["text"]};letter-spacing:1px;font-size:13px">NOV 16, 2026</b><br>MODEL V8 · LIGHTGBM</div></div>')
    head = (f'<div class="abs frame"></div>{side}'
            f'<div class="abs htitle">{"Sales Forecast" if page=="Forecast" else "Deal Risk"}</div>'
            f'<div class="abs hsub">{"Q4 2026  |  will we hit the quarter?" if page=="Forecast" else "Q4 2026  |  which deals need attention?"}</div>'
            f'<div class="abs" style="right:70px;top:66px;display:flex;gap:12px"><span class="ghost">Week of Nov 16 ▾</span><span class="ghost">All teams ▾</span>'
            f'<span class="btn">{"See deals at risk →" if page=="Forecast" else "Back to forecast ←"}</span></div>')
    if page == "Forecast":
        tiles = [("Won to date", "$3.38M", "↓ $1.08M vs pace", "neg", "funnel"), ("Forecast P50", "$9.28M", "↑ 4.2% vs quota", "pos", "grid"),
                 ("Range P10–P90", "$7.5–11.4M", "narrower vs last wk", "", "shield")]
        tl = "".join(f'<div class="card" style="padding:26px 30px;flex:1"><div class="row"><div><div class="ct">{h}</div><div class="cs">Q4 2026</div></div><div class="ib">{icon(ic, t["accent"], 24)}</div></div>'
                     f'<div style="margin-top:10px"><div class="big" style="font-size:52px">{v}</div><div class="{c}" style="font-size:14px;margin-top:2px;color:{t["muted"] if not c else ""}">{d}</div></div></div>'
                     for h, v, d, c, ic in tiles)
        body = f"""
<div class="abs" style="left:370px;top:160px;width:1150px;display:flex;gap:20px">{tl}</div>
<div class="abs card" style="left:1544px;top:160px;width:318px;height:452px;padding:26px 28px">
 <div class="ct">Quarter outlook</div><div class="cs">Chance to hit quota</div>
 <div style="display:flex;justify-content:center;margin-top:24px">{ring(t, .58, 236)}</div>
 <div class="row" style="margin-top:22px;font-size:13px;color:{t['muted']}"><span>Gap at P50</span><b class="pos" style="font-size:18px;font-weight:500">+$0.37M</b></div></div>
<div class="abs card" style="left:370px;top:380px;width:1150px;height:232px;padding:22px 30px">
 <div class="row"><div><div class="ct">Quarter timeline</div><div class="cs">Week 7 of 13 · forecast checkpoints</div></div><div style="text-align:right"><span style="font-size:42px;font-weight:200">7</span><span style="font-size:20px;color:{t['muted']}"> / 13</span><div class="cs">weeks elapsed</div></div></div>
 <div style="margin-top:6px">{stepper(t, 1088)}</div>
 <div class="row" style="margin-top:6px;font-size:13px;color:{t['muted']}"><span>Quarter start · Oct 5</span><span style="color:{t['text']}">Today · Nov 16</span><span>Quarter end · Jan 3</span></div></div>
<div class="abs card" style="left:370px;top:636px;width:1150px;height:388px;padding:24px 30px">
 <div class="row"><div><div class="ct">Forecast by week</div><div class="cs">Model vs CRM stage-weighted vs rep commit</div></div>
 <div style="display:flex;gap:22px;font-size:12px;color:{t['muted']}"><span>● Model</span><span>-- CRM</span><span>·· Commit</span></div></div>
 <div style="margin-top:6px">{trend(t, 1090, 300)}</div></div>
<div class="abs card" style="left:1544px;top:636px;width:318px;height:388px;padding:24px 28px">
 <div class="ct">By team</div><div class="cs">Forecast vs quota</div>
 {"".join(f'<div style="margin-top:26px"><div class="row" style="margin-bottom:10px"><span style="font-size:13px;letter-spacing:2px">{n}</span><b style="font-weight:300;font-size:26px;color:{c}">{p:.0%}</b></div>{dots(t, min(p,1), c, 11, 8, 4)}<div class="cs" style="margin-top:8px">{a} of {b}</div></div>' for n,a,b,p,c in [("EAST","$4.4M","$4.0M",1.10,t["accent2"]),("WEST","$4.9M","$4.9M",.99,t["accent"])])}
</div>"""
    else:
        rows = "".join(
            f'<tr><td><b style="font-weight:600">{c}</b><div class="lbl" style="margin-top:2px">{p} · {r}</div></td><td>{s}</td><td class="r">${a}K</td>'
            f'<td>{dots(t, pr, band(t, pr), 10, 6, 3)}</td><td class="r" style="color:{band(t, pr)};font-size:18px;font-weight:300">{pr:.0%}</td>'
            f'<td class="r {"pos" if w > 0 else "neg" if w < 0 else ""}">{w:+d}</td><td class="r">{sl:.0%}</td><td class="lbl" style="font-size:14px">{why}</td></tr>'
            for c, p, r, s, a, pr, w, sl, why in DEALS[:8])
        tiles = [("Open pipeline", "$18.4M", "302 deals", "", "grid"), ("$ at risk", "$6.12M", "↑ $0.41M vs last wk", "neg", "risk"), ("Hygiene flags", "47", "↓ 5 vs last wk", "pos", "shield")]
        tl = "".join(f'<div class="card" style="padding:24px 30px;flex:1"><div class="row"><div><div class="ct">{h}</div><div class="cs">open deals</div></div><div class="ib">{icon(ic, t["accent"], 24)}</div></div>'
                     f'<div style="margin-top:10px"><div class="big" style="font-size:52px">{v}</div><div class="{c}" style="font-size:14px;margin-top:2px;color:{t["muted"] if not c else ""}">{d}</div></div></div>'
                     for h, v, d, c, ic in tiles)
        flags = [("No activity 14+ days", 21), ("Close date passed", 14), ("Pushed 2+ times", 12), ("Stuck in stage", 9), ("No next step", 18)]
        fl = "".join(f'<div style="margin-top:16px"><div class="row" style="font-size:13px;margin-bottom:8px;color:{t["muted"]}"><span>{n}</span><b style="color:{t["text"]};font-weight:400">{v}</b></div>'
                     f'<div style="height:6px;border-radius:3px;background:#26285099"><div style="height:100%;width:{v/21*100:.0f}%;border-radius:3px;background:{t["accent"]};box-shadow:0 0 10px {t["accent"]}"></div></div></div>' for n, v in flags)
        body = f"""
<div class="abs" style="left:370px;top:160px;width:1150px;display:flex;gap:20px">{tl}</div>
<div class="abs card" style="left:370px;top:380px;width:1150px;height:644px;padding:24px 30px">
 <div class="ct">Deals to review</div><div class="cs" style="margin-bottom:20px">sorted by $ at risk this quarter</div>
 <table><colgroup><col style="width:24%"><col style="width:11%"><col style="width:8%"><col style="width:14%"><col style="width:7%"><col style="width:6%"><col style="width:6%"><col style="width:24%"></colgroup>
 <tr><th>Deal</th><th>Stage</th><th class="r">Amount</th><th>Win this quarter</th><th></th><th class="r">Δ wk</th><th class="r">Slip</th><th>Top reason</th></tr>{rows}</table></div>
<div class="abs card" style="left:1544px;top:160px;width:318px;height:440px;padding:24px 22px">
 <div class="ct">Size vs chance</div><div class="cs">by score band</div><div style="margin-top:20px">{scatter(t, 274, 330)}</div></div>
<div class="abs card" style="left:1544px;top:624px;width:318px;height:400px;padding:24px 28px">
 <div class="ct">CRM hygiene</div><div class="cs">rule-based flags</div>{fl}</div>"""
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>{css}</style></head><body>{head}{body}</body></html>"""


if __name__ == "__main__":
    for name, fn in [("glacier", glacier), ("lavender", lavender), ("indigo", indigo), ("sky", lambda pg: lavender(pg, "sky"))]:
        for page, slug in [("Forecast", "forecast"), ("Deal risk", "risk")]:
            (OUT / f"{name}-{slug}.html").write_text(fn(page))
    print("ok")
