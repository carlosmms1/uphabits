import unittest
from datetime import date, time

from tests.helpers import at, goal
from uphabits import text
from uphabits.engine import Ask


class Countdown(unittest.TestCase):
    def test_counts_down_and_then_goes_away(self):
        exam = date(2027, 4, 11)
        for today, expected in (
            (date(2026, 12, 30), "faltam 102 dias"), (date(2027, 4, 10), "falta 1 dia"),
            (exam, "é hoje"), (date(2027, 4, 12), None)):
            self.assertEqual(text.countdown(exam, today), expected)
        self.assertIsNone(text.countdown(None, exam))


class LatestLine(unittest.TestCase):
    def line(self, number, latest, fits):
        return text.latest_line(Ask(goal(), number, latest, fits, False))

    def test_every_case(self):
        self.assertEqual(self.line(1, at(19), 13), "Para fechar os 3 até as 22h, comece até as 19h")
        self.assertEqual(self.line(3, at(21), 5), "Para fechar a meta até as 22h, comece até as 21h")
        self.assertEqual(self.line(1, None, 2), "Até as 22h ainda cabem 2 blocos de 1h")
        self.assertEqual(self.line(1, None, 1), "Até as 22h ainda cabe 1 bloco de 1h")
        self.assertEqual(self.line(1, None, 0), "Já não cabe um bloco inteiro até as 22h, mas você pode começar mesmo assim")


class Parsing(unittest.TestCase):
    def test_times_people_type(self):
        for typed, expected in (("14", time(14)), ("14h", time(14)), ("14h30", time(14, 30)), (" 14:30 ", time(14, 30)),
                                ("1430", time(14, 30)), ("9", time(9)), ("9h05", time(9, 5)), ("930", time(9, 30)), ("0h", time(0))):
            self.assertEqual(text.parse_time(typed), expected, typed)

    def test_times_that_do_not_exist(self):
        for typed in ("25:00", "14:60", "abc", "", "14h3000", "-1", "14:5:0"):
            self.assertIsNone(text.parse_time(typed), typed)

    def test_dates(self):
        self.assertEqual(text.parse_date("11/04/2027"), date(2027, 4, 11))
        self.assertEqual(text.parse_date("1/4/27"), date(2027, 4, 1))
        for typed in ("31/02/2027", "abril", "11/04", ""):
            self.assertIsNone(text.parse_date(typed), typed)


class Durations(unittest.TestCase):
    def test_reads_naturally(self):
        self.assertEqual([text.duration(m) for m in (5, 50, 60, 90, 125)], ["5 min", "50 min", "1h", "1h30", "2h05"])
