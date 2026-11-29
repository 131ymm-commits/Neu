#!/bin/bash
# DISTILL-05: сухой прогон задания анализа теста (jobs/distill05_sum_test.sh) на заглушках — до регистрации (повтор 2 критика 29.11, Н1;
# урок ERRORS № 233). Заглушки вывода 170 заданий пишутся во временные папки gha_out/distill05_test_* и gha_out/distill05_rep_*
# рабочей копии раннера: neu-par.yml коммитит только gha_out/<имя задания>/, а trap удаляет заглушки и временные хеши при любом исходе.
# Проверки: (1) полный набор — анализ проходит, детерминизм; (2) одно задание со сбоем — анализ останавливается (СТОП).
set -euo pipefail
OUT=$(realpath "$1")
E=experiments/2026-11-25_DISTILL-05
cleanup() { rm -rf gha_out/distill05_test_* gha_out/distill05_rep_* "$E/prereg_hashes_d5.json"; }
trap cleanup EXIT
python3 -m pip install -q numpy==2.5.3 scipy==1.18.1 scikit-learn==1.9.1 threadpoolctl==3.8.0
if ls -d gha_out/distill05_test_* >/dev/null 2>&1; then echo "СТОП: в рабочей копии уже есть выводы теста — сухой прогон не ставится"; exit 1; fi
[ ! -e "$E/prereg_hashes_d5.json" ] || { echo "СТОП: регистрация уже есть — сухой прогон не ставится"; exit 1; }
python3 $E/prereg_hashes_d5.py | tee "$OUT/hashes_write.log"               # временные хеши: нужны шагу сверки в задании анализа
python3 $E/dry_answers_d5.py . | tee "$OUT/stubs_full.log"
mkdir -p "$OUT/full"
if bash $E/jobs/distill05_sum_test.sh "$OUT/full" > "$OUT/full.log" 2>&1; then
  echo "полный набор заглушек: анализ прошёл (код 0)" | tee "$OUT/result.txt"
else
  echo "полный набор заглушек: СБОЙ анализа" | tee "$OUT/result.txt"; tail -40 "$OUT/full.log"; exit 1
fi
grep -E "^star1 Р1:OLMo|^star1 Р2|детерминизм" "$OUT/full.log" | tee -a "$OUT/result.txt" || true
rm -rf gha_out/distill05_test_* gha_out/distill05_rep_*
python3 $E/dry_answers_d5.py . --fail olmo1_T_X179_p3 | tee "$OUT/stubs_fail.log"
mkdir -p "$OUT/fail"
if bash $E/jobs/distill05_sum_test.sh "$OUT/fail" > "$OUT/fail.log" 2>&1; then
  echo "одно задание со сбоем: анализ НЕ остановился" | tee -a "$OUT/result.txt"; exit 1
fi
if grep -q "СТОП" "$OUT/fail.log"; then
  echo "одно задание со сбоем: анализ остановился (СТОП)" | tee -a "$OUT/result.txt"
else
  echo "одно задание со сбоем: анализ упал без СТОП" | tee -a "$OUT/result.txt"; tail -20 "$OUT/fail.log"; exit 1
fi
rm -rf "$OUT"/full/t_* "$OUT"/fail/t_*
