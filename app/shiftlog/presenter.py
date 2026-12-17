"""presenter: all the UI logic is written here
"""
from __future__ import annotations

from dataclasses import dataclass, fields
from datetime import date, datetime, timedelta
from typing import Callable, Protocol

from worktime import Report, format_duration

from .services import EntryService, ReportService, TimerService, ValidationError
from .settings import Settings, SettingsStore


@dataclass(frozen=True)
class EntryRow:
    """a line of the entry table"""

    id: int
    date: str
    weekday: str
    start: str
    end: str
    duration: str
    client: str
    note: str


@dataclass(frozen=True)
class SummaryView:
    month_total: str
    overtime: str
    days_worked: int
    warnings: list[str]


class MainView(Protocol):
    def show_month(self, title: str) -> None: ...
    def show_entries(self, rows: list[EntryRow]) -> None: ...
    def show_summary(self, summary: SummaryView) -> None: ...
    def show_timer(self, running: bool, text: str) -> None: ...
    def show_clients(self, clients: list[str]) -> None: ...
    def show_error(self, message: str) -> None: ...
    def show_info(self, message: str) -> None: ...


def parse_date(text: str) -> date:
    """Accepts ``2026-12-07`` and German ``07.12.2026``."""
    text = text.strip()
    for fmt in ("%Y-%m-%d", "%d.%m.%Y"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            pass
    raise ValidationError(f"invalid date '{text}' - use YYYY-MM-DD or DD.MM.YYYY")


def parse_time(text: str) -> tuple[int, int]:
    try:
        parsed = datetime.strptime(text.strip(), "%H:%M")
    except ValueError:
        raise ValidationError(f"invalid time '{text}' - use HH:MM") from None
    return parsed.hour, parsed.minute


def parse_period(day: str, start: str, end: str) -> tuple[datetime, datetime]:
    """Create start/end datetimes. an end that seems earlier than the start, should mean the day right after has begu."""
    d = parse_date(day)
    s = datetime(d.year, d.month, d.day, *parse_time(start))
    e = datetime(d.year, d.month, d.day, *parse_time(end))
    if e <= s:
        e += timedelta(days=1)
    return s, e


class MainPresenter:
    def __init__(
        self,
        view: MainView,
        entries: EntryService,
        timer: TimerService,
        reports: ReportService,
        settings_store: SettingsStore,
        settings: Settings,
        today: Callable[[], date] = date.today,
    ) -> None:
        self.view = view
        self.entries = entries
        self.timer = timer
        self.reports = reports
        self.settings_store = settings_store
        self.settings = settings
        current = today()
        self.year, self.month = current.year, current.month
        # Observer: refresh automatically whenever data or timer change.
        entries.subscribe("entries_changed", lambda _: self.refresh())
        timer.subscribe("timer_changed", lambda _: self.tick())

    def refresh(self) -> None:
        report = self.reports.month_report(self.year, self.month)
        self.view.show_month(report.title)
        self.view.show_entries(self._rows(report))
        self.view.show_summary(self._summary(report))
        self.view.show_clients(self.entries.clients())

    @staticmethod
    def _rows(report: Report) -> list[EntryRow]:
        return [
            EntryRow(
                id=e.id, date=e.start.strftime("%d.%m.%Y"), weekday=e.start.strftime("%a"),
                start=e.start.strftime("%H:%M"), end=e.end.strftime("%H:%M"),
                duration=format_duration(e.duration), client=e.client, note=e.note,
            )
            for day in report.days for e in day.entries
        ]

    @staticmethod
    def _summary(report: Report) -> SummaryView:
        return SummaryView(
            month_total=format_duration(report.total_net),
            overtime=format_duration(report.overtime or timedelta(0)),
            days_worked=len(report.days),
            warnings=[f"{v.day:%d.%m.}  {v.message}" for v in report.violations],
        )

    def tick(self) -> None:
        """The view calls it every second while window is active/open."""
        if self.timer.running:
            text = f"Running {format_duration(self.timer.elapsed())}"
            if self.timer.client:
                text += f" - {self.timer.client}"
            self.view.show_timer(True, text)
        else:
            self.view.show_timer(False, "Timer stopped")

    def previous_month(self) -> None:
        self.year, self.month = (self.year - 1, 12) if self.month == 1 else (self.year, self.month - 1)
        self.refresh()

    def next_month(self) -> None:
        self.year, self.month = (self.year + 1, 1) if self.month == 12 else (self.year, self.month + 1)
        self.refresh()

    def _run(self, action: Callable[[], object]) -> bool:
        """convert validation errors into an understandable message."""
        try:
            action()
            return True
        except (ValidationError, ValueError, OSError) as exc:
            self.view.show_error(str(exc))
            return False

    def toggle_timer(self, client: str = "", note: str = "") -> None:
        if self.timer.running:
            self._run(self.timer.stop)
        else:
            self._run(lambda: self.timer.start(client.strip(), note.strip()))

    def add_entry(self, day: str, start: str, end: str, client: str = "", note: str = "") -> bool:
        def action():
            s, e = parse_period(day, start, end)
            self.entries.add(s, e, client, note)
            self._show_month_of(s)
        return self._run(action)

    def update_entry(self, entry_id: int, day: str, start: str, end: str,
                     client: str = "", note: str = "") -> bool:
        def action():
            s, e = parse_period(day, start, end)
            self.entries.update(entry_id, s, e, client, note)
        return self._run(action)

    def delete_entry(self, entry_id: int) -> None:
        self._run(lambda: self.entries.delete(entry_id))

    def entry_form(self, entry_id: int) -> dict[str, str] | None:
        """ready values for the edit dialog."""
        e = self.entries.get(entry_id)
        if e is None:
            return None
        return {"day": e.start.strftime("%d.%m.%Y"), "start": e.start.strftime("%H:%M"),
                "end": e.end.strftime("%H:%M"), "client": e.client, "note": e.note}

    def _show_month_of(self, moment: datetime) -> None:
        if (moment.year, moment.month) != (self.year, self.month):
            self.year, self.month = moment.year, moment.month
            self.refresh()

    def default_export_name(self, fmt: str) -> str:
        return f"worklog_{self.year}-{self.month:02d}.{fmt}"

    def export(self, fmt: str, path: str) -> None:
        if not path:
            return
        def action():
            report = self.reports.month_report(self.year, self.month)
            written = self.reports.export(report, fmt, path)
            self.view.show_info(f"Exported to {written}")
        self._run(action)

    def save_settings(self, rounding: str, weekly_target: str, rule_set: str,
                      deduct_breaks: bool) -> bool:
        def action():
            try:
                target = float(weekly_target.replace(",", "."))
            except ValueError:
                raise ValidationError("weekly target must be a number") from None
            new = Settings(rounding.strip() or "none", target, rule_set, deduct_breaks)
            self.settings_store.save(new)   # validates first
            # Copy the values into the shared settings object the services read.
            for field in fields(Settings):
                setattr(self.settings, field.name, getattr(new, field.name))
            self.refresh()
        return self._run(action)
