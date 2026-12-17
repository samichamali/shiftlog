"""Using worktime on its own - no GUI, no database.

Run from the library folder:  python examples/basic_usage.py
"""
from datetime import datetime, timedelta
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # only needed if not pip-installed

from worktime import (  # noqa: E402
    ExporterFactory, RuleSetFactory, TimeEntry, WorkTimeCalculator, create_rounding,
)

entries = [
    TimeEntry(datetime(2026, 12, 7, 8, 0), datetime(2026, 12, 7, 15, 0), "Client A"),
    TimeEntry(datetime(2026, 12, 8, 9, 0), datetime(2026, 12, 8, 13, 7), "Client B"),
]

calc = WorkTimeCalculator(
    rounding=create_rounding("nearest:15"),
    rules=RuleSetFactory.create("arbzg"),
)
report = calc.build_report(entries, "Week 50", weekly_target=timedelta(hours=20))
print(ExporterFactory.create("txt").export(report))
