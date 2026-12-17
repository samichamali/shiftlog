# Core objects of the worktime library

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from enum import Enum
from typing import Iterable


@dataclass(frozen=True)
class TimeEntry:
    """
    An entry that exceeds midnight belongs to the day it got initiated on.
    """

    start: datetime
    end: datetime
    client: str = ""
    note: str = ""
    id: int | None = None

    def __post_init__(self) -> None:
        if self.end <= self.start:
            raise ValueError(f"end ({self.end}) must be after start ({self.start})")

    @property
    def duration(self) -> timedelta:
        return self.end - self.start

    @property
    def day(self) -> date:
        return self.start.date()

    def overlaps(self, other: "TimeEntry") -> bool:
        return self.start < other.end and other.start < self.end


class Severity(Enum):
    WARNING = "warning"
    ERROR = "error"


@dataclass(frozen=True)
class Violation:
    """A warning triggered by rule"""

    rule: str
    day: date
    message: str
    severity: Severity = Severity.WARNING


@dataclass(frozen=True)
class DaySummary:
    """Calculating figures for a working day"""

    day: date
    entries: tuple[TimeEntry, ...]
    gross: timedelta            # sum of (could be rounded) entry durations
    breaks_taken: timedelta     # gaps between entries that are considered breaks
    break_deducted: timedelta   # required break missing gets deducted automatically
    net: timedelta              # = total work time (gross) - break_deducted


@dataclass(frozen=True)
class Report:
    """All the information an exporter might need."""

    title: str
    days: tuple[DaySummary, ...]
    total_net: timedelta
    overtime: timedelta | None
    violations: tuple[Violation, ...]


def group_by_day(entries: Iterable[TimeEntry]) -> dict[date, list[TimeEntry]]:
    """Group entries by their start day; days and entries are sorted."""
    groups: dict[date, list[TimeEntry]] = defaultdict(list)
    for entry in entries:
        groups[entry.day].append(entry)
    return {day: sorted(groups[day], key=lambda e: e.start) for day in sorted(groups)}
