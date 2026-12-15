"""When was a job posted? Boards say it in different ways.

posted_at() returns an aware datetime, or None when the board doesn't say.
A date with no time counts from the start of that day in India time, so a
posting only passes an "in the last N hours" check when it surely does.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
_REL = re.compile(r"posted\s+(today|yesterday|(\d+)\+?\s+days?\s+ago)", re.I)


def _day_start(d: datetime) -> datetime:
    return datetime(d.year, d.month, d.day, tzinfo=IST)


def posted_at(text: str, now: datetime | None = None) -> datetime | None:
    if not text:
        return None
    now = now or datetime.now(timezone.utc)
    t = str(text).strip().replace(" UTC", "+00:00")
    if t.isdigit():                                   # epoch seconds or milliseconds
        v = int(t)
        return datetime.fromtimestamp(v / 1000 if v > 10**11 else v, timezone.utc)
    m = _REL.search(t)                                 # Workday: "Posted Yesterday"
    if m:
        today = _day_start(now.astimezone(IST))
        if m.group(1).lower() == "today":
            return today
        if m.group(1).lower() == "yesterday":
            return today - timedelta(days=1)
        if "+" in m.group(0):                          # "30+ Days Ago": old, exact day unknown
            return today - timedelta(days=int(m.group(2)) + 1)
        return today - timedelta(days=int(m.group(2)))
    try:                                               # ISO date or timestamp
        d = datetime.fromisoformat(t.replace("Z", "+00:00"))
        if len(t) <= 10:
            return _day_start(d)
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except ValueError:
        pass
    for fmt in ("%B %d, %Y", "%b %d, %Y", "%d %B %Y", "%d-%m-%Y"):   # Amazon: "December 14, 2026"
        try:
            return _day_start(datetime.strptime(t, fmt))
        except ValueError:
            continue
    return None


def age_hours(text: str, now: datetime | None = None) -> float | None:
    now = now or datetime.now(timezone.utc)
    p = posted_at(text, now)
    return None if p is None else max(0.0, (now - p).total_seconds() / 3600)


def age_label(hours: float | None) -> str:
    if hours is None:
        return ""
    if hours < 1:
        return "posted just now"
    if hours < 48:
        return f"posted {round(hours)}h ago"
    return f"posted {round(hours / 24)}d ago"
