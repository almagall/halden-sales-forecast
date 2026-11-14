"""Where CRM records come from.

The pipeline only talks to a `CRMSource`. In this case study the source is the simulator; in a
client deployment it is HubSpot's API. Swapping one for the other is the only change needed.
"""

from __future__ import annotations

import datetime as dt
from typing import Protocol

from simulator.engine import Engine


class CRMSource(Protocol):
    def changes(self, through: dt.date) -> dict[str, list[dict]]:
        """Records created or modified since the last sync, up to the end of `through`."""
        ...


class SimulatorSource:
    """Generates HubSpot-shaped records; its state lives in Neon (sim.state) between runs."""

    def __init__(self, engine: Engine):
        self.engine = engine

    @property
    def last_day(self) -> dt.date:
        return self.engine.today - dt.timedelta(days=1)

    @classmethod
    def fresh(cls) -> SimulatorSource:
        return cls(Engine.new())

    @classmethod
    def from_db(cls, conn, before: dt.date | None = None) -> SimulatorSource:
        """Latest saved state, or the latest one saved before `before` (to re-run a week)."""
        sql = "select engine_state from sim.state"
        args: tuple = ()
        if before:
            sql += " where through_date < %s"
            args = (before,)
        with conn.cursor() as cur:
            cur.execute(sql + " order by through_date desc limit 1", args)
            row = cur.fetchone()
        if not row:
            raise SystemExit(
                "No simulator state in Neon yet. Run the backfill first: uv run python -m ingestion.backfill"
            )
        return cls(Engine.loads(bytes(row[0])))

    def changes(self, through: dt.date) -> dict[str, list[dict]]:
        if through.weekday() != 6:
            raise ValueError(f"Runs end on a Sunday; got {through} ({through:%A})")
        return self.engine.run_until(through)

    def save(self, conn, keep_weeks: int = 12):
        """Save state after a run; keep the history-end state and the last `keep_weeks` weeks."""
        history_end = self.engine.sc["calendar"]["history_end"]
        with conn.cursor() as cur:
            cur.execute(
                "insert into sim.state (through_date, engine_state) values (%s, %s) "
                "on conflict (through_date) do update set engine_state = excluded.engine_state, created_at = now()",
                (self.last_day, self.engine.dumps()),
            )
            cur.execute(
                "delete from sim.state where through_date <> %s and through_date not in "
                "(select through_date from sim.state order by through_date desc limit %s)",
                (history_end, keep_weeks),
            )


class HubSpotSource:
    """Client deployment: pull changed records from HubSpot's CRM API.

    Uses the CRM search endpoints filtered on hs_lastmodifieddate > last sync for deals,
    companies, contacts and engagements, the associations API for deal links, and property
    history (propertiesWithHistory) for dealstage, closedate, amount and owner. Not built for
    the case study, which runs on simulated data.
    """

    def __init__(self, token: str, last_sync: dt.datetime):
        self.token = token
        self.last_sync = last_sync

    def changes(self, through: dt.date) -> dict[str, list[dict]]:
        raise NotImplementedError("Live HubSpot sync is out of scope for the case study.")
