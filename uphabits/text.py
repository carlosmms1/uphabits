"""Everything that turns values into Portuguese, and back."""

import re
from datetime import date, datetime, time

from .engine import Ask


def hour(t: time | datetime) -> str:
    return f"{t.hour}h{t.minute:02d}" if t.minute else f"{t.hour}h"


def duration(minutes: int) -> str:
    if minutes < 60:
        return f"{minutes} min"
    return f"{minutes // 60}h{minutes % 60:02d}" if minutes % 60 else f"{minutes // 60}h"


def countdown(target: date | None, today: date) -> str | None:
    if target is None or target < today:
        return None
    days = (target - today).days
    return "é hoje" if days == 0 else "falta 1 dia" if days == 1 else f"faltam {days} dias"


def latest_line(ask: Ask) -> str:
    h = ask.habit
    end, left = hour(h.end), h.blocks - ask.number + 1
    if ask.latest:
        what = "a meta" if left == 1 else f"os {left}"
        return f"Para fechar {what} até as {end}, comece até as {hour(ask.latest)}"
    if ask.fits:
        what = "cabe 1 bloco" if ask.fits == 1 else f"cabem {ask.fits} blocos"
        return f"Até as {end} ainda {what} de {duration(h.minutes)}"
    return f"Já não cabe um bloco inteiro até as {end}, mas você pode começar mesmo assim"


def parse_time(typed: str) -> time | None:
    m = re.fullmatch(r"(\d{1,2})(?:\s*[h:]\s*(\d{2})?|(\d{2}))?", typed.strip().lower())
    if not m:
        return None
    try:
        return time(int(m[1]), int(m[2] or m[3] or 0))
    except ValueError:
        return None


def parse_date(typed: str) -> date | None:
    m = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{2}|\d{4})", typed.strip())
    if not m:
        return None
    year = int(m[3]) + (2000 if len(m[3]) == 2 else 0)
    try:
        return date(year, int(m[2]), int(m[1]))
    except ValueError:
        return None
