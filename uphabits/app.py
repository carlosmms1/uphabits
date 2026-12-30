from gi.repository import Adw, Gio, GLib, Gtk

from . import APP_ID
from .overlay import Overlay


def main(argv):  # replaced in task 6
    app = Adw.Application(application_id=APP_ID, flags=Gio.ApplicationFlags.NON_UNIQUE)

    def go(app):
        app.hold()
        app.o = Overlay(app, lambda: None)
        def build(main):
            b = Gtk.Box(orientation=1, valign=3, halign=3, spacing=20)
            b.append(Gtk.Label(label="Hora do bloco" if main else "secundário"))
            b.append(Gtk.Image(icon_name="alarm-symbolic", pixel_size=64))
            b.append(Gtk.Button(label="Começar"))
            return b
        GLib.timeout_add_seconds(3, lambda: app.o.show("x", build))
    app.connect("activate", go)
    return app.run([])
