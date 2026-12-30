# A passing error must not stop the reminders for good.
DB="$XDG_DATA_HOME/uphabits/uphabits.db"
run_sql() { python3 -c 'import sqlite3,sys; sqlite3.connect(sys.argv[1]).execute(sys.argv[2])' "$DB" "$1"; }
python3 "$PROJECT/tests/desktop/distraction.py" "$OUT/typed" & sleep 3; leave_overview DISTRACTION
python3 "$PROJECT/tests/desktop/seed.py" "$DB" due
$APP --background >"$OUT/app.log" 2>&1 &
sleep 2; run_sql 'alter table days rename to away'; sleep 3; run_sql 'alter table away rename to days'
check "the error really happened" yes "$(grep -q 'no such table' "$OUT/app.log" && echo yes)"
sleep 5
check "the reminder still comes" uphabits "$(focus)"
