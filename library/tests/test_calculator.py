import unittest
from datetime import timedelta

from worktime import RuleSetFactory, WorkTimeCalculator, create_rounding
from helpers import entry

H = lambda h, m=0: timedelta(hours=h, minutes=m)  # noqa: E731


class CalculatorTest(unittest.TestCase):
    def setUp(self):
        self.calc = WorkTimeCalculator()

    def test_day_with_break_taken(self):
        day = [entry("2026-12-07", "08:00", "12:00"), entry("2026-12-07", "12:30", "16:00")]
        s = self.calc.summarize_day(day[0].day, day)
        self.assertEqual(s.gross, H(7, 30))
        self.assertEqual(s.breaks_taken, H(0, 30))
        self.assertEqual(s.break_deducted, H(0))
        self.assertEqual(s.net, H(7, 30))

    def test_missing_break_is_deducted(self):
        s = self.calc.daily_summaries([entry("2026-12-07", "08:00", "15:00")])[0]
        self.assertEqual(s.break_deducted, H(0, 30))
        self.assertEqual(s.net, H(6, 30))

    def test_break_deduction_can_be_disabled(self):
        calc = WorkTimeCalculator(deduct_breaks=False)
        self.assertEqual(calc.total([entry("2026-12-07", "08:00", "15:00")]), H(7))

    def test_rounding_is_applied_per_entry(self):
        calc = WorkTimeCalculator(rounding=create_rounding("up:15"))
        entries = [entry("2026-12-07", "09:00", "09:50"), entry("2026-12-07", "10:00", "10:20")]
        self.assertEqual(calc.total(entries), H(1, 30))   # 60 + 30

    def test_weekly_totals_and_overtime(self):
        entries = [
            entry("2026-12-07", "09:00", "15:00"),   # week 50: 6h
            entry("2026-12-08", "09:00", "15:00"),   # week 50: 6h -> 12h
            entry("2026-12-14", "09:00", "13:00"),   # week 51: 4h
        ]
        weeks = self.calc.weekly_totals(entries)
        self.assertEqual(weeks[(2026, 50)], H(12))
        self.assertEqual(weeks[(2026, 51)], H(4))
        # target 10h/week: +2h and -6h -> -4h
        self.assertEqual(self.calc.overtime(entries, H(10)), H(-4))

    def test_empty_input(self):
        self.assertEqual(self.calc.total([]), H(0))
        self.assertEqual(self.calc.overtime([], H(20)), H(0))
        report = self.calc.build_report([])
        self.assertEqual(report.days, ())

    def test_report(self):
        entries = [entry("2026-12-06", "10:00", "17:00")]   # Sunday, no break
        report = WorkTimeCalculator(rules=RuleSetFactory.create("arbzg")).build_report(
            entries, "Dec", weekly_target=H(5))
        self.assertEqual(report.total_net, H(6, 30))
        self.assertEqual(report.overtime, H(1, 30))
        self.assertEqual({v.rule for v in report.violations}, {"sunday", "break"})

    def test_report_without_target_has_no_overtime(self):
        self.assertIsNone(self.calc.build_report([entry("2026-12-07", "09:00", "10:00")]).overtime)


if __name__ == "__main__":
    unittest.main()
