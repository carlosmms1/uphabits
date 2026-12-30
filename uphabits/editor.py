from datetime import date

from gi.repository import Adw, Gtk

from . import text
from .model import Habit, Kind

_DAYS = (("S", "Segunda"), ("T", "Terça"), ("Q", "Quarta"), ("Q", "Quinta"), ("S", "Sexta"), ("S", "Sábado"), ("D", "Domingo"))


class HabitEditor(Adw.Dialog):
    def __init__(self, habit: Habit, on_save, on_delete=None):
        super().__init__(title="Editar hábito" if habit.id else "Novo hábito", content_width=460, content_height=680)
        self._habit, self._on_save, self._on_delete = habit, on_save, on_delete
        goal = habit.kind is Kind.GOAL

        self._name = Adw.EntryRow(title="Nome", text=habit.name)
        about = Adw.PreferencesGroup()
        about.add(self._name)

        rhythm = Adw.PreferencesGroup(title="Ritmo")
        if goal:
            self._blocks = _spin("Blocos por dia", habit.blocks, 1, 12)
            self._minutes = _spin("Minutos por bloco", habit.minutes, 5, 240, 5)
            rhythm.add(self._blocks)
        else:
            self._every = _spin("Minutos de uso até a pausa", habit.every, 10, 240, 5)
            self._minutes = _spin("Minutos de pausa", habit.minutes, 2, 60)
            rhythm.add(self._every)
        rhythm.add(self._minutes)

        when = Adw.PreferencesGroup(title="Quando pode aparecer")
        self._start = Adw.EntryRow(title="Das", text=text.hour(habit.start))
        self._end = Adw.EntryRow(title="Até", text=text.hour(habit.end))
        when.add(self._start)
        when.add(self._end)
        week = Gtk.Box(spacing=6, halign=Gtk.Align.CENTER, margin_top=12, margin_bottom=12)
        self._days = []
        for i, (letter, name) in enumerate(_DAYS):
            day = Gtk.ToggleButton(label=letter, active=i in habit.weekdays, tooltip_text=name)
            day.add_css_class("weekday")
            day.update_property([Gtk.AccessibleProperty.LABEL], [name])
            self._days.append(day)
            week.append(day)
        when.add(Adw.PreferencesRow(child=week, activatable=False, title="Dias da semana"))

        page = Adw.PreferencesPage()
        for group in (about, rhythm, when):
            page.add(group)

        if goal:
            extras = Adw.PreferencesGroup()
            self._target = Adw.EntryRow(title="Data-alvo, opcional (dia/mês/ano)",
                                        text=f"{habit.target:%d/%m/%Y}" if habit.target else "")
            self._warnings = Adw.SwitchRow(title="Avisar 10 e 5 minutos antes", active=habit.warnings)
            extras.add(self._target)
            extras.add(self._warnings)
            page.add(extras)

        if habit.id:
            remove = Gtk.Button(label="Excluir hábito", halign=Gtk.Align.CENTER)
            remove.add_css_class("destructive-action")
            remove.add_css_class("pill")
            remove.connect("clicked", self._confirm_delete)
            danger = Adw.PreferencesGroup()
            danger.add(remove)
            page.add(danger)

        header = Adw.HeaderBar(show_start_title_buttons=False, show_end_title_buttons=False)
        cancel = Gtk.Button(label="Cancelar")
        cancel.connect("clicked", lambda _b: self.close())
        save = Gtk.Button(label="Salvar")
        save.add_css_class("suggested-action")
        save.connect("clicked", self._save)
        header.pack_start(cancel)
        header.pack_end(save)
        self._problem = Adw.Banner()
        view = Adw.ToolbarView(content=page)
        view.add_top_bar(header)
        view.add_top_bar(self._problem)
        self.set_child(view)
        self.set_focus(self._name)

    def _save(self, _button) -> None:
        old = self._habit
        start, end = text.parse_time(self._start.get_text()), text.parse_time(self._end.get_text())
        if start is None or end is None:
            return self._complain("Escreva os horários como 8h ou 21h30.")
        target: date | None = None
        if old.kind is Kind.GOAL and (typed := self._target.get_text().strip()):
            target = text.parse_date(typed)
            if target is None:
                return self._complain("Escreva a data-alvo como 11/04/2027.")
        changes = {
            "name": self._name.get_text().strip()[:80], "minutes": int(self._minutes.get_value()),
            "start": start, "end": end,
            "weekdays": frozenset(i for i, day in enumerate(self._days) if day.get_active()),
        }
        if old.kind is Kind.GOAL:
            changes |= {"blocks": int(self._blocks.get_value()), "target": target, "warnings": self._warnings.get_active()}
        else:
            changes |= {"every": int(self._every.get_value())}
        new = Habit(**{**vars(old), **changes})
        if problem := new.problem():
            return self._complain(problem)
        self._on_save(new)
        self.close()

    def _complain(self, problem: str) -> None:
        self._problem.set_title(problem)
        self._problem.set_revealed(True)

    def _confirm_delete(self, _button) -> None:
        dialog = Adw.AlertDialog(heading="Excluir este hábito?", body="O histórico dele também será apagado.")
        dialog.add_response("cancel", "Cancelar")
        dialog.add_response("delete", "Excluir")
        dialog.set_response_appearance("delete", Adw.ResponseAppearance.DESTRUCTIVE)

        def answered(_dialog, answer: str) -> None:
            if answer == "delete":
                self._on_delete(self._habit)
                self.close()

        dialog.connect("response", answered)
        dialog.present(self)


def _spin(title: str, value: int, low: int, high: int, step: int = 1) -> Adw.SpinRow:
    row = Adw.SpinRow.new_with_range(low, high, step)
    row.set_title(title)
    row.set_value(value)
    return row
