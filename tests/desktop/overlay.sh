# The overlay covers a fullscreen app, takes focus and comes back after an escape.
python3 "$PROJECT/tests/desktop/distraction.py" "$OUT/typed" & sleep 3
click 900 500; sleep 1
check "distraction starts focused" DISTRACTION "$(focus)"
python3 "$PROJECT/tests/desktop/seed.py" "$XDG_DATA_HOME/uphabits/uphabits.db" due
$APP --background &
for _ in $(seq 40); do probe Key 97 >/dev/null; sleep .2; done
shot overlay
check "overlay has focus" uphabits "$(focus)"
check "one window per monitor" 2 "$(state | grep -o 'uphabits|' | wc -l)"
probe ActivateOther DISTRACTION >/dev/null; sleep .3
check "escape works for a moment" DISTRACTION "$(focus)"
sleep 3
check "overlay came back" uphabits "$(focus)"
