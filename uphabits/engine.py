"""The rules: which screen should be up right now, and which warnings to send.

Nothing here knows about GTK or GNOME. The app calls tick() every second with
the time and what the person is doing, shows whatever `screen` says, and calls
one of the action methods when they answer.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from math import ceil

from .model import Block, Day, Habit, Kind, Record
from .store import Store

SNOOZE = timedelta(minutes=5)
MAX_SNOOZES = 2
PRESENT_IDLE = 60  # seconds without input until we stop opening questions
STILL_HERE = 300  # seconds without input that still count as sitting
GAP = 60  # seconds between ticks that mean the computer was asleep
LATE = timedelta(minutes=10)
SEEN_EVERY = timedelta(seconds=30)


@dataclass(frozen=True)
class Screen:
    habit: Habit

    @property
    def key(self) -> tuple:
        """Changes only when the screen has to be drawn again."""
        return (type(self).__name__, self.habit.id)


@dataclass(frozen=True)
class Recover(Screen):
    started: datetime
    ends: datetime


@dataclass(frozen=True)
class BlockDone(Screen):
    number: int
    met: bool


@dataclass(frozen=True)
class BreakRunning(Screen):
    until: datetime


@dataclass(frozen=True)
class BreakDue(Screen):
    used_minutes: int
    snoozes_left: int


@dataclass(frozen=True)
class Due(Screen):
    number: int
    snoozes_left: int


@dataclass(frozen=True)
class Ask(Screen):
    number: int
    latest: datetime | None  # last start that still fits every block, if any
    fits: int
    finished: bool  # a block has just ended

    @property
    def key(self) -> tuple:
        return (*super().key, self.number, self.latest, None if self.latest else self.fits)


@dataclass(frozen=True)
class Notice:
    habit: Habit
    minutes: int
    number: int


@dataclass
class _Use:
    seconds: float = 0
    extra: float = 0
    snoozes: int = 0


@dataclass
class _Finished:
    habit_id: int
    number: int
    met: bool
    alone: bool | None = None  # own screen, or merged into the next question


class Engine:
    def __init__(self, store: Store):
        self._store = store
        self._habits: dict[int, Habit] = {h.id: h for h in store.habits()}
        self._block = store.block()
        self._saved_seen = self._block.seen if self._block else None
        self._last: datetime | None = None
        self._idle = 0.0
        self._locked = False
        self._locked_since: datetime | None = None
        self._asking: set[int] = set()
        self._finished: _Finished | None = None
        self._use: dict[int, _Use] = {}
        self._resting: tuple[int, datetime, datetime] | None = None
        paused = store.get("paused_until")
        self.paused_until = datetime.fromisoformat(paused).astimezone() if paused else None
        self.screen: Screen | None = None

    # What the windows need to know

    @property
    def habits(self) -> list[Habit]:
        return list(self._habits.values())

    @property
    def block(self) -> Block | None:
        return self._block

    def used_minutes(self, habit_id: int) -> int:
        return int(self._used(habit_id).seconds // 60)

    # Time passing

    def tick(self, now: datetime, idle: float = 0.0, locked: bool = False) -> list[Notice]:
        gap = (now - self._last).total_seconds() if self._last else 0.0
        if locked and not self._locked_since:
            self._locked_since = self._last or now
        locked_for = (now - self._locked_since).total_seconds() if self._locked_since else 0.0
        if not locked:
            self._locked_since = None
        self._last, self._idle, self._locked = now, idle, locked
        if self.paused_until and now >= self.paused_until:
            self._set_pause(None)
        self._advance_block(now)
        self._advance_intervals(now, max(gap, 0.0), locked_for)
        self._drop_stale_plans(now)
        notices = self._warnings(now)
        self._refresh(now)
        return notices

    def _advance_block(self, now: datetime) -> None:
        b = self._block
        if b is None:
            return
        if now < b.ends:
            b.seen = now
            if now - self._saved_seen >= SEEN_EVERY:
                self._store.save_block(b)
                self._saved_seen = now
        elif not self._needs_recovery(now):
            self._close_block("done", self._length(b.started, b.ends), now)

    def _needs_recovery(self, now: datetime) -> bool:
        """The block ended while the computer was off or asleep."""
        b = self._block
        gap = timedelta(seconds=GAP)
        return b is not None and now >= b.ends and now - b.seen > gap and b.ends - b.seen > gap

    def _advance_intervals(self, now: datetime, gap: float, locked_for: float) -> None:
        if self._resting and now >= self._resting[2]:
            habit_id, started, until = self._resting
            self._store.add(Record(habit_id, started.date(), "break", started, self._length(started, until)))
            self.end_break(now)
        away = max(self._idle, locked_for, gap if gap > GAP else 0.0)
        for h in self._enabled(Kind.INTERVAL):
            if away >= h.minutes * 60:
                self._use[h.id] = _Use()
            elif not self._locked and gap <= GAP and self._idle < STILL_HERE:
                self._used(h.id).seconds += gap

    def _drop_stale_plans(self, now: datetime) -> None:
        for h in self._enabled(Kind.GOAL):
            d = self._day(h, now)
            if d.scheduled and now > d.scheduled + LATE and now >= self._window(h, now)[1]:
                d.scheduled = None
                self._store.save_day(d)

    def _warnings(self, now: datetime) -> list[Notice]:
        if self._block or self.paused_until:
            return []
        notices = []
        for h in self._enabled(Kind.GOAL):
            d = self._day(h, now)
            if not h.warnings or not d.scheduled or d.scheduled <= now:
                continue
            lead = (d.scheduled - now).total_seconds() / 60
            mark = 5 if lead <= 5 else 10 if lead <= 10 else None
            if mark and (d.warned is None or mark < d.warned):
                d.warned = mark
                self._store.save_day(d)
                notices.append(Notice(h, ceil(lead), self._done(h, now) + 1))
        return notices

    # Which screen

    def _refresh(self, now: datetime) -> None:
        candidates = [] if self._locked or self.paused_until else self._candidates(now)
        # What is being read stays up; the rest waits in line.
        same = [c for c in candidates if self.screen
                and type(c) is type(self.screen) and c.habit.id == self.screen.habit.id]
        self.screen = (same or candidates or [None])[0]

    def _candidates(self, now: datetime) -> list[Screen]:
        if self._block:
            if not self._needs_recovery(now):
                return []
            return [Recover(self._habits[self._block.habit_id], self._block.started, self._block.ends)]

        found: list[Screen] = []
        breaks = [h for h in self._enabled(Kind.INTERVAL) if self._break_due(h, now)]

        if f := self._finished:
            h = self._habits[f.habit_id]
            if f.alone is None:
                f.alone = f.met or bool(breaks) or not self._can_ask(h, now)
                self._asking.add(h.id)
            if f.alone:
                found.append(BlockDone(h, f.number, f.met))
        if self._resting:
            found.append(BreakRunning(self._habits[self._resting[0]], self._resting[2]))
        for h in breaks:
            use = self._used(h.id)
            found.append(BreakDue(h, int(use.seconds // 60), MAX_SNOOZES - use.snoozes))

        goals = self._enabled(Kind.GOAL)
        due = [(d.scheduled, h, d) for h in goals if (d := self._day(h, now)).scheduled and d.scheduled <= now]
        for _, h, d in sorted(due, key=lambda item: item[0]):
            found.append(Due(h, self._done(h, now) + 1, MAX_SNOOZES - d.snoozes))

        for h in goals:
            if not self._can_ask(h, now):
                self._asking.discard(h.id)
            elif self._idle < PRESENT_IDLE or h.id in self._asking:
                self._asking.add(h.id)
                found.append(self._question(h, now))
        return found

    def _question(self, h: Habit, now: datetime) -> Ask:
        end = self._window(h, now)[1]
        length = timedelta(minutes=h.minutes)
        done = self._done(h, now)
        fits = (end - now) // length
        latest = end - (h.blocks - done) * length if fits >= h.blocks - done else None
        finished = self._finished is not None and self._finished.habit_id == h.id
        return Ask(h, done + 1, latest, fits, finished)

    def _can_ask(self, h: Habit, now: datetime) -> bool:
        d = self._day(h, now)
        return (h.enabled and self._open(h, now) and not d.skipped and not d.scheduled
                and self._done(h, now) < h.blocks)

    def _break_due(self, h: Habit, now: datetime) -> bool:
        use = self._used(h.id)
        return not self._resting and self._open(h, now) and use.seconds >= h.every * 60 + use.extra

    # Answers: goals

    def start(self, habit_id: int, now: datetime) -> None:
        h = self._habits.get(habit_id)
        if self._block or h is None or not h.enabled:
            return
        self._block = Block(h.id, now, now + timedelta(minutes=h.minutes), now)
        self._saved_seen = now
        self._store.save_block(self._block)
        self._plan(h, None, now)
        self._refresh(now)

    def schedule(self, habit_id: int, at: datetime, now: datetime) -> str | None:
        """Plan the next block. Returns what is wrong, or None when it is planned."""
        h = self._habits.get(habit_id)
        if h is None:
            return None
        start, end = self._window(h, now)
        if at <= now:
            return "Escolha um horário que ainda não passou."
        if not start <= at < end:
            return f"Escolha um horário entre {start:%H:%M} e {end:%H:%M}."
        for other in self._enabled(Kind.GOAL):
            taken = self._day(other, now).scheduled
            if (other.id != h.id and taken and at < taken + timedelta(minutes=other.minutes)
                    and taken < at + timedelta(minutes=h.minutes)):
                return f"Nesse horário já tem {other.name}, às {taken:%H:%M}."
        lead = at - now
        too_late = 5 if lead < timedelta(minutes=5) else 10 if lead < timedelta(minutes=10) else None
        self._plan(h, at, now, warned=too_late)
        self._refresh(now)
        return None

    def snooze(self, habit_id: int, now: datetime) -> None:
        h = self._habits.get(habit_id)
        if h is None:
            return
        d = self._day(h, now)
        if d.scheduled and d.scheduled <= now and d.snoozes < MAX_SNOOZES:
            self._plan(h, now + SNOOZE, now, snoozes=d.snoozes + 1, warned=5)
        self._refresh(now)

    def reschedule(self, habit_id: int, now: datetime) -> None:
        if h := self._habits.get(habit_id):
            self._plan(h, None, now)
            self._asking.add(h.id)
            self._refresh(now)

    def skip_day(self, habit_id: int, reason: str, now: datetime) -> None:
        h = self._habits.get(habit_id)
        if h is None or self._day(h, now).skipped:
            return
        self._plan(h, None, now, skipped=reason)
        self._store.add(Record(h.id, now.date(), "skip", now, 0, reason))
        self._refresh(now)

    def interrupt(self, now: datetime) -> None:
        if self._block:
            self._close_block("partial", self._length(self._block.started, now), now)
            self._refresh(now)

    def recover(self, done: bool, now: datetime) -> None:
        if not self._needs_recovery(now):
            return
        b = self._block
        self._close_block("done" if done else "partial", self._length(b.started, b.ends if done else b.seen), now)
        self._refresh(now)

    def acknowledge(self, now: datetime) -> None:
        self._finished = None
        self._refresh(now)

    # Answers: intervals

    def start_break(self, habit_id: int, now: datetime) -> None:
        h = self._habits.get(habit_id)
        if h and not self._resting:
            self._resting = (h.id, now, now + timedelta(minutes=h.minutes))
            self._refresh(now)

    def end_break(self, now: datetime) -> None:
        if self._resting:
            self._use[self._resting[0]] = _Use()
            self._resting = None
            self._refresh(now)

    def snooze_break(self, habit_id: int, now: datetime) -> None:
        h, use = self._habits.get(habit_id), self._used(habit_id)
        if h and use.snoozes < MAX_SNOOZES:
            use.extra = use.seconds - h.every * 60 + SNOOZE.total_seconds()
            use.snoozes += 1
        self._refresh(now)

    def skip_break(self, habit_id: int, reason: str, now: datetime) -> None:
        if habit_id in self._habits:
            self._store.add(Record(habit_id, now.date(), "break_skip", now, 0, reason))
            self._use[habit_id] = _Use()
            self._refresh(now)

    # Everything else

    def pause(self, until: datetime | None, now: datetime) -> None:
        self._set_pause(until)
        self._refresh(now)

    def reload(self, now: datetime) -> None:
        """Call after habits were added, edited or deleted."""
        self._habits = {h.id: h for h in self._store.habits()}
        gone = lambda habit_id: habit_id not in self._habits or not self._habits[habit_id].enabled  # noqa: E731
        if self._block and gone(self._block.habit_id):
            if self._block.habit_id in self._habits:
                self._close_block("partial", self._length(self._block.started, self._block.seen), now)
            self._block = None
            self._store.save_block(None)
        if self._finished and gone(self._finished.habit_id):
            self._finished = None
        if self._resting and gone(self._resting[0]):
            self._resting = None
        self._asking = {i for i in self._asking if not gone(i)}
        self._use = {i: use for i, use in self._use.items() if not gone(i)}
        for h in self._habits.values():
            if h.kind is Kind.GOAL and not h.enabled and self._day(h, now).scheduled:
                self._plan(h, None, now)
        self._refresh(now)

    # Helpers

    def _enabled(self, kind: Kind) -> list[Habit]:
        return [h for h in self._habits.values() if h.enabled and h.kind is kind]

    def _used(self, habit_id: int) -> _Use:
        return self._use.setdefault(habit_id, _Use())

    def _day(self, h: Habit, now: datetime) -> Day:
        return self._store.day(h.id, now.date())

    def _done(self, h: Habit, now: datetime) -> int:
        return self._store.count_done(h.id, now.date())

    @staticmethod
    def _length(start: datetime, end: datetime) -> int:
        return max(0, int((end - start).total_seconds() // 60))

    @staticmethod
    def _window(h: Habit, now: datetime) -> tuple[datetime, datetime]:
        return tuple(datetime.combine(now.date(), t).astimezone() for t in (h.start, h.end))

    def _open(self, h: Habit, now: datetime) -> bool:
        start, end = self._window(h, now)
        return now.weekday() in h.weekdays and start <= now < end

    def _plan(self, h: Habit, at: datetime | None, now: datetime, snoozes: int = 0,
              warned: int | None = None, skipped: str | None = None) -> None:
        """Replace today's decision. Any answer also closes the previous question."""
        self._store.save_day(Day(h.id, now.date(), at, snoozes, skipped, warned))
        self._asking.discard(h.id)
        if self._finished and self._finished.habit_id == h.id:
            self._finished = None

    def _close_block(self, kind: str, minutes: int, now: datetime) -> None:
        b, self._block = self._block, None
        day = b.started.date()
        self._store.finish_block(Record(b.habit_id, day, kind, b.started, minutes))
        h = self._habits.get(b.habit_id)
        if kind == "done" and h and h.enabled:
            number = self._store.count_done(h.id, day)
            self._finished = _Finished(h.id, number, number >= h.blocks)
        elif h:
            self._asking.add(h.id)

    def _set_pause(self, until: datetime | None) -> None:
        self.paused_until = until
        self._store.set("paused_until", until.isoformat() if until else None)
