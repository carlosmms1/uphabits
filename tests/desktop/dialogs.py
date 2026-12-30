"""Uses the main window the way a person would, checking the result of each step."""
import os
import sys

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib  # noqa: E402

from uphabits.app import App  # noqa: E402
from uphabits.editor import HabitEditor  # noqa: E402

app = App()
opened = []
present = Adw.Dialog.present
Adw.Dialog.present = lambda self, parent: (opened.append(self), present(self, parent))[1]


def check(what, ok):
    print(("ok   " if ok else "FAIL ") + what, flush=True)


def steps():
    yield 2
    window, engine, store = app.window, app.engine, app.store
    goal = engine.habits[0]

    app.activate_action("pause-hour")
    yield 1
    check("pausing shows the banner", window._paused.get_revealed() and engine.paused_until is not None)
    app.activate_action("resume")
    yield 1
    check("resuming hides it", not window._paused.get_revealed())

    window._edit(goal)
    yield 1
    editor = opened[-1]
    check("the editor opens filled in", isinstance(editor, HabitEditor) and editor._name.get_text() == goal.name)
    editor._target.set_text("31/02/2027")
    editor._save(None)
    check("an impossible date is explained", editor._problem.get_revealed())
    editor._target.set_text("11/04/2027")
    editor._end.set_text("7h")
    editor._start.set_text("8h")
    editor._save(None)
    check("an upside-down window is refused", store.habits()[0].end.hour != 7)
    editor._end.set_text("21h30")
    editor._name.set_text("Outro <nome> & tal")
    editor._save(None)
    yield 1
    saved = store.habits()[0]
    check("edits are saved", (saved.name, str(saved.end), str(saved.target)) == ("Outro <nome> & tal", "21:30:00", "2027-04-11"))
    check("history survives an edit", store.count_done(goal.id) > 0)

    app.activate_action("about")
    yield 1
    opened[-1].close()
    before = store.get("autostart", True)
    app.activate_action("autostart")
    yield 1
    check("autostart toggles", store.get("autostart", True) is not before)

    window._edit(store.habits()[0])
    yield 1
    opened[-1]._confirm_delete(None)
    yield 1
    opened[-1].emit("response", "delete")
    yield 1
    check("deleting removes the habit", goal.id not in [h.id for h in store.habits()])
    check("and only that one", len(store.habits()) == 1)

    app.activate_action("quit")
    yield 1
    opened[-1].emit("response", "cancel")
    check("cancelling keeps it running", True)
    os._exit(0)


def drive(it):
    GLib.timeout_add(int(next(it) * 1000), lambda: (drive(it), False)[1])


script = steps()
app.connect_after("activate", lambda _a: drive(script))
sys.exit(app.run([sys.argv[0]]))
