"""seed.py DB SCENARIO - puts the app in a given situation, relative to now."""
import sys
from datetime import datetime, time, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[2]))
from uphabits.model import Block, Day, Habit, Kind, Record  # noqa: E402
from uphabits.store import Store  # noqa: E402

store, scenario = Store(Path(sys.argv[1])), sys.argv[2]
now = datetime.now().astimezone()
today = now.date()
all_day = {"start": time(0), "end": time(23, 59)}
name = "Livro & <b>Caderno</b> " + "muito longo " * 12 if scenario == "nasty" else "Concurso"
target = today + timedelta(days=102)
goal = store.save_habit(Habit(Kind.GOAL, name, target=target, minutes=5 if scenario == "ask" else 60, **all_day))
if scenario in ("due", "nasty"):
    store.save_day(Day(goal.id, today, scheduled=now + timedelta(seconds=6), warned=5))
elif scenario == "warn":
    store.save_day(Day(goal.id, today, scheduled=now + timedelta(minutes=10, seconds=6)))
elif scenario == "ending":
    start = now - timedelta(minutes=60) + timedelta(seconds=6)
    store.save_block(Block(goal.id, start, start + timedelta(hours=1), now + timedelta(seconds=5)))
elif scenario == "recover":
    store.save_block(Block(goal.id, now - timedelta(hours=3), now - timedelta(hours=2), now - timedelta(hours=2, minutes=40)))
elif scenario == "break":
    store.save_day(Day(goal.id, today, skipped="Outro"))
    store.save_habit(Habit(Kind.INTERVAL, "Levantar da cadeira", minutes=5, every=0, **all_day))
elif scenario == "history":
    store.save_habit(Habit(Kind.INTERVAL, "Levantar da cadeira", minutes=5, every=50, **all_day))
    store.save_day(Day(goal.id, today, scheduled=now + timedelta(hours=1)))
    for back in range(100):
        for _ in range((3, 3, 2, 3, 0, 3, 3, 1)[back % 8] if back > 3 else 3 if back else 1):
            store.add(Record(goal.id, today - timedelta(days=back), "done", now - timedelta(days=back), 60))
store.close()
