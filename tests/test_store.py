import tempfile
import unittest
from datetime import date, datetime, time, timedelta
from pathlib import Path

from uphabits.model import Block, Day, Habit, Kind, Record
from uphabits.store import Store


def goal(**changes):
    return Habit(**{"kind": Kind.GOAL, "name": "Estudar", **changes})


class StoreTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "sub" / "uphabits.db"
        self.store = Store(self.path)
        self.addCleanup(lambda: self.store.close())

    def reopen(self):
        self.store.close()
        self.store = Store(self.path)
        return self.store

    def test_habit_survives_reopening(self):
        saved = self.store.save_habit(goal(
            blocks=2, minutes=45, start=time(9, 30), end=time(21), weekdays=frozenset({0, 4}),
            target=date(2027, 4, 11), warnings=False, enabled=False))
        self.assertIsNotNone(saved.id)
        self.assertEqual(self.reopen().habits(), [saved])

    def test_saving_again_updates_instead_of_duplicating(self):
        saved = self.store.save_habit(goal())
        saved.name = "Ler"
        self.store.save_habit(saved)
        self.assertEqual([h.name for h in self.store.habits()], ["Ler"])

    def test_day_and_block_survive_reopening(self):
        h = self.store.save_habit(goal())
        now = datetime(2027, 1, 4, 9).astimezone()
        day = Day(h.id, now.date(), scheduled=now, snoozes=1, skipped="Reunião", warned=10)
        block = Block(h.id, now, now + timedelta(hours=1), now)
        self.store.save_day(day)
        self.store.save_block(block)
        store = self.reopen()
        self.assertEqual(store.day(h.id, now.date()), day)
        self.assertEqual(store.block(), block)
        store.save_block(None)
        self.assertIsNone(store.block())

    def test_unknown_day_is_blank(self):
        self.assertEqual(self.store.day(7, date(2027, 1, 4)), Day(7, date(2027, 1, 4)))

    def test_only_done_records_count(self):
        h = self.store.save_habit(goal())
        d = date(2027, 1, 4)
        at = datetime(2027, 1, 4, 9).astimezone()
        for kind in ("done", "done", "partial", "skip"):
            self.store.add(Record(h.id, d, kind, at, 60))
        self.store.add(Record(h.id, d + timedelta(days=1), "done", at, 60))
        self.assertEqual(self.store.count_done(h.id, d), 2)
        self.assertEqual(self.store.count_done(h.id), 3)
        self.assertEqual(len(self.store.records(h.id, d + timedelta(days=1))), 1)

    def test_deleting_a_habit_removes_everything_about_it(self):
        h = self.store.save_habit(goal())
        now = datetime(2027, 1, 4, 9).astimezone()
        self.store.save_day(Day(h.id, now.date(), scheduled=now))
        self.store.save_block(Block(h.id, now, now, now))
        self.store.add(Record(h.id, now.date(), "done", now, 60))
        self.store.delete_habit(h.id)
        store = self.reopen()
        self.assertEqual(store.habits(), [])
        self.assertIsNone(store.day(h.id, now.date()).scheduled)
        self.assertIsNone(store.block())
        self.assertEqual(store.records(h.id, date(2000, 1, 1)), [])

    def test_settings(self):
        self.assertEqual(self.store.get("autostart", True), True)
        self.store.set("autostart", False)
        self.assertEqual(self.reopen().get("autostart", True), False)

    def test_corrupt_file_is_kept_aside_and_replaced(self):
        self.store.close()
        self.path.write_bytes(b"isto nao e um banco" * 500)
        self.store = Store(self.path)
        self.assertTrue(self.store.recovered)
        self.store.save_habit(goal())
        self.assertEqual(len(self.store.habits()), 1)
        kept = list(self.path.parent.glob("uphabits.db.corrupt-*"))
        self.assertEqual(len(kept), 1)
        self.assertTrue(kept[0].read_bytes().startswith(b"isto nao"))
        self.assertFalse(self.reopen().recovered)


class Validation(unittest.TestCase):
    def test_accepts_the_defaults(self):
        self.assertIsNone(goal().problem())

    def test_rejects_what_could_never_remind(self):
        for bad in (dict(name="  "), dict(start=time(22), end=time(8)), dict(start=time(8), end=time(8)),
                    dict(weekdays=frozenset())):
            with self.subTest(bad):
                self.assertTrue(goal(**bad).problem())
