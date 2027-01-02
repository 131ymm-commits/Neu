# СЛОН-01R, проверка: две ступени и анализ. До него заданы OUT, E, RUNS и heads; сухой прогон на заглушке идёт по этому же файлу.
# RUNS — папки прежних заданий проверки: ими продолжается прогон, которому не хватило времени.
# Итоги печатаются, когда опыт кончен: готовы обе ступени, повтор не прошёл или кончились деньги. Не хватило времени — только сколько папок готово.
# До печати их сверяет второй код. Разошлись хоть в одном числе — в журнале только сколько расхождений; сами числа лежат в recheck.txt и totals.txt.
CODE=0
heads --plan повтор --then проверка --limit 44 --hours 5 2>&1 | tee "$OUT/heads.txt" || CODE=$?
PART=проверка; OVER=()
if grep -q 'ворота: повтор не прошёл' "$OUT/heads.txt"; then PART=повтор; fi
if grep -q '^ОСТАНОВКА: деньги' "$OUT/heads.txt"; then OVER=(--конец); fi
date -u +%T
python3 "$E/turn_analyze.py" "$PART" "$OUT/check.json" "${RUNS[@]}" "$OUT" "${OVER[@]}" > "$OUT/totals.txt"
if [ -f "$OUT/check.json" ]; then
  SAME=0
  python3 "$E/turn_recheck.py" "$PART" "$OUT/check.json" "${RUNS[@]}" "$OUT" > "$OUT/recheck.txt" 2>&1 || SAME=1
  tail -n 1 "$OUT/recheck.txt"
  [ "$SAME" = 0 ] || { echo "второй код не согласен: итогов не показываю. Сперва причина"; exit 1; }
fi
cat "$OUT/totals.txt"
date -u +%T
exit "$CODE"
