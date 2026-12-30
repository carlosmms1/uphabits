import json
import sqlite3
from datetime import date, datetime, time
from pathlib import Path

from .model import Block, Day, Habit, Kind, Record

_SCHEMA = """
CREATE TABLE IF NOT EXISTS habits (
  id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL, name TEXT NOT NULL,
  blocks INTEGER NOT NULL, minutes INTEGER NOT NULL, every INTEGER NOT NULL,
  start TEXT NOT NULL, end TEXT NOT NULL, weekdays TEXT NOT NULL,
  target TEXT, warnings INTEGER NOT NULL, enabled INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS days (
  habit_id INTEGER NOT NULL, day TEXT NOT NULL, scheduled REAL, snoozes INTEGER NOT NULL,
  skipped TEXT, warned INTEGER, PRIMARY KEY (habit_id, day));
CREATE TABLE IF NOT EXISTS records (
  id INTEGER PRIMARY KEY, habit_id INTEGER NOT NULL, day TEXT NOT NULL, type TEXT NOT NULL,
  started REAL NOT NULL, minutes INTEGER NOT NULL, reason TEXT);
CREATE INDEX IF NOT EXISTS records_by_day ON records (habit_id, day);
CREATE TABLE IF NOT EXISTS block (
  one INTEGER PRIMARY KEY CHECK (one = 1), habit_id INTEGER NOT NULL,
  started REAL NOT NULL, ends REAL NOT NULL, seen REAL NOT NULL);
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""


def _out(moment: datetime | None) -> float | None:
    return None if moment is None else moment.timestamp()


def _in(stamp: float | None) -> datetime | None:
    return None if stamp is None else datetime.fromtimestamp(stamp).astimezone()


class Store:
    """Every method commits before returning, so a power cut loses nothing."""

    def __init__(self, path: Path):
        self.recovered = False
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            self._db = self._open(path)
        except sqlite3.OperationalError:
            raise  # locked, read-only, disk full: the data may be fine, keep it
        except sqlite3.DatabaseError:
            path.rename(path.with_name(f"{path.name}.corrupt-{datetime.now():%Y%m%d-%H%M%S}"))
            self._db = self._open(path)
            self.recovered = True

    @staticmethod
    def _open(path: Path) -> sqlite3.Connection:
        db = sqlite3.connect(path, isolation_level=None)
        try:
            if db.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                raise sqlite3.DatabaseError("quick_check failed")
            db.executescript(_SCHEMA)
        except sqlite3.Error:
            db.close()
            raise
        db.row_factory = sqlite3.Row
        return db

    def close(self) -> None:
        self._db.close()

    # Habits

    def habits(self) -> list[Habit]:
        return [
            Habit(
                id=r["id"], kind=Kind(r["kind"]), name=r["name"], blocks=r["blocks"], minutes=r["minutes"],
                every=r["every"], start=time.fromisoformat(r["start"]), end=time.fromisoformat(r["end"]),
                weekdays=frozenset(int(c) for c in r["weekdays"]),
                target=date.fromisoformat(r["target"]) if r["target"] else None,
                warnings=bool(r["warnings"]), enabled=bool(r["enabled"]),
            )
            for r in self._db.execute("SELECT * FROM habits ORDER BY id")
        ]

    def save_habit(self, h: Habit) -> Habit:
        cursor = self._db.execute(
            "INSERT OR REPLACE INTO habits VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (h.id, h.kind.value, h.name.strip(), h.blocks, h.minutes, h.every,
             h.start.isoformat("minutes"), h.end.isoformat("minutes"),
             "".join(str(d) for d in sorted(h.weekdays)),
             h.target.isoformat() if h.target else None, h.warnings, h.enabled),
        )
        h.id = h.id or cursor.lastrowid
        return h

    def delete_habit(self, habit_id: int) -> None:
        with self._db:
            self._db.execute("BEGIN")
            for table, column in (("habits", "id"), ("days", "habit_id"), ("records", "habit_id"), ("block", "habit_id")):
                self._db.execute(f"DELETE FROM {table} WHERE {column} = ?", (habit_id,))

    # Today's decisions

    def day(self, habit_id: int, day: date) -> Day:
        r = self._db.execute("SELECT * FROM days WHERE habit_id = ? AND day = ?", (habit_id, day.isoformat())).fetchone()
        if r is None:
            return Day(habit_id, day)
        return Day(habit_id, day, _in(r["scheduled"]), r["snoozes"], r["skipped"], r["warned"])

    def save_day(self, d: Day) -> None:
        self._db.execute(
            "INSERT OR REPLACE INTO days VALUES (?,?,?,?,?,?)",
            (d.habit_id, d.day.isoformat(), _out(d.scheduled), d.snoozes, d.skipped, d.warned),
        )

    def block(self) -> Block | None:
        r = self._db.execute("SELECT * FROM block").fetchone()
        return r and Block(r["habit_id"], _in(r["started"]), _in(r["ends"]), _in(r["seen"]))

    def save_block(self, b: Block | None) -> None:
        if b is None:
            self._db.execute("DELETE FROM block")
        else:
            self._db.execute("INSERT OR REPLACE INTO block VALUES (1,?,?,?,?)",
                             (b.habit_id, _out(b.started), _out(b.ends), _out(b.seen)))

    # History

    def add(self, r: Record) -> None:
        self._db.execute(
            "INSERT INTO records (habit_id, day, type, started, minutes, reason) VALUES (?,?,?,?,?,?)",
            (r.habit_id, r.day.isoformat(), r.type, _out(r.started), r.minutes, r.reason),
        )

    def finish_block(self, r: Record) -> None:
        """Record a block and clear it in one go, so a crash cannot count it twice."""
        with self._db:
            self._db.execute("BEGIN")
            self.add(r)
            self.save_block(None)

    def records(self, habit_id: int, since: date) -> list[Record]:
        rows = self._db.execute(
            "SELECT * FROM records WHERE habit_id = ? AND day >= ? ORDER BY started", (habit_id, since.isoformat()))
        return [Record(r["habit_id"], date.fromisoformat(r["day"]), r["type"], _in(r["started"]), r["minutes"], r["reason"])
                for r in rows]

    def count_done(self, habit_id: int, day: date | None = None) -> int:
        sql, args = "SELECT COUNT(*) FROM records WHERE habit_id = ? AND type = 'done'", [habit_id]
        if day:
            sql, args = sql + " AND day = ?", args + [day.isoformat()]
        return self._db.execute(sql, args).fetchone()[0]

    # Settings

    def get(self, key: str, default=None):
        r = self._db.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        return default if r is None else json.loads(r["value"])

    def set(self, key: str, value) -> None:
        self._db.execute("INSERT OR REPLACE INTO settings VALUES (?,?)", (key, json.dumps(value)))
