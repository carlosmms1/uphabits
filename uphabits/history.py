from datetime import date, timedelta

from .model import Habit


def streak(habit: Habit, done: dict[date, int], today: date) -> int:
    """Days in a row that met the goal. Today only counts once it is met."""
    if not done:
        return 0
    first, day, total = min(done), today, 0
    while day >= first:
        if done.get(day, 0) >= habit.blocks:
            total += 1
        elif day != today and day.weekday() in habit.weekdays:
            break
        day -= timedelta(days=1)
    return total


def weeks(today: date, n: int) -> list[list[date]]:
    """The last n weeks, Monday to Sunday, ending in the current one."""
    monday = today - timedelta(days=today.weekday() + 7 * (n - 1))
    return [[monday + timedelta(days=7 * w + d) for d in range(7)] for w in range(n)]
