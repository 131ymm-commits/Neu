"""Проверяющий, LADDER-01 р5, вторая волна к генератору заданий — против своего стенда stand_jobs_r5.py. Формат — как mutants_jobs_r5.py."""
M = [
 ("JW1", 'then echo "задание — как из генератора $REG" | tee -a "$OUT/lock.txt"', 'then echo "задание — как из генератора $REG" | tee "$OUT/lock.txt"',
  "строка самопроверки задания стирает замок (tee без -a)"),
 ("JW2", 'v["verdict"] if b3["gates_applied"] else', 'v["verdict"] if not b3["gates_failed"] else', "печать вердикта по пустому списку провалов, а не по «применены»"),
 ("JW3", "(не пересчитываются).\nset -euo pipefail", "(не пересчитываются).\nset -eu", "сводка без pipefail: выход сверки json/замков теряется в tee"),
]
