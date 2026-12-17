import unittest
from datetime import date

from worktime import RuleSet, RuleSetFactory, Severity
from worktime.rules import (
    BreakRule, MaxDailyHoursRule, OverlapRule, RestPeriodRule, SundayWorkRule,
)
from helpers import entry


class RuleTest(unittest.TestCase):
    def test_overlap_is_an_error(self):
        found = OverlapRule().check([
            entry("2026-12-07", "09:00", "12:00"),
            entry("2026-12-07", "11:00", "13:00"),
        ])
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].severity, Severity.ERROR)

    def test_touching_entries_do_not_overlap(self):
        self.assertEqual(OverlapRule().check([
            entry("2026-12-07", "09:00", "12:00"),
            entry("2026-12-07", "12:00", "13:00"),
        ]), [])

    def test_max_daily_hours(self):
        rule = MaxDailyHoursRule()
        # 10h45 gross - 45 min break missing = 10h00 -> allowed
        self.assertEqual(rule.check([entry("2026-12-07", "07:00", "17:45")]), [])
        # 11h with a 1h break in between = 11h net -> violation
        too_long = [entry("2026-12-07", "06:00", "12:00"), entry("2026-12-07", "13:00", "18:00")]
        self.assertEqual(len(rule.check(too_long)), 1)

    def test_rest_period(self):
        late_then_early = [
            entry("2026-12-07", "14:00", "23:00"),
            entry("2026-12-08", "07:00", "12:00"),   # only 8h rest
        ]
        found = RestPeriodRule().check(late_then_early)
        self.assertEqual([v.day for v in found], [date(2026, 12, 8)])

    def test_rest_period_ok(self):
        self.assertEqual(RestPeriodRule().check([
            entry("2026-12-07", "08:00", "17:00"),
            entry("2026-12-08", "08:00", "17:00"),
        ]), [])

    def test_break_rule(self):
        self.assertEqual(len(BreakRule().check([entry("2026-12-07", "08:00", "15:00")])), 1)
        self.assertEqual(BreakRule().check([
            entry("2026-12-07", "08:00", "12:00"),
            entry("2026-12-07", "12:30", "15:30"),
        ]), [])

    def test_sunday(self):
        self.assertEqual(len(SundayWorkRule().check([entry("2026-12-06", "10:00", "12:00")])), 1)
        self.assertEqual(SundayWorkRule().check([entry("2026-12-07", "10:00", "12:00")]), [])


class CompositeTest(unittest.TestCase):
    def test_rule_set_combines_and_sorts(self):
        rules = RuleSet("test", [SundayWorkRule(), BreakRule()])
        found = rules.check([
            entry("2026-12-07", "08:00", "15:00"),   # Monday, break missing
            entry("2026-12-06", "10:00", "12:00"),   # Sunday
        ])
        self.assertEqual([v.rule for v in found], ["sunday", "break"])

    def test_rule_sets_can_be_nested(self):
        inner = RuleSet("inner", [SundayWorkRule()])
        outer = RuleSet("outer", [inner, OverlapRule()])
        self.assertEqual(len(outer.check([entry("2026-12-06", "10:00", "12:00")])), 1)

    def test_add_is_chainable(self):
        rules = RuleSet("x").add(SundayWorkRule()).add(BreakRule())
        self.assertEqual(len(rules), 2)


class FactoryTest(unittest.TestCase):
    def test_presets(self):
        self.assertEqual(len(RuleSetFactory.create("arbzg")), 5)
        self.assertEqual(len(RuleSetFactory.create("none")), 0)

    def test_each_call_returns_a_new_instance(self):
        self.assertIsNot(RuleSetFactory.create("arbzg"), RuleSetFactory.create("arbzg"))

    def test_unknown_preset(self):
        with self.assertRaises(ValueError):
            RuleSetFactory.create("nope")

    def test_register_custom_preset(self):
        RuleSetFactory.register("sunday-only", lambda: RuleSet("s", [SundayWorkRule()]))
        self.assertIn("sunday-only", RuleSetFactory.available())


if __name__ == "__main__":
    unittest.main()
