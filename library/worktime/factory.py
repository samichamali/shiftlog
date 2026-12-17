# Factory for pre-made rule sets.

from __future__ import annotations

from typing import Callable

from .rules import (
    BreakRule,
    MaxDailyHoursRule,
    OverlapRule,
    RestPeriodRule,
    RuleSet,
    SundayWorkRule,
)


class RuleSetFactory:
    """generates presets for rule-sets"""

    _presets: dict[str, Callable[[], RuleSet]] = {}

    @classmethod
    def register(cls, name: str, builder: Callable[[], RuleSet]) -> None:
        cls._presets[name.lower()] = builder

    @classmethod
    def create(cls, name: str) -> RuleSet:
        try:
            return cls._presets[name.lower()]()
        except KeyError:
            raise ValueError(
                f"unknown rule set '{name}' - available: {', '.join(cls.available())}"
            ) from None

    @classmethod
    def available(cls) -> list[str]:
        return sorted(cls._presets)


RuleSetFactory.register("none", lambda: RuleSet("none"))
RuleSetFactory.register("basic", lambda: RuleSet("basic", [OverlapRule()]))
RuleSetFactory.register("arbzg", lambda: RuleSet("arbzg", [
    OverlapRule(),
    MaxDailyHoursRule(),
    RestPeriodRule(),
    BreakRule(),
    SundayWorkRule(),
]))
