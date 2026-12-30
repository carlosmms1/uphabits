import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from uphabits.engine import Engine
from uphabits.model import Habit, Kind
from uphabits.store import Store


def at(hour, minute=0, day=4, second=0):
    """A moment in January 2027. The 4th is a Monday."""
    return datetime(2027, 1, day, hour, minute, second).astimezone()


class EngineCase(unittest.TestCase):
    habits: list[Habit] = []

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "t.db"
        self.store = Store(self.path)
        self.addCleanup(lambda: self.store.close())
        self.ids = [self.store.save_habit(Habit(**vars(h))).id for h in self.habits]
        self.engine = Engine(self.store)
        self.now = None
        self.notices = []

    def restart(self):
        self.store.close()
        self.store = Store(self.path)
        self.engine = Engine(self.store)

    def jump(self, moment, **activity):
        """One tick, as after a suspend."""
        self.now = moment
        self.notices += [(moment, n) for n in self.engine.tick(moment, **activity)]
        return self.engine.screen

    def run_to(self, moment, step=10, **activity):
        """Ticks all the way, as with the app open."""
        while self.now < moment:
            self.jump(min(self.now + timedelta(seconds=step), moment), **activity)
        return self.engine.screen

    def assertScreen(self, kind, **fields):
        self.assertIsInstance(self.engine.screen, kind)
        for name, value in fields.items():
            self.assertEqual(getattr(self.engine.screen, name), value, name)

    def assertNoScreen(self):
        self.assertIsNone(self.engine.screen)


def goal(**changes):
    return Habit(**{"kind": Kind.GOAL, "name": "Estudar", **changes})


def interval(**changes):
    return Habit(**{"kind": Kind.INTERVAL, "name": "Levantar", "minutes": 5, "every": 50, "warnings": False, **changes})
