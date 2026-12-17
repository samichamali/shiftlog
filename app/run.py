"""Start ShiftLog:  python run.py
Library is loaded from (../library)
"""
import sys
from pathlib import Path

try:
    import worktime
except ImportError:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "library"))

from shiftlog.main import main

if __name__ == "__main__":
    main()
