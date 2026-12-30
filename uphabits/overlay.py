"""Fullscreen windows that come back when they are left unanswered.

GNOME on Wayland does not let an app raise a window it already has open, but
it does focus a brand-new one. So the way back to the front is always to
replace the windows, never to call present() on the old ones.
"""

from collections.abc import Callable, Hashable

from gi.repository import Gdk, GLib, Gtk

from . import APP_NAME
from .backoff import next_delay

CHECK_MS = 500
GUARD_MS = 1000
MAIN_DELAY_MS = 250


class Overlay:
    def __init__(self, app: Gtk.Application, primary: Callable[[], str | None]):
        self._app = app
        self._primary = primary
        self._windows: list[Gtk.Window] = []
        self._key: Hashable | None = None
        self._build: Callable[[bool], Gtk.Widget] | None = None
        self._timer = 0
        self._unfocused = 0.0
        self._failures = 0
        self._monitors = Gdk.Display.get_default().get_monitors()
        self._monitors.connect("items-changed", self._on_monitors_changed)

    @property
    def visible(self) -> bool:
        return self._build is not None

    def show(self, key: Hashable, build: Callable[[bool], Gtk.Widget]) -> bool:
        """Returns whether this is a different screen from the one already up."""
        if self.visible and key == self._key:
            return False
        self._key, self._build = key, build
        self._unfocused, self._failures = 0.0, 0
        self._rebuild()
        if not self._timer:
            self._timer = GLib.timeout_add(CHECK_MS, self._check_focus)
        return True

    def hide(self) -> None:
        if not self.visible:
            return
        self._key = self._build = None
        if self._timer:
            GLib.source_remove(self._timer)
            self._timer = 0
        old, self._windows = self._windows, []
        for window in old:
            window.destroy()

    def _on_monitors_changed(self, *_args) -> None:
        if self.visible:
            GLib.idle_add(self._rebuild)

    def _check_focus(self) -> bool:
        if any(_focused(w) for w in self._windows):
            self._unfocused, self._failures = 0.0, 0
            return GLib.SOURCE_CONTINUE
        self._unfocused += CHECK_MS / 1000
        if self._unfocused >= next_delay(self._failures):
            self._unfocused = 0.0
            self._failures += 1
            self._rebuild()
        return GLib.SOURCE_CONTINUE

    def _rebuild(self) -> bool:
        if not self.visible:
            return GLib.SOURCE_REMOVE
        old, self._windows = self._windows, []
        monitors = [self._monitors.get_item(i) for i in range(self._monitors.get_n_items())]
        wanted = self._primary()
        main = next((m for m in monitors if m.get_connector() == wanted), monitors[0] if monitors else None)
        others = [m for m in monitors if m is not main]
        for monitor in others:
            self._windows.append(self._open(monitor, False))
        # GNOME focuses the newest window. Opened together, any of them could
        # end up with the keyboard, so the one with the answers comes later.
        windows = self._windows

        def open_main() -> bool:
            if windows is self._windows and self.visible and main:
                windows.append(self._open(main, True))
            for window in old:
                window.destroy()
            return GLib.SOURCE_REMOVE

        if others:
            GLib.timeout_add(MAIN_DELAY_MS, open_main)
        else:
            open_main()
        return GLib.SOURCE_REMOVE

    def _open(self, monitor: Gdk.Monitor, main: bool) -> Gtk.Window:
        window = Gtk.Window(application=self._app, title=APP_NAME, decorated=False)
        window.add_css_class("overlay")
        window.connect("close-request", lambda _w: True)
        window.set_child(self._build(main))
        _ignore_input(window, GUARD_MS)
        window.fullscreen_on_monitor(monitor)
        window.present()
        return window


def _focused(window: Gtk.Window) -> bool:
    """What the compositor says. Gtk's is_active() also needs a keyboard plugged in."""
    surface = window.get_surface()
    return surface is not None and bool(surface.get_state() & Gdk.ToplevelState.FOCUSED)


def _ignore_input(window: Gtk.Window, ms: int) -> None:
    """Swallow input for a moment, so someone mid-typing does not answer by accident."""
    keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
    keys.connect("key-pressed", lambda *_a: True)
    window.add_controller(keys)
    window.get_child().set_can_target(False)

    def release() -> bool:
        window.remove_controller(keys)
        if window.get_child():
            window.get_child().set_can_target(True)
        return GLib.SOURCE_REMOVE

    GLib.timeout_add(ms, release)
