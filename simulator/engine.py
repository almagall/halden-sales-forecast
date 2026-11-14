"""Halden CRM simulator.

One engine generates both the backfilled history and each new week, so there is no seam
between them. Every deal carries hidden traits (true quality, true timing) that the model
never sees; the CRM fields it writes are noisy signals of those traits. Outcomes emerge
from the simulation rather than being typed in.

Usage:
    eng = Engine.new()                 # fresh state at the scenario's warm-up start
    batch = eng.run_until(date)        # simulate through `date` (a Sunday), get changed records
    blob = eng.dumps(); Engine.loads(blob)   # save / restore state between weekly runs

Each week uses its own random seed (scenario seed + the week's Monday), so re-running a week
from the state saved before it reproduces exactly the same records.
"""

from __future__ import annotations

import datetime as dt
import math
import pickle
import zlib
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import yaml
from faker import Faker

from . import text
from .calendar import (
    ONE_DAY,
    as_date,
    at,
    monday_of,
    month_end,
    next_business_day,
    quarter_end,
    quarter_label,
    quarter_of,
    quarter_start,
)

SCENARIO_PATH = Path(__file__).with_name("scenario.yaml")
OPEN_STAGES = ["qualified", "discovery", "proposal", "negotiation"]
NEXT_STAGE = {"qualified": "discovery", "discovery": "proposal", "proposal": "negotiation"}
SEGMENTS = ["SMB", "Mid-market", "Enterprise"]
ACTIVITY_TABLES = ["emails", "calls", "meetings", "notes", "tasks"]

# Primary keys for de-duplicating records within a batch (latest version wins)
TABLE_KEYS = {
    "owners": ("id",),
    "pipeline_stages": ("pipeline_id", "stage_id"),
    "companies": ("hs_object_id",),
    "contacts": ("hs_object_id",),
    "deals": ("hs_object_id",),
    "deal_company": ("from_id", "to_id"),
    "deal_contact": ("from_id", "to_id"),
    "deal_property_history": ("deal_id", "property", "timestamp"),
    "quotas": ("owner_id", "quarter"),
    "rep_commits": ("owner_id", "week_of"),
    **{t: ("hs_object_id",) for t in ACTIVITY_TABLES},
}


def load_scenario(path: Path | str | None = None) -> dict:
    with open(path or SCENARIO_PATH) as f:
        return yaml.safe_load(f)


def logit(p: float) -> float:
    return math.log(p / (1 - p))


def sigmoid(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


def pick(rng: np.random.Generator, weights: dict):
    keys = list(weights)
    p = np.array([weights[k] for k in keys], dtype=float)
    return keys[int(rng.choice(len(keys), p=p / p.sum()))]


@dataclass
class Rep:
    id: int
    first: str
    last: str
    team: str
    quota: float
    hired: dt.date
    skill: float = 0.0
    stage: dict = field(default_factory=dict)
    optimism: float = 0.9
    commit_bias: float = 1.0
    hygiene: float = 0.8
    enterprise_weight: float = 1.0
    ramp_days: int = 0
    ramp_from: float = -0.6
    takeover: int = 0

    def ramp(self, d: dt.date) -> float:
        if not self.ramp_days:
            return 1.0
        return min(1.0, max(0.0, (d - self.hired).days / self.ramp_days))

    def skill_at(self, d: dt.date) -> float:
        if not self.ramp_days:
            return self.skill
        r = self.ramp(d)
        return self.ramp_from * (1 - r) + self.skill * r


@dataclass
class Company:
    id: int
    name: str
    domain: str
    industry: str
    employees: int
    revenue: int
    city: str
    state: str
    team: str
    segment: str
    created: dt.datetime
    owner_id: int | None = None
    is_customer: bool = False
    contacts: list = field(default_factory=list)  # contact row dicts (+ "_emitted")
    emitted: bool = False


@dataclass
class Deal:
    id: int
    name: str
    company_id: int
    owner_id: int
    segment: str
    product: str
    source: str
    hs_source: str
    dealtype: str
    amount: float
    created: dt.datetime
    quality: float  # hidden
    timing: float  # hidden
    contact_target: int  # hidden
    dm_index: int  # hidden: which contact (0-based) is the decision maker, -1 if none
    contact_plan: list  # hidden: dates when further contacts join
    stage: str = "qualified"
    stage_entered: dt.date | None = None
    next_exit: dt.date | None = None
    closedate: dt.date | None = None
    next_step: str | None = None
    contacts: list = field(default_factory=list)
    stalled_since: dt.date | None = None
    pushes: int = 0
    status: str = "open"
    lost_reason: str | None = None
    closed_on: dt.date | None = None
    reopened: bool = False
    lingering: bool = False  # hidden: already doomed, dragging on before it's marked lost
    buffer: list = field(default_factory=list)  # records held until cutover


class Engine:
    def __init__(self, scenario: dict):
        self.sc = scenario
        cal = scenario["calendar"]
        self.seed = int(scenario["seed"])
        self.warmup_start = as_date(cal["warmup_start"])
        self.cutover = as_date(cal["cutover"])
        self.reps = [Rep(**{k: (as_date(v) if k == "hired" else v) for k, v in r.items()}) for r in scenario["reps"]]
        self.rep_by_id = {r.id: r for r in self.reps}
        self.today = self.warmup_start
        self.ids = {
            "company": 21_400_000_000,
            "contact": 96_100_000_000,
            "deal": 18_300_000,
            "activity": 41_200_000_000,
        }
        self.companies: dict[int, Company] = {}
        self.open: list[Deal] = []
        self.reopen_queue: list[tuple[dt.date, Deal]] = []
        self.outbox: list[tuple[dt.datetime, str, dict]] = []
        self.won_by_rep_q: dict[tuple[int, str], float] = {}
        self.quota_quarters: set[str] = set()
        self.pulled_quarters: set[str] = set()
        self.owners_emitted: set[int] = set()
        self._rng = None
        self._fake = None
        self._week = None
        self._calibrate()

    # ------------------------------------------------------------------ persistence
    @classmethod
    def new(cls, scenario_path: Path | str | None = None) -> Engine:
        return cls(load_scenario(scenario_path))

    def __getstate__(self):
        state = self.__dict__.copy()
        state.update(_rng=None, _fake=None, _week=None)
        return state

    def dumps(self) -> bytes:
        return zlib.compress(pickle.dumps(self, protocol=pickle.HIGHEST_PROTOCOL), 6)

    @staticmethod
    def loads(blob: bytes) -> Engine:
        return pickle.loads(zlib.decompress(blob))

    # ------------------------------------------------------------------ calibration
    def _calibrate(self):
        """Find hidden segment and lead-source offsets so expected win rates hit the scenario targets."""
        sc, rng = self.sc, np.random.default_rng(12345)  # fixed: offsets do not depend on the run seed
        n = 60_000
        seg_names, src_names = SEGMENTS, list(sc["lead_sources"])
        mix = dict(sc["source_mix"][0]["mix"])
        mix["paid_social"] = 0.15
        src = rng.choice(len(src_names), n, p=np.array([mix[s] for s in src_names]) / sum(mix.values()))
        tilt = np.array([sc["lead_sources"][s]["smb_tilt"] for s in src_names])[src]
        base = np.array([sc["segments"][s]["share"] for s in seg_names])
        w = base[None, :] * np.exp(np.outer(tilt, [1.0, 0.0, -1.0]))
        w /= w.sum(1, keepdims=True)
        seg = (w.cumsum(1) > rng.random(n)[:, None]).argmax(1)
        eff = sc["deal_effects"]
        ncont = np.zeros(n, int)
        dm = np.zeros(n)
        for i, s in enumerate(seg_names):
            dist = sc["segments"][s]["contacts"]
            idx = seg == i
            ncont[idx] = rng.choice(list(dist), idx.sum(), p=np.array(list(dist.values())) / sum(dist.values()))
        dm = (rng.random(n) < 1 - 0.72**ncont).astype(float)
        cust = (rng.random(n) < 0.22).astype(float)
        noise = rng.normal(0, eff["noise_sd"], n)
        z0 = eff["contacts_per_extra"] * np.minimum(ncont - 1, 3) + eff["decision_maker"] * dm
        z0 += eff["existing_customer"] * cust + noise
        reps = [r for r in self.reps]
        rep_idx = rng.integers(0, len(reps), n)
        sw = eff["stage_weight"]
        stage_rep = np.array([[r.stage.get(s, 0.0) + 0.5 * r.skill for s in OPEN_STAGES] for r in reps])[rep_idx]
        base_logit = np.array([logit(sc["pipeline"]["pass_rate"][s]) for s in OPEN_STAGES])
        seg_off, src_off = np.zeros(3), np.zeros(len(src_names))
        seg_t = np.array([sc["segments"][s]["win_rate"] for s in seg_names])
        src_t = np.array([sc["lead_sources"][s]["win_rate"] for s in src_names])
        for _ in range(60):
            z = z0 + seg_off[seg] + src_off[src]
            p = np.prod(1 / (1 + np.exp(-(base_logit[None, :] + sw * z[:, None] + stage_rep))), axis=1)
            for i in range(3):
                seg_off[i] += 0.8 * (logit(seg_t[i]) - logit(p[seg == i].mean())) / (2 * sw)
            z = z0 + seg_off[seg] + src_off[src]
            p = np.prod(1 / (1 + np.exp(-(base_logit[None, :] + sw * z[:, None] + stage_rep))), axis=1)
            for j in range(len(src_names)):
                src_off[j] += 0.8 * (logit(src_t[j]) - logit(p[src == j].mean())) / (2 * sw)
        self.seg_off = dict(zip(seg_names, seg_off.round(4).tolist()))
        self.src_off = dict(zip(src_names, src_off.round(4).tolist()))

    # ------------------------------------------------------------------ running
    def run_until(self, end: dt.date) -> dict[str, list[dict]]:
        """Simulate every day through `end` and return the records changed up to then."""
        end = as_date(end)
        while self.today <= end:
            d = self.today
            if self._week != monday_of(d):
                self._start_week(monday_of(d))
            if d == self.cutover:
                self._cutover(d)
            self._day(d)
            self.today = d + ONE_DAY
        return self._flush(at(end + ONE_DAY, 0))

    def _start_week(self, monday: dt.date):
        self._week = monday
        self._rng = np.random.default_rng([self.seed, monday.toordinal()])
        self._fake = Faker("en_US")
        self._fake.seed_instance(int(self._rng.integers(2**31)))

    def _next_id(self, kind: str) -> int:
        self.ids[kind] += int(self._rng.integers(1, 40))
        return self.ids[kind]

    # ------------------------------------------------------------------ emission
    def _emit(self, table: str, row: dict, mod: dt.datetime, deal: Deal | None = None):
        if self.today < self.cutover:
            if deal is not None:
                deal.buffer.append((mod, table, row))
            return
        self.outbox.append((mod, table, row))

    def _flush(self, before: dt.datetime) -> dict[str, list[dict]]:
        ready, keep = [], []
        for item in self.outbox:
            (ready if item[0] < before else keep).append(item)
        self.outbox = keep
        ready.sort(key=lambda x: x[0])
        out: dict[str, dict] = {}
        for _, table, row in ready:
            key = tuple(row[k] for k in TABLE_KEYS[table])
            out.setdefault(table, {})[key] = dict(row)
        return {t: list(rows.values()) for t, rows in out.items()}

    def _cutover(self, d: dt.date):
        ts = at(d, 9)
        for r in self.reps:
            if r.hired <= d:
                self._emit_owner(r, ts)
        for m in self.sc["managers"]:
            self._emit("owners", self._owner_row(m["id"], m["first"], m["last"], m["team"], ts), ts)
        for s in self.sc["pipeline"]["stages"]:
            self._emit(
                "pipeline_stages",
                {
                    "pipeline_id": self.sc["pipeline"]["id"],
                    "pipeline_label": self.sc["pipeline"]["label"],
                    "stage_id": s["id"],
                    "label": s["label"],
                    "display_order": s["order"],
                    "probability": s["probability"],
                    "is_closed": s["id"] in ("closedwon", "closedlost"),
                },
                ts,
            )
        for deal in self.open:
            self._ensure_company(self.companies[deal.company_id])
            for mod, table, row in deal.buffer:
                self.outbox.append((mod, table, row))
            deal.buffer = []
        self.reopen_queue = []  # deals lost before go-live stay out of the CRM

    def _owner_row(self, oid, first, last, team, ts):
        dom = self.sc["company"]["domain"]
        return {
            "id": oid,
            "firstname": first,
            "lastname": last,
            "email": f"{first}.{last}@{dom}".lower(),
            "teams": team,
            "archived": False,
            "createdat": ts,
            "updatedat": ts,
        }

    def _emit_owner(self, r: Rep, ts: dt.datetime):
        if r.id not in self.owners_emitted:
            self.owners_emitted.add(r.id)
            self._emit("owners", self._owner_row(r.id, r.first, r.last, r.team, ts), ts)

    def _ensure_company(self, c: Company):
        if self.today < self.cutover:
            return
        if not c.emitted:
            c.emitted = True
            self.outbox.append((c.created, "companies", self._company_row(c, c.created)))
        for row in c.contacts:
            if not row["_emitted"] and row["_on_deal"]:
                row["_emitted"] = True
                clean = {k: v for k, v in row.items() if not k.startswith("_")}
                self.outbox.append((row["createdate"], "contacts", clean))

    def _company_row(self, c: Company, mod: dt.datetime) -> dict:
        return {
            "hs_object_id": c.id,
            "name": c.name,
            "domain": c.domain,
            "industry": c.industry,
            "numberofemployees": c.employees,
            "annualrevenue": c.revenue,
            "city": c.city,
            "state": c.state,
            "createdate": c.created,
            "hubspot_owner_id": c.owner_id,
            "hs_lastmodifieddate": mod,
        }

    def _deal_row(self, deal: Deal, mod: dt.datetime) -> dict:
        return {
            "hs_object_id": deal.id,
            "dealname": deal.name,
            "pipeline": self.sc["pipeline"]["id"],
            "dealstage": deal.stage,
            "amount": deal.amount,
            "createdate": deal.created,
            "closedate": at(deal.closedate, 17) if deal.closedate else None,
            "hubspot_owner_id": deal.owner_id,
            "dealtype": deal.dealtype,
            "hs_next_step": deal.next_step,
            "hs_analytics_source": deal.hs_source,
            "product_line": deal.product,
            "closed_lost_reason": deal.lost_reason,
            "hs_lastmodifieddate": mod,
        }

    def _touch(self, deal: Deal, mod: dt.datetime):
        self._emit("deals", self._deal_row(deal, mod), mod, deal)

    def _history(self, deal: Deal, prop: str, value, ts: dt.datetime, source: str = "CRM_UI"):
        val = value.isoformat() if isinstance(value, dt.date) else (None if value is None else str(value))
        self._emit(
            "deal_property_history",
            {"deal_id": deal.id, "property": prop, "value": val, "timestamp": ts, "source": source},
            ts,
            deal,
        )

    # ------------------------------------------------------------------ scenario lookups
    def _source_mix(self, d: dt.date) -> dict:
        mix = self.sc["source_mix"][0]["mix"]
        for row in self.sc["source_mix"]:
            if as_date(row["from"]) <= d:
                mix = row["mix"]
        return mix

    def _events(self, d: dt.date):
        for e in self.sc.get("events", []):
            if as_date(e["from"]) <= d <= as_date(e["to"]):
                yield e

    def _event_applies(self, e: dict, deal: Deal) -> bool:
        a = e.get("applies_to")
        if not a:
            return True
        return deal.segment in a.get("segments", []) or deal.product in a.get("products", [])

    def _volume_factor(self, d: dt.date) -> float:
        v = self.sc["volume"]
        f = v["month"][d.month]
        for w in v["slow_weeks"] + v.get("boosts", []):
            if as_date(w["from"]) <= d <= as_date(w["to"]):
                f *= w["x"]
        return f

    def _capacity(self, d: dt.date) -> float:
        total = sum(r.quota for r in self.reps)
        active = sum(r.quota * max(0.6, r.ramp(d)) for r in self.reps if r.hired <= d)
        return active / total

    def _stall_shift(self, d: dt.date) -> float:
        return sum(e.get("stall_shift", 0.0) for e in self._events(d))

    # ------------------------------------------------------------------ deal mechanics
    def _dwell(self, deal: Deal, stage: str, rng=None) -> float:
        seg = self.sc["segments"][deal.segment]
        b = self.sc["behavior"]
        days = seg["cycle_days"] * self.sc["pipeline"]["dwell_share"][stage] * deal.timing
        days *= math.exp(-b["slow_for_low_quality"] * deal.quality)
        if deal.stalled_since is not None:
            days *= b["stall"]["slow_x"]
        if rng is not None:
            days *= float(rng.lognormal(0, 0.45))
        return max(1.0, days)

    def _pass_prob(self, deal: Deal, stage: str, d: dt.date) -> float:
        sc = self.sc
        rep = self.rep_by_id[deal.owner_id]
        x = logit(sc["pipeline"]["pass_rate"][stage]) + sc["deal_effects"]["stage_weight"] * deal.quality
        x += rep.stage.get(stage, 0.0) + 0.5 * rep.skill_at(d)
        if deal.stalled_since is not None and d >= deal.stalled_since and stage in ("proposal", "negotiation"):
            x += sc["behavior"]["stall"]["pass_penalty"]
        mult = 1.0
        for e in self._events(d):
            x += e.get("pass_shift", {}).get(stage, 0.0)
            if "pass_multiplier" in e and self._event_applies(e, deal):
                mult *= e["pass_multiplier"].get(stage, 1.0)
        return sigmoid(x) * mult

    def _remaining_days(self, deal: Deal) -> float:
        later = OPEN_STAGES[OPEN_STAGES.index(deal.stage) + 1 :]
        return sum(self._dwell(deal, s) for s in later)

    def _p_win_this_quarter(self, deal: Deal, d: dt.date) -> float:
        """Oracle used for rep commits: chance the deal is won by quarter end, given what the rep sees."""
        qe = quarter_end(d)
        est_close = deal.next_exit + dt.timedelta(days=self._remaining_days(deal))
        if est_close > qe + dt.timedelta(days=7):
            return 0.0
        p = 1.0
        for s in OPEN_STAGES[OPEN_STAGES.index(deal.stage) :]:
            p *= self._pass_prob(deal, s, d)
        return p * (1.0 if est_close <= qe else 0.4)

    def _estimate_close(self, deal: Deal, d: dt.date, rep: Rep, rng) -> dt.date:
        """What the rep types into the close date: optimistic guess at remaining time."""
        seg = self.sc["segments"][deal.segment]
        share = self.sc["pipeline"]["dwell_share"]
        left = sum(share[s] for s in OPEN_STAGES[OPEN_STAGES.index(deal.stage) :])
        days = seg["cycle_days"] * left * rep.optimism * float(rng.lognormal(0, 0.22))
        guess = d + dt.timedelta(days=max(7, round(days)))
        if rng.random() < 0.35:
            guess = month_end(guess)
        return next_business_day(guess)

    # ------------------------------------------------------------------ daily loop
    def _day(self, d: dt.date):
        business = d.weekday() < 5
        if d >= self.cutover and d.weekday() == 0:
            self._emit_quotas(d)
            self._weekly_commits(d)
        for r in self.reps:
            if r.hired == d:
                self._hire(r, d)
        if business:
            self._create_deals(d)
        due = [x for x in self.reopen_queue if x[0] <= d]
        if due:
            self.reopen_queue = [x for x in self.reopen_queue if x[0] > d]
            for _, deal in due:
                self._reopen(deal, d)
        if not business:
            return
        qe = quarter_end(d)
        ql = quarter_label(d)
        if (qe - d).days <= 20 and ql not in self.pulled_quarters:
            self.pulled_quarters.add(ql)
            self._quarter_end_pull(d, qe)
        holiday = self._volume_factor(d) / self.sc["volume"]["month"][d.month]
        for deal in list(self.open):
            while deal.contact_plan and deal.contact_plan[0] <= d:
                deal.contact_plan.pop(0)
                self._add_contact(deal, d)
            if d >= deal.next_exit:
                self._exit(deal, d)
                if deal.status != "open":
                    continue
            self._activities(deal, d, holiday)
            self._closedate_upkeep(deal, d)

    def _hire(self, r: Rep, d: dt.date):
        if d >= self.cutover:
            self._emit_owner(r, at(d, 15))
        if not r.takeover:
            return
        pool = [
            x
            for x in self.open
            if self.rep_by_id[x.owner_id].team == r.team
            and x.stage in ("qualified", "discovery")
            and x.segment != "Enterprise"
        ]
        self._rng.shuffle(pool)
        for deal in pool[: r.takeover]:
            ts = at(d, 16)
            deal.owner_id = r.id
            self._history(deal, "hubspot_owner_id", r.id, ts)
            self._touch(deal, ts)

    def _create_deals(self, d: dt.date):
        sc, rng = self.sc, self._rng
        mix = self._source_mix(d)
        paid = mix.get("paid_social", 0.0)
        lam = sc["volume"]["deals_per_week"] / 5 * self._volume_factor(d) * self._capacity(d) / (1 - paid)
        for _ in range(int(rng.poisson(lam))):
            self._new_deal(d, mix)

    def _new_deal(self, d: dt.date, mix: dict):
        sc, rng = self.sc, self._rng
        source = pick(rng, mix)
        src_cfg = sc["lead_sources"][source]
        hs_source = src_cfg["hs"][int(rng.integers(len(src_cfg["hs"])))]
        tilt = src_cfg["smb_tilt"]
        seg_w = {s: sc["segments"][s]["share"] * math.exp(tilt * t) for s, t in zip(SEGMENTS, [1, 0, -1])}
        segment = pick(rng, seg_w)
        product = pick(rng, {k: v["share"] for k, v in sc["products"].items()})
        if segment == "SMB" and product == "equipment_purchase" and rng.random() < 0.25:
            product = "equipment_lease"

        company, existing = None, False
        if rng.random() < sc["volume"]["existing_company_share"]:
            pool = [c for c in self.companies.values() if c.segment == segment]
            if pool:
                customers = [c for c in pool if c.is_customer]
                src_pool = customers if customers and rng.random() < 0.6 else pool
                company = src_pool[int(rng.integers(len(src_pool)))]
                existing = True
        if company is None:
            company = self._new_company(d, segment)

        team_reps = [r for r in self.reps if r.team == company.team and r.hired <= d]
        prev = self.rep_by_id.get(company.owner_id)
        if existing and prev and prev.hired <= d and rng.random() < 0.7:
            rep = prev
        else:
            w = {
                r.id: r.quota * max(0.6, r.ramp(d)) * (r.enterprise_weight if segment == "Enterprise" else 1.0)
                for r in team_reps
            }
            rep = self.rep_by_id[pick(rng, w)]
        if company.owner_id is None:
            company.owner_id = rep.id

        seg = sc["segments"][segment]
        amount = seg["typical_amount"] * sc["products"][product]["amount_x"] * float(rng.lognormal(-0.04, 0.38))
        amount = max(1500.0, round(amount / 500) * 500)
        dist = seg["contacts"]
        n_contacts = int(pick(rng, dist))
        dm_index = -1
        if rng.random() < 1 - 0.72**n_contacts:
            dm_index = int(rng.integers(0, n_contacts)) if n_contacts > 1 else 0
        eff = sc["deal_effects"]
        quality = (
            self.seg_off[segment]
            + self.src_off[source]
            + eff["contacts_per_extra"] * min(n_contacts - 1, 3)
            + eff["decision_maker"] * (dm_index >= 0)
            + eff["existing_customer"] * company.is_customer
            + float(rng.normal(0, eff["noise_sd"]))
        )
        timing = float(rng.lognormal(0, sc["behavior"]["slip_timing_sd"]))
        created = at(d, float(rng.uniform(13.5, 23.5)))
        words = sc["products"][product]["name"]
        deal = Deal(
            id=self._next_id("deal"),
            name=f"{company.name} - {words[int(rng.integers(len(words)))]}",
            company_id=company.id,
            owner_id=rep.id,
            segment=segment,
            product=product,
            source=source,
            hs_source=hs_source,
            dealtype="existingbusiness" if company.is_customer else "newbusiness",
            amount=amount,
            created=created,
            quality=quality,
            timing=timing,
            contact_target=n_contacts,
            dm_index=dm_index,
            contact_plan=[],
        )
        early = (
            seg["cycle_days"]
            * (sc["pipeline"]["dwell_share"]["qualified"] + sc["pipeline"]["dwell_share"]["discovery"])
            * timing
        )
        deal.contact_plan = sorted(
            d + dt.timedelta(days=max(1, round(early * float(rng.uniform(0.05, 0.9))))) for _ in range(n_contacts - 1)
        )
        deal.stage_entered = d
        deal.next_exit = next_business_day(d + dt.timedelta(days=round(self._dwell(deal, "qualified", rng))))
        deal.closedate = self._estimate_close(deal, d, rep, rng)
        deal.next_step = self._next_step(deal, rep)
        self.open.append(deal)
        self._ensure_company(company)
        self._emit("deal_company", {"from_id": deal.id, "to_id": company.id}, created, deal)
        self._touch(deal, created)
        for prop, val in (
            ("dealstage", "qualified"),
            ("amount", deal.amount),
            ("closedate", deal.closedate),
            ("hubspot_owner_id", rep.id),
            ("hs_next_step", deal.next_step),
        ):
            self._history(deal, prop, val, created)
        self._add_contact(deal, d, first=True)

    def _new_company(self, d: dt.date, segment: str) -> Company:
        rng, fake = self._rng, self._fake
        team = "East" if rng.random() < 0.52 else "West"
        state = list(text.GEOGRAPHY[team])[int(rng.integers(len(text.GEOGRAPHY[team])))]
        cities = text.GEOGRAPHY[team][state]
        industry = pick(rng, {k: v[0] for k, v in text.INDUSTRIES.items()})
        words = text.INDUSTRIES[industry][1]
        lead = (
            fake.last_name() if rng.random() < 0.55 else text.COMPANY_WORDS[int(rng.integers(len(text.COMPANY_WORDS)))]
        )
        name = f"{lead} {words[int(rng.integers(len(words)))]}"
        domain = "".join(ch for ch in name.lower() if ch.isalnum()) + ".com"
        lo, hi = self.sc["segments"][segment]["employees"]
        employees = int(math.exp(rng.uniform(math.log(lo), math.log(hi))))
        created = at(d, float(rng.uniform(13, 22))) - dt.timedelta(days=int(rng.integers(0, 120)))
        c = Company(
            id=self._next_id("company"),
            name=name,
            domain=domain,
            industry=industry,
            employees=employees,
            revenue=int(round(employees * float(rng.uniform(120, 320)), -3) * 1000),
            city=cities[int(rng.integers(len(cities)))],
            state=state,
            team=team,
            segment=segment,
            created=created,
        )
        self.companies[c.id] = c
        name, domain = self._unique_name(c)
        if rng.random() < 0.03:  # duplicate record someone creates later
            dup_name = rng.choice([name + " Inc.", name.upper(), name.replace(" ", "  "), name + " LLC"])
            dup_created = created + dt.timedelta(days=int(rng.integers(20, 300)), hours=3)
            dup = {
                "hs_object_id": self._next_id("company"),
                "name": str(dup_name),
                "domain": domain if rng.random() < 0.6 else None,
                "industry": None,
                "numberofemployees": None,
                "annualrevenue": None,
                "city": c.city,
                "state": state,
                "createdate": dup_created,
                "hubspot_owner_id": None,
                "hs_lastmodifieddate": dup_created,
            }
            self._emit_later("companies", dup, dup_created)
        return c

    def _unique_name(self, c: Company) -> tuple[str, str]:
        """Real companies don't share a name and domain; qualify repeats by city (no random draws)."""
        names = self.__dict__.setdefault("company_names", set())
        base, name, n = c.name, c.name, 1
        while name.lower() in names:
            n += 1
            name = f"{base} of {c.city}" if n == 2 else f"{base} {c.state} {n - 2}"
        names.add(name.lower())
        c.name = name
        c.domain = "".join(ch for ch in name.lower() if ch.isalnum()) + ".com"
        return c.name, c.domain

    def _emit_later(self, table: str, row: dict, mod: dt.datetime):
        """Records dated after cutover go to the outbox even during warm-up (they are released by date)."""
        if mod.date() >= self.cutover:
            self.outbox.append((mod, table, row))

    def _add_contact(self, deal: Deal, d: dt.date, first: bool = False):
        rng, fake = self._rng, self._fake
        company = self.companies[deal.company_id]
        idx = len(deal.contacts)
        reuse = [c for c in company.contacts if c["hs_object_id"] not in deal.contacts]
        if reuse and rng.random() < 0.6:
            row = reuse[int(rng.integers(len(reuse)))]
        else:
            if idx == deal.dm_index:
                role = "DECISION_MAKER"
            else:
                role = pick(rng, text.FIRST_CONTACT_ROLES if first else text.LATER_CONTACT_ROLES)
            fn, ln = fake.first_name(), fake.last_name()
            titles = text.ROLES[role]
            created = at(d, float(rng.uniform(13, 23)))
            row = {
                "hs_object_id": self._next_id("contact"),
                "firstname": fn,
                "lastname": ln,
                "email": f"{fn}.{ln}@{company.domain}".lower(),
                "jobtitle": titles[int(rng.integers(len(titles)))],
                "hs_buying_role": role,
                "associatedcompanyid": company.id,
                "createdate": created,
                "hs_lastmodifieddate": created,
                "_emitted": False,
                "_on_deal": False,
            }
            company.contacts.append(row)
        if idx == deal.dm_index and row["hs_buying_role"] != "DECISION_MAKER":
            row["hs_buying_role"] = "DECISION_MAKER"
            row["hs_lastmodifieddate"] = at(d, 18)
            row["_emitted"] = False
        row["_on_deal"] = True
        deal.contacts.append(row["hs_object_id"])
        ts = at(d, float(rng.uniform(14, 23)))
        if self.today >= self.cutover:
            self._ensure_company(company)
        else:
            clean = {k: v for k, v in row.items() if not k.startswith("_")}
            deal.buffer.append((row["createdate"], "contacts", clean))
        self._emit("deal_contact", {"from_id": deal.id, "to_id": row["hs_object_id"]}, ts, deal)

    def _set_next_step(self, deal: Deal, rep: Rep, ts: dt.datetime):
        new = self._next_step(deal, rep)
        if new != deal.next_step:
            deal.next_step = new
            self._history(deal, "hs_next_step", new, ts)

    def _next_step(self, deal: Deal, rep: Rep) -> str | None:
        if self._rng.random() > min(0.97, rep.hygiene + 0.06):
            return None
        opts = text.NEXT_STEPS[deal.stage]
        return opts[int(self._rng.integers(len(opts)))]

    def _exit(self, deal: Deal, d: dt.date):
        rng = self._rng
        rep = self.rep_by_id[deal.owner_id]
        ts = at(d, float(rng.uniform(15, 23)))
        if deal.lingering:
            return self._close(deal, d, ts, won=False)
        if rng.random() < self._pass_prob(deal, deal.stage, d):
            if deal.stage == "negotiation":
                return self._close(deal, d, ts, won=True)
            deal.stage = NEXT_STAGE[deal.stage]
            deal.stage_entered = d
            self._history(deal, "dealstage", deal.stage, ts)
            self._maybe_stall(deal, d)
            if deal.stage == "proposal" and rng.random() < 0.5:
                new_amt = max(
                    1500.0,
                    round(deal.amount * float(rng.lognormal(0, self.sc["behavior"]["amount_revision_sd"])) / 500) * 500,
                )
                if new_amt != deal.amount:
                    deal.amount = new_amt
                    self._history(deal, "amount", new_amt, ts)
            deal.next_exit = next_business_day(d + dt.timedelta(days=round(self._dwell(deal, deal.stage, rng))))
            qe = quarter_end(d)
            if (
                deal.stage == "negotiation"
                and (qe - d).days <= 24
                and deal.next_exit > qe
                and rng.random() < self.sc["behavior"]["quarter_end_pull"]
            ):
                deal.next_exit = self._before_quarter_end(d, qe)
            self._set_next_step(deal, rep, ts)
            if deal.closedate < deal.next_exit and rng.random() < rep.hygiene * 0.6:
                self._push_close(deal, d, rep, ts)
            self._touch(deal, ts)
        elif deal.stage != "qualified" and rng.random() < self.sc["behavior"]["linger_rate"]:
            deal.lingering = True
            extra = 10 + self._dwell(deal, deal.stage, rng) * float(rng.uniform(0.8, 2.2))
            deal.next_exit = next_business_day(d + dt.timedelta(days=round(extra)))
        else:
            self._close(deal, d, ts, won=False)

    def _maybe_stall(self, deal: Deal, d: dt.date):
        st = self.sc["behavior"]["stall"]
        if deal.stalled_since is not None or deal.amount < st["min_amount"]:
            return
        if deal.stage not in ("proposal", "negotiation"):
            return
        p = sigmoid(st["base_logit"] + st["quality_x"] * deal.quality + self._stall_shift(d))
        if self._rng.random() < p:
            deal.stalled_since = d + dt.timedelta(days=int(self._rng.integers(2, 12)))

    def _close(self, deal: Deal, d: dt.date, ts: dt.datetime, won: bool):
        rng = self._rng
        lost_stage = deal.stage
        deal.status = "won" if won else "lost"
        deal.closed_on = d
        deal.stage = "closedwon" if won else "closedlost"
        if won and rng.random() < 0.35:
            deal.amount = max(1500.0, round(deal.amount * float(rng.uniform(0.9, 0.98)) / 500) * 500)
            self._history(deal, "amount", deal.amount, ts)
        if not won:
            deal.lost_reason = self._lost_reason(deal, lost_stage, d)
        if deal.next_step is not None:
            deal.next_step = None
            self._history(deal, "hs_next_step", None, ts)
        self._history(deal, "dealstage", deal.stage, ts)
        if deal.closedate != d:
            deal.closedate = d
            self._history(deal, "closedate", d, ts, source="AUTOMATION")
        self._touch(deal, ts)
        self.open.remove(deal)
        if won:
            company = self.companies[deal.company_id]
            company.is_customer = True
            q = quarter_label(d)
            self.won_by_rep_q[(deal.owner_id, q)] = self.won_by_rep_q.get((deal.owner_id, q), 0.0) + deal.amount
        elif (
            lost_stage in ("proposal", "negotiation")
            and not deal.reopened
            and rng.random() < self.sc["behavior"]["reopen_rate"]
        ):
            self.reopen_queue.append((d + dt.timedelta(days=int(rng.integers(14, 43))), deal))
        if self.today < self.cutover and not any(deal is x for _, x in self.reopen_queue):
            deal.buffer = []

    def _lost_reason(self, deal: Deal, stage: str, d: dt.date) -> str:
        for e in self._events(d):
            applies = e.get("lost_reason") and self._event_applies(e, deal) and stage in e.get("pass_multiplier", {})
            if applies and self._rng.random() < e["lost_reason_share"]:
                return e["lost_reason"]
        if deal.stalled_since is not None and self._rng.random() < 0.6:
            return "No decision / went dark"
        return pick(self._rng, self.sc["lost_reasons"][stage])

    def _reopen(self, deal: Deal, d: dt.date):
        rng = self._rng
        rep = self.rep_by_id[deal.owner_id]
        ts = at(d, float(rng.uniform(15, 22)))
        deal.status, deal.stage, deal.reopened, deal.lingering = "open", "proposal", True, False
        deal.lost_reason, deal.closed_on, deal.stalled_since = None, None, None
        deal.stage_entered = d
        deal.quality += 0.3
        deal.next_exit = next_business_day(d + dt.timedelta(days=round(self._dwell(deal, "proposal", rng))))
        self._set_next_step(deal, rep, ts)
        self.open.append(deal)
        self._history(deal, "dealstage", "proposal", ts)
        self._push_close(deal, d, rep, ts)
        self._touch(deal, ts)

    def _push_close(self, deal: Deal, d: dt.date, rep: Rep, ts: dt.datetime):
        stuck = deal.lingering or (deal.stalled_since is not None and d >= deal.stalled_since)
        if stuck:  # "should land next month" - over and over
            new = next_business_day(d + dt.timedelta(days=int(self._rng.integers(5, 19))))
        elif deal.pushes or d >= deal.closedate:
            # once a healthy deal slips, the rep checks with the buyer and sets a realistic date
            remaining = self._remaining_days(deal) * float(self._rng.uniform(0.2, 0.7))
            new = deal.next_exit + dt.timedelta(days=remaining + float(self._rng.uniform(0, 7)))
            new = next_business_day(max(new, d + dt.timedelta(days=5)))
        else:
            new = self._estimate_close(deal, d, rep, self._rng)
        if new != deal.closedate:
            if deal.closedate and new > deal.closedate:
                deal.pushes += 1
            deal.closedate = new
            self._history(deal, "closedate", new, ts)

    def _closedate_upkeep(self, deal: Deal, d: dt.date):
        if d < deal.closedate:
            return
        rep = self.rep_by_id[deal.owner_id]
        if self._rng.random() < self.sc["behavior"]["closedate_upkeep"] * rep.hygiene**2:
            ts = at(d, float(self._rng.uniform(15, 23)))
            self._push_close(deal, d, rep, ts)
            if self._rng.random() < 0.5:
                self._set_next_step(deal, rep, ts)
            self._touch(deal, ts)

    def _quarter_end_pull(self, d: dt.date, qe: dt.date):
        rng = self._rng
        horizon = qe + dt.timedelta(days=self.sc["behavior"]["quarter_end_horizon"])
        for deal in self.open:
            pullable = deal.stage == "negotiation" and qe < deal.next_exit <= horizon and not deal.lingering
            if pullable and rng.random() < self.sc["behavior"]["quarter_end_pull"]:
                deal.next_exit = self._before_quarter_end(d, qe)

    def _before_quarter_end(self, d: dt.date, qe: dt.date) -> dt.date:
        span = max(1, (qe - d).days)
        x = next_business_day(d + dt.timedelta(days=int(self._rng.integers(0, span))))
        if x > qe:
            x = qe - dt.timedelta(days=max(0, qe.weekday() - 4))
        return x

    # ------------------------------------------------------------------ activities
    def _activities(self, deal: Deal, d: dt.date, holiday: float):
        b = self.sc["behavior"]
        rng = self._rng
        lam = b["activities_per_day"][deal.stage] * math.exp(0.15 * deal.quality) * holiday
        if deal.stalled_since is not None and d >= deal.stalled_since:
            lam *= b["stall"]["activity_x"]
        if deal.lingering:
            lam *= b["linger_activity_x"]
        n = int(rng.poisson(lam))
        if not n:
            return
        rep = self.rep_by_id[deal.owner_id]
        mix = dict(b["activity_mix"])
        mix["meetings"] *= math.exp(0.25 * deal.quality)
        for _ in range(n):
            kind = pick(rng, mix)
            if kind != "emails" and rng.random() > 0.35 + 0.65 * rep.hygiene:
                continue  # done but never logged
            self._activity(deal, d, rep, kind)

    def _activity(self, deal: Deal, d: dt.date, rep: Rep, kind: str):
        rng = self._rng
        ts = at(d, float(rng.uniform(13, 23.5)))
        lag = dt.timedelta(0)
        if kind != "emails" and rng.random() < (1 - rep.hygiene) * 0.6:
            lag = dt.timedelta(days=int(1 + rng.geometric(0.25)), hours=float(rng.uniform(0, 6)))
        logged = ts + lag + dt.timedelta(minutes=float(rng.uniform(1, 90)))
        contact = deal.contacts[int(rng.integers(len(deal.contacts)))] if deal.contacts else None
        row = {
            "hs_object_id": self._next_id("activity"),
            "hs_timestamp": ts,
            "hubspot_owner_id": rep.id,
            "deal_id": deal.id,
            "contact_id": contact,
            "hs_createdate": logged,
            "hs_lastmodifieddate": logged,
        }
        if kind == "emails":
            inbound = rng.random() < sigmoid(-0.7 + 0.45 * deal.quality)
            subj = text.EMAIL_SUBJECTS_IN if inbound else text.EMAIL_SUBJECTS_OUT
            row.update(
                hs_email_subject=subj[int(rng.integers(len(subj)))],
                hs_email_direction="INCOMING_EMAIL" if inbound else "EMAIL",
                hs_email_status="SENT",
            )
        elif kind == "calls":
            disp = pick(rng, text.CALL_DISPOSITIONS)
            row.update(
                hs_call_title=text.CALL_TITLES[int(rng.integers(len(text.CALL_TITLES)))],
                hs_call_direction="INBOUND" if rng.random() < 0.15 else "OUTBOUND",
                hs_call_duration=int(rng.uniform(4, 40) * 60000)
                if disp == "Connected"
                else int(rng.uniform(10, 60) * 1000),
                hs_call_disposition=disp,
            )
        elif kind == "meetings":
            mins = int(rng.choice([30, 45, 60, 90]))
            outcome = pick(rng, {"COMPLETED": 0.82, "NO_SHOW": 0.06, "RESCHEDULED": 0.07, "CANCELED": 0.05})
            row.update(
                hs_meeting_title=text.MEETING_TITLES[int(rng.integers(len(text.MEETING_TITLES)))],
                hs_meeting_start_time=ts,
                hs_meeting_end_time=ts + dt.timedelta(minutes=mins),
                hs_meeting_outcome=outcome,
            )
        elif kind == "notes":
            row.update(hs_note_body=text.NOTE_BODIES[int(rng.integers(len(text.NOTE_BODIES)))])
        else:
            row.update(
                hs_task_subject=text.TASK_SUBJECTS[int(rng.integers(len(text.TASK_SUBJECTS)))],
                hs_task_status="COMPLETED" if rng.random() < rep.hygiene else "NOT_STARTED",
                hs_task_priority=pick(rng, {"LOW": 0.3, "MEDIUM": 0.5, "HIGH": 0.2}),
                hs_task_type=pick(rng, {"CALL": 0.4, "EMAIL": 0.35, "TODO": 0.25}),
            )
        if self.today < self.cutover:
            deal.buffer.append((logged, kind, row))
        else:
            self.outbox.append((logged, kind, row))

    # ------------------------------------------------------------------ spreadsheets
    def _emit_quotas(self, d: dt.date):
        ql = quarter_label(d)
        if ql in self.quota_quarters:
            return
        self.quota_quarters.add(ql)
        qs, qe = quarter_start(d), quarter_end(d)
        mid = qs + (qe - qs) / 2
        season = self.sc["company"]["quota_season"][quarter_of(d)]
        ts = at(max(qs, self.cutover) - dt.timedelta(days=5 if qs > self.cutover else 0), 18)
        for r in self.reps:
            if r.hired > qe:
                continue
            f = max(0.25, r.ramp(mid)) if r.ramp_days else 1.0
            amount = round(r.quota * season * f, -4)
            self._emit("quotas", {"owner_id": r.id, "quarter": ql, "quota_amount": amount, "updated_at": ts}, ts)

    def _weekly_commits(self, d: dt.date):
        rng = self._rng
        ql = quarter_label(d)
        ts = at(d, 16)
        for r in self.reps:
            if r.hired > d:
                continue
            expected = self.won_by_rep_q.get((r.id, ql), 0.0)
            expected += sum(x.amount * self._p_win_this_quarter(x, d) for x in self.open if x.owner_id == r.id)
            qrng = np.random.default_rng([self.seed, r.id, quarter_start(d).toordinal()])
            q_err = float(qrng.lognormal(0, 0.02 + 0.6 * (1 - r.hygiene)))
            noise = q_err * float(rng.lognormal(0, 0.05))
            commit = round(expected * r.commit_bias * noise, -3)
            best = round(commit * float(rng.uniform(1.15, 1.4)), -3)
            self._emit(
                "rep_commits",
                {
                    "owner_id": r.id,
                    "week_of": d,
                    "quarter": ql,
                    "commit_amount": commit,
                    "best_case_amount": best,
                    "updated_at": ts,
                },
                ts,
            )
