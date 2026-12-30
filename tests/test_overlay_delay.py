import unittest

from uphabits.backoff import next_delay


class NextDelay(unittest.TestCase):
    def test_grows_then_stays_at_thirty_seconds(self):
        self.assertEqual([next_delay(i) for i in range(6)], [1.5, 2, 5, 15, 30, 30])
