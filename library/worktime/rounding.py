# Rounding policies

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import timedelta


class RoundingStrategy(ABC):
    """this converts a raw duration into a countableduration"""

    @abstractmethod
    def apply(self, duration: timedelta) -> timedelta:
        ...

    @property
    @abstractmethod
    def spec(self) -> str:
        """text form"""


class NoRounding(RoundingStrategy):
    def apply(self, duration: timedelta) -> timedelta:
        return duration

    @property
    def spec(self) -> str:
        return "none"


class _StepRounding(RoundingStrategy):
    """base class strategies that round to fixed step in minutes"""

    mode = ""

    def __init__(self, minutes: int) -> None:
        if minutes <= 0:
            raise ValueError("rounding step must be positive number of minutes")
        self.minutes = minutes
        self.step = timedelta(minutes=minutes)

    @property
    def spec(self) -> str:
        return f"{self.mode}:{self.minutes}"


class RoundNearest(_StepRounding):
    """round to nearest step"""

    mode = "nearest"

    def apply(self, duration: timedelta) -> timedelta:
        steps, rest = divmod(duration, self.step)
        if rest * 2 >= self.step:
            steps += 1
        return steps * self.step


class RoundUp(_StepRounding):
    mode = "up"

    def apply(self, duration: timedelta) -> timedelta:
        steps, rest = divmod(duration, self.step)
        if rest:
            steps += 1
        return steps * self.step


class RoundDown(_StepRounding):
    mode = "down"

    def apply(self, duration: timedelta) -> timedelta:
        return (duration // self.step) * self.step


_STEP_STRATEGIES: dict[str, type[_StepRounding]] = {
    "nearest": RoundNearest,
    "up": RoundUp,
    "down": RoundDown,
}


def create_rounding(spec: str) -> RoundingStrategy:
    """factory: construct a strategy from text like "none" or "up:15" """
    spec = spec.strip().lower()
    if spec in ("", "none"):
        return NoRounding()
    mode, _, minutes = spec.partition(":")
    if mode not in _STEP_STRATEGIES or not minutes.isdigit():
        raise ValueError(
            f"unknown rounding '{spec}' - use none, nearest:N, up:N or down:N"
        )
    return _STEP_STRATEGIES[mode](int(minutes))
