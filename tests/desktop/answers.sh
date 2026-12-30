# Answering by mouse and keyboard, and plugging monitors while a reminder is up.
DB="$XDG_DATA_HOME/uphabits/uphabits.db"
sql() { python3 -c 'import sqlite3,sys; print(*(r[0] for r in sqlite3.connect(sys.argv[1]).execute(sys.argv[2])))' "$DB" "$1"; }
type_keys() { for k in "$@"; do probe Key "$k" >/dev/null; sleep .08; done; }
launch() { # situation, seconds to wait
  python3 -c "import pathlib,sys; pathlib.Path(sys.argv[1]).unlink(missing_ok=True)" "$DB"
  python3 "$PROJECT/tests/desktop/seed.py" "$DB" "$1"
  $APP --background >"$OUT/app.log" 2>&1 & A=$!
  sleep "$2"
}
stop() { check "$1: no errors in the log" "" "$(grep -vE 'libEGL|MESA|dconf|a11y|accessib' "$OUT/app.log")"; kill $A; wait $A 2>/dev/null; sleep 1; }
python3 "$PROJECT/tests/desktop/distraction.py" "$OUT/typed" & sleep 3; click 900 500

launch due 11
check "keyboard is on the main monitor" 0 "$(focus_monitor)"
click 735 674; click 735 674; sleep 2
check "double click starts one block" 1 "$(sql 'select count(*) from block')"
check "screen leaves when the block starts" DISTRACTION "$(focus)"
stop start

launch due 11
click 960 674; sleep 2
check "snooze is stored" 1 "$(sql 'select snoozes from days')"
check "screen leaves on snooze" DISTRACTION "$(focus)"
stop snooze

launch ask 6
type_keys 57 57 65293; sleep 1; shot typed-wrong      # 99 Enter
check "nonsense plans nothing" "" "$(sql 'select scheduled from days where scheduled is not null')"
type_keys 65288 65288 50 51 104 53 56 65293; sleep 2   # 23h58 Enter
check "typed time is planned" 23:58 "$(date -d @"$(sql 'select cast(scheduled as int) from days')" +%H:%M)"
check "screen leaves when planned" DISTRACTION "$(focus)"
stop plan

launch ask 6
click 959 728; sleep 1.5; shot reasons
click 700 640; sleep 2; shot after-reason
check "a reason ends the day" 1 "$(sql "select count(*) from records where type='skip'")"
stop skip

launch due 8
probe Key 32 >/dev/null; probe Key 65293 >/dev/null; probe Key 65307 >/dev/null; sleep 1
check "Space, Enter and Esc answer nothing" "0 uphabits" "$(sql 'select count(*) from block') $(focus)"
probe ShowOverview >/dev/null; sleep 6; probe HideOverview >/dev/null; sleep 6
check "comes back after the overview" uphabits "$(focus)"
python3 "$PROJECT/tests/desktop/monitors.py" 1; sleep 3
check "monitor unplugged" 1 "$(state | grep -o 'uphabits|' | wc -l)"
check "still focused" uphabits "$(focus)"
python3 "$PROJECT/tests/desktop/monitors.py" 2; sleep 3
check "monitor plugged back" 2 "$(state | grep -o 'uphabits|' | wc -l)"
stop monitors
