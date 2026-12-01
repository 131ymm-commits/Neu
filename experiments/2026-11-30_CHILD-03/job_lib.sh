#!/bin/bash
# CHILD-03: общие проверки заданий теста, анализа и отчёта (совет 81, пп. 17–19). Подключается через source после того, как сам этот файл сверен с регистрацией.
# Все функции пишут строки в "$OUT/steps.txt" и возвращают ненулевой код при отказе.

# check_registered <коммит регистрации> <каталог опыта> <файл>... — каждый файл есть в коммите регистрации и в рабочем каталоге и совпадает с ним
check_registered() {
  local reg="$1" e="$2" f; shift 2
  git cat-file -e "$reg^{commit}" 2>/dev/null || { echo "нет коммита регистрации $reg — задание остановлено (не подставлен хеш?)" | tee -a "$OUT/steps.txt"; return 1; }
  for f in "$@"; do
    [ -f "$e/$f" ] || { echo "$f — нет в рабочем каталоге" | tee -a "$OUT/steps.txt"; return 1; }
    git cat-file -e "$reg:$e/$f" 2>/dev/null || { echo "$f — нет в коммите регистрации" | tee -a "$OUT/steps.txt"; return 1; }
    if git diff --quiet "$reg" -- "$e/$f"; then echo "$f — как в регистрации" | tee -a "$OUT/steps.txt"; else echo "$f ИЗМЕНЁН после регистрации" | tee -a "$OUT/steps.txt"; return 1; fi
  done
}

# check_runs_code <каталог прогонов> <каталог с кодом мира> — поле code у всех прогонов равно хешу кода мира в этом каталоге (п. 18)
check_runs_code() {
  python3 - "$1" "$2" <<'PY' | tee -a "$OUT/steps.txt"; return "${PIPESTATUS[0]}"
import glob, json, os, sys
sys.path.insert(0, sys.argv[2]); import child03
want = child03.code_hash(); codes = {}
for f in glob.glob(os.path.join(sys.argv[1], '*.json')):
    c = json.load(open(f)).get('code'); codes[c] = codes.get(c, 0) + 1
ok = bool(codes) and set(codes) == {want}
print(('код прогонов совпадает с кодом мира в каталоге' if ok else 'код прогонов НЕ совпадает с кодом мира в каталоге') + f': прогоны {codes}, каталог {want}')
sys.exit(0 if ok else 1)
PY
}

# print_sums <файл>... — суммы вывода задания анализа в steps.txt; check_sums <steps.txt задания анализа> <файл>... — сверка в задании отчёта (п. 19)
print_sums() { local f; for f in "$@"; do echo "sha256 вывода: $(basename "$f") $(sha256sum < "$f" | cut -c1-64)" | tee -a "$OUT/steps.txt"; done; }
check_sums() {
  local steps="$1" f want have; shift
  for f in "$@"; do
    want=$(grep "^sha256 вывода: $(basename "$f") " "$steps" | tail -1 | cut -d' ' -f4); have=$(sha256sum < "$f" | cut -c1-64)
    if [ -n "$want" ] && [ "$want" = "$have" ]; then echo "$(basename "$f") — сумма как в задании анализа" | tee -a "$OUT/steps.txt"; else echo "$(basename "$f") — сумма НЕ сходится с заданием анализа" | tee -a "$OUT/steps.txt"; return 1; fi
  done
}
