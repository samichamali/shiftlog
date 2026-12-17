# Turning report classes to CSVs, JSONs or text.

from __future__ import annotations

import csv
import io
import json
from abc import ABC, abstractmethod

from .formatting import format_duration, hours_decimal
from .models import DaySummary, Report


class BaseExporter(ABC):
    extension = "txt"
    separator = "\n"

    def export(self, report: Report) -> str:
        """template, its like a fixed standard for all exports."""
        rows = self.separator.join(self.row(day) for day in report.days)
        return self.header(report) + rows + self.footer(report)

    @abstractmethod
    def header(self, report: Report) -> str: ...

    @abstractmethod
    def row(self, day: DaySummary) -> str: ...

    @abstractmethod
    def footer(self, report: Report) -> str: ...


def _csv_line(values: list[object]) -> str:
    buffer = io.StringIO()
    csv.writer(buffer, lineterminator="").writerow(values)
    return buffer.getvalue()


class CsvExporter(BaseExporter):
    extension = "csv"

    def header(self, report: Report) -> str:
        return _csv_line(["date", "entries", "gross_h", "break_taken_h",
                          "break_deducted_h", "net_h", "clients"]) + "\n"

    def row(self, day: DaySummary) -> str:
        clients = sorted({e.client for e in day.entries if e.client})
        return _csv_line([
            day.day.isoformat(), len(day.entries), hours_decimal(day.gross),
            hours_decimal(day.breaks_taken), hours_decimal(day.break_deducted),
            hours_decimal(day.net), "; ".join(clients),
        ])

    def footer(self, report: Report) -> str:
        lines = ["", _csv_line(["total", "", "", "", "", hours_decimal(report.total_net), ""])]
        if report.overtime is not None:
            lines.append(_csv_line(["overtime", "", "", "", "", hours_decimal(report.overtime), ""]))
        return "\n".join(lines) + "\n"


class JsonExporter(BaseExporter):
    extension = "json"
    separator = ","

    def header(self, report: Report) -> str:
        return '{"title": ' + json.dumps(report.title) + ', "days": ['

    def row(self, day: DaySummary) -> str:
        return json.dumps({
            "date": day.day.isoformat(),
            "entries": [
                {"start": e.start.isoformat(), "end": e.end.isoformat(),
                 "client": e.client, "note": e.note}
                for e in day.entries
            ],
            "gross_hours": hours_decimal(day.gross),
            "break_deducted_hours": hours_decimal(day.break_deducted),
            "net_hours": hours_decimal(day.net),
        })

    def footer(self, report: Report) -> str:
        rest = {
            "total_net_hours": hours_decimal(report.total_net),
            "overtime_hours": None if report.overtime is None else hours_decimal(report.overtime),
            "violations": [
                {"date": v.day.isoformat(), "rule": v.rule,
                 "severity": v.severity.value, "message": v.message}
                for v in report.violations
            ],
        }
        # use json.dumps again for closing fields without outer braces
        return "], " + json.dumps(rest)[1:]


class TextExporter(BaseExporter):
    """A printable plain-text WorkLog."""

    extension = "txt"
    _line = "-" * 62

    def header(self, report: Report) -> str:
        return (
            f"{report.title}\n{self._line}\n"
            f"{'Date':<12}{'Day':<5}{'Entries':>8}{'Gross':>9}{'Break':>9}{'Net':>9}\n"
            f"{self._line}\n"
        )

    def row(self, day: DaySummary) -> str:
        return (
            f"{day.day.isoformat():<12}{day.day.strftime('%a'):<5}{len(day.entries):>8}"
            f"{format_duration(day.gross):>9}{format_duration(day.break_deducted):>9}"
            f"{format_duration(day.net):>9}"
        )

    def footer(self, report: Report) -> str:
        lines = ["", self._line, f"{'Total net':<34}{format_duration(report.total_net):>19}"]
        if report.overtime is not None:
            lines.append(f"{'Overtime balance':<34}{format_duration(report.overtime):>19}")
        if report.violations:
            lines += ["", "Warnings:"]
            lines += [f"  {v.day}  [{v.severity.value}] {v.message}" for v in report.violations]
        return "\n".join(lines) + "\n"


class ExporterFactory:
    _exporters: dict[str, type[BaseExporter]] = {
        "csv": CsvExporter,
        "json": JsonExporter,
        "txt": TextExporter,
    }

    @classmethod
    def register(cls, fmt: str, exporter: type[BaseExporter]) -> None:
        cls._exporters[fmt.lower()] = exporter

    @classmethod
    def create(cls, fmt: str) -> BaseExporter:
        try:
            return cls._exporters[fmt.lower()]()
        except KeyError:
            raise ValueError(
                f"unknown format '{fmt}' - available: {', '.join(cls.available())}"
            ) from None

    @classmethod
    def available(cls) -> list[str]:
        return sorted(cls._exporters)
