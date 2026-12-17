# Application services - the business logic of ShiftLog.

from __future__ import annotations

import calendar
from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path
from typing import Callable

from worktime import (
    ExporterFactory, Report, RuleSetFactory, TimeEntry, WorkTimeCalculator, create_rounding,
)

from .events import Observable
from .repository import EntryRepository
from .settings import Settings

Clock = Callable[[], datetime]


class ValidationError(ValueError):
    """Raised when user breaks a business rule"""


def month_range(year: int, month: int) -> tuple[datetime, datetime]:
    start = datetime(year, month, 1)
    days = calendar.monthrange(year, month)[1]
    return start, start + timedelta(days=days)


class EntryService(Observable):
    """change, create and delete user entries"""

    MAX_ENTRY_LENGTH = timedelta(hours=24)

    def __init__(self, repository: EntryRepository) -> None:
        super().__init__()
        self._repo = repository

    def _validate(self, entry: TimeEntry) -> None:
        if entry.duration > self.MAX_ENTRY_LENGTH:
            raise ValidationError("an entry cannot be longer than 24 hours")
        window = timedelta(days=1)
        for other in self._repo.between(entry.start - window, entry.end):
            if other.id != entry.id and other.overlaps(entry):
                raise ValidationError(
                    f"overlaps the entry {other.start:%d.%m. %H:%M}-{other.end:%H:%M}"
                )

    def add(self, start: datetime, end: datetime, client: str = "", note: str = "") -> TimeEntry:
        try:
            entry = TimeEntry(start, end, client.strip(), note.strip())
        except ValueError as exc:
            raise ValidationError(str(exc)) from exc
        self._validate(entry)
        stored = self._repo.add(entry)
        self.notify("entries_changed", stored)
        return stored

    def update(self, entry_id: int, start: datetime, end: datetime,
               client: str = "", note: str = "") -> TimeEntry:
        if self._repo.get(entry_id) is None:
            raise ValidationError(f"entry {entry_id} does not exist")
        try:
            entry = TimeEntry(start, end, client.strip(), note.strip(), entry_id)
        except ValueError as exc:
            raise ValidationError(str(exc)) from exc
        self._validate(entry)
        self._repo.update(entry)
        self.notify("entries_changed", entry)
        return entry

    def delete(self, entry_id: int) -> None:
        self._repo.delete(entry_id)
        self.notify("entries_changed", entry_id)

    def get(self, entry_id: int) -> TimeEntry | None:
        return self._repo.get(entry_id)

    def in_month(self, year: int, month: int) -> list[TimeEntry]:
        return self._repo.between(*month_range(year, month))

    def until(self, end: datetime) -> list[TimeEntry]:
        return [e for e in self._repo.all() if e.start < end]

    def clients(self) -> list[str]:
        return sorted({e.client for e in self._repo.all() if e.client})


class TimerService(Observable):
    """start or stop the timer"""

    def __init__(self, entries: EntryService, clock: Clock = datetime.now) -> None:
        super().__init__()
        self._entries = entries
        self._clock = clock
        self._started: datetime | None = None
        self.client = ""
        self.note = ""

    @property
    def running(self) -> bool:
        return self._started is not None

    def _now(self) -> datetime:
        return self._clock().replace(microsecond=0)

    def start(self, client: str = "", note: str = "") -> None:
        if self.running:
            raise ValidationError("the timer is already running")
        self._started, self.client, self.note = self._now(), client, note
        self.notify("timer_changed", True)

    def stop(self) -> TimeEntry:
        if self._started is None:
            raise ValidationError("the timer is not running")
        started, self._started = self._started, None
        self.notify("timer_changed", False)
        end = self._now()
        if end - started < timedelta(minutes=1):
            raise ValidationError("entries shorter than one minute are discarded")
        return self._entries.add(started, end, self.client, self.note)

    def cancel(self) -> None:
        self._started = None
        self.notify("timer_changed", False)

    def elapsed(self) -> timedelta:
        return self._now() - self._started if self._started else timedelta(0)


class ReportService:
    """Constructs month reports and the generates exports with the worktime library."""

    def __init__(self, entries: EntryService, settings: Callable[[], Settings]) -> None:
        self._entries = entries
        self._settings = settings   # a function, so changed settings apply at once

    def calculator(self) -> WorkTimeCalculator:
        s = self._settings()
        return WorkTimeCalculator(
            rounding=create_rounding(s.rounding),
            rules=RuleSetFactory.create(s.rule_set),
            deduct_breaks=s.deduct_breaks,
        )

    def weekly_target(self) -> timedelta:
        return timedelta(hours=self._settings().weekly_target_hours)

    def month_report(self, year: int, month: int) -> Report:
        """This just a Report for one month and overtime is the running balance at the end of the month
        """
        calc = self.calculator()
        _, month_end = month_range(year, month)
        title = f"WorkLog {calendar.month_name[month]} {year}"
        report = calc.build_report(self._entries.in_month(year, month), title)
        balance = calc.overtime(self._entries.until(month_end), self.weekly_target())
        return replace(report, overtime=balance)

    def export(self, report: Report, fmt: str, path: str | Path) -> Path:
        path = Path(path)
        path.write_text(ExporterFactory.create(fmt).export(report), encoding="utf-8")
        return path
