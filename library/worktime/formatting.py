# turning durations to understandable text
from __future__ import annotations

from datetime import timedelta


def format_duration(td: timedelta) -> str:
    total_minutes = round(td.total_seconds() / 60)
    sign = "-" if total_minutes < 0 else ""
    hours, minutes = divmod(abs(total_minutes), 60)
    return f"{sign}{hours}:{minutes:02d}"


def hours_decimal(td: timedelta) -> float:
    return round(td.total_seconds() / 3600, 2)
