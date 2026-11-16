"""Remaining pages in the Sky theme (placeholder data)."""
import build as B
from build import dots, tri, stepper, icon

L = "left:86px;top:356px;width:1170px;height:642px"
R = "left:1288px;top:356px;width:546px;height:642px"


def card(style, inner, pad="28px 34px"):
    return f'<div class="abs card" style="{style};padding:{pad}">{inner}</div>'


def head(title, sub, right=""):
    return f'<div class="row"><div><div class="ptitle">{title}</div><div class="psub">{sub}</div></div>{right}</div>'


def pillset(t, items, on=0):
    return ('<div style="display:flex;gap:8px">' + "".join(
        f'<span style="padding:7px 14px;border-radius:999px;font-size:12px;{"background:"+t["accent"]+";color:#fff" if i==on else "background:"+t["frame"]+";color:"+t["muted"]}">{x}</span>'
        for i, x in enumerate(items)) + "</div>")


# ------------------------------------------------------------------ Conversion
def conversion(t, strip):
    body = strip([("Win rate (QTD)", "23.8%", [("vs trailing 4Q", "−1.9 pts", False, False)]),
                  ("Median cycle", "71 days", [("vs trailing 4Q", "+6 days", True, False)]),
                  ("Avg won deal", "$58.4K", [("vs trailing 4Q", "+$2.1K", True, True)]),
                  ("New pipeline", "$7.9M", [("vs same point LQ", "+12%", True, True)]),
                  ("Deals lost (QTD)", "212", [("vs same point LQ", "+18", True, False)])])
    stages = [("Qualified → Discovery", .74, .75), ("Discovery → Proposal", .67, .68), ("Proposal → Negotiation", .49, .62), ("Negotiation → Won", .72, .75)]
    rows = ""
    for n, cur, tr in stages:
        d = (cur - tr) * 100
        flag = d <= -5
        col = t["alert"] if flag else t["accent"]
        rows += (f'<div style="margin-top:22px"><div class="row" style="font-size:15px;margin-bottom:10px"><b style="font-weight:600">{n}</b>'
                 f'<span><b style="font-weight:600;font-size:18px">{cur:.0%}</b><span class="lbl" style="margin-left:10px">vs {tr:.0%}</span>'
                 f'<span style="margin-left:12px;padding:3px 10px;border-radius:999px;font-size:12px;font-weight:600;background:{col}1A;color:{col}">{d:+.0f} pts</span></span></div>'
                 f'<div style="position:relative;height:16px;border-radius:8px;background:{t["line"]}"><div style="height:100%;width:{cur*100:.0f}%;border-radius:8px;background:{col}"></div>'
                 f'<div style="position:absolute;left:calc({tr*100:.0f}% - 2px);top:-6px;width:4px;height:28px;border-radius:2px;background:{t["text"]}"></div></div></div>')
    leg = f'<div class="lg"><span><i style="border-top:10px solid {t["accent"]};width:14px;border-radius:3px"></i>This quarter</span><span><i style="border-left:4px solid {t["text"]};height:16px;width:4px"></i>Trailing 4 quarters</span></div>'
    CYC = (f'<div style="margin-top:34px" class="ptitle" >Sales cycle</div><div class="psub">Median and 75th percentile days, won deals</div>' +
               "".join(f'<div class="row" style="margin-top:14px;font-size:13px"><span style="width:96px;color:{t["muted"]}">{n}</span><div style="flex:1;position:relative;height:12px;background:{t["line"]};border-radius:6px">'
                       f'<div style="width:{m/160*100:.0f}%;height:100%;background:{t["accent"]};border-radius:6px"></div><div style="position:absolute;left:{q/160*100:.0f}%;top:-4px;width:3px;height:20px;background:{t["accent2"]};border-radius:2px"></div></div><b style="width:70px;text-align:right;font-weight:600">{m}d · {q}d</b></div>'
                       for n, m, q in [("SMB", 38, 55), ("Mid-market", 72, 101), ("Enterprise", 128, 158)]))
    left_top = card("left:86px;top:356px;width:700px;height:642px", head("Stage conversion", "Pass rate out of each stage, quarter to date", "") + f'<div style="margin-top:14px">{leg}</div>' + rows +
                    f'<div class="lbl" style="margin-top:18px;font-size:12px">Highlighted when a stage is 5+ points below its trailing rate</div>' + CYC)
    reasons = ["Went dark", "Price", "Competitor", "Timing / no fit"]
    cols = [t["accent"], t["accent2"], t["alert"], t["line"]]
    mix = [("Qualified", [40, 15, 10, 35]), ("Discovery", [38, 22, 20, 20]), ("Proposal", [44, 21, 24, 11]), ("Negotiation", [22, 30, 38, 10])]
    bars = "".join(f'<div class="row" style="margin-top:24px;font-size:13px"><span style="width:96px;color:{t["muted"]}">{n}</span><div style="flex:1;display:flex;height:30px;gap:2px;border-radius:6px;overflow:hidden">' +
                   "".join(f'<i style="flex:{v};background:{c}"></i>' for v, c in zip(m, cols)) + "</div></div>" for n, m in mix)
    lg2 = '<div class="lg" style="flex-wrap:wrap;gap:14px;margin-top:14px">' + "".join(f'<span><i style="border-top:10px solid {c};width:10px;border-radius:3px"></i>{r}</span>' for r, c in zip(reasons, cols)) + "</div>"
    bars2 = (f'<div style="margin-top:34px;padding:18px 20px;border-radius:18px;background:{t["frame"]}"><div class="lbl" style="font-size:12px">MOST COMMON LOSS REASON, QTD</div>'
             f'<div class="row" style="margin-top:6px"><b style="font-size:22px;font-weight:600">Went dark</b><span class="lbl">37% of losses · <b style="color:{t["text"]}">+4 pts</b> vs trailing</span></div></div>')
    mid = card("left:810px;top:356px;width:446px;height:642px", head("Why deals are lost", "Lost reasons by stage reached, QTD") + lg2 + bars + bars2)
    src = [("Referral", .11, .36, "$61K", 0), ("Inbound web", .22, .25, "$54K", 0), ("Outbound", .15, .19, "$67K", 0), ("Paid social", .52, .10, "$31K", 1)]
    srows = "".join(f'<tr><td><b style="font-weight:600">{n}</b></td><td>{dots(t, sh, t["accent2"], 10, 5, 3)}<div class="lbl" style="font-size:12px;margin-top:4px">{sh:.0%} of new deals</div></td>'
                    f'<td class="r" style="font-size:17px;font-weight:600;color:{t["alert"] if wr < .15 else t["text"]}">{wr:.0%}</td><td class="r">{ad}</td></tr>' for n, sh, wr, ad, _ in src)
    right = card(R, head("Lead sources", "Mix of new deals vs how each converts") +
                 f'<table style="margin-top:22px"><colgroup><col style="width:28%"><col style="width:40%"><col style="width:16%"><col style="width:16%"></colgroup><tr><th>Source</th><th>Share (last 4 wks)</th><th class="r">Win rate</th><th class="r">Avg deal</th></tr>{srows}</table>'
                 f'<div style="margin-top:26px" class="ptitle">Win rate trend by source</div><div class="psub">Trailing 4 quarters → this quarter</div>' + spark_rows(t, src))
    return body + left_top + mid + right


def spark_rows(t, src):
    import random
    random.seed(2)
    out = ""
    for n, _, wr, _, _ in src:
        pts = [wr + random.uniform(-.03, .03) for i in range(5)] + [wr]
        w, h = 300, 34
        xs = [i * w / 5 for i in range(6)]
        lo, hi = min(pts) - .01, max(pts) + .01
        ys = [3 + (h - 6) * (1 - (v - lo) / (hi - lo)) for v in pts]
        d = "M" + " L".join(f"{x:.0f},{y:.1f}" for x, y in zip(xs, ys))
        out += (f'<div class="row" style="margin-top:12px;font-size:13px"><span style="width:110px;color:{t["muted"]}">{n}</span>'
                f'<svg width="{w}" height="{h}"><path d="{d}" fill="none" stroke="{t["accent"]}" stroke-width="2.2"/><circle cx="{xs[-1]}" cy="{ys[-1]:.1f}" r="4" fill="{t["accent"]}"/></svg></div>')
    return out


# ------------------------------------------------------------------ Rep coaching
def coaching(t, strip):
    body = strip([("Team attainment", "38%", [("vs pace (54%)", "−16 pts", False, False)]),
                  ("Reps on pace", "4 of 10", [("vs last wk", "+1", True, True)]),
                  ("Median win rate", "24%", [("vs trailing 4Q", "−1 pt", False, False)]),
                  ("Commit accuracy", "±18%", [("vs last qtr", "−4 pts", False, True)]),
                  ("Hygiene score", "78", [("vs last wk", "+3", True, True)])])
    reps = [("Jordan Ortiz", "East", .29, .19, 72, 88, 2.1, .41, 61), ("Anika Patel", "East", .52, .31, 58, 64, 3.0, .02, 92),
            ("Marco Reyes", "East", .33, .21, 51, 70, 2.4, .06, 74), ("Tyler Brooks", "East", .24, .17, 44, 79, 2.2, .11, 63),
            ("Camila Diaz", "East", .31, .22, 47, 66, 2.6, .05, 79), ("Sarah Kim", "West", .47, .29, 62, 61, 2.9, -.15, 86),
            ("Lucas Chen", "West", .49, .28, 60, 63, 2.8, .01, 90), ("Paige Walsh", "West", .36, .23, 81, 92, 2.3, .03, 83),
            ("Ryan Novak", "West", .34, .22, 55, 71, 2.5, .07, 76), ("David Okafor", "West", .30, .18, 64, 84, 2.0, .09, 68)]
    med = dict(att=.33, wr=.22, deal=57, cyc=70, cov=2.45, hyg=78)

    def chip(v, good, fmt):
        c = t["good"] if good else t["alert"]
        return f'<span style="color:{c};font-weight:600">{fmt}</span>'
    rows = ""
    for n, tm, att, wr, deal, cyc, cov, bias, hyg in reps:
        on = n == "Ryan Novak"
        rows += (f'<tr style="{"background:"+t["frame"] if on else ""}"><td><b style="font-weight:600">{n}</b> <span class="lbl" style="margin-left:6px">{tm}</span></td>'
                 f'<td>{dots(t, min(att/0.54,1), t["accent"] if att >= med["att"] else t["alert"], 8, 5, 3)}</td><td class="r"><b style="font-weight:600">{att:.0%}</b></td>'
                 f'<td class="r">{chip(wr, wr>=med["wr"], f"{wr:.0%}")}</td><td class="r">{chip(deal, deal>=med["deal"], f"${deal}K")}</td>'
                 f'<td class="r">{chip(cyc, cyc<=med["cyc"], f"{cyc}d")}</td><td class="r">{chip(cov, cov>=med["cov"], f"{cov:.1f}×")}</td>'
                 f'<td class="r">{chip(bias, abs(bias)<=.1, f"{bias:+.0%}")}</td><td class="r">{chip(hyg, hyg>=med["hyg"], hyg)}</td></tr>')
    table = card("left:86px;top:356px;width:1170px;height:642px",
                 head("Rep scorecard", "Each metric colored against the team median · click a rep for detail") +
                 f'<table class="tight" style="margin-top:12px"><colgroup><col style="width:17%"><col style="width:16%"><col style="width:8%"><col style="width:10%"><col style="width:11%"><col style="width:9%"><col style="width:10%"><col style="width:10%"><col style="width:9%"></colgroup>'
                 f'<tr><th>Rep</th><th>Attainment vs pace</th><th></th><th class="r">Win rate</th><th class="r">Avg deal</th><th class="r">Cycle</th><th class="r">Coverage</th><th class="r">Commit bias</th><th class="r">Hygiene</th></tr>{rows}</table>', "26px 30px")
    stg = [("Qualified", .76, .75), ("Discovery", .69, .68), ("Proposal", .44, .60), ("Negotiation", .73, .74)]
    sp = "".join(f'<div style="margin-top:16px"><div class="row" style="font-size:14px;margin-bottom:8px"><span>{n}</span><span><b style="font-weight:600;color:{t["alert"] if r-m<=-.05 else t["text"]}">{r:.0%}</b><span class="lbl" style="margin-left:8px">team {m:.0%}</span></span></div>'
                 f'<div style="position:relative;height:12px;border-radius:6px;background:{t["line"]}"><div style="height:100%;width:{r*100:.0f}%;border-radius:6px;background:{t["alert"] if r-m<=-.05 else t["accent"]}"></div>'
                 f'<div style="position:absolute;left:{m*100:.0f}%;top:-4px;width:3px;height:20px;border-radius:2px;background:{t["text"]}"></div></div></div>' for n, r, m in stg)
    qs = [("Q1 25", 1.08, 1.0), ("Q2 25", 1.05, .96), ("Q3 25", 1.1, 1.02), ("Q4 25", 1.04, .97), ("Q1 26", 1.07, 1.01), ("Q2 26", 1.06, .99), ("Q3 26", 1.09, 1.0)]
    mx = 1.2
    cv = "".join(f'<div style="display:flex;flex-direction:column;align-items:center;gap:6px;flex:1"><div style="height:110px;display:flex;align-items:flex-end;gap:4px">'
                 f'<i style="width:12px;height:{c/mx*110:.0f}px;background:{t["accent2"]};border-radius:4px 4px 0 0"></i><i style="width:12px;height:{a/mx*110:.0f}px;background:{t["accent"]};border-radius:4px 4px 0 0"></i></div>'
                 f'<span class="lbl" style="font-size:11px">{q}</span></div>' for q, c, a in qs)
    right = card(R, head("Ryan Novak", "West · selected rep") + f'<div style="margin-top:10px;font-size:15px;font-weight:600">Pass rate by stage vs team</div>{sp}'
                 f'<div style="margin-top:28px;font-size:15px;font-weight:600">Commit vs actual (finished quarters)</div>'
                 f'<div class="lg" style="margin-top:8px"><span><i style="border-top:10px solid {t["accent2"]};width:10px"></i>Commit at week 6</span><span><i style="border-top:10px solid {t["accent"]};width:10px"></i>Actual won</span></div>'
                 f'<div style="display:flex;margin-top:12px">{cv}</div>'
                 f'<div style="margin-top:22px;padding:16px 20px;border-radius:18px;background:{t["frame"]}"><div class="lbl" style="font-size:12px">LARGEST GAP VS TEAM</div>'
                 f'<div class="row" style="margin-top:6px"><b style="font-size:20px;font-weight:600">Proposal stage</b><span style="color:{t["alert"]};font-weight:600">−16 pts</span></div></div>')
    return body + table + right


# ------------------------------------------------------------------ Model trust
def trust(t, strip):
    body = strip([("Model error", "6.1%", [("median, wk 6", "best of 4", True, True)]),
                  ("CRM stage % error", "14.9%", [("median, wk 6", "", True, False)][:0] + [("vs model", "+8.8 pts", True, False)]),
                  ("Within ±10% by", "Week 4", [("CRM method", "Week 10", True, False)]),
                  ("Calibration gap", "2.8%", [("target", "< 5%", False, True)]),
                  ("Model health", "Stable", [("drifting features", "2 of 16", False, True)])])
    qs = ["Q3 25", "Q4 25", "Q1 26", "Q2 26", "Q3 26"]
    vals = {"Model": [5, 7, 9, 4, 6], "Historical rates": [9, 12, 17, 8, 11], "CRM stage %": [13, 15, 24, 11, 14], "Rep commit": [16, 9, 21, 14, 18]}
    cols = [t["accent"], t["accent2"], "#9AA9C0", "#C9D3E2"]
    mx = 26
    groups = "".join(f'<div style="flex:1;display:flex;flex-direction:column;align-items:center;gap:10px"><div style="height:250px;display:flex;align-items:flex-end;gap:6px">' +
                     "".join(f'<div style="display:flex;flex-direction:column;align-items:center;gap:4px"><span style="font-size:11px;color:{t["muted"]}">{vals[k][i]}%</span><i style="width:26px;height:{vals[k][i]/mx*230:.0f}px;background:{c};border-radius:6px 6px 0 0"></i></div>' for k, c in zip(vals, cols)) +
                     f'</div><span class="lbl">{q}</span></div>' for i, q in enumerate(qs))
    lg = '<div class="lg">' + "".join(f'<span><i style="border-top:10px solid {c};width:10px;border-radius:3px"></i>{k}</span>' for k, c in zip(vals, cols)) + "</div>"
    left = card("left:86px;top:356px;width:700px;height:642px", head("Forecast error by quarter", "Absolute % error vs final actual, finished quarters", pillset(t, ["Week 4", "Week 6", "Week 9"], 1)) +
                f'<div style="margin-top:18px">{lg}</div><div style="display:flex;margin-top:24px">{groups}</div>'
                f'<div class="lbl" style="margin-top:22px;font-size:12px">Scores from models trained only on data before each quarter began (out of sample)</div>')
    # calibration
    w, h, pl, pb = 360, 250, 40, 30
    pts = [(.05, .04), (.15, .14), (.25, .27), (.35, .33), (.45, .47), (.55, .52), (.65, .68), (.75, .73), (.85, .86)]
    sx = lambda v: pl + (w - pl - 10) * v
    sy = lambda v: (h - pb) * (1 - v) + 5
    svg = f'<svg width="{w}" height="{h}" font-family="Inter"><line x1="{sx(0)}" y1="{sy(0)}" x2="{sx(1)}" y2="{sy(1)}" stroke="{t["line"]}" stroke-width="2" stroke-dasharray="5 5"/>'
    for v in (0, .5, 1):
        svg += f'<text x="{sx(v)}" y="{h-8}" font-size="11" fill="{t["muted"]}" text-anchor="middle">{int(v*100)}%</text><text x="{pl-8}" y="{sy(v)+4}" font-size="11" fill="{t["muted"]}" text-anchor="end">{int(v*100)}%</text>'
    svg += f'<path d="M' + " L".join(f"{sx(a):.0f},{sy(b):.0f}" for a, b in pts) + f'" fill="none" stroke="{t["accent"]}" stroke-width="2.5"/>'
    svg += "".join(f'<circle cx="{sx(a):.0f}" cy="{sy(b):.0f}" r="{5+i%3}" fill="#fff" stroke="{t["accent"]}" stroke-width="2.5"/>' for i, (a, b) in enumerate(pts)) + "</svg>"
    mid = card("left:810px;top:356px;width:446px;height:642px", head("Calibration", "Predicted vs actual win rate, resolved deals") +
               f'<div style="margin-top:20px">{svg}</div><div class="lbl" style="margin-top:6px;font-size:12px">On the dashed line = probabilities mean what they say</div>'
               f'<div style="margin-top:26px" class="ptitle">Model health</div><div class="psub">Weekly checks since last training</div>' + health_rows(t))
    vers = [("v8", "LightGBM", "Nov 16", "Scheduled", True), ("v7", "Logistic", "Nov 16", "Scheduled", False), ("v4", "LightGBM", "Oct 19", "Initial", False), ("v2", "LightGBM", "Oct 13", "Initial", False)]
    vrows = "".join(f'<div class="row" style="padding:14px 0;border-top:1px solid {t["line"]};font-size:14px"><span style="display:flex;align-items:center;gap:12px"><span style="width:38px;height:38px;border-radius:50%;display:grid;place-items:center;font-weight:600;font-size:13px;{"background:"+t["accent"]+";color:#fff" if pr else "background:"+t["frame"]+";color:"+t["muted"]}">{v}</span><span><b style="font-weight:600">{ty}</b><div class="lbl" style="font-size:12px">trained {d}</div></span></span>'
                    f'<span style="padding:4px 12px;border-radius:999px;font-size:12px;background:{t["frame"]};color:{t["muted"]}">{r}</span><b style="font-weight:600;color:{t["good"] if pr else t["muted"]};font-size:13px;width:90px;text-align:right">{"In production" if pr else "Archived"}</b></div>' for v, ty, d, r, pr in vers)
    right = card(R, head("Model history", "Retraining and promotions") + f'<div style="margin-top:18px">{vrows}</div>'
                 f'<div style="margin-top:22px;padding:18px 20px;border-radius:18px;background:{t["frame"]}"><div class="lbl" style="font-size:12px">NEXT SCHEDULED RETRAIN</div><div style="font-size:22px;font-weight:600;margin-top:6px">Dec 14, 2026</div>'
                 f'<div class="lbl" style="font-size:12px;margin-top:6px">Sooner if drift and slipping accuracy appear together</div></div>')
    return body + left + mid + right


def health_rows(t):
    items = [("Features drifting", "2 of 16", .12, .5), ("Lead-source shift (PSI)", "0.04", .04 / .3, .2 / .3), ("Accuracy vs training", "0.97×", .97 / 1.3, 1.1 / 1.3)]
    out = ""
    for n, v, frac, thr in items:
        out += (f'<div style="margin-top:14px"><div class="row" style="font-size:13px;margin-bottom:7px"><span class="lbl" style="font-size:13px">{n}</span><b style="font-weight:600">{v}</b></div>'
                f'<div style="position:relative;height:10px;border-radius:5px;background:{t["line"]}"><div style="height:100%;width:{frac*100:.0f}%;border-radius:5px;background:{t["good"]}"></div>'
                f'<div style="position:absolute;left:{thr*100:.0f}%;top:-4px;width:2px;height:18px;background:{t["alert"]}"></div></div></div>')
    return out


# ------------------------------------------------------------------ Deal detail
def detail(t, strip):
    body = strip([("Amount", "$286K", [("changed", "1×", True, True)]), ("Stage", "Negotiation", [("days in stage", "34", True, False)]),
                  ("Win this quarter", "31%", [("vs last wk", "−9 pts", False, False)]), ("Slip risk", "62%", [("vs last wk", "+7 pts", True, False)]),
                  ("Close date", "Dec 18", [("pushed", "3×", True, False)])])
    # win chance trend
    import math
    wk = ["Sep 7", "Sep 14", "Sep 21", "Sep 28", "Oct 5", "Oct 12", "Oct 19", "Oct 26", "Nov 2", "Nov 9", "Nov 16"]
    v = [.22, .25, .31, .38, .44, .47, .46, .43, .40, .40, .31]
    w, h, pl, pb = 1090, 250, 50, 34
    sx = lambda i: pl + (w - pl - 20) * i / (len(v) - 1)
    sy = lambda x: 10 + (h - pb - 10) * (1 - x / .6)
    svg = f'<svg width="{w}" height="{h}" font-family="Inter">'
    for g in (0, .2, .4, .6):
        svg += f'<line x1="{pl}" x2="{w-20}" y1="{sy(g)}" y2="{sy(g)}" stroke="{t["line"]}" stroke-dasharray="2 6"/><text x="{pl-10}" y="{sy(g)+4}" font-size="12" fill="{t["muted"]}" text-anchor="end">{int(g*100)}%</text>'
    area = f'M{sx(0)},{sy(0)} ' + " ".join(f"L{sx(i):.0f},{sy(x):.0f}" for i, x in enumerate(v)) + f' L{sx(len(v)-1)},{sy(0)} Z'
    svg += f'<path d="{area}" fill="{t["accent"]}" opacity=".10"/><path d="M' + " L".join(f"{sx(i):.0f},{sy(x):.0f}" for i, x in enumerate(v)) + f'" fill="none" stroke="{t["accent"]}" stroke-width="3"/>'
    for i, x in enumerate(v):
        svg += f'<text x="{sx(i)}" y="{h-10}" font-size="12" fill="{t["muted"]}" text-anchor="middle">{wk[i]}</text>'
    for k, (i, lab) in enumerate([(3, "→ Proposal"), (6, "→ Negotiation"), (8, "Close date pushed"), (10, "Close date pushed")]):
        top = .58 if k % 2 == 0 else .52
        svg += f'<line x1="{sx(i)}" x2="{sx(i)}" y1="{sy(top)}" y2="{sy(v[i])}" stroke="{t["accent2"]}" stroke-dasharray="3 4"/><circle cx="{sx(i)}" cy="{sy(v[i])}" r="6" fill="#fff" stroke="{t["accent2"]}" stroke-width="2.5"/><text x="{sx(i)+(6 if i < 10 else -6)}" y="{sy(top)-4}" font-size="12" fill="{t["text"]}" text-anchor="{"start" if i < 10 else "end"}">{lab}</text>'
    svg += "</svg>"
    top = card("left:86px;top:356px;width:1170px;height:330px", head("Win chance this quarter, week by week", "Each point is the score the deal had that week", "") + f'<div style="margin-top:14px">{svg}</div>', "24px 34px")
    st = ["Qualified", "Discovery", "Proposal", "Negotiation", "Closed"]
    stepsvg = f'<svg width="1100" height="100" font-family="Inter">'
    for i, n in enumerate(st):
        x = 40 + i * 255
        if i < 4:
            stepsvg += f'<line x1="{x}" x2="{x+255}" y1="28" y2="28" stroke="{t["accent"] if i<3 else t["line"]}" stroke-width="3"/>'
    for i, n in enumerate(st):
        x = 40 + i * 255
        if i < 3:
            stepsvg += f'<circle cx="{x}" cy="28" r="10" fill="{t["accent"]}"/>'
        elif i == 3:
            stepsvg += f'<circle cx="{x}" cy="28" r="17" fill="{t["accent"]}" opacity=".2"/><circle cx="{x}" cy="28" r="11" fill="{t["accent"]}"/>'
        else:
            stepsvg += f'<circle cx="{x}" cy="28" r="10" fill="#fff" stroke="{t["line"]}" stroke-width="2.5"/>'
        stepsvg += f'<text x="{x}" y="66" font-size="14" text-anchor="middle" fill="{t["text"] if i==3 else t["muted"]}" font-weight="{600 if i==3 else 400}">{n}</text>'
        dd = ["12 days", "19 days", "26 days", "34 days so far", ""][i]
        stepsvg += f'<text x="{x}" y="92" font-size="13" text-anchor="middle" fill="{t["muted"]}">{dd}</text>'
    stepsvg += "</svg>"
    days = "".join(f'<span style="flex:1;text-align:center" class="lbl">{d}</span>' for d in ["12 days", "19 days", "26 days", "34 days so far", ""])
    path = card("left:86px;top:710px;width:1170px;height:288px", head("Stage path", "Time spent in each stage") + f'<div style="margin-top:30px">{stepsvg}</div>', "24px 34px")
    fac = [("Close date pushed 3 times", -.42), ("No decision maker engaged", -.31), ("Rep's win rate 19%", -.18), ("3 contacts engaged", .22), ("Buyer replied 4× in 30 days", .15)]
    fr = "".join(f'<div class="row" style="margin-top:14px;font-size:14px"><span style="width:210px">{n}</span><div style="flex:1;display:flex;height:12px"><div style="flex:1;display:flex;justify-content:flex-end">'
                 f'{"<i style=width:"+str(int(-v*230))+"px;background:"+t["alert"]+";border-radius:6px></i>" if v<0 else ""}</div><div style="width:2px;background:{t["line"]};margin:0 4px"></div><div style="flex:1">'
                 f'{"<i style=display:block;height:100%;width:"+str(int(v*230))+"px;background:"+t["good"]+";border-radius:6px></i>" if v>0 else ""}</div></div></div>' for n, v in fac)
    flags = "".join(f'<span style="padding:6px 12px;border-radius:999px;font-size:12px;background:{t["alert"]}1A;color:{t["alert"]};font-weight:600">{f}</span>' for f in ["Pushed 3×", "No decision maker"])
    acts = [("Nov 12", "Email sent", "Pricing follow-up"), ("Nov 6", "Meeting", "Fleet walkthrough · 45 min"), ("Oct 30", "Email received", "Questions on lease terms"), ("Oct 24", "Call", "Procurement intro")]
    al = "".join(f'<div class="row" style="padding:10px 0;border-top:1px solid {t["line"]};font-size:13px"><span class="lbl" style="width:56px">{d}</span><b style="font-weight:600;width:120px">{a}</b><span class="lbl" style="flex:1">{s}</span></div>' for d, a, s in acts)
    right = card(R, head("Brightline Logistics", "Forklift fleet · J. Ortiz · East") +
                 f'<div style="margin-top:16px;font-size:15px;font-weight:600">What moves the score</div><div class="row lbl" style="font-size:12px;margin-top:6px"><span style="margin-left:220px">← hurts</span><span>helps →</span></div>{fr}'
                 f'<div style="margin-top:22px;font-size:15px;font-weight:600">Hygiene flags</div><div style="display:flex;gap:8px;margin-top:10px">{flags}</div>'
                 f'<div style="margin-top:22px;font-size:15px;font-weight:600">Recent activity</div><div style="margin-top:8px">{al}</div>', "26px 30px")
    return body + top + path + right


B.EXTRA.update({"Conversion": conversion, "Rep coaching": coaching, "Model trust": trust, "Deal detail": detail})

if __name__ == "__main__":
    for page, slug in [("Conversion", "conversion"), ("Rep coaching", "coaching"), ("Model trust", "trust"), ("Deal detail", "detail")]:
        (B.OUT / f"sky-{slug}.html").write_text(B.lavender(page, "sky"))
    print("ok")
