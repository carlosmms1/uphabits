from datetime import timedelta

from tests.helpers import EngineCase, at, goal, interval
from uphabits.engine import Ask, BlockDone, BreakDue, BreakRunning, Due


class Interval(EngineCase):
    habits = [interval()]

    @property
    def id(self):
        return self.ids[0]

    def types(self):
        return [r.type for r in self.store.records(self.id, at(0).date())]

    def test_calls_after_fifty_minutes_of_use(self):
        self.jump(at(9))
        self.run_to(at(9, 49, second=50))
        self.assertNoScreen()
        self.run_to(at(9, 50))
        self.assertScreen(BreakDue, used_minutes=50, snoozes_left=2)

    def test_walking_away_for_the_length_of_a_break_starts_over(self):
        def idle():
            self.jump(at(9, 45), idle=300)

        def lock():
            self.run_to(at(9, 45), locked=True)

        def suspend():
            self.jump(at(9, 45))

        for away in (idle, lock, suspend):
            with self.subTest(away.__name__):
                self.setUp()
                self.jump(at(9))
                self.run_to(at(9, 40))
                away()
                self.run_to(at(10, 34))
                self.assertNoScreen()
                self.run_to(at(10, 35, second=10))  # one tick of slack
                self.assertScreen(BreakDue)

    def test_a_few_quiet_minutes_still_count_as_sitting(self):
        self.jump(at(9))
        self.run_to(at(9, 40))
        self.run_to(at(9, 44), idle=239)
        self.run_to(at(9, 50))
        self.assertScreen(BreakDue)

    def test_long_breaks_do_not_count_absence_as_use(self):
        h = self.store.habits()[0]
        h.minutes = 20
        self.store.save_habit(h)
        self.engine.reload(at(8))
        self.jump(at(9))
        self.run_to(at(9, 40))
        self.run_to(at(9, 50), idle=600)
        self.assertNoScreen()
        self.run_to(at(10))
        self.assertScreen(BreakDue)

    def test_leaving_by_yourself_dismisses_the_call(self):
        self.jump(at(9))
        self.run_to(at(9, 50))
        self.jump(at(9, 55), idle=300)
        self.assertNoScreen()

    def test_only_inside_the_window(self):
        self.jump(at(21, 30))
        self.run_to(at(22, 30))
        self.assertNoScreen()

    def test_snoozes(self):
        self.jump(at(9))
        self.run_to(at(9, 50))
        self.engine.snooze_break(self.id, self.now)
        self.assertNoScreen()
        self.run_to(at(9, 55))
        self.assertScreen(BreakDue, snoozes_left=1)
        self.engine.snooze_break(self.id, self.now)
        self.run_to(at(10))
        self.assertScreen(BreakDue, snoozes_left=0)
        self.engine.snooze_break(self.id, self.now)
        self.assertScreen(BreakDue, snoozes_left=0)

    def test_taking_the_break(self):
        self.jump(at(9))
        self.run_to(at(9, 50))
        self.engine.start_break(self.id, self.now)
        self.assertScreen(BreakRunning, until=at(9, 55))
        self.run_to(at(9, 54, second=50))
        self.assertScreen(BreakRunning)
        self.run_to(at(9, 55))
        self.assertNoScreen()
        self.assertEqual(self.types(), ["break"])
        self.run_to(at(10, 45))
        self.assertScreen(BreakDue)

    def test_ending_the_break_early_is_not_recorded(self):
        self.jump(at(9))
        self.run_to(at(9, 50))
        self.engine.start_break(self.id, self.now)
        self.engine.end_break(self.now)
        self.assertNoScreen()
        self.assertEqual(self.types(), [])

    def test_skipping_starts_over(self):
        self.jump(at(9))
        self.run_to(at(9, 50))
        self.engine.skip_break(self.id, "Reunião", self.now)
        self.assertEqual(self.types(), ["break_skip"])
        self.run_to(at(10, 39))
        self.assertNoScreen()
        self.run_to(at(10, 40))
        self.assertScreen(BreakDue)


class Together(EngineCase):
    habits = [goal(), interval()]

    def start_block(self):
        self.jump(at(9))
        self.engine.start(self.ids[0], at(9))

    def test_break_waits_for_the_block_and_comes_before_the_question(self):
        self.start_block()
        self.run_to(at(9, 59))
        self.assertNoScreen()
        self.run_to(at(10))
        self.assertScreen(BlockDone, met=False, number=1)
        self.engine.acknowledge(self.now)
        self.assertScreen(BreakDue)
        self.engine.start_break(self.ids[1], self.now)
        self.run_to(at(10, 5))
        self.assertScreen(Ask, number=2)

    def test_a_screen_being_read_is_not_replaced(self):
        self.jump(at(9))
        self.assertScreen(Ask)
        self.run_to(at(10))
        self.assertScreen(Ask)
        self.engine.schedule(self.ids[0], at(12), self.now)
        self.assertScreen(BreakDue)

    def test_locked_session_waits(self):
        self.jump(at(9))
        self.run_to(at(9, 1), locked=True)
        self.assertNoScreen()
        self.run_to(at(9, 2))
        self.assertScreen(Ask)

    def test_pause_hides_everything_but_still_records(self):
        self.start_block()
        self.engine.pause(at(11), self.now)
        self.run_to(at(10, 30))
        self.assertNoScreen()
        self.assertEqual(self.store.count_done(self.ids[0]), 1)
        self.restart()
        self.jump(at(10, 40))
        self.assertNoScreen()
        self.run_to(at(11))
        self.assertIsNotNone(self.engine.screen)
        self.assertIsNone(self.engine.paused_until)

    def test_pause_can_be_lifted_early(self):
        self.jump(at(9))
        self.engine.pause(at(11), self.now)
        self.assertNoScreen()
        self.engine.pause(None, self.now)
        self.assertScreen(Ask)

    def test_removed_or_disabled_habits_never_come_back(self):
        def due():
            self.engine.schedule(self.ids[0], at(9, 5), self.now)
            self.run_to(at(9, 5))
            self.assertScreen(Due)
            return 0

        def warned():
            self.engine.schedule(self.ids[0], at(9, 30), self.now)
            return 0

        def block():
            self.engine.start(self.ids[0], self.now)
            return 0

        def resting():
            self.engine.schedule(self.ids[0], at(12), self.now)
            self.run_to(at(9, 50))
            self.engine.start_break(self.ids[1], self.now)
            self.assertScreen(BreakRunning)
            return 1

        for situation in (due, warned, block, resting):
            for how in ("delete", "disable"):
                with self.subTest(situation.__name__, how=how):
                    self.setUp()
                    self.jump(at(9))
                    which = situation()
                    if how == "delete":
                        self.store.delete_habit(self.ids[which])
                    else:
                        h = self.store.habits()[which]
                        h.enabled = False
                        self.store.save_habit(h)
                    self.engine.reload(self.now)
                    self.notices.clear()
                    self.assertNoScreen()
                    self.assertIsNone(self.engine.block)
                    for _ in range(30):
                        self.jump(self.now + timedelta(minutes=1), idle=0)
                        screen = self.engine.screen
                        self.assertTrue(screen is None or screen.habit.id != self.ids[which])
                    self.assertEqual(self.notices, [])
