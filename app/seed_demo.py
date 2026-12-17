"""Fill ShiftLog with demo data for screenshots and the demo video.
could be used to check out the program quickly.
"""
import sys
from pathlib import Path

try:
    import worktime  # noqa: F401
except ImportError:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "library"))

from worktime import read_entries  # noqa: E402

from shiftlog.main import data_dir  # noqa: E402
from shiftlog.repository import SqliteEntryRepository  # noqa: E402
from shiftlog.services import EntryService, ValidationError  # noqa: E402

source = Path(sys.argv[1]) if len(sys.argv) > 1 else \
    Path(__file__).resolve().parent.parent / "library" / "examples" / "shifts.csv"

repo = SqliteEntryRepository(data_dir() / "shiftlog.db")
service = EntryService(repo)
added = 0
for entry in read_entries(source):
    try:
        service.add(entry.start, entry.end, entry.client, entry.note)
        added += 1
    except ValidationError as exc:
        print(f"skipped {entry.start}: {exc}")
repo.close()
print(f"imported {added} entries into {data_dir() / 'shiftlog.db'}")
