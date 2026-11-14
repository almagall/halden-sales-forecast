"""Small date helpers shared by the simulator, checks and pipeline."""

from __future__ import annotations

import datetime as dt

UTC = dt.UTC
ONE_DAY = dt.timedelta(days=1)


def as_date(x) -> dt.date:
    if isinstance(x, dt.datetime):
        return x.date()
    if isinstance(x, dt.date):
        return x
    return dt.date.fromisoformat(str(x))


def quarter_of(d: dt.date) -> int:
    return (d.month - 1) // 3 + 1


def quarter_label(d: dt.date) -> str:
    return f"{d.year}Q{quarter_of(d)}"


def quarter_start(d: dt.date) -> dt.date:
    return dt.date(d.year, 3 * (quarter_of(d) - 1) + 1, 1)


def quarter_end(d: dt.date) -> dt.date:
    qs = quarter_start(d)
    m, y = qs.month + 3, qs.year
    if m > 12:
        m, y = m - 12, y + 1
    return dt.date(y, m, 1) - ONE_DAY


def quarter_bounds(label: str) -> tuple[dt.date, dt.date]:
    y, q = int(label[:4]), int(label[-1])
    start = dt.date(y, 3 * (q - 1) + 1, 1)
    return start, quarter_end(start)


def monday_of(d: dt.date) -> dt.date:
    return d - dt.timedelta(days=d.weekday())


def month_end(d: dt.date) -> dt.date:
    nxt = dt.date(d.year + (d.month == 12), d.month % 12 + 1, 1)
    return nxt - ONE_DAY


def next_business_day(d: dt.date) -> dt.date:
    while d.weekday() >= 5:
        d += ONE_DAY
    return d


def at(d: dt.date, hours: float) -> dt.datetime:
    """A UTC timestamp `hours` after midnight UTC on day d."""
    return dt.datetime(d.year, d.month, d.day, tzinfo=UTC) + dt.timedelta(hours=hours)
