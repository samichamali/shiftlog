import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path

from shiftlog.presenter import MainPresenter, parse_period
from shiftlog.repository import InMemoryEntryRepository
from shiftlog.services import EntryService, ReportService, TimerService, ValidationError
from shiftlog.settings import Settings, SettingsStore


class FakeView:
    """Keeps track of everything the present requests to show"""

    def __init__(self):
        self.month = ""
        self.rows = []
        self.summary = None
        self.timer = (False, "")
        self.clients = []
        self.errors = []
        self.infos = []

    def show_month(self, title): self.month = title
    def show_entries(self, rows): self.rows = rows
    def show_summary(self, summary): self.summary = summary
    def show_timer(self, running, text): self.timer = (running, text)
    def show_clients(self, clients): self.clients = clients
    def show_error(self, message): self.errors.append(message)
    def show_info(self, message): self.infos.append(message)


class ParseTest(unittest.TestCase):
    def test_both_date_formats(self):
        self.assertEqual(parse_period("07.12.2026", "09:00", "17:00")[0], datetime(2026, 12, 7, 9))
        self.assertEqual(parse_period("2026-12-07", "09:00", "17:00")[1], datetime(2026, 12, 7, 17))

    def test_night_shift(self):
        self.assertEqual(parse_period("31.12.2026", "22:00", "06:00")[1], datetime(2027, 1, 1, 6))

    def test_invalid_input(self):
        for args in [("32.12.2026", "09:00", "10:00"), ("07.12.2026", "9", "10:00"),
                     ("07.12.2026", "09:00", "25:00")]:
            with self.assertRaises(ValidationError):
                parse_period(*args)


class PresenterTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.view = FakeView()
        self.settings = Settings()
        self.entries = EntryService(InMemoryEntryRepository())
        self.presenter = MainPresenter(
            self.view, self.entries, TimerService(self.entries),
            ReportService(self.entries, lambda: self.settings),
            SettingsStore(Path(self.tmp.name) / "settings.json"), self.settings,
            today=lambda: date(2026, 12, 7),
        )
        self.presenter.refresh()

    def test_initial_state(self):
        self.assertEqual(self.view.month, "WorkLog December 2026")
        self.assertEqual(self.view.rows, [])
        self.assertEqual(self.view.summary.warnings, [])

    def test_add_entry_refreshes_view(self):
        self.assertTrue(self.presenter.add_entry("07.12.2026", "08:00", "15:00", "Client A"))
        row = self.view.rows[0]
        self.assertEqual((row.date, row.weekday, row.duration), ("07.12.2026", "Mon", "7:00"))
        self.assertEqual(self.view.summary.month_total, "6:30")   # 30 min break deducted
        self.assertEqual(len(self.view.summary.warnings), 1)
        self.assertEqual(self.view.clients, ["Client A"])

    def test_invalid_entry_shows_error(self):
        self.assertFalse(self.presenter.add_entry("bad", "08:00", "15:00"))
        self.assertEqual(len(self.view.errors), 1)
        self.assertEqual(self.view.rows, [])

    def test_adding_in_other_month_switches_month(self):
        self.presenter.add_entry("05.01.2027", "08:00", "10:00")
        self.assertEqual(self.view.month, "WorkLog January 2027")
        self.assertEqual(len(self.view.rows), 1)

    def test_edit_and_delete(self):
        self.presenter.add_entry("07.12.2026", "08:00", "10:00", "A")
        entry_id = self.view.rows[0].id
        self.assertEqual(self.presenter.entry_form(entry_id)["start"], "08:00")
        self.presenter.update_entry(entry_id, "07.12.2026", "08:00", "11:00", "A")
        self.assertEqual(self.view.rows[0].duration, "3:00")
        self.presenter.delete_entry(entry_id)
        self.assertEqual(self.view.rows, [])

    def test_month_navigation_wraps_year(self):
        self.presenter.next_month()
        self.assertEqual(self.view.month, "WorkLog January 2027")
        self.presenter.previous_month()
        self.presenter.previous_month()
        self.assertEqual(self.view.month, "WorkLog November 2026")

    def test_timer_toggle(self):
        self.presenter.toggle_timer("Client A")
        self.assertTrue(self.view.timer[0])
        self.assertIn("Client A", self.view.timer[1])
        self.presenter.toggle_timer()          # stopped after < 1 minute -> error shown
        self.assertFalse(self.view.timer[0])
        self.assertEqual(len(self.view.errors), 1)

    def test_save_settings(self):
        self.assertTrue(self.presenter.save_settings("up:15", "30,5", "basic", True))
        self.assertEqual(self.settings.rounding, "up:15")
        self.assertEqual(self.settings.weekly_target_hours, 30.5)
        self.assertFalse(self.presenter.save_settings("up:15", "abc", "basic", True))
        self.assertEqual(len(self.view.errors), 1)

    def test_export(self):
        self.presenter.add_entry("07.12.2026", "08:00", "12:00")
        path = Path(self.tmp.name) / self.presenter.default_export_name("csv")
        self.presenter.export("csv", str(path))
        self.assertTrue(path.exists())
        self.assertEqual(path.name, "worklog_2026-12.csv")
        self.assertEqual(len(self.view.infos), 1)

    def test_export_cancelled(self):
        self.presenter.export("csv", "")
        self.assertEqual(self.view.infos, [])


if __name__ == "__main__":
    unittest.main()
