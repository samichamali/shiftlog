import unittest
from datetime import date, datetime, timedelta

from worktime import TimeEntry, breaks_taken, group_by_day, missing_break, required_break
from helpers import entry

H = lambda h, m=0: timedelta(hours=h, minutes=m)  # noqa: E731


class TimeEntryTest(unittest.TestCase):
    def test_duration(self):
        self.assertEqual(entry("2026-12-07", "09:00", "13:30").duration, H(4, 30))

    def test_end_before_start_is_rejected(self):
        with self.assertRaises(ValueError):
            TimeEntry(datetime(2026, 12, 7, 10), datetime(2026, 12, 7, 9))

    def test_zero_length_is_rejected(self):
        with self.assertRaises(ValueError):
            TimeEntry(datetime(2026, 12, 7, 10), datetime(2026, 12, 7, 10))

    def test_night_shift_belongs_to_start_day(self):
        night = entry("2026-12-07", "22:00", "06:00")
        self.assertEqual(night.day, date(2026, 12, 7))
        self.assertEqual(night.duration, H(8))

    def test_overlaps(self):
        a = entry("2026-12-07", "09:00", "12:00")
        self.assertTrue(a.overlaps(entry("2026-12-07", "11:00", "13:00")))
        self.assertFalse(a.overlaps(entry("2026-12-07", "12:00", "13:00")))

    def test_group_by_day_sorts_days_and_entries(self):
        later = entry("2026-12-08", "09:00", "10:00")
        b = entry("2026-12-07", "14:00", "15:00")
        a = entry("2026-12-07", "09:00", "10:00")
        groups = group_by_day([later, b, a])
        self.assertEqual(list(groups), [date(2026, 12, 7), date(2026, 12, 8)])
        self.assertEqual(groups[date(2026, 12, 7)], [a, b])


class BreakTest(unittest.TestCase):
    def test_required_break_thresholds(self):
        self.assertEqual(required_break(H(6)), H(0))          # exactly 6h: no break
        self.assertEqual(required_break(H(6, 1)), H(0, 30))
        self.assertEqual(required_break(H(9)), H(0, 30))
        self.assertEqual(required_break(H(9, 1)), H(0, 45))

    def test_only_gaps_of_15_minutes_count(self):
        day = [
            entry("2026-12-07", "08:00", "10:00"),
            entry("2026-12-07", "10:10", "12:00"),   # 10 min gap - ignored
            entry("2026-12-07", "12:30", "15:00"),   # 30 min gap - counts
        ]
        self.assertEqual(breaks_taken(day), H(0, 30))

    def test_missing_break(self):
        self.assertEqual(missing_break(H(7), H(0)), H(0, 30))
        self.assertEqual(missing_break(H(7), H(0, 20)), H(0, 10))
        self.assertEqual(missing_break(H(7), H(1)), H(0))
        self.assertEqual(missing_break(H(10), H(0, 30)), H(0, 15))


if __name__ == "__main__":
    unittest.main()
