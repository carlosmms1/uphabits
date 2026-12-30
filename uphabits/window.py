from collections import Counter
from datetime import date, datetime, timedelta

from gi.repository import Adw, Gio, GLib, Gtk

from . import APP_NAME, text
from .editor import HabitEditor
from .history import streak, weeks
from .model import Habit, Kind

WEEKS = 16


class MainWindow(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title=APP_NAME, default_width=640, default_height=720)
        self._app = app
        self._drawn = None  # what the pages were last built from

        self._today, self._history, self._habits = Adw.Bin(), Adw.Bin(), Adw.Bin()
        stack = Adw.ViewStack()
        stack.add_titled_with_icon(self._today, "today", "Hoje", "alarm-symbolic")
        stack.add_titled_with_icon(self._history, "history", "Constância", "x-office-calendar-symbolic")
        stack.add_titled_with_icon(self._habits, "habits", "Hábitos", "view-list-symbolic")

        menu = Gio.Menu()
        pause = Gio.Menu()
        pause.append("Pausar por 1 hora", "app.pause-hour")
        pause.append("Pausar até amanhã", "app.pause-today")
        rest = Gio.Menu()
        rest.append("Iniciar com o computador", "app.autostart")
        rest.append("Sobre o uphabits", "app.about")
        rest.append("Sair", "app.quit")
        menu.append_section(None, pause)
        menu.append_section(None, rest)

        header = Adw.HeaderBar(title_widget=Adw.ViewSwitcher(stack=stack, policy=Adw.ViewSwitcherPolicy.WIDE))
        header.pack_end(Gtk.MenuButton(icon_name="open-menu-symbolic", menu_model=menu, tooltip_text="Menu", primary=True))
        self._paused = Adw.Banner(button_label="Retomar", action_name="app.resume")
        self._toasts = Adw.ToastOverlay(child=stack)
        view = Adw.ToolbarView(content=self._toasts)
        view.add_top_bar(header)
        view.add_top_bar(self._paused)
        self.set_content(view)

        if app.store.recovered:
            app.store.recovered = False
            self._toasts.add_toast(Adw.Toast(
                title="Os dados estavam danificados. Guardei uma cópia e comecei do zero.", timeout=0))
        self.refresh(app.now())

    def refresh(self, now: datetime) -> None:
        """Called every second; rebuilds only when something shown has changed."""
        engine = self._app.engine
        until = engine.paused_until
        self._paused.set_revealed(until is not None)
        if until:
            when = f"às {text.hour(until)}" if until.date() == now.date() else "amanhã"
            self._paused.set_title(f"Lembretes pausados. Voltam {when}.")

        rows = [(h, *self._status(h, now)) for h in engine.habits]
        drawn = ([(vars(h).copy(), *rest) for h, *rest in rows], now.date())
        if drawn == self._drawn:
            return
        self._drawn = drawn
        self._today.set_child(self._today_page(rows) if rows else self._welcome())
        self._history.set_child(self._history_page(engine.habits, now.date()))
        self._habits.set_child(self._habits_page(engine.habits))

    # Today

    def _status(self, h: Habit, now: datetime) -> tuple[str, str | None]:
        """What is going on with a habit, and which button makes sense."""
        engine, store = self._app.engine, self._app.store
        if not h.enabled:
            return "Desativado", None
        if h.kind is Kind.INTERVAL:
            if not self._app.activity.available:
                return f"A cada {text.duration(h.every)}, contando tempo corrido", None
            return f"{engine.used_minutes(h.id)} de {h.every} min de uso até a pausa", None
        done, day = store.count_done(h.id, now.date()), store.day(h.id, now.date())
        parts = [f"{done} de {h.blocks} hoje"]
        block = engine.block
        if block and block.habit_id == h.id:
            left = max(1, -int((now - block.ends).total_seconds() // 60))
            return f"Bloco em andamento, faltam {text.duration(left)}", "interrupt"
        if day.scheduled:
            parts.append(f"próximo às {text.hour(day.scheduled)}")
        elif day.skipped:
            parts.append("hoje não")
        if left := text.countdown(h.target, now.date()):
            parts.append(left)
        return " · ".join(parts), None if block else "start"

    def _today_page(self, rows) -> Gtk.Widget:
        group = Adw.PreferencesGroup()
        for h, status, button in rows:
            row = _row(h.name, status)
            if button == "interrupt":
                row.add_suffix(_button("Interromper", lambda _b: self._app.act("interrupt")))
            elif button == "start":
                if self._app.store.day(h.id, self._app.now().date()).scheduled:
                    row.add_suffix(_button("Remarcar", lambda _b, i=h.id: self._app.act("reschedule", i)))
                row.add_suffix(_button("Começar", lambda _b, i=h.id: self._app.act("start", i), "suggested-action"))
            group.add(row)
        page = Adw.PreferencesPage()
        page.add(group)
        return page

    def _welcome(self) -> Gtk.Widget:
        buttons = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, halign=Gtk.Align.CENTER)
        for label, model, style in (
            ("Meta diária, como estudar 3 blocos de 1h", _study, "suggested-action"),
            ("Pausa por intervalo, como levantar da cadeira", _stand_up, None)):
            button = _button(label, lambda _b, m=model: self._edit(m()), style)
            button.add_css_class("pill")
            buttons.append(button)
        return Adw.StatusPage(
            icon_name="alarm-symbolic", title="Qual hábito vem primeiro?",
            description="O lembrete ocupa a tela inteira na hora certa. Você ajusta tudo antes de salvar.",
            child=buttons)

    # History

    def _history_page(self, habits: list[Habit], today: date) -> Gtk.Widget:
        if not habits:
            return Adw.StatusPage(icon_name="x-office-calendar-symbolic", title="Nada por aqui ainda",
                                  description="Os blocos e as pausas que você fizer aparecem nesta página.")
        page = Adw.PreferencesPage()
        for h in habits:
            page.add(self._goal_history(h, today) if h.kind is Kind.GOAL else self._break_history(h, today))
        return page

    def _goal_history(self, h: Habit, today: date) -> Gtk.Widget:
        records = self._app.store.records(h.id, date.min)
        done = Counter(r.day for r in records if r.type == "done")
        days, total = streak(h, done, today), sum(done.values())
        summary = f"{_count(days, 'dia seguido', 'dias seguidos')} com a meta cumprida · {_count(total, 'bloco', 'blocos')} no total"
        group = Adw.PreferencesGroup(title=GLib.markup_escape_text(h.name), description=summary)

        grid = Gtk.Grid(row_spacing=5, column_spacing=5, halign=Gtk.Align.CENTER, margin_top=16, margin_bottom=16)
        for r, name in ((0, "seg"), (2, "qua"), (4, "sex"), (6, "dom")):
            label = Gtk.Label(label=name, xalign=1, margin_end=6)
            label.add_css_class("caption")
            label.add_css_class("dim-label")
            grid.attach(label, 0, r, 1, 1)
        for c, week in enumerate(weeks(today, WEEKS), 1):
            for r, day in enumerate(week):
                grid.attach(_square(h, day, done.get(day, 0), today), c, r, 1, 1)
        group.add(Adw.PreferencesRow(child=grid, activatable=False, focusable=False))
        return group

    def _break_history(self, h: Habit, today: date) -> Gtk.Widget:
        kinds = Counter(r.type for r in self._app.store.records(h.id, today - timedelta(days=6)))
        group = Adw.PreferencesGroup(title=GLib.markup_escape_text(h.name))
        group.add(_row("Últimos 7 dias",
                       f"{_count(kinds['break'], 'pausa feita', 'pausas feitas')} · {_count(kinds['break_skip'], 'pulada', 'puladas')}"))
        return group

    # Habits

    def _habits_page(self, habits: list[Habit]) -> Gtk.Widget:
        page = Adw.PreferencesPage()
        if habits:
            group = Adw.PreferencesGroup()
            for h in habits:
                window = f"das {text.hour(h.start)} às {text.hour(h.end)}"
                what = (f"{h.blocks} × {text.duration(h.minutes)} por dia, {window}" if h.kind is Kind.GOAL
                        else f"{text.duration(h.minutes)} a cada {text.duration(h.every)}, {window}")
                row = _row(h.name, what)
                switch = Gtk.Switch(active=h.enabled, valign=Gtk.Align.CENTER, tooltip_text="Ativo")
                switch.connect("notify::active", lambda s, _p, h=h: self._save(Habit(**{**vars(h), "enabled": s.get_active()})))
                row.add_suffix(switch)
                row.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
                row.set_activatable(True)
                row.connect("activated", lambda _r, h=h: self._edit(h))
                group.add(row)
            page.add(group)
        new = Adw.PreferencesGroup(title="Novo hábito")
        for title, subtitle, model in (("Meta diária", "Blocos por dia, com a hora decidida no próprio dia", _study),
                                       ("Pausa por intervalo", "Depois de um tempo de uso do computador", _stand_up)):
            row = _row(title, subtitle)
            row.add_suffix(Gtk.Image(icon_name="list-add-symbolic"))
            row.set_activatable(True)
            row.connect("activated", lambda _r, m=model: self._edit(m()))
            new.add(row)
        page.add(new)
        return page

    def _edit(self, h: Habit) -> None:
        HabitEditor(h, self._save, self._delete).present(self)

    def _save(self, h: Habit) -> None:
        self._app.store.save_habit(h)
        self._app.act("reload")

    def _delete(self, h: Habit) -> None:
        self._app.store.delete_habit(h.id)
        self._app.act("reload")


def _study() -> Habit:
    return Habit(Kind.GOAL, "Estudar")


def _stand_up() -> Habit:
    return Habit(Kind.INTERVAL, "Levantar da cadeira", minutes=5, every=50, warnings=False)


def _count(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def _row(title: str, subtitle: str) -> Adw.ActionRow:
    row = Adw.ActionRow(title_lines=1, subtitle_lines=2)
    row.set_use_markup(False)  # before the texts, or a "&" in a name breaks them
    row.set_title(title)
    row.set_subtitle(subtitle)
    return row


def _button(label: str, clicked, style: str | None = None) -> Gtk.Button:
    button = Gtk.Button(label=label, valign=Gtk.Align.CENTER)
    if style:
        button.add_css_class(style)
    button.connect("clicked", clicked)
    return button


def _square(h: Habit, day: date, done: int, today: date) -> Gtk.Widget:
    square = Gtk.Box(halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
    square.add_css_class("day")
    if day > today:
        square.add_css_class("future")
        return square
    if done:
        square.add_css_class("met" if done >= h.blocks else "some")
    elif day.weekday() not in h.weekdays:
        square.add_css_class("off")
    if day == today:
        square.add_css_class("today")
    square.set_tooltip_text(f"{day:%d/%m}: {done} de {h.blocks}")
    return square
