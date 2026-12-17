import unittest
from datetime import timedelta

from worktime import create_rounding
from worktime.rounding import NoRounding, RoundDown, RoundNearest, RoundUp

M = lambda m: timedelta(minutes=m)  # noqa: E731


class RoundingTest(unittest.TestCase):
    def test_no_rounding(self):
        self.assertEqual(NoRounding().apply(M(67)), M(67))

    def test_nearest(self):
        r = RoundNearest(15)
        self.assertEqual(r.apply(M(67)), M(60))
        self.assertEqual(r.apply(M(68)), M(75))   # 7.5 min would be half - 8 rounds up
        self.assertEqual(r.apply(M(60)), M(60))

    def test_nearest_half_step_rounds_up(self):
        self.assertEqual(RoundNearest(10).apply(M(65)), M(70))

    def test_up_and_down(self):
        self.assertEqual(RoundUp(15).apply(M(61)), M(75))
        self.assertEqual(RoundUp(15).apply(M(60)), M(60))
        self.assertEqual(RoundDown(15).apply(M(74)), M(60))

    def test_invalid_step(self):
        with self.assertRaises(ValueError):
            RoundUp(0)

    def test_factory_round_trip(self):
        for spec in ["none", "nearest:15", "up:5", "down:30"]:
            self.assertEqual(create_rounding(spec).spec, spec)

    def test_factory_rejects_unknown(self):
        for bad in ["sideways:15", "up", "up:abc"]:
            with self.assertRaises(ValueError):
                create_rounding(bad)


if __name__ == "__main__":
    unittest.main()
