"""The contents of each fullscreen reminder."""

from datetime import datetime, timedelta

from gi.repository import GLib, Gtk, Pango

from . import text
from .engine import Ask, BlockDone, BreakDue, BreakRunning, Due, Recover, Screen

REASONS = ("Reunião", "Trabalho urgente", "Cansaço")


def build(screen: Screen, app, primary: bool) -> Gtk.Widget:
    """`app` offers now(), done_today(habit_id) and act(method, *args)."""
    page = _column(28)
    _BUILDERS[type(screen)](page, screen, app, primary)
    # Something harmless holds the focus, so Space or Enter answers nothing.
    root = Gtk.Box(focusable=True, halign=Gtk.Align.FILL, valign=Gtk.Align.FILL)
    root.append(page)
    root.connect("map", lambda w: None if _has_entry(w) else w.grab_focus())
    return root


def _ask(page, s: Ask, app, primary) -> None:
    h, now = s.habit, app.now()
    if s.finished:
        page.append(_label(f"Bloco {s.number - 1} registrado", "eyebrow"))
        page.append(_label(f"Quando é o {s.number}º bloco?", "headline"))
    else:
        page.append(_label(_named(h, now), "eyebrow"))
        page.append(_label(f"Quando é o {s.number}º bloco?", "headline"))
    page.append(_dots(s.number - 1, h.blocks))
    page.append(_label(text.latest_line(s), "detail"))
    if not primary:
        return

    problem = _label("", "problem")

    def plan(moment: datetime | None) -> None:
        wrong = "Digite um horário, como 14h30." if moment is None else app.act("schedule", h.id, moment)
        problem.set_label(wrong or "")

    def typed(*_a) -> None:
        t = text.parse_time(entry.get_text())
        plan(t and datetime.combine(app.now().date(), t).astimezone())

    entry = Gtk.Entry(placeholder_text="14h30", max_length=5, width_chars=6, max_width_chars=6, xalign=0.5)
    entry.update_property([Gtk.AccessibleProperty.LABEL], ["Horário do bloco"])
    entry.connect("activate", typed)

    choices = _row()
    choices.append(_button("Agora", lambda: app.act("start", h.id), "main"))
    choices.append(_button("Em 30 min", lambda: plan(app.now() + timedelta(minutes=30))))
    choices.append(_button("Em 1h", lambda: plan(app.now() + timedelta(hours=1))))
    exact = Gtk.Box(spacing=10, margin_start=14)
    exact.append(_label("Às", "detail"))
    exact.append(entry)
    exact.append(_button("Marcar", typed))
    choices.append(exact)
    _with_reasons(page, choices, problem, "Hoje não vou", lambda why: app.act("skip_day", h.id, why))
    entry.connect("map", lambda e: e.grab_focus())


def _due(page, s: Due, app, primary) -> None:
    h = s.habit
    page.append(_label(_named(h, app.now()), "eyebrow"))
    page.append(_label("Está na hora", "headline"))
    page.append(_dots(s.number - 1, h.blocks))
    page.append(_label(f"Bloco {s.number} de {h.blocks}, {text.duration(h.minutes)}", "detail"))
    if primary:
        row = _row()
        row.append(_button("Começar", lambda: app.act("start", h.id), "main"))
        if s.snoozes_left:
            row.append(_button(f"Adiar 5 min (restam {s.snoozes_left})", lambda: app.act("snooze", h.id)))
        row.append(_button("Remarcar", lambda: app.act("reschedule", h.id)))
        page.append(row)


def _done(page, s: BlockDone, app, primary) -> None:
    page.append(_label(s.habit.name, "eyebrow"))
    page.append(_label("Meta do dia cumprida" if s.met else f"Bloco {s.number} registrado", "headline"))
    page.append(_dots(s.number, max(s.number, s.habit.blocks)))
    page.append(_label("Parabéns, por hoje é só." if s.met else f"{s.number} de {s.habit.blocks} hoje", "detail"))
    if primary:
        row = _row()
        row.append(_button("Fechar" if s.met else "Continuar", lambda: app.act("acknowledge"), "main"))
        page.append(row)


def _recover(page, s: Recover, app, primary) -> None:
    page.append(_label(s.habit.name, "eyebrow"))
    page.append(_label("Você concluiu o bloco?", "headline"))
    page.append(_label(
        f"Ele ia das {text.hour(s.started)} às {text.hour(s.ends)}, e o computador estava desligado ou suspenso no fim.",
        "detail"))
    if primary:
        row = _row()
        row.append(_button("Concluí", lambda: app.act("recover", True), "main"))
        row.append(_button("Parei antes", lambda: app.act("recover", False)))
        page.append(row)


def _break_due(page, s: BreakDue, app, primary) -> None:
    h = s.habit
    page.append(_label(h.name, "eyebrow"))
    page.append(_label("Hora de fazer uma pausa", "headline"))
    page.append(_label(f"{text.duration(s.used_minutes)} seguidos no computador", "detail"))
    if primary:
        row = _row()
        row.append(_button(f"Vou agora ({text.duration(h.minutes)})", lambda: app.act("start_break", h.id), "main"))
        if s.snoozes_left:
            row.append(_button(f"Adiar 5 min (restam {s.snoozes_left})", lambda: app.act("snooze_break", h.id)))
        _with_reasons(page, row, None, "Pular", lambda why: app.act("skip_break", h.id, why))


def _break_running(page, s: BreakRunning, app, primary) -> None:
    page.append(_label(s.habit.name, "eyebrow"))
    clock = _label("", "clock")

    def update() -> bool:
        left = max(0, round((s.until - app.now()).total_seconds()))
        clock.set_label(f"{left // 60}:{left % 60:02d}")
        return GLib.SOURCE_CONTINUE

    update()
    _while_mapped(clock, update)
    page.append(clock)
    page.append(_label("A tela se fecha sozinha no fim", "detail"))
    if primary:
        row = _row()
        row.append(_button("Voltar antes do fim", lambda: app.act("end_break"), "quiet"))
        page.append(row)


_BUILDERS = {Ask: _ask, Due: _due, BlockDone: _done, Recover: _recover, BreakDue: _break_due, BreakRunning: _break_running}


# Pieces

def _named(h, now: datetime) -> str:
    left = text.countdown(h.target, now.date())
    return f"{h.name}, {left}" if left else h.name


def _column(spacing: int) -> Gtk.Box:
    return Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=spacing, hexpand=True, vexpand=True,
                   halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER, margin_start=40, margin_end=40)


def _row() -> Gtk.Box:
    return Gtk.Box(spacing=14, halign=Gtk.Align.CENTER, margin_top=14)


def _label(content: str, style: str) -> Gtk.Label:
    label = Gtk.Label(label=content, justify=Gtk.Justification.CENTER, wrap=True, lines=2,
                      ellipsize=Pango.EllipsizeMode.END, max_width_chars=48)
    label.add_css_class(style)
    return label


def _button(label: str, action, style: str | None = None) -> Gtk.Button:
    button = Gtk.Button(label=label, valign=Gtk.Align.CENTER)
    if style:
        button.add_css_class(style)
    button.connect("clicked", lambda _b: action())
    return button


def _dots(done: int, total: int) -> Gtk.Box:
    row = Gtk.Box(spacing=12, halign=Gtk.Align.CENTER)
    row.update_property([Gtk.AccessibleProperty.LABEL], [f"{done} de {total} blocos feitos"])
    for i in range(total):
        dot = Gtk.Box(valign=Gtk.Align.CENTER)
        dot.add_css_class("dot")
        if i < done:
            dot.add_css_class("done")
        row.append(dot)
    return row


def _with_reasons(page, choices, problem, label: str, done) -> None:
    """The choices, plus a way out that first asks why."""
    stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, vhomogeneous=False)

    first = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)
    first.append(choices)
    if problem:
        first.append(problem)
    out = _button(label, lambda: stack.set_visible_child_name("why"), "quiet")
    out.set_halign(Gtk.Align.CENTER)
    first.append(out)

    why = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)
    why.append(_label("O que aconteceu?", "detail"))
    row = _row()
    for reason in REASONS:
        row.append(_button(reason, lambda r=reason: done(r)))
    other = Gtk.Entry(placeholder_text="Outro motivo", max_length=80, width_chars=16)
    other.connect("activate", lambda e: done(e.get_text().strip() or "Outro"))
    row.append(other)
    row.append(_button("Outro", lambda: done(other.get_text().strip() or "Outro")))
    why.append(row)
    back = _button("Voltar", lambda: stack.set_visible_child_name("choices"), "quiet")
    back.set_halign(Gtk.Align.CENTER)
    why.append(back)

    stack.add_named(first, "choices")
    stack.add_named(why, "why")
    page.append(stack)


def _has_entry(root: Gtk.Widget) -> bool:
    window = root.get_root()
    return isinstance(window.get_focus(), Gtk.Text) if window else False


def _while_mapped(widget: Gtk.Widget, update) -> None:
    timer = 0

    def start(_w) -> None:
        nonlocal timer
        timer = timer or GLib.timeout_add(500, update)

    def stop(_w) -> None:
        nonlocal timer
        if timer:
            GLib.source_remove(timer)
            timer = 0

    widget.connect("map", start)
    widget.connect("unmap", stop)
