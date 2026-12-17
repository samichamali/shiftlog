"""How time entries are stored
"""
from __future__ import annotations

import sqlite3
from abc import ABC, abstractmethod
from dataclasses import replace
from datetime import datetime
from pathlib import Path

from worktime import TimeEntry


class EntryRepository(ABC):
    @abstractmethod
    def add(self, entry: TimeEntry) -> TimeEntry:
        """this stores a new entry and then returns it with its new id"""

    @abstractmethod
    def update(self, entry: TimeEntry) -> None: ...

    @abstractmethod
    def delete(self, entry_id: int) -> None: ...

    @abstractmethod
    def get(self, entry_id: int) -> TimeEntry | None: ...

    @abstractmethod
    def between(self, start: datetime, end: datetime) -> list[TimeEntry]:
        """entries that are started as [start, end) are then sorted by start"""

    @abstractmethod
    def all(self) -> list[TimeEntry]: ...


class InMemoryEntryRepository(EntryRepository):
    def __init__(self) -> None:
        self._entries: dict[int, TimeEntry] = {}
        self._next_id = 1

    def add(self, entry: TimeEntry) -> TimeEntry:
        stored = replace(entry, id=self._next_id)
        self._entries[stored.id] = stored
        self._next_id += 1
        return stored

    def update(self, entry: TimeEntry) -> None:
        if entry.id not in self._entries:
            raise KeyError(f"no entry with id {entry.id}")
        self._entries[entry.id] = entry

    def delete(self, entry_id: int) -> None:
        self._entries.pop(entry_id, None)

    def get(self, entry_id: int) -> TimeEntry | None:
        return self._entries.get(entry_id)

    def between(self, start: datetime, end: datetime) -> list[TimeEntry]:
        return sorted((e for e in self._entries.values() if start <= e.start < end),
                      key=lambda e: e.start)

    def all(self) -> list[TimeEntry]:
        return sorted(self._entries.values(), key=lambda e: e.start)


class SqliteEntryRepository(EntryRepository):
    """Entries are stored in an SQLite file (data stays strictly in the machine)"""

    _SCHEMA = """
        CREATE TABLE IF NOT EXISTS entries (
            id     INTEGER PRIMARY KEY AUTOINCREMENT,
            start  TEXT NOT NULL,
            end    TEXT NOT NULL,
            client TEXT NOT NULL DEFAULT '',
            note   TEXT NOT NULL DEFAULT ''
        );
        CREATE INDEX IF NOT EXISTS idx_entries_start ON entries(start);
    """

    def __init__(self, path: str | Path = ":memory:") -> None:
        self._conn = sqlite3.connect(str(path))
        self._conn.executescript(self._SCHEMA)

    def close(self) -> None:
        self._conn.close()

    @staticmethod
    def _to_entry(row: tuple) -> TimeEntry:
        id_, start, end, client, note = row
        return TimeEntry(datetime.fromisoformat(start), datetime.fromisoformat(end),
                         client, note, id_)

    def add(self, entry: TimeEntry) -> TimeEntry:
        with self._conn:
            cur = self._conn.execute(
                "INSERT INTO entries (start, end, client, note) VALUES (?, ?, ?, ?)",
                (entry.start.isoformat(), entry.end.isoformat(), entry.client, entry.note),
            )
        return replace(entry, id=cur.lastrowid)

    def update(self, entry: TimeEntry) -> None:
        with self._conn:
            cur = self._conn.execute(
                "UPDATE entries SET start = ?, end = ?, client = ?, note = ? WHERE id = ?",
                (entry.start.isoformat(), entry.end.isoformat(), entry.client, entry.note, entry.id),
            )
        if cur.rowcount == 0:
            raise KeyError(f"no entry with id {entry.id}")

    def delete(self, entry_id: int) -> None:
        with self._conn:
            self._conn.execute("DELETE FROM entries WHERE id = ?", (entry_id,))

    def get(self, entry_id: int) -> TimeEntry | None:
        row = self._conn.execute(
            "SELECT id, start, end, client, note FROM entries WHERE id = ?", (entry_id,)
        ).fetchone()
        return self._to_entry(row) if row else None

    def between(self, start: datetime, end: datetime) -> list[TimeEntry]:
        rows = self._conn.execute(
            "SELECT id, start, end, client, note FROM entries "
            "WHERE start >= ? AND start < ? ORDER BY start",
            (start.isoformat(), end.isoformat()),
        )
        return [self._to_entry(r) for r in rows]

    def all(self) -> list[TimeEntry]:
        rows = self._conn.execute("SELECT id, start, end, client, note FROM entries ORDER BY start")
        return [self._to_entry(r) for r in rows]
