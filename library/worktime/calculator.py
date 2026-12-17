# the library's main point of entry.

from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from typing import Iterable, Sequence

from .breaks import breaks_taken, missing_break
from .factory import RuleSetFactory
from .models import DaySummary, Report, TimeEntry, Violation, group_by_day
from .rounding import NoRounding, RoundingStrategy
from .rules import Rule


class WorkTimeCalculator:
    def __init__(
        self,
        rounding: RoundingStrategy | None = None,
        rules: Rule | None = None,
        deduct_breaks: bool = True,
    ) -> None:
        self.rounding = rounding or NoRounding()
        self.rules = rules if rules is not None else RuleSetFactory.create("arbzg")
        self.deduct_breaks = deduct_breaks

    # daily figures 
    def summarize_day(self, day: date, entries: Sequence[TimeEntry]) -> DaySummary:
        gross = sum((self.rounding.apply(e.duration) for e in entries), timedelta(0))
        taken = breaks_taken(entries)
        deducted = missing_break(gross, taken) if self.deduct_breaks else timedelta(0)
        return DaySummary(
            day=day,
            entries=tuple(sorted(entries, key=lambda e: e.start)),
            gross=gross,
            breaks_taken=taken,
            break_deducted=deducted,
            net=gross - deducted,
        )

    def daily_summaries(self, entries: Iterable[TimeEntry]) -> list[DaySummary]:
        return [self.summarize_day(d, es) for d, es in group_by_day(entries).items()]

    # totals
    def total(self, entries: Iterable[TimeEntry]) -> timedelta:
        return sum((s.net for s in self.daily_summaries(entries)), timedelta(0))

    def weekly_totals(self, entries: Iterable[TimeEntry]) -> dict[tuple[int, int], timedelta]:
        """Net time per ISO week, keyed by ``(year, week)``."""
        weeks: dict[tuple[int, int], timedelta] = defaultdict(timedelta)
        for summary in self.daily_summaries(entries):
            iso = summary.day.isocalendar()
            weeks[(iso.year, iso.week)] += summary.net
        return dict(sorted(weeks.items()))

    def overtime(self, entries: Iterable[TimeEntry], weekly_target: timedelta) -> timedelta:
        """Overtime balance: for every week with work, net time minus the target.

        Weeks without any entry are ignored (holidays, vacation).
        """
        return sum(
            (net - weekly_target for net in self.weekly_totals(entries).values()),
            timedelta(0),
        )

    # rule checks
    def check(self, entries: Sequence[TimeEntry]) -> list[Violation]:
        return self.rules.check(list(entries))

    # everything at once
    def build_report(
        self,
        entries: Sequence[TimeEntry],
        title: str = "WorkLog",
        weekly_target: timedelta | None = None,
    ) -> Report:
        entries = list(entries)
        days = self.daily_summaries(entries)
        return Report(
            title=title,
            days=tuple(days),
            total_net=sum((d.net for d in days), timedelta(0)),
            overtime=self.overtime(entries, weekly_target) if weekly_target is not None else None,
            violations=tuple(self.check(entries)),
        )
