import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from worktime import TimeEntry

from shiftlog.repository import InMemoryEntryRepository, SqliteEntryRepository


def make(day, h1, h2, client=""):
    return TimeEntry(datetime(2026, 12, day, h1), datetime(2026, 12, day, h2), client)


class RepositoryContract:
    """same tests run against every repository setup."""

    def make_repo(self):
        raise NotImplementedError

    def setUp(self):
        self.repo = self.make_repo()

    def test_add_assigns_ids(self):
        a = self.repo.add(make(7, 9, 12))
        b = self.repo.add(make(8, 9, 12))
        self.assertIsNotNone(a.id)
        self.assertNotEqual(a.id, b.id)
        self.assertEqual(self.repo.get(a.id), a)

    def test_update(self):
        a = self.repo.add(make(7, 9, 12, "A"))
        changed = TimeEntry(a.start, datetime(2026, 12, 7, 13), "B", "n", a.id)
        self.repo.update(changed)
        self.assertEqual(self.repo.get(a.id), changed)

    def test_update_unknown_raises(self):
        with self.assertRaises(KeyError):
            self.repo.update(TimeEntry(datetime(2026, 1, 1, 9), datetime(2026, 1, 1, 10), id=999))

    def test_delete(self):
        a = self.repo.add(make(7, 9, 12))
        self.repo.delete(a.id)
        self.assertIsNone(self.repo.get(a.id))
        self.assertEqual(self.repo.all(), [])

    def test_between_is_sorted_and_half_open(self):
        later = self.repo.add(make(9, 9, 10))
        early = self.repo.add(make(7, 9, 10))
        self.repo.add(make(10, 9, 10))
        found = self.repo.between(datetime(2026, 12, 7), datetime(2026, 12, 10))
        self.assertEqual(found, [early, later])


class InMemoryRepositoryTest(RepositoryContract, unittest.TestCase):
    def make_repo(self):
        return InMemoryEntryRepository()


class SqliteRepositoryTest(RepositoryContract, unittest.TestCase):
    def make_repo(self):
        repo = SqliteEntryRepository(":memory:")
        self.addCleanup(repo.close)
        return repo

    def test_data_survives_reopening(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.db"
            repo = SqliteEntryRepository(path)
            stored = repo.add(make(7, 9, 12, "Client A"))
            repo.close()
            reopened = SqliteEntryRepository(path)
            self.assertEqual(reopened.all(), [stored])
            reopened.close()


if __name__ == "__main__":
    unittest.main()
