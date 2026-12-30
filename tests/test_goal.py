from datetime import time, timedelta

from tests.helpers import EngineCase, at, goal
from uphabits.engine import Ask, BlockDone, Due, Recover


class Goal(EngineCase):
    habits = [goal()]

    @property
    def id(self):
        return self.ids[0]

    def records(self):
        return [(r.type, r.minutes, r.day.day) for r in self.store.records(self.id, at(0, day=1).date())]

    def do_block(self, moment):
        self.jump(moment)
        self.engine.start(self.id, moment)
        self.run_to(moment + timedelta(hours=1))


class Asking(Goal):
    def test_asks_when_nothing_is_planned(self):
        self.jump(at(9))
        self.assertScreen(Ask, number=1, latest=at(19), fits=13, finished=False)

    def test_does_not_ask_outside_the_window_or_when_away(self):
        for moment, activity in ((at(7, 59), {}), (at(22), {}), (at(9), {"idle": 60}), (at(9), {"locked": True})):
            with self.subTest(moment=moment, **activity):
                self.engine._asking.clear()
                self.assertIsNone(self.jump(moment, **activity))

    def test_does_not_ask_on_other_weekdays(self):
        h = self.store.habits()[0]
        h.weekdays = frozenset({1})
        self.store.save_habit(h)
        self.engine.reload(at(8))
        self.assertIsNone(self.jump(at(9, day=4)))
        self.assertIsInstance(self.jump(at(9, day=5)), Ask)

    def test_question_stays_after_you_walk_away(self):
        self.jump(at(9))
        self.run_to(at(9, 10), idle=300)
        self.assertScreen(Ask)

    def test_says_how_many_still_fit(self):
        self.jump(at(19, 30))
        self.assertScreen(Ask, latest=None, fits=2)
        self.jump(at(21, 30))
        self.assertScreen(Ask, latest=None, fits=0)

    def test_skipping_silences_only_today(self):
        self.jump(at(9))
        self.engine.skip_day(self.id, "Reunião", at(9))
        self.assertNoScreen()
        self.run_to(at(22), step=60)
        self.assertNoScreen()
        self.assertEqual(self.store.records(self.id, at(0).date())[0].reason, "Reunião")
        self.jump(at(9, day=5))
        self.assertScreen(Ask, number=1)


class Scheduling(Goal):
    def plan(self, moment, now=None):
        now = now or at(9)
        self.jump(now)
        return self.engine.schedule(self.id, moment, now)

    def test_warns_at_ten_and_five_then_calls(self):
        self.assertIsNone(self.plan(at(10)))
        self.assertNoScreen()
        self.run_to(at(9, 59, second=50))
        self.assertNoScreen()
        self.assertEqual([(t, n.minutes, n.number) for t, n in self.notices], [(at(9, 50), 10, 1), (at(9, 55), 5, 1)])
        self.run_to(at(10))
        self.assertScreen(Due, number=1, snoozes_left=2)

    def test_short_notice_skips_warnings_that_no_longer_make_sense(self):
        self.plan(at(9, 8))
        self.run_to(at(9, 8))
        self.assertEqual([n.minutes for _, n in self.notices], [5])
        self.notices.clear()
        self.engine.reschedule(self.id, at(9, 8))
        self.engine.schedule(self.id, at(9, 12), at(9, 8))
        self.run_to(at(9, 12))
        self.assertEqual(self.notices, [])

    def test_warnings_can_be_turned_off(self):
        h = self.store.habits()[0]
        h.warnings = False
        self.store.save_habit(h)
        self.engine.reload(at(8))
        self.plan(at(10))
        self.run_to(at(10))
        self.assertEqual(self.notices, [])

    def test_two_snoozes_and_no_more(self):
        self.plan(at(10))
        self.run_to(at(10))
        self.notices.clear()
        self.engine.snooze(self.id, at(10))
        self.assertNoScreen()
        self.run_to(at(10, 5))
        self.assertScreen(Due, snoozes_left=1)
        self.engine.snooze(self.id, at(10, 5))
        self.run_to(at(10, 10))
        self.assertScreen(Due, snoozes_left=0)
        self.engine.snooze(self.id, at(10, 10))
        self.assertScreen(Due, snoozes_left=0)
        self.assertEqual(self.notices, [])
        self.engine.reschedule(self.id, at(10, 10))
        self.assertScreen(Ask)
        self.engine.schedule(self.id, at(11), at(10, 10))
        self.run_to(at(11))
        self.assertScreen(Due, snoozes_left=2)

    def test_refuses_times_that_cannot_work(self):
        self.assertTrue(self.plan(at(9)))
        self.assertTrue(self.plan(at(8, 30)))
        self.assertTrue(self.plan(at(22)))
        self.assertTrue(self.plan(at(10, day=5)))
        self.assertScreen(Ask)
        self.assertIsNone(self.plan(at(21, 59)))

    def test_plan_survives_a_restart(self):
        self.plan(at(10))
        self.restart()
        self.jump(at(9, 30))
        self.assertNoScreen()
        self.jump(at(10))
        self.assertScreen(Due)

    def test_late_return_still_calls_inside_the_window(self):
        self.plan(at(15))
        self.jump(at(17))
        self.assertScreen(Due)

    def test_late_return_outside_the_window_drops_it(self):
        self.plan(at(15))
        self.jump(at(23))
        self.assertNoScreen()
        self.assertIsNone(self.store.day(self.id, at(9).date()).scheduled)

    def test_snooze_past_the_window_still_calls(self):
        self.plan(at(21, 58))
        self.run_to(at(21, 58))
        self.engine.snooze(self.id, at(21, 58))
        self.run_to(at(22, 3))
        self.assertScreen(Due)

    def test_yesterday_stays_in_yesterday(self):
        self.do_block(at(9))
        self.engine.schedule(self.id, at(21, 58), at(10))
        self.run_to(at(21, 59), step=60)
        self.engine.snooze(self.id, at(21, 59))
        self.jump(at(8, day=5))
        self.assertScreen(Ask, number=1)


class Blocks(Goal):
    def test_quiet_during_the_block_then_records_and_asks(self):
        self.jump(at(10))
        self.engine.start(self.id, at(10))
        self.assertNoScreen()
        self.run_to(at(10, 59, second=50))
        self.assertNoScreen()
        self.assertEqual(self.records(), [])
        self.run_to(at(11), idle=3600)
        self.assertEqual(self.records(), [("done", 60, 4)])
        self.assertScreen(Ask, finished=True, number=2)

    def test_goal_met(self):
        self.do_block(at(9))
        self.do_block(at(11))
        self.do_block(at(13))
        self.assertScreen(BlockDone, number=3, met=True)
        self.engine.acknowledge(at(14))
        self.run_to(at(22), step=60)
        self.assertNoScreen()

    def test_starting_twice_keeps_the_first(self):
        self.jump(at(10))
        self.engine.start(self.id, at(10))
        self.engine.start(self.id, at(10, second=1))
        self.run_to(at(11))
        self.assertEqual(self.records(), [("done", 60, 4)])

    def test_starting_early_cancels_the_plan(self):
        self.jump(at(9))
        self.engine.schedule(self.id, at(10), at(9))
        self.run_to(at(9, 52))
        self.engine.start(self.id, at(9, 52))
        self.notices.clear()
        self.run_to(at(10, 30))
        self.assertNoScreen()
        self.assertEqual(self.notices, [])

    def test_interrupting_keeps_the_minutes_but_not_the_block(self):
        self.jump(at(10))
        self.engine.start(self.id, at(10))
        self.run_to(at(10, 20))
        self.engine.interrupt(at(10, 20))
        self.assertEqual(self.records(), [("partial", 20, 4)])
        self.assertScreen(Ask, number=1, finished=False)

    def test_suspended_past_the_end_asks_what_happened(self):
        for done, expected in ((True, ("done", 60, 4)), (False, ("partial", 30, 4))):
            with self.subTest(done=done):
                self.setUp()
                self.jump(at(9))
                self.engine.start(self.id, at(9))
                self.run_to(at(9, 30))
                self.jump(at(12))
                self.assertScreen(Recover, started=at(9), ends=at(10))
                self.run_to(at(12, 5))
                self.assertScreen(Recover)
                self.engine.recover(done, at(12, 5))
                self.assertEqual(self.records(), [expected])
                self.assertScreen(Ask)

    def test_powered_off_past_the_end_asks_what_happened(self):
        self.jump(at(9))
        self.engine.start(self.id, at(9))
        self.run_to(at(9, 30))
        self.restart()
        self.jump(at(12))
        self.assertScreen(Recover)

    def test_short_suspend_does_not_stop_the_block(self):
        self.jump(at(9))
        self.engine.start(self.id, at(9))
        self.run_to(at(9, 30))
        self.jump(at(9, 50))
        self.assertNoScreen()
        self.run_to(at(10))
        self.assertEqual(self.records(), [("done", 60, 4)])

    def test_block_ending_after_the_window_counts_for_its_day(self):
        self.do_block(at(21, 30))
        self.assertScreen(BlockDone, number=1, met=False)
        self.engine.acknowledge(at(22, 30))
        self.assertNoScreen()

    def test_block_crossing_midnight_counts_for_the_day_it_started(self):
        h = self.store.habits()[0]
        h.end = time(23, 59)
        self.store.save_habit(h)
        self.engine.reload(at(8))
        self.do_block(at(23, 30))
        self.assertEqual(self.records(), [("done", 60, 4)])
        self.assertScreen(BlockDone)


class TwoGoals(EngineCase):
    habits = [goal(), goal(name="Inglês", minutes=30)]

    def test_plans_cannot_overlap(self):
        a, b = self.ids
        self.jump(at(9))
        self.assertIsNone(self.engine.schedule(a, at(10), at(9)))
        for bad in (at(9, 31), at(10), at(10, 59)):
            self.assertIn("Estudar", self.engine.schedule(b, bad, at(9)))
        self.assertIsNone(self.engine.schedule(b, at(11), at(9)))

    def test_one_question_at_a_time(self):
        self.jump(at(9))
        self.assertEqual(self.engine.screen.habit.id, self.ids[0])
        self.engine.schedule(self.ids[0], at(12), at(9))
        self.assertScreen(Ask)
        self.assertEqual(self.engine.screen.habit.id, self.ids[1])
