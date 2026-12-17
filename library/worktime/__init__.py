"""worktime - a simple library made for accurate working time calculation
"""
from .breaks import breaks_taken, missing_break, required_break
from .calculator import WorkTimeCalculator
from .csv_io import read_entries, write_entries
from .exporters import BaseExporter, ExporterFactory
from .factory import RuleSetFactory
from .formatting import format_duration, hours_decimal
from .models import DaySummary, Report, Severity, TimeEntry, Violation, group_by_day
from .rounding import RoundingStrategy, create_rounding
from .rules import Rule, RuleSet

__version__ = "1.0.0"

__all__ = [
    "BaseExporter", "DaySummary", "ExporterFactory", "Report", "Rule", "RuleSet",
    "RuleSetFactory", "RoundingStrategy", "Severity", "TimeEntry", "Violation",
    "WorkTimeCalculator", "breaks_taken", "create_rounding", "format_duration",
    "group_by_day", "hours_decimal", "missing_break", "read_entries",
    "required_break", "write_entries",
]
