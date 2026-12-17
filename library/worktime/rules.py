# Work rules

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import timedelta
from typing import Iterator, Sequence

from .breaks import breaks_taken, missing_break
from .formatting import format_duration as _fmt
from .models import Severity, TimeEntry, Violation, group_by_day


class Rule(ABC):
    """single rule check"""

    name: str = "rule"

    @abstractmethod
    def check(self, entries: Sequence[TimeEntry]) -> list[Violation]:
        ...


class RuleSet(Rule):
    """general composite of rules"""

    def __init__(self, name: str, rules: Sequence[Rule] = ()) -> None:
        self.name = name
        self._rules: list[Rule] = list(rules)

    def add(self, rule: Rule) -> "RuleSet":
        self._rules.append(rule)
        return self

    def __iter__(self) -> Iterator[Rule]:
        return iter(self._rules)

    def __len__(self) -> int:
        return len(self._rules)

    def check(self, entries: Sequence[TimeEntry]) -> list[Violation]:
        found: list[Violation] = []
        for rule in self._rules:
            found.extend(rule.check(entries))
        return sorted(found, key=lambda v: (v.day, v.rule))


class OverlapRule(Rule):
    """2 entries cannot overlap, this is done to avoid errors and has nothing to do with legal stuff."""

    name = "overlap"

    def check(self, entries: Sequence[TimeEntry]) -> list[Violation]:
        ordered = sorted(entries, key=lambda e: e.start)
        return [
            Violation(
                self.name,
                current.day,
                f"entry {current.start:%H:%M}-{current.end:%H:%M} overlaps "
                f"{previous.start:%H:%M}-{previous.end:%H:%M}",
                Severity.ERROR,
            )
            for previous, current in zip(ordered, ordered[1:])
            if current.start < previous.end
        ]


class MaxDailyHoursRule(Rule):
    """A maximum working time of 10 hours, not including break"""

    name = "max_daily_hours"

    def __init__(self, limit: timedelta = timedelta(hours=10)) -> None:
        self.limit = limit

    def check(self, entries: Sequence[TimeEntry]) -> list[Violation]:
        found = []
        for day, day_entries in group_by_day(entries).items():
            gross = sum((e.duration for e in day_entries), timedelta(0))
            worked = gross - missing_break(gross, breaks_taken(day_entries))
            if worked > self.limit:
                found.append(Violation(
                    self.name, day,
                    f"worked {_fmt(worked)}h, limit is {_fmt(self.limit)}h",
                ))
        return found


class RestPeriodRule(Rule):
    """Atleast a resting period of 11 hours between 2 working days."""

    name = "rest_period"

    def __init__(self, minimum: timedelta = timedelta(hours=11)) -> None:
        self.minimum = minimum

    def check(self, entries: Sequence[TimeEntry]) -> list[Violation]:
        days = list(group_by_day(entries).items())
        found = []
        for (_, previous), (day, current) in zip(days, days[1:]):
            rest = current[0].start - max(e.end for e in previous)
            if rest < self.minimum:
                found.append(Violation(
                    self.name, day,
                    f"only {_fmt(max(rest, timedelta(0)))}h rest before this day, "
                    f"minimum is {_fmt(self.minimum)}h",
                ))
        return found


class BreakRule(Rule):
    """Send a warning if a required break hasnt been takem."""

    name = "break"

    def check(self, entries: Sequence[TimeEntry]) -> list[Violation]:
        found = []
        for day, day_entries in group_by_day(entries).items():
            gross = sum((e.duration for e in day_entries), timedelta(0))
            missing = missing_break(gross, breaks_taken(day_entries))
            if missing:
                found.append(Violation(
                    self.name, day,
                    f"{_fmt(missing)}h of required break time is missing (has been subtracted automatically)",
                ))
        return found


class SundayWorkRule(Rule):
    """Working on sundays is not allowed generally."""

    name = "sunday"

    def check(self, entries: Sequence[TimeEntry]) -> list[Violation]:
        return [
            Violation(self.name, day, "work on a Sunday")
            for day in group_by_day(entries)
            if day.weekday() == 6
        ]
