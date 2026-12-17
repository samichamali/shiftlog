import json
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from shiftlog.events import Observable
from shiftlog.repository import InMemoryEntryRepository
from shiftlog.services import (
    EntryService, ReportService, TimerService, ValidationError, month_range,
)
from shiftlog.settings import Settings, SettingsStore


class FakeClock:
    def __init__(self, now: datetime):
        self.now = now

    def __call__(self):
        return self.now

    def advance(self, **kwargs):
        self.now += timedelta(**kwargs)


def dt(day, hour, minute=0, month=12):
    return datetime(2026, month, day, hour, minute)


class ObservableTest(unittest.TestCase):
    def test_subscribe_notify_unsubscribe(self):
        subject, received = Observable(), []
        subject.subscribe("x", received.append)
        subject.notify("x", 1)
        subject.unsubscribe("x", received.append)
        subject.notify("x", 2)
        self.assertEqual(received, [1])


class EntryServiceTest(unittest.TestCase):
    def setUp(self):
        self.service = EntryService(InMemoryEntryRepository())
        self.events = []
        self.service.subscribe("entries_changed", self.events.append)

    def test_add_notifies_observers(self):
        e = self.service.add(dt(7, 9), dt(7, 12), " Client A ")
        self.assertEqual(e.client, "Client A")
        self.assertEqual(self.events, [e])

    def test_overlap_is_rejected(self):
        self.service.add(dt(7, 9), dt(7, 12))
        with self.assertRaisesRegex(ValidationError, "overlaps"):
            self.service.add(dt(7, 11), dt(7, 13))

    def test_overlap_with_night_shift_from_previous_day(self):
        self.service.add(dt(6, 22), dt(7, 6))
        with self.assertRaises(ValidationError):
            self.service.add(dt(7, 5), dt(7, 8))

    def test_end_before_start_is_rejected(self):
        with self.assertRaises(ValidationError):
            self.service.add(dt(7, 12), dt(7, 9))

    def test_entry_longer_than_24h_is_rejected(self):
        with self.assertRaises(ValidationError):
            self.service.add(dt(7, 9), dt(8, 10))

    def test_update_may_keep_its_own_time_slot(self):
        e = self.service.add(dt(7, 9), dt(7, 12))
        updated = self.service.update(e.id, dt(7, 9), dt(7, 13), "B")
        self.assertEqual(self.service.get(e.id), updated)

    def test_update_unknown(self):
        with self.assertRaises(ValidationError):
            self.service.update(42, dt(7, 9), dt(7, 10))

    def test_in_month_and_clients(self):
        self.service.add(dt(30, 9, month=11), dt(30, 10, month=11), "Old")
        self.service.add(dt(7, 9), dt(7, 10), "B")
        self.service.add(dt(8, 9), dt(8, 10), "A")
        self.assertEqual(len(self.service.in_month(2026, 12)), 2)
        self.assertEqual(self.service.clients(), ["A", "B", "Old"])

    def test_month_range(self):
        self.assertEqual(month_range(2026, 12), (datetime(2026, 12, 1), datetime(2027, 1, 1)))
        self.assertEqual(month_range(2028, 2)[1], datetime(2028, 3, 1))   # leap year


class TimerServiceTest(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock(dt(7, 9))
        self.entries = EntryService(InMemoryEntryRepository())
        self.timer = TimerService(self.entries, self.clock)

    def test_start_stop_creates_entry(self):
        self.timer.start("Client A", "visit")
        self.clock.advance(hours=2, minutes=15)
        self.assertEqual(self.timer.elapsed(), timedelta(hours=2, minutes=15))
        entry = self.timer.stop()
        self.assertEqual((entry.start, entry.end, entry.client), (dt(7, 9), dt(7, 11, 15), "Client A"))
        self.assertFalse(self.timer.running)

    def test_too_short_is_discarded(self):
        self.timer.start()
        self.clock.advance(seconds=30)
        with self.assertRaises(ValidationError):
            self.timer.stop()
        self.assertFalse(self.timer.running)
        self.assertEqual(self.entries.in_month(2026, 12), [])

    def test_double_start_and_stop_without_start(self):
        with self.assertRaises(ValidationError):
            self.timer.stop()
        self.timer.start()
        with self.assertRaises(ValidationError):
            self.timer.start()

    def test_notifies(self):
        events = []
        self.timer.subscribe("timer_changed", events.append)
        self.timer.start()
        self.timer.cancel()
        self.assertEqual(events, [True, False])


class ReportServiceTest(unittest.TestCase):
    def setUp(self):
        self.settings = Settings(weekly_target_hours=10)
        self.entries = EntryService(InMemoryEntryRepository())
        self.reports = ReportService(self.entries, lambda: self.settings)

    def test_month_report_uses_running_balance(self):
        self.entries.add(dt(23, 9, month=11), dt(23, 21, month=11))  # Nov wk 48: 12h - 0:45 = 11:15
        self.entries.add(dt(7, 9), dt(7, 14))                        # Dec wk 50: 5h
        report = self.reports.month_report(2026, 12)
        self.assertEqual(report.total_net, timedelta(hours=5))
        # balance: +1:15 (Nov) - 5:00 (Dec) = -3:45
        self.assertEqual(report.overtime, timedelta(hours=-3, minutes=-45))
        self.assertIn("December 2026", report.title)

    def test_settings_changes_apply_immediately(self):
        self.entries.add(dt(7, 9), dt(7, 9, 50))
        self.assertEqual(self.reports.month_report(2026, 12).total_net, timedelta(minutes=50))
        self.settings.rounding = "up:15"
        self.assertEqual(self.reports.month_report(2026, 12).total_net, timedelta(hours=1))

    def test_export_writes_file(self):
        self.entries.add(dt(7, 9), dt(7, 14))
        with tempfile.TemporaryDirectory() as tmp:
            path = self.reports.export(self.reports.month_report(2026, 12), "json",
                                       Path(tmp) / "out.json")
            self.assertEqual(json.loads(path.read_text())["total_net_hours"], 5.0)


class SettingsStoreTest(unittest.TestCase):
    def test_round_trip_and_defaults(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = SettingsStore(Path(tmp) / "s.json")
            self.assertEqual(store.load(), Settings())
            store.save(Settings("nearest:15", 30, "basic", False))
            self.assertEqual(store.load(), Settings("nearest:15", 30, "basic", False))

    def test_invalid_settings_are_not_saved(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = SettingsStore(Path(tmp) / "s.json")
            for bad in [Settings(rounding="weird"), Settings(rule_set="x"),
                        Settings(weekly_target_hours=-1)]:
                with self.assertRaises(ValueError):
                    store.save(bad)

    def test_corrupt_file_falls_back_to_defaults(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "s.json"
            path.write_text("{not json")
            self.assertEqual(SettingsStore(path).load(), Settings())


if __name__ == "__main__":
    unittest.main()
