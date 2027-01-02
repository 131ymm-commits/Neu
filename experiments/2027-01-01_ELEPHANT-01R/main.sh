# СЛОН-01R, проверка: две ступени и анализ. До него заданы OUT, E, RUNS и heads; сухой прогон на заглушке идёт по этому же файлу.
# RUNS — папки прежних заданий проверки: ими продолжается прогон, которому не хватило времени.
# Итоги печатаются, когда опыт кончен: готовы обе ступени, повтор не прошёл или кончились деньги. Не хватило времени — только сколько папок готово.
# До печати их сверяет второй код. Разошлись хоть в одном числе — итогов в журнале нет: причину ищут, не зная, кто выиграл.
CODE=0
heads --plan повтор --then проверка --limit 44 --hours 5 2>&1 | tee "$OUT/heads.txt" || CODE=$?
PART=проверка; OVER=()
if grep -q 'ворота: повтор не прошёл' "$OUT/heads.txt"; then PART=повтор; fi
if grep -q '^ОСТАНОВКА: деньги' "$OUT/heads.txt"; then OVER=(--конец); fi
date -u +%T
python3 "$E/turn_analyze.py" "$PART" "$OUT/check.json" "${RUNS[@]}" "$OUT" "${OVER[@]}" > "$OUT/totals.txt"
if [ -f "$OUT/check.json" ]; then
  python3 "$E/turn_recheck.py" "$PART" "$OUT/check.json" "${RUNS[@]}" "$OUT" || { echo "второй код не согласен: итогов не показываю, они в totals.txt и check.json. Сперва причина"; exit 1; }
fi
cat "$OUT/totals.txt"
date -u +%T
exit "$CODE"
