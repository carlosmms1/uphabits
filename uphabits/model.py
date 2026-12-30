"""Plain data. Datetimes are always timezone-aware."""

from dataclasses import dataclass
from datetime import date, datetime, time
from enum import StrEnum


class Kind(StrEnum):
    GOAL = "goal"
    INTERVAL = "interval"


@dataclass
class Habit:
    kind: Kind
    name: str
    id: int | None = None
    blocks: int = 3  # goal: blocks per day
    minutes: int = 60  # length of a block or of a break
    every: int = 50  # interval: minutes of use between breaks
    start: time = time(8)
    end: time = time(22)
    weekdays: frozenset[int] = frozenset(range(7))  # Monday is 0
    target: date | None = None
    warnings: bool = True
    enabled: bool = True

    def problem(self) -> str | None:
        if not self.name.strip():
            return "Dê um nome ao hábito."
        if self.end <= self.start:
            return "O fim do dia precisa ser depois do início."
        if not self.weekdays:
            return "Escolha pelo menos um dia da semana."
        return None


@dataclass
class Day:
    """What was decided about a goal on one day."""

    habit_id: int
    day: date
    scheduled: datetime | None = None
    snoozes: int = 0
    skipped: str | None = None
    warned: int | None = None  # last warning sent: 10 or 5


@dataclass
class Block:
    """The block in progress."""

    habit_id: int
    started: datetime
    ends: datetime
    seen: datetime  # last moment the app was running during the block


@dataclass
class Record:
    habit_id: int
    day: date
    type: str  # done, partial, skip, break, break_skip
    started: datetime
    minutes: int = 0
    reason: str | None = None
