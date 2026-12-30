import os
import signal
import sys
import traceback
from datetime import datetime, timedelta
from pathlib import Path

from gi.repository import Adw, Gdk, Gio, GLib, Gtk

from . import APP_ID, APP_NAME, __version__, screens
from .engine import Ask, BlockDone, Engine
from .integration import integrate
from .overlay import Overlay
from .store import Store
from .system import Activity, Notifier, primary_connector
from .window import MainWindow

POLL_EVERY = 5  # seconds


class App(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
        self.window: MainWindow | None = None
        self.engine: Engine | None = None
        self._ticks = 0

    # Life cycle

    def do_startup(self) -> None:
        Adw.Application.do_startup(self)
        css = Gtk.CssProvider()
        css.load_from_path(str(Path(__file__).parent / "style.css"))
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        self.store = Store(Path(GLib.get_user_data_dir()) / APP_NAME / f"{APP_NAME}.db")
        self.engine = Engine(self.store)
        self.activity = Activity()
        self.notifier = Notifier(lambda habit_id: self.act("start", habit_id))
        self.overlay = Overlay(self, primary_connector)
        self._add_actions()
        self.integrate()
        self.hold()  # keeps reminding with no window open
        GLib.timeout_add_seconds(1, self._tick)
        for number in (signal.SIGTERM, signal.SIGINT):  # logout and Ctrl+C
            GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, number, self._quit_now)

    def do_command_line(self, line: Gio.ApplicationCommandLine) -> int:
        if "--background" not in line.get_arguments()[1:]:
            self.activate()
        return 0

    def do_activate(self) -> None:
        if self.window is None:
            self.window = MainWindow(self)
            self.window.connect("close-request", self._window_closed)
        self.window.present()

    def do_shutdown(self) -> None:
        if self.engine:
            for habit_id in self.notifier.pending:
                self.notifier.withdraw(habit_id)  # its button would do nothing without us
            self.store.close()
        Adw.Application.do_shutdown(self)

    def _window_closed(self, _window) -> bool:
        self.window = None
        return False

    def integrate(self) -> None:
        try:
            integrate(os.environ.get("APPIMAGE"), self.store.get("autostart", True),
                      Path(GLib.get_user_data_dir()), Path(GLib.get_user_config_dir()))
        except OSError as error:
            print(f"uphabits: atalhos não atualizados: {error}", file=sys.stderr)

    def _quit_now(self) -> bool:
        self.quit()
        return GLib.SOURCE_REMOVE

    # The loop

    @staticmethod
    def now() -> datetime:
        return datetime.now().astimezone()

    def act(self, method: str, *args):
        """Forward an answer to the engine and show what comes next."""
        now = self.now()
        result = getattr(self.engine, method)(*args, now)
        self.sync(now)
        return result

    def _tick(self) -> bool:
        try:
            self._step(self.now())
        except Exception:  # a full disk now must not cost every later reminder
            traceback.print_exc()
        return GLib.SOURCE_CONTINUE

    def _step(self, now: datetime) -> None:
        self._ticks += 1
        if self._ticks % POLL_EVERY == 0:
            self.activity.poll()
        for n in self.engine.tick(now, self.activity.idle, self.activity.locked):
            when = "1 minuto" if n.minutes == 1 else f"{n.minutes} minutos"
            self.notifier.send(n.habit.id, f"Em {when}: {n.habit.name}, bloco {n.number} de {n.habit.blocks}",
                               "Hora de se preparar.")
        self.sync(now)

    def sync(self, now: datetime) -> None:
        for habit_id in self.notifier.pending:
            planned = self.store.day(habit_id, now.date()).scheduled
            if self.engine.block or not planned or planned <= now:
                self.notifier.withdraw(habit_id)

        screen = self.engine.screen
        if screen is None:
            self.overlay.hide()
        else:
            ended = isinstance(screen, BlockDone) or isinstance(screen, Ask) and screen.finished
            new = self.overlay.show(screen.key, lambda primary: screens.build(screen, self, primary))
            if new and ended:
                Gdk.Display.get_default().beep()
        if self.window:
            self.window.refresh(now)

    # Menu

    def _add_actions(self) -> None:
        def add(name, handler):
            action = Gio.SimpleAction.new(name, None)
            action.connect("activate", lambda *_a: handler())
            self.add_action(action)

        add("pause-hour", lambda: self.act("pause", self.now() + timedelta(hours=1)))
        add("pause-today", lambda: self.act("pause", self._tomorrow()))
        add("resume", lambda: self.act("pause", None))
        add("about", self._about)
        add("quit", self._confirm_quit)
        self.set_accels_for_action("app.quit", ["<Control>q"])

        autostart = Gio.SimpleAction.new_stateful(
            "autostart", None, GLib.Variant("b", self.store.get("autostart", True)))
        autostart.connect("change-state", self._set_autostart)
        self.add_action(autostart)

    def _tomorrow(self) -> datetime:
        return datetime.combine(self.now().date() + timedelta(days=1), datetime.min.time()).astimezone()

    def _set_autostart(self, action, value) -> None:
        action.set_state(value)
        self.store.set("autostart", value.get_boolean())
        self.integrate()

    def _about(self) -> None:
        Adw.AboutDialog(
            application_name=APP_NAME, application_icon=APP_ID, version=__version__,
            comments="Lembretes em tela cheia para construir hábitos. Funciona sem internet.",
            license_type=Gtk.License.MIT_X11,
        ).present(self.window)

    def _confirm_quit(self) -> None:
        dialog = Adw.AlertDialog(
            heading="Sair do uphabits?",
            body="Os lembretes param até você abrir o app de novo. Para mantê-los, basta fechar a janela.")
        dialog.add_response("cancel", "Cancelar")
        dialog.add_response("quit", "Sair")
        dialog.set_response_appearance("quit", Adw.ResponseAppearance.DESTRUCTIVE)
        dialog.connect("response", lambda _d, answer: self.quit() if answer == "quit" else None)
        dialog.present(self.window)


def main(argv: list[str]) -> int:
    if "--version" in argv:
        print(f"{APP_NAME} {__version__}")
        return 0
    GLib.set_prgname(APP_ID)
    GLib.set_application_name(APP_NAME)
    return App().run(argv)
