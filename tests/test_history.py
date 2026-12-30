import unittest
from datetime import date, timedelta

from tests.helpers import goal
from uphabits.history import streak, weeks

MON = date(2027, 1, 4)


def done(*counts, start=MON):
    return {start + timedelta(days=i): n for i, n in enumerate(counts)}


class Streak(unittest.TestCase):
    def test_counts_days_that_met_the_goal(self):
        self.assertEqual(streak(goal(), done(3, 4, 3), MON + timedelta(days=2)), 3)

    def test_today_still_in_progress_does_not_break_it(self):
        self.assertEqual(streak(goal(), done(3, 3, 1), MON + timedelta(days=2)), 2)

    def test_a_missed_day_breaks_it(self):
        self.assertEqual(streak(goal(), done(3, 1, 3), MON + timedelta(days=2)), 1)

    def test_days_off_are_ignored(self):
        weekdays = goal(weekdays=frozenset(range(5)))
        friday = done(3, start=date(2027, 1, 8))
        self.assertEqual(streak(weekdays, friday | done(3, start=date(2027, 1, 11)), date(2027, 1, 11)), 2)

    def test_nothing_yet(self):
        self.assertEqual(streak(goal(), {}, MON), 0)


class Weeks(unittest.TestCase):
    def test_monday_to_sunday_ending_this_week(self):
        got = weeks(date(2027, 1, 6), 2)
        self.assertEqual([len(w) for w in got], [7, 7])
        self.assertEqual((got[0][0], got[1][0], got[1][6]), (date(2026, 12, 28), MON, date(2027, 1, 10)))
