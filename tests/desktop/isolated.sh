#!/bin/bash
# isolated.sh OUT SCENARIO.sh - runs a scenario inside a headless GNOME with its
# own HOME, D-Bus and settings, so the real session is never touched.
set -u
DIR=$(cd "$(dirname "$0")" && pwd); export PROJECT=$(cd "$DIR/../.." && pwd)
if [ -z "${UPHABITS_INNER:-}" ]; then
  mkdir -p "$1"; OUT=$(cd "$1" && pwd); SCN=$(realpath "$2")
  H=$(mktemp -d "$OUT/home.XXXX"); R=$(mktemp -d "/run/user/$(id -u)/uph.XXXX")
  mkdir -p "$H"/{.config,.cache} "$H/.local/share/gnome-shell/extensions"
  cp -r "$DIR/probe@uphabits" "$H/.local/share/gnome-shell/extensions/"
  env -u DISPLAY -u WAYLAND_DISPLAY -u XAUTHORITY -u APPIMAGE -u APPDIR HOME="$H" XDG_RUNTIME_DIR="$R" \
    XDG_CONFIG_HOME="$H/.config" XDG_CACHE_HOME="$H/.cache" XDG_DATA_HOME="$H/.local/share" OUT="$OUT" SCN="$SCN" UPHABITS_INNER=1 \
    timeout "${LIMIT:-120}" dbus-run-session -- bash "$DIR/isolated.sh" 2>"$OUT/stderr.log"
  code=$?; fusermount3 -uq "$R/doc" 2>/dev/null; rm -rf --one-file-system "$R"; exit $code
fi
probe() { gdbus call --session -d uphabits.Probe -o /probe -m uphabits.Probe."$1" "${@:2}"; }
state() { probe State | sed -E "s/^\('//; s/',\)$//"; }
focus() { state | python3 -c 'import json,sys; print(json.load(sys.stdin)["focus"])'; }
focus_monitor() { state | python3 -c 'import json,sys; print(json.load(sys.stdin)["monitor"])'; }
shot() { probe Shot "$OUT/$1.png" >/dev/null; }
click() { probe Click "$1" "$2" >/dev/null; sleep .2; }
leave_overview() { # GNOME opens the overview at startup, at its own pace
  local quiet=0
  for _ in $(seq 15); do
    if state | grep -q '"overview":false'; then quiet=$((quiet + 1)); else quiet=0; probe ActivateOther "$1" >/dev/null; fi
    [ $quiet = 4 ] && break; sleep 1
  done
}
check() { if [ "$2" = "$3" ]; then echo "ok   $1"; else echo "FAIL $1: expected '$2', got '$3'"; FAILED=1; fi; }
FAILED=0
gsettings set org.gnome.shell enabled-extensions "['probe@uphabits']"
gsettings set org.gnome.shell welcome-dialog-last-shown-version 99
gsettings set org.gnome.desktop.interface color-scheme "${SCHEME:-default}"
gsettings set org.gnome.desktop.interface enable-animations false
gnome-shell --headless --wayland-display=wl-uph --virtual-monitor 1920x1080 --virtual-monitor 1280x800 >"$OUT/shell.log" 2>&1 & SHELL_PID=$!
for _ in $(seq 60); do probe State >/dev/null 2>&1 && break; sleep .5; done
export WAYLAND_DISPLAY=wl-uph GTK_A11Y=none; unset DISPLAY
sleep 3
for _ in $(seq 10); do probe HideOverview >/dev/null; sleep 1; state | grep -q '"overview":false' && break; done
for _ in 1 2 3; do click 1900 1000; sleep .3; done  # the virtual mouse loses its first clicks
. "$SCN"
kill -0 $SHELL_PID 2>/dev/null || { echo "FAIL gnome-shell died"; FAILED=1; }
kill $(jobs -p) 2>/dev/null; wait 2>/dev/null
exit $FAILED
