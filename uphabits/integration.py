"""Menu entry, icon and autostart. An AppImage has no installer to do this."""

import re
from pathlib import Path

from . import APP_ID, APP_NAME

ICON = Path(__file__).parent / "assets" / f"{APP_ID}.svg"


def _exec(path: str) -> str:
    quoted = '"' + re.sub(r'(["`$\\])', r"\\\1", path) + '"'
    return quoted.replace("\\", "\\\\").replace("%", "%%")


def desktop_entry(path: str, background: bool) -> str:
    return "\n".join((
        "[Desktop Entry]",
        "Type=Application",
        f"Name={APP_NAME}",
        "Comment=Lembretes em tela cheia para construir hábitos",
        f"Exec={_exec(path)}{' --background' if background else ''}",
        f"Icon={APP_ID}",
        "Categories=Utility;GTK;",
        "Keywords=hábito;estudo;lembrete;foco;pausa;",
        "Terminal=false",
        f"StartupWMClass={APP_ID}",
        "",
    ))


def _write(path: Path, content: str) -> None:
    if path.exists() and path.read_text() == content:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)


def integrate(appimage: str | None, autostart: bool, data_home: Path, config_home: Path) -> None:
    """Runs on every start, so a moved AppImage fixes its own shortcuts."""
    if not appimage:
        return
    _write(data_home / "icons/hicolor/scalable/apps" / ICON.name, ICON.read_text())
    _write(data_home / "applications" / f"{APP_ID}.desktop", desktop_entry(appimage, background=False))
    startup = config_home / "autostart" / f"{APP_ID}.desktop"
    if autostart:
        _write(startup, desktop_entry(appimage, background=True))
    else:
        startup.unlink(missing_ok=True)
