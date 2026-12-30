# Every situation once: screenshots plus the answers a person would click.
DB="$XDG_DATA_HOME/uphabits/uphabits.db"
sql() { python3 - "$DB" "$1" <<'P'
import sqlite3, sys
print(*sqlite3.connect(sys.argv[1]).execute(sys.argv[2]).fetchall())
P
}
python3 "$PROJECT/tests/desktop/distraction.py" "$OUT/typed" & sleep 3; click 900 500
for s in ${SITUATIONS:-ask due nasty warn ending recover break}; do
  python3 -c "import pathlib,sys; pathlib.Path(sys.argv[1]).unlink(missing_ok=True)" "$DB"
  python3 "$PROJECT/tests/desktop/seed.py" "$DB" $s
  $APP --background >"$OUT/app-$s.log" 2>&1 & A=$!
  sleep 11; shot $s
  case $s in
    warn) check "warn: nothing covers the screen yet" DISTRACTION "$(focus)";;
    *) check "$s: reminder has focus" uphabits "$(focus)";;
  esac
  if [ $s = break ]; then cp "$OUT/break.png" "$OUT/before.png"; click 803 608; sleep 2; shot resting; check "break: countdown replaced the question" different "$(cmp -s "$OUT/before.png" "$OUT/resting.png" && echo same || echo different)"; check "break: countdown covers the screen" uphabits "$(focus)"; fi
  check "$s: no errors in the log" "" "$(grep -vE 'libEGL|MESA|dconf|a11y|accessib' "$OUT/app-$s.log")"
  if kill -0 $A 2>/dev/null; then echo "ok   $s: still running"; else echo "FAIL $s: app died"; FAILED=1; fi
  kill $A; wait $A 2>/dev/null; sleep 1
done
