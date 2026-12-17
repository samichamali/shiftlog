# main: creates all objects and connects them.

from __future__ import annotations

import os
from pathlib import Path

from .repository import SqliteEntryRepository
from .services import EntryService, ReportService, TimerService
from .settings import SettingsStore


def data_dir() -> Path:
    path = Path(os.environ.get("SHIFTLOG_HOME", Path.home() / ".shiftlog"))
    path.mkdir(parents=True, exist_ok=True)
    return path


def main() -> None:
    import tkinter as tk   # imported here to avoid redundancy

    from .presenter import MainPresenter
    from .tk_view import TkMainView

    home = data_dir()
    store = SettingsStore(home / "settings.json")
    settings = store.load()
    repository = SqliteEntryRepository(home / "shiftlog.db")
    entries = EntryService(repository)
    timer = TimerService(entries)
    reports = ReportService(entries, lambda: settings)

    root = tk.Tk()
    view = TkMainView(root)
    presenter = MainPresenter(view, entries, timer, reports, store, settings)
    view.presenter = presenter
    presenter.refresh()
    view.start_clock()
    root.mainloop()
    repository.close()


if __name__ == "__main__":
    main()
