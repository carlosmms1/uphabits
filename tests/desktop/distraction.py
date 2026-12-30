"""A fullscreen app that wants your attention, to be covered by the overlay."""
import sys

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk


def activate(app):
    window = Gtk.ApplicationWindow(application=app, title="DISTRACTION")
    entry = Gtk.Entry(text="DISTRACTION ")
    entry.connect("changed", lambda e: open(sys.argv[1], "w").write(e.get_text()))
    window.set_child(entry)
    window.fullscreen()
    window.present()
    entry.grab_focus_without_selecting()
    entry.set_position(-1)


app = Gtk.Application(application_id="uphabits.Distraction")
app.connect("activate", activate)
app.run([])
