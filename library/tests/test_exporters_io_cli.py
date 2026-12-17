import contextlib
import io
import json
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path

from worktime import (
    BaseExporter, ExporterFactory, WorkTimeCalculator, format_duration,
    read_entries, write_entries,
)
from worktime.cli import main
from helpers import entry

SAMPLE = [
    entry("2026-12-07", "08:00", "12:00", "Client A"),
    entry("2026-12-07", "12:30", "16:00", "Client B"),
    entry("2026-12-06", "10:00", "17:00", "Client A"),
]


def make_report(target=timedelta(hours=20)):
    return WorkTimeCalculator().build_report(SAMPLE, "December", target)


class FormattingTest(unittest.TestCase):
    def test_format_duration(self):
        self.assertEqual(format_duration(timedelta(hours=7, minutes=5)), "7:05")
        self.assertEqual(format_duration(timedelta(minutes=-90)), "-1:30")
        self.assertEqual(format_duration(timedelta(0)), "0:00")


class ExporterTest(unittest.TestCase):
    def test_json_is_valid(self):
        data = json.loads(ExporterFactory.create("json").export(make_report()))
        self.assertEqual(data["title"], "December")
        self.assertEqual(len(data["days"]), 2)
        self.assertEqual(data["total_net_hours"], 14.0)
        self.assertEqual(data["overtime_hours"], -26.0)
        self.assertTrue(data["violations"])

    def test_json_with_no_days_is_valid(self):
        report = WorkTimeCalculator().build_report([])
        data = json.loads(ExporterFactory.create("json").export(report))
        self.assertEqual(data["days"], [])
        self.assertIsNone(data["overtime_hours"])

    def test_csv(self):
        lines = ExporterFactory.create("csv").export(make_report()).splitlines()
        self.assertTrue(lines[0].startswith("date,entries"))
        self.assertIn("2026-12-07,2,7.5,0.5,0.0,7.5,Client A; Client B", lines)
        self.assertIn("overtime,,,,,-26.0,", lines)

    def test_text(self):
        text = ExporterFactory.create("txt").export(make_report())
        self.assertIn("December", text)
        self.assertIn("Total net", text)
        self.assertIn("Warnings", text)

    def test_unknown_format(self):
        with self.assertRaises(ValueError):
            ExporterFactory.create("docx")

    def test_custom_exporter_can_be_registered(self):
        class CountExporter(BaseExporter):
            extension = "cnt"
            def header(self, report): return "days:"
            def row(self, day): return "x"
            def footer(self, report): return ""

        ExporterFactory.register("count", CountExporter)
        self.assertEqual(ExporterFactory.create("count").export(make_report()), "days:x\nx")


class CsvIoTest(unittest.TestCase):
    def test_round_trip(self):
        buffer = io.StringIO()
        write_entries(SAMPLE, buffer)
        buffer.seek(0)
        self.assertEqual(read_entries(buffer), SAMPLE)

    def test_bad_line_reports_line_number(self):
        bad = io.StringIO("start,end,client,note\n2026-12-07T10:00,2026-12-07T09:00,A,\n")
        with self.assertRaisesRegex(ValueError, "line 2"):
            read_entries(bad)


class CliTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.file = Path(self.tmp.name) / "shifts.csv"
        with open(self.file, "w", encoding="utf-8") as handle:
            write_entries(SAMPLE, handle)

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(list(args))
        return code, out.getvalue(), err.getvalue()

    def test_summary(self):
        code, out, _ = self.run_cli("summary", str(self.file), "--target", "20")
        self.assertEqual(code, 0)
        self.assertIn("Overtime balance", out)

    def test_check_returns_1_on_warnings(self):
        code, out, _ = self.run_cli("check", str(self.file))
        self.assertEqual(code, 1)
        self.assertIn("sunday", out)

    def test_check_clean_file(self):
        with open(self.file, "w", encoding="utf-8") as handle:
            write_entries(SAMPLE[:2], handle)
        code, out, _ = self.run_cli("check", str(self.file))
        self.assertEqual((code, out.strip()), (0, "No warnings."))

    def test_missing_file(self):
        code, _, err = self.run_cli("check", "does-not-exist.csv")
        self.assertEqual(code, 2)
        self.assertIn("error", err)


if __name__ == "__main__":
    unittest.main()
