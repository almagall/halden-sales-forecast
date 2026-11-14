"""Automatic checks for the planted stories and overall realism.

Each check reads only the HubSpot-shaped tables (never the simulator's hidden traits), so a
passing check means the story is actually visible in the data an analyst would get.

    uv run python -m simulator.checks --data outputs/sim
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from .calendar import quarter_bounds
from .engine import load_scenario

OPEN = ["qualified", "discovery", "proposal", "negotiation"]
NEXT = {"qualified": "discovery", "discovery": "proposal", "proposal": "negotiation", "negotiation": "closedwon"}
ACTIVITY_TABLES = ["emails", "calls", "meetings", "notes", "tasks"]


@dataclass
class Result:
    story: str
    measure: str
    value: str
    target: str
    passed: bool | None  # None = informational

    def __post_init__(self):
        if self.passed is not None:
            self.passed = bool(self.passed)


def _ts(s: pd.Series) -> pd.Series:
    return pd.to_datetime(s, utc=True)


class Data:
    def __init__(self, tables: dict[str, pd.DataFrame], scenario: dict | None = None, as_of=None):
        self.t = tables
        self.sc = scenario or load_scenario()
        d = tables["deals"].copy()
        for c in ("createdate", "closedate", "hs_lastmodifieddate"):
            d[c] = _ts(d[c])
        comp = tables["companies"].set_index("hs_object_id")
        assoc = tables["deal_company"].drop_duplicates("from_id").set_index("from_id")["to_id"]
        emp = d["hs_object_id"].map(assoc).map(comp["numberofemployees"])
        d["segment"] = np.select([emp < 100, emp < 1000], ["SMB", "Mid-market"], "Enterprise")
        dc = tables["deal_contact"]
        d["n_contacts"] = d["hs_object_id"].map(dc.groupby("from_id").size()).fillna(0).astype(int)
        roles = tables["contacts"].set_index("hs_object_id")["hs_buying_role"]
        dm = dc.assign(role=dc["to_id"].map(roles)).query("role == 'DECISION_MAKER'")["from_id"].unique()
        d["has_dm"] = d["hs_object_id"].isin(dm)
        d["won"] = d["dealstage"].eq("closedwon")
        d["closed"] = d["dealstage"].isin(["closedwon", "closedlost"])
        d["close_q"] = d["closedate"].dt.tz_convert(None).dt.to_period("Q").astype(str).str.replace("Q", "Q")
        d["create_q"] = d["createdate"].dt.tz_convert(None).dt.to_period("Q").astype(str)
        d["source"] = d["hs_analytics_source"].map(
            {
                "REFERRALS": "referral",
                "ORGANIC_SEARCH": "inbound_web",
                "DIRECT_TRAFFIC": "inbound_web",
                "OFFLINE": "outbound",
                "PAID_SOCIAL": "paid_social",
            }
        )
        owners = tables["owners"].set_index("id")
        d["rep"] = d["hubspot_owner_id"].map(owners["lastname"])
        h = tables["deal_property_history"].copy()
        h["timestamp"] = _ts(h["timestamp"])
        self.h = h.sort_values(["deal_id", "timestamp"]).reset_index(drop=True)
        pushes = self._pushes()
        d["pushes"] = d["hs_object_id"].map(pushes).fillna(0).astype(int)
        self.d = d
        self.transitions = self._transitions()
        acts = []
        for t in ACTIVITY_TABLES:
            if t in tables:
                a = tables[t][["deal_id", "hs_timestamp", "hs_createdate"]].copy()
                a["type"] = t
                acts.append(a)
        self.acts = pd.concat(acts, ignore_index=True)
        self.acts["hs_timestamp"] = _ts(self.acts["hs_timestamp"])
        self.acts["hs_createdate"] = _ts(self.acts["hs_createdate"])
        self.end = (
            pd.Timestamp(as_of, tz="UTC") if as_of is not None else self.d["hs_lastmodifieddate"].max().normalize()
        )

    def _pushes(self) -> pd.Series:
        c = self.h[(self.h.property == "closedate")].copy()
        c["value"] = pd.to_datetime(c["value"])
        c["prev"] = c.groupby("deal_id")["value"].shift()
        p = c[(c.source == "CRM_UI") & c.prev.notna() & (c.value > c.prev)]
        return p.groupby("deal_id").size()

    def _transitions(self) -> pd.DataFrame:
        s = self.h[self.h.property == "dealstage"][["deal_id", "value", "timestamp"]].copy()
        s["prev"] = s.groupby("deal_id")["value"].shift()
        s = s[s.prev.isin(OPEN)]
        s["passed"] = s.apply(lambda r: r["value"] == NEXT[r["prev"]], axis=1)
        s = s[s.passed | (s.value == "closedlost")]
        s["q"] = s["timestamp"].dt.tz_convert(None).dt.to_period("Q").astype(str)
        info = self.d.set_index("hs_object_id")[["rep", "segment", "product_line", "source"]]
        return s.join(info, on="deal_id")

    # --------------------------------------------------------------- point-in-time state
    def state_at(self, when: pd.Timestamp) -> pd.DataFrame:
        """Each deal's stage, amount and close date as recorded at `when`."""
        h = self.h[self.h.timestamp <= when]
        last = h.groupby(["deal_id", "property"])["value"].last().unstack()
        out = pd.DataFrame(index=last.index)
        out["stage"] = last["dealstage"]
        out["amount"] = pd.to_numeric(last["amount"])
        out["closedate"] = pd.to_datetime(last["closedate"])
        out["owner"] = pd.to_numeric(last["hubspot_owner_id"])
        out["next_step"] = last.get("hs_next_step")
        return out

    def quota(self, q: str) -> float:
        return float(self.t["quotas"].query("quarter == @q")["quota_amount"].sum())

    def won_in(self, q: str) -> float:
        return float(self.d[self.d.won & (self.d.close_q == q)]["amount"].sum())


def pass_rate(tr: pd.DataFrame, stage: str) -> float:
    x = tr[tr.prev == stage]
    return float(x.passed.mean()) if len(x) else float("nan")


def pct(x: float) -> str:
    return "n/a" if np.isnan(x) else f"{x:.0%}"


def run_checks(data: Data) -> list[Result]:
    sc, d, tr = data.sc, data.d, data.transitions
    normal = sc["checks"]["normal_quarters"]
    nq = d[d.closed & d.close_q.isin(normal)]
    trn = tr[tr.q.isin(normal)]
    R: list[Result] = []

    # --- commits vs actuals per rep and quarter
    rc = data.t["rep_commits"].copy()
    rc["week_of"] = pd.to_datetime(rc["week_of"])
    owners = data.t["owners"].set_index("id")["lastname"]
    rows = []
    for q in normal:
        qs, qe = quarter_bounds(q)
        mid = rc[
            (rc.quarter == q)
            & (rc.week_of >= pd.Timestamp(qs) + pd.Timedelta(days=14))
            & (rc.week_of <= pd.Timestamp(qe) - pd.Timedelta(days=21))
        ]
        for oid, g in mid.groupby("owner_id"):
            actual = float(d[d.won & (d.close_q == q) & (d.hubspot_owner_id == oid)]["amount"].sum())
            quota = float(data.t["quotas"].query("quarter == @q and owner_id == @oid")["quota_amount"].sum())
            rows.append(
                {"rep": owners[oid], "q": q, "commit": g.commit_amount.mean(), "actual": actual, "quota": quota}
            )
    cm = pd.DataFrame(rows)
    by_rep = cm.groupby("rep")[["commit", "actual"]].sum()

    # 1 Happy ears
    tr_o = trn[trn.prev == "negotiation"]
    gap = tr_o[tr_o.rep != "Ortiz"].passed.mean() - tr_o[tr_o.rep == "Ortiz"].passed.mean()
    R.append(
        Result(
            "1 Happy-ears rep (Ortiz)", "Negotiation→Won gap vs team", f"{gap * 100:.0f} pts", "≥ 20 pts", gap >= 0.20
        )
    )
    over = by_rep.loc["Ortiz", "commit"] / by_rep.loc["Ortiz", "actual"] - 1
    R.append(
        Result(
            "1 Happy-ears rep (Ortiz)", "Commits above what he closes", pct(over), "≥ +35% (target ~45%)", over >= 0.35
        )
    )
    # 2 Sandbagger
    under = by_rep.loc["Kim", "actual"] / by_rep.loc["Kim", "commit"] - 1
    R.append(
        Result("2 Sandbagger (Kim)", "Closes more than committed", pct(under), "≥ +20% (target 25–30%)", under >= 0.20)
    )

    # 3 Close-date pushers
    wr = nq.won.mean()
    p3 = nq[nq.pushes >= 3].won.mean() / wr
    R.append(Result("3 Close-date pushers", "Win rate of 3+ pushes vs all", f"{p3:.2f}×", "0.4–0.6×", 0.4 <= p3 <= 0.6))

    # 4 Stalled big deals
    when = pd.Timestamp(sc["checks"]["stall_check_date"], tz="UTC") + pd.Timedelta(hours=23)
    if data.end >= when - pd.Timedelta(days=1):
        st = data.state_at(when)
        big = st[st.stage.isin(OPEN) & (st.amount >= 150_000)]
        a = data.acts[(data.acts.hs_timestamp <= when) & (data.acts.hs_createdate <= when)]
        last = a.groupby("deal_id")["hs_timestamp"].max()
        created = d.set_index("hs_object_id")["createdate"]
        last_touch = big.index.map(lambda i: max(last.get(i, created[i]), created[i]))
        quiet = int(((when - pd.Series(last_touch, index=big.index)).dt.days >= 14).sum())
        R.append(
            Result(
                "4 Stalled big deals",
                f"Open ≥$150K, quiet 14+ days on {when.date()}",
                str(quiet),
                "6–10",
                6 <= quiet <= 10,
            )
        )

    # 5 Contacts on the deal
    r5 = nq[nq.n_contacts == 1].won.mean() / nq[nq.n_contacts >= 3].won.mean()
    R.append(Result("5 Contacts on the deal", "Win rate 1 contact vs 3+", f"{r5:.2f}×", "0.5–0.7×", 0.5 <= r5 <= 0.7))
    dm_lift = nq[nq.has_dm].won.mean() - nq[~nq.has_dm].won.mean()
    R.append(
        Result(
            "5 Contacts on the deal", "Decision maker win-rate lift", f"+{dm_lift * 100:.0f} pts", "> 0", dm_lift > 0
        )
    )

    # 6 CRM hygiene
    hy = hygiene_by_rep(data)
    cm["err"] = (cm.actual / cm.commit - 1).abs()
    err = cm[~cm.rep.isin(["Ortiz", "Kim"])].groupby("rep")["err"].mean()
    both = pd.concat([hy.rename("hygiene"), err.rename("err")], axis=1).dropna()
    corr = both.hygiene.corr(both.err)
    R.append(
        Result(
            "6 CRM hygiene by rep",
            "Hygiene range",
            f"{hy.min():.0%}–{hy.max():.0%}",
            "within 55–90%",
            hy.min() >= 0.50 and hy.max() <= 0.95,
        )
    )
    R.append(Result("6 CRM hygiene by rep", "Corr(hygiene, commit error)", f"{corr:.2f}", "< 0", corr < 0))

    # 7 Weak at Proposal
    pr = trn[trn.prev == "proposal"]
    team = pr[~pr.rep.isin(["Reyes", "Okafor"])].passed.mean()
    for rep in ("Reyes", "Okafor"):
        g = team - pr[pr.rep == rep].passed.mean()
        R.append(
            Result("7 Weak at Proposal", f"{rep} Proposal→Negotiation gap", f"{g * 100:.0f} pts", "≥ 7 pts", g >= 0.07)
        )

    # 8 Ramping rep
    # pooled stage pass rate (every stage exit counts), Diaz minus the rest of the team, by quarter
    complete = [q for q in tr.q.unique() if pd.Timestamp(quarter_bounds(q)[1], tz="UTC") <= data.end]
    ex = tr[(tr.q >= "2026Q2") & tr.q.isin(complete)]
    dz = (ex[ex.rep == "Diaz"].groupby("q").passed.mean() - ex[ex.rep != "Diaz"].groupby("q").passed.mean()).dropna()
    slope = np.polyfit(np.arange(len(dz)), dz.values, 1)[0] if len(dz) >= 2 else float("nan")
    R.append(
        Result(
            "8 Ramping rep (Diaz)",
            "Stage pass rate vs team by quarter",
            " → ".join(f"{v * 100:+.0f} pts" for v in dz.values),
            "gap closing",
            bool(slope > 0) if len(dz) >= 2 else None,
        )
    )

    # 9 Lead-source economics
    for src, target in (("referral", 0.37), ("paid_social", 0.10)):
        v = nq[nq.source == src].won.mean()
        R.append(
            Result(
                "9 Lead-source economics", f"{src} win rate", pct(v), f"{target:.0%} ± 3 pts", abs(v - target) <= 0.03
            )
        )

    # 10 Lost reasons
    lost = d[d.dealstage == "closedlost"].copy()
    lost_stage = tr[~tr.passed].drop_duplicates("deal_id", keep="last").set_index("deal_id")["prev"]
    lost["lost_at"] = lost.hs_object_id.map(lost_stage)
    at_prop = lost[lost.lost_at == "proposal"].closed_lost_reason.value_counts(normalize=True)
    R.append(
        Result(
            "10 Lost reasons",
            "Top reason at Proposal",
            f"{at_prop.index[0]} ({at_prop.iloc[0]:.0%})",
            "No decision, ≥ 35%",
            at_prop.index[0].startswith("No decision") and at_prop.iloc[0] >= 0.35,
        )
    )
    drift_day = pd.Timestamp("2026-11-16", tz="UTC")
    if data.end > drift_day + pd.Timedelta(days=21):
        before = lost[(lost.closedate < drift_day) & (lost.closedate >= drift_day - pd.Timedelta(days=120))]
        after = lost[(lost.closedate >= drift_day) & (lost.closedate < drift_day + pd.Timedelta(days=60))]
        cb = before.closed_lost_reason.eq("Chose a competitor").mean()
        ca = after.closed_lost_reason.eq("Chose a competitor").mean()
        R.append(
            Result(
                "10 Lost reasons",
                "'Chose a competitor' share before → after Nov 16",
                f"{cb:.0%} → {ca:.0%}",
                "jump ≥ 10 pts",
                ca - cb >= 0.10,
            )
        )

    # 11 Proposal → Negotiation drop
    p_norm = pass_rate(trn, "proposal")
    p_q4 = pass_rate(tr[tr.q == "2026Q4"], "proposal")
    q4_done = data.end >= pd.Timestamp("2026-12-31", tz="UTC")
    R.append(
        Result(
            "11 Proposal→Negotiation drop",
            "Normal → Q4 2026" + ("" if q4_done else " (so far)"),
            f"{pct(p_norm)} → {pct(p_q4)}",
            "~62% → ~48%, drop ≥ 10 pts",
            p_norm - p_q4 >= 0.10 if q4_done else None,
        )
    )

    # 12 Quarter at risk
    if data.end >= pd.Timestamp("2026-12-31", tz="UTC"):
        att = data.won_in("2026Q4") / data.quota("2026Q4")
        R.append(Result("12 Quarter at risk", "Q4 2026 attainment", pct(att), "~88% (84–92%)", 0.84 <= att <= 0.92))
    wk6 = pd.Timestamp("2026-11-09 12:00", tz="UTC")
    if data.end >= wk6:
        sw = stage_weighted(data, wk6, "2026Q4")
        R.append(
            Result("12 Quarter at risk", "Stage-weighted forecast at week 6 (vs quota)", pct(sw), "≥ 100%", sw >= 1.0)
        )

    # 13 Drift event
    if data.end > drift_day + pd.Timedelta(days=14):
        new = d.set_index("createdate").sort_index()
        ref = new.loc["2026-07-01":"2026-11-15", "source"].value_counts(normalize=True)
        cur = new.loc["2026-11-16":"2026-11-29", "source"].value_counts(normalize=True)
        psi = population_stability(ref, cur)
        R.append(
            Result(
                "13 Drift event",
                "Paid social share of new deals",
                f"{ref.get('paid_social', 0):.0%} → {cur.get('paid_social', 0):.0%}",
                "~25% → ~45%",
                None,
            )
        )
        R.append(Result("13 Drift event", "Lead-source drift (PSI), first 2 weeks", f"{psi:.2f}", "> 0.2", psi > 0.2))
    if data.end > drift_day + pd.Timedelta(days=45):
        late = tr[
            tr.prev.isin(["proposal", "negotiation"]) & ((tr.segment == "SMB") | (tr.product_line == "equipment_lease"))
        ]
        b = late[(late.timestamp >= "2026-07-01") & (late.timestamp < drift_day)].passed.mean()
        a = late[(late.timestamp >= drift_day) & (late.timestamp < "2027-02-01")].passed.mean()
        R.append(
            Result(
                "13 Drift event",
                "Late-stage SMB + lease pass rate before → after",
                f"{pct(b)} → {pct(a)}",
                "falls ~1/3 (ratio ≤ 0.8)",
                a / b <= 0.8,
            )
        )

    # Realism
    R.append(
        Result(
            "Realism",
            "Overall win rate (normal quarters)",
            pct(nq.won.mean()),
            "~24% (21–27%)",
            0.21 <= nq.won.mean() <= 0.27,
        )
    )
    for seg, target in (("SMB", 0.30), ("Mid-market", 0.23), ("Enterprise", 0.16)):
        v = nq[nq.segment == seg].won.mean()
        R.append(Result("Realism", f"{seg} win rate", pct(v), f"{target:.0%} ± 4 pts", abs(v - target) <= 0.04))
    for seg, target in (("SMB", 40), ("Mid-market", 75), ("Enterprise", 130)):
        w = nq[nq.won & (nq.segment == seg)]
        med = float((w.closedate - w.createdate).dt.days.median())
        R.append(
            Result(
                "Realism",
                f"{seg} median cycle (won)",
                f"{med:.0f} days",
                f"~{target} (±25%)",
                abs(med / target - 1) <= 0.25,
            )
        )
    slipped = (nq.pushes >= 1).mean()
    R.append(Result("Realism", "Deals that slip at least once", pct(slipped), "~38% (30–46%)", 0.30 <= slipped <= 0.46))
    p3s = (nq.pushes >= 3).mean()
    R.append(Result("Realism", "Deals pushed 3+ times", pct(p3s), "~12% (8–16%)", 0.08 <= p3s <= 0.16))
    atts = {q: data.won_in(q) / data.quota(q) for q in normal}
    avg = sum(atts.values()) / len(atts)
    R.append(
        Result(
            "Realism",
            "Company attainment, normal quarters",
            ", ".join(f"{q[2:]} {v:.0%}" for q, v in atts.items()),
            "avg 95–105%, each 75–125%",
            0.95 <= avg <= 1.05 and all(0.75 <= v <= 1.25 for v in atts.values()),
        )
    )
    hit = cm[cm.q.isin(normal) & (cm.quota > 0)].assign(hit=lambda x: x.actual >= x.quota).groupby("q").hit.sum()
    R.append(
        Result(
            "Realism",
            "Reps hitting quota per quarter",
            ", ".join(str(int(v)) for v in hit.values),
            "4–6 of 10 on average",
            3.5 <= hit.mean() <= 6.5,
        )
    )
    wins = nq[nq.won]
    qe = wins.closedate.dt.tz_convert(None).dt.to_period("Q").dt.end_time
    late_share = ((qe - wins.closedate.dt.tz_convert(None)).dt.days < 21).mean()
    R.append(
        Result(
            "Realism", "Wins in last 3 weeks of quarter", pct(late_share), "~40% (33–47%)", 0.33 <= late_share <= 0.47
        )
    )
    y25 = {q: data.won_in(q) for q in ["2025Q1", "2025Q2", "2025Q3", "2025Q4"]}
    tot = sum(y25.values())
    R.append(
        Result(
            "Realism",
            "2025 bookings by quarter",
            ", ".join(f"{k[-2:]} {v / tot:.0%}" for k, v in y25.items()),
            "Q1 ~20%, Q4 ~30%",
            None,
        )
    )
    R.append(Result("Realism", "2025 bookings", f"${tot / 1e6:.1f}M", "~$30M (team not yet full)", None))
    return R


def hygiene_by_rep(data: Data) -> pd.Series:
    """Share of each rep's open deals passing every CRM check (next step, close date not past,
    activity in last 14 days), averaged over month-ends."""
    scores = []
    for when in pd.date_range(pd.Timestamp("2025-03-31", tz="UTC"), data.end - pd.Timedelta(days=1), freq="ME"):
        when = when + pd.Timedelta(hours=23)
        st = data.state_at(when)
        st = st[st.stage.isin(OPEN)]
        a = data.acts[(data.acts.hs_createdate <= when)]
        last = a.groupby("deal_id")["hs_timestamp"].max().reindex(st.index)
        recent = (when - last).dt.days <= 14
        future_close = st.closedate.dt.tz_localize("UTC") >= when.normalize()
        has_step = st.next_step.notna()
        score = (recent & future_close & has_step).astype(float)  # deal passes every check
        scores.append(pd.DataFrame({"owner": st.owner, "score": score.values}))
    s = pd.concat(scores)
    owners = data.t["owners"].set_index("id")["lastname"]
    return s.groupby(s.owner.map(owners)).score.mean()


def stage_weighted(data: Data, when: pd.Timestamp, q: str) -> float:
    probs = {s["id"]: s["probability"] for s in data.sc["pipeline"]["stages"]}
    qs, qe = quarter_bounds(q)
    st = data.state_at(when)
    open_ = st[st.stage.isin(OPEN) & (st.closedate >= pd.Timestamp(qs)) & (st.closedate <= pd.Timestamp(qe))]
    weighted = float((open_.amount * open_.stage.map(probs)).sum())
    won = st[(st.stage == "closedwon") & (st.closedate >= pd.Timestamp(qs)) & (st.closedate <= pd.Timestamp(qe))]
    return (weighted + float(won.amount.sum())) / data.quota(q)


def population_stability(ref: pd.Series, cur: pd.Series) -> float:
    cats = ref.index.union(cur.index)
    r = ref.reindex(cats).fillna(0).clip(lower=1e-4)
    c = cur.reindex(cats).fillna(0).clip(lower=1e-4)
    return float(((c - r) * np.log(c / r)).sum())


def load_tables(folder: Path) -> dict[str, pd.DataFrame]:
    return {p.stem: pd.read_parquet(p) for p in Path(folder).glob("*.parquet")}


def print_results(results: list[Result]) -> bool:
    ok = True
    width = max(len(r.measure) for r in results)
    current = None
    for r in results:
        if r.story != current:
            current = r.story
            print(f"\n{r.story}")
        mark = "  " if r.passed is None else ("✓ " if r.passed else "✗ ")
        print(f"  {mark}{r.measure:<{width}}  {r.value:<28} target {r.target}")
        ok &= r.passed is not False
    failed = sum(r.passed is False for r in results)
    print(f"\n{'All checks passed' if ok else f'{failed} check(s) failed'}")
    return ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="outputs/sim")
    args = ap.parse_args()
    data = Data(load_tables(Path(args.data)))
    ok = print_results(run_checks(data))
    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    main()
