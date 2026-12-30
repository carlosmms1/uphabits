"""What the desktop tells us, and the notifications we send it. All over D-Bus."""

from collections.abc import Callable

from gi.repository import Gio, GLib

from . import APP_ID, APP_NAME
from .integration import ICON

_TIMEOUT = 500


def _bus() -> Gio.DBusConnection:
    return Gio.bus_get_sync(Gio.BusType.SESSION)


class Activity:
    """Is the person at the computer?"""

    def __init__(self):
        self._bus = _bus()
        self._input_idle = 0.0
        self._inhibited = False
        self.locked = False
        self.available = True
        self._bus.signal_subscribe(
            "org.gnome.ScreenSaver", "org.gnome.ScreenSaver", "ActiveChanged", None, None,
            Gio.DBusSignalFlags.NONE, lambda *a: self._set_locked(a[5]))
        self._call("org.gnome.ScreenSaver", "/org/gnome/ScreenSaver", "org.gnome.ScreenSaver", "GetActive",
                   None, self._set_locked)
        self.poll()

    @property
    def idle(self) -> float:
        # A video player keeping the screen on means someone is watching.
        return 0.0 if self._inhibited or not self.available else self._input_idle

    def poll(self) -> None:
        self._call("org.gnome.Mutter.IdleMonitor", "/org/gnome/Mutter/IdleMonitor/Core",
                   "org.gnome.Mutter.IdleMonitor", "GetIdletime", None, self._set_idle, self._no_idle)
        self._call("org.gnome.SessionManager", "/org/gnome/SessionManager", "org.gnome.SessionManager",
                   "IsInhibited", GLib.Variant("(u)", (8,)), self._set_inhibited)

    def _call(self, name, path, interface, method, args, done, failed=None) -> None:
        def finish(bus, result):
            try:
                done(bus.call_finish(result))
            except GLib.Error:
                if failed:
                    failed()

        self._bus.call(name, path, interface, method, args, None, Gio.DBusCallFlags.NO_AUTO_START, _TIMEOUT, None, finish)

    def _set_idle(self, reply) -> None:
        self._input_idle, self.available = reply.unpack()[0] / 1000, True

    def _no_idle(self) -> None:
        self.available = False

    def _set_inhibited(self, reply) -> None:
        self._inhibited = reply.unpack()[0]

    def _set_locked(self, reply) -> None:
        self.locked = reply.unpack()[0]


class Notifier:
    """Urgent notifications: the only kind GNOME shows over a fullscreen app."""

    def __init__(self, on_start: Callable[[int], None]):
        self._bus = _bus()
        self._ids: dict[int, int] = {}
        self._on_start = on_start
        for signal, handler in (("ActionInvoked", self._invoked), ("NotificationClosed", self._closed)):
            self._bus.signal_subscribe("org.freedesktop.Notifications", "org.freedesktop.Notifications", signal,
                                       None, None, Gio.DBusSignalFlags.NONE, lambda *a, h=handler: h(*a[5].unpack()))

    @property
    def pending(self) -> list[int]:
        return list(self._ids)

    def send(self, habit_id: int, title: str, body: str) -> None:
        args = GLib.Variant("(susssasa{sv}i)", (
            APP_NAME, self._ids.get(habit_id, 0), str(ICON), title, GLib.markup_escape_text(body),
            ["start", "Já estou pronto, começar"],
            {"urgency": GLib.Variant("y", 2), "desktop-entry": GLib.Variant("s", APP_ID)}, 0))
        try:
            self._ids[habit_id] = self._method("Notify", args).unpack()[0]
        except GLib.Error as error:
            print(f"uphabits: aviso não enviado: {error.message}")

    def withdraw(self, habit_id: int) -> None:
        if (number := self._ids.pop(habit_id, None)) is not None:
            try:
                self._method("CloseNotification", GLib.Variant("(u)", (number,)))
            except GLib.Error:
                pass  # already gone

    def _method(self, name: str, args: GLib.Variant) -> GLib.Variant:
        return self._bus.call_sync("org.freedesktop.Notifications", "/org/freedesktop/Notifications",
                                   "org.freedesktop.Notifications", name, args, None,
                                   Gio.DBusCallFlags.NONE, _TIMEOUT)

    def _habit(self, number: int) -> int | None:
        return next((h for h, n in self._ids.items() if n == number), None)

    def _invoked(self, number: int, _action: str) -> None:
        if (habit_id := self._habit(number)) is not None:
            self._on_start(habit_id)

    def _closed(self, number: int, _reason: int) -> None:
        self._ids.pop(self._habit(number), None)


def primary_connector() -> str | None:
    try:
        state = _bus().call_sync(
            "org.gnome.Mutter.DisplayConfig", "/org/gnome/Mutter/DisplayConfig", "org.gnome.Mutter.DisplayConfig",
            "GetCurrentState", None, None, Gio.DBusCallFlags.NO_AUTO_START, _TIMEOUT).unpack()
    except GLib.Error:
        return None
    return next((monitors[0][0] for *_, primary, monitors, _ in state[2] if primary and monitors), None)
