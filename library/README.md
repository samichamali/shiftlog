# worktime
A little python library that calculates working times accurately according to the german working hours act (ArbZG).

## Installation

```bash
pip install ./library        # from the repository root
```

## Usage

```python

from datetime import datetime, timedelta
from worktime import TimeEntry, WorkTimeCalculator, RuleSetFactory, ExporterFactory, create_rounding

entries = [
    TimeEntry(datetime(2026, 12, 7, 8, 0), datetime(2026, 12, 7, 15, 0), "Client A"),
]
calc = WorkTimeCalculator(rounding=create_rounding("nearest:15"), rules=RuleSetFactory.create("arbzg"))
report = calc.build_report(entries, "December", weekly_target=timedelta(hours=20))

print(report.total_net)  # 6:30 (30min break removed)
print(ExporterFactory.create("txt").export(report))

```

### Command line

```bash
python -m worktime summary examples/shifts.csv --rounding nearest:15 --target 20
python -m worktime summary examples/shifts.csv --format json
python -m worktime check   examples/shifts.csv     # exit code 1 if there are warnings
```

CSV input format: `start,end,client,note` with ISO timestamps (`2026-12-07T09:00`).

### Extending

```python
from worktime import Rule, RuleSet, RuleSetFactory, Violation

class NoNightWorkRule(Rule):
    name = "night"
    def check(self, entries):
        return [Violation(self.name, e.day, "night work") for e in entries if e.start.hour >= 23]

RuleSetFactory.register("strict", lambda: RuleSet("strict", [RuleSetFactory.create("arbzg"), NoNightWorkRule()]))
```

New exporters: subclass `BaseExporter` (implement `header`, `row`, `footer`) and call
`ExporterFactory.register("fmt", MyExporter)`.


## Tests

```bash
cd library
python -m unittest discover -s tests -t tests
```
