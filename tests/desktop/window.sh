# The main window: first run, the editor, every page.
DB="$XDG_DATA_HOME/uphabits/uphabits.db"
sql() { python3 -c 'import sqlite3,sys; print(*(r[0] for r in sqlite3.connect(sys.argv[1]).execute(sys.argv[2])))' "$DB" "$1"; }
$APP >"$OUT/app.log" 2>&1 & A=$!
sleep 3
quiet=0  # GNOME opens the overview at startup, at its own pace
for _ in $(seq 15); do
  if state | grep -q '"overview":false'; then quiet=$((quiet + 1)); else quiet=0; probe ActivateOther uphabits >/dev/null; fi
  [ $quiet = 4 ] && break; sleep 1
done
click 960 450; sleep 1; shot welcome
click 958 683; sleep 2; shot editor
click 1144 239; sleep 3; shot first-question
check "saving creates the habit" Estudar "$(sql 'select name from habits')"
kill $A; wait $A 2>/dev/null
python3 -c "import pathlib,sys; pathlib.Path(sys.argv[1]).unlink(missing_ok=True)" "$DB"
python3 "$PROJECT/tests/desktop/seed.py" "$DB" history
$APP >>"$OUT/app.log" 2>&1 & A=$!
sleep 4; shot today
click 966 219; sleep 1.5; shot history
click 1101 219; sleep 1.5; shot habits
check "second launch reuses the first" 1 "$($APP >>"$OUT/app.log" 2>&1; sleep 1; state | grep -o 'uphabits|' | wc -l)"
check "no errors in the log" "" "$(grep -vE 'libEGL|MESA|dconf|a11y|accessib' "$OUT/app.log")"
