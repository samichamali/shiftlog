"""this the comand line interface, it proves that the library functions with an interface
"""
from __future__ import annotations

import argparse
import sys
from datetime import timedelta

from .calculator import WorkTimeCalculator
from .csv_io import read_entries
from .exporters import ExporterFactory
from .factory import RuleSetFactory
from .rounding import create_rounding


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="worktime", description="Working-time calculator")
    sub = parser.add_subparsers(dest="command", required=True)

    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("file", help="CSV file with columns start,end,client,note")
    common.add_argument("--rules", default="arbzg", choices=RuleSetFactory.available())

    summary = sub.add_parser("summary", parents=[common], help="print a WorkLog")
    summary.add_argument("--rounding", default="none", help="none | nearest:N | up:N | down:N")
    summary.add_argument("--target", type=float, help="weekly target hours for overtime")
    summary.add_argument("--format", default="txt", choices=ExporterFactory.available())
    summary.add_argument("--title", default="WorkLog")

    sub.add_parser("check", parents=[common], help="list warnings only")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        entries = read_entries(args.file)
        rules = RuleSetFactory.create(args.rules)
        if args.command == "summary":
            calc = WorkTimeCalculator(create_rounding(args.rounding), rules)
            target = timedelta(hours=args.target) if args.target is not None else None
            report = calc.build_report(entries, args.title, target)
            print(ExporterFactory.create(args.format).export(report))
            return 0
        violations = WorkTimeCalculator(rules=rules).check(entries)
        for v in violations:
            print(f"{v.day}  [{v.severity.value}] {v.rule}: {v.message}")
        if not violations:
            print("No warnings.")
        return 1 if violations else 0
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
