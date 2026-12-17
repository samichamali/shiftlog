"""reading and writing time entries as CSV
"""
from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path
from typing import Iterable, TextIO

from .models import TimeEntry

FIELDS = ["start", "end", "client", "note"]


def read_entries(source: str | Path | TextIO) -> list[TimeEntry]:
    if isinstance(source, (str, Path)):
        with open(source, newline="", encoding="utf-8") as handle:
            return read_entries(handle)
    entries = []
    for line_no, row in enumerate(csv.DictReader(source), start=2):
        try:
            entries.append(TimeEntry(
                start=datetime.fromisoformat(row["start"].strip()),
                end=datetime.fromisoformat(row["end"].strip()),
                client=(row.get("client") or "").strip(),
                note=(row.get("note") or "").strip(),
            ))
        except (KeyError, ValueError) as exc:
            raise ValueError(f"line {line_no}: {exc}") from exc
    return entries


def write_entries(entries: Iterable[TimeEntry], target: TextIO) -> None:
    writer = csv.DictWriter(target, fieldnames=FIELDS, lineterminator="\n")
    writer.writeheader()
    for e in entries:
        writer.writerow({
            "start": e.start.isoformat(timespec="minutes"),
            "end": e.end.isoformat(timespec="minutes"),
            "client": e.client,
            "note": e.note,
        })
