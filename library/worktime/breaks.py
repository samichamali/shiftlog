# The requird break rules according to the german law.
from __future__ import annotations

from datetime import timedelta
from typing import Sequence

from .models import TimeEntry

SIX_HOURS = timedelta(hours=6)
NINE_HOURS = timedelta(hours=9)
MIN_BREAK_BLOCK = timedelta(minutes=15)


def required_break(worked: timedelta) -> timedelta:
    """calculates the minimum break duration according to the work time provided
    """
    if worked > NINE_HOURS:
        return timedelta(minutes=45)
    if worked > SIX_HOURS:
        return timedelta(minutes=30)
    return timedelta(0)


def breaks_taken(day_entries: Sequence[TimeEntry]) -> timedelta:
    """Sum of 15+ min gaps in between entries"""
    ordered = sorted(day_entries, key=lambda e: e.start)
    total = timedelta(0)
    for previous, current in zip(ordered, ordered[1:]):
        gap = current.start - previous.end
        if gap >= MIN_BREAK_BLOCK:
            total += gap
    return total


def missing_break(worked: timedelta, taken: timedelta) -> timedelta:
    """if a required break wasnt fully taken."""
    return max(timedelta(0), required_break(worked) - taken)
