"""monitors.py N - turn on only the first N monitors of the isolated shell."""
import sys

from gi.repository import Gio, GLib

NAME, PATH = "org.gnome.Mutter.DisplayConfig", "/org/gnome/Mutter/DisplayConfig"
bus = Gio.bus_get_sync(Gio.BusType.SESSION)
serial, monitors, _logical, _props = bus.call_sync(NAME, PATH, NAME, "GetCurrentState", None, None, 0, -1).unpack()
layout, x = [], 0
for i, (spec, modes, _p) in enumerate(monitors[: int(sys.argv[1])]):
    layout.append((x, 0, 1.0, 0, i == 0, [(spec[0], modes[0][0], {})]))
    x += modes[0][1]
bus.call_sync(NAME, PATH, NAME, "ApplyMonitorsConfig",
              GLib.Variant("(uua(iiduba(ssa{sv}))a{sv})", (serial, 1, layout, {})), None, 0, -1)
