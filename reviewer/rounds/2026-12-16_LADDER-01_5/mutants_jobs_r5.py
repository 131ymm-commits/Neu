"""Проверяющий, LADDER-01 р5: мои мутанты experiments/2026-12-15_LADDER-01/jobs_test/gen_test_jobs.py (blob 4b650459).
Написаны до чтения mutants_author_r5/. Одна механическая правка; строка «было» входит в генератор ровно один раз.
Мишени: замок (состав, цикл), самосверка задания и сводки, сверка json и замков в сводке, печать вердиктов В3, проверки в сводке."""
M = [
    ("J01", " {E}/jobs_test/gen_test_jobs.py\")", "\")", "генератор вне замка"),
    ("J02", "        \"kid/test_ladder_read_r4.py \"\n", "", "r4 вне замка"),
    ("J03", "if cmp -s \"$0\" \"$G/ladder_t${SEED}_${PART}.sh\"", "if cmp -s \"$G/ladder_t${SEED}_${PART}.sh\" \"$G/ladder_t${SEED}_${PART}.sh\"", "задание сверяет генератор сам с собой"),
    ("J04", "SEED=__SEED__; PART=__PART__;", "SEED=__SEED__; PART=lifeA;", "часть в самосверке — всегда lifeA"),
    ("J05", "if cmp -s \"$0\" \"$G/ladder_test_sum.sh\"", "if cmp -s \"$G/ladder_test_sum.sh\" \"$G/ladder_test_sum.sh\"", "сводка сверяет генератор сам с собой"),
    ("J06", "if j.get(\"seed\") != s or j.get(\"part\") != p or", "if j.get(\"part\") != p or", "сид json не сверяется"),
    ("J07", "or j.get(\"part\") != p or j.get(\"scale\") != 1:", "or j.get(\"scale\") != 1:", "часть json не сверяется"),
    ("J08", "j.get(\"scale\") != 1: bad.append", "j.get(\"scale\") not in (1, 4): bad.append", "масштаб 4 допустим"),
    ("J09", "if \"ИЗМЕНЁН\" in lk or \"ОТЛИЧАЕТСЯ\" in lk or f\"как в {reg}\" not in lk:", "if \"ИЗМЕНЁН\" in lk or \"ОТЛИЧАЕТСЯ\" in lk:", "REG в замке задания не сверяется"),
    ("J10", "if \"ИЗМЕНЁН\" in lk or \"ОТЛИЧАЕТСЯ\" in lk or f\"как в {reg}\" not in lk:", "if \"ОТЛИЧАЕТСЯ\" in lk or f\"как в {reg}\" not in lk:", "«ИЗМЕНЁН» не ищется"),
    ("J11", "if \"ИЗМЕНЁН\" in lk or \"ОТЛИЧАЕТСЯ\" in lk or f\"как в {reg}\" not in lk:", "if \"ИЗМЕНЁН\" in lk or f\"как в {reg}\" not in lk:", "«ОТЛИЧАЕТСЯ» не ищется"),
    ("J12", "sys.exit(1 if bad else 0)\nPY\npython3 kid/ladder_read.py", "sys.exit(0)\nPY\npython3 kid/ladder_read.py", "сверка не останавливает"),
    ("J13", "v[\"verdict\"] if b3[\"gates_applied\"] else \"нет вердикта", "v[\"verdict\"] if b3[\"gates_applied\"] or True else \"нет вердикта", "печать вердикта без ворот"),
    ("J14", "python3 kid/test_ladder_read_r4.py kid > \"$OUT/test_ladder_read_r4.txt\" 2>&1\n", "", "r4 не гоняется в сводке"),
    ("J15", "for f in __LOCK__ tools/raw_status.py tools/test_raw_status.py; do", "for f in __LOCK__; do", "raw_status вне замка сводки"),
    ("J16", "    for p in (\"lifeA\", \"lifeB\", \"cause\"):\n        d = f\"gha_out/ladder_t{s}_{p}\"", "    for p in (\"lifeA\", \"lifeB\"):\n        d = f\"gha_out/ladder_t{s}_{p}\"", "json «причины» не сверяются"),
    ("J17", "for s in range(1000, 1060):\n    for p in (\"lifeA\", \"lifeB\", \"cause\"):\n        d = f\"gha_out", "for s in range(1000, 1059):\n    for p in (\"lifeA\", \"lifeB\", \"cause\"):\n        d = f\"gha_out", "последний сид не сверяется"),
    ("J18", "set -euo pipefail\nOUT=\"$(realpath \"$1\")\"; REG=__REG__; E=__E__", "set -eu\nOUT=\"$(realpath \"$1\")\"; REG=__REG__; E=__E__", "сводка без pipefail"),
    ("J19", "for f in __LOCK__; do\n  if git diff --quiet \"$REG\" -- \"$f\"", "for f in __LOCK__; do\n  if git diff --quiet HEAD -- \"$f\"", "замок задания против HEAD"),
    ("J20", "if not os.path.exists(f): continue", "if not os.path.exists(f): break", "пропуск файла обрывает сид"),
    ("J21", "        f\"{E}/PREREG-LADDER-01.md {E}/exclusions_pilot.json", "        f\"{E}/PREREG-LADDER-01.md", "exclusions_pilot.json вне замка"),
    ("J22", "if cmp -s \"$0\" \"$G/ladder_t${SEED}_${PART}.sh\"; then", "if cmp -s \"$0\" \"$G/ladder_t${SEED}_${PART}.sh\" || true; then", "самосверка задания не останавливает"),
]
