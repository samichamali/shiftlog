# user settings, saves as a JSON next to main database

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, fields
from pathlib import Path

from worktime import RuleSetFactory, create_rounding


@dataclass
class Settings:
    rounding: str = "none"              # none | nearest:N | up:N | down:N
    weekly_target_hours: float = 20.0
    rule_set: str = "arbzg"
    deduct_breaks: bool = True

    def validate(self) -> None:
        create_rounding(self.rounding)          # raises ValueError if invalid
        RuleSetFactory.create(self.rule_set)    # raises ValueError if unknown
        if not 0 <= self.weekly_target_hours <= 80:
            raise ValueError("weekly target must be between 0 and 80 hours")


class SettingsStore:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)

    def load(self) -> Settings:
        if not self.path.exists():
            return Settings()
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            known = {f.name for f in fields(Settings)}
            settings = Settings(**{k: v for k, v in data.items() if k in known})
            settings.validate()
            return settings
        except (ValueError, TypeError):
            return Settings()   # corrupt file -> fall back to defaults

    def save(self, settings: Settings) -> None:
        settings.validate()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(asdict(settings), indent=2), encoding="utf-8")
