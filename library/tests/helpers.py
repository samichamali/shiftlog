from datetime import datetime, timedelta

from worktime import TimeEntry


def entry(day: str, start: str, end: str, client: str = "") -> TimeEntry:
    """entry("2026-12-07", "09:00", "13:00") - end before start means next day."""
    s = datetime.fromisoformat(f"{day}T{start}")
    e = datetime.fromisoformat(f"{day}T{end}")
    if e <= s:
        e += timedelta(days=1)
    return TimeEntry(s, e, client)
