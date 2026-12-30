python3 "$PROJECT/tests/desktop/seed.py" "$XDG_DATA_HOME/uphabits/uphabits.db" history
timeout 60 python3 "$PROJECT/tests/desktop/dialogs.py" >"$OUT/app.log" 2>&1 || FAILED=1
grep -E "^(ok|FAIL)" "$OUT/app.log"
check "reached the end" 1 "$(grep -c 'cancelling keeps' "$OUT/app.log")"
check "no warnings" "" "$(grep -vE "^(ok|FAIL)|MESA|libEGL|dconf|a11y" "$OUT/app.log" | tr -d "\n")"
