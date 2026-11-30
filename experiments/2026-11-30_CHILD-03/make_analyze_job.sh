#!/bin/bash
# CHILD-03: создаёт задание анализа теста gha_par/child03_test_analyze.sh из шаблона test_analyze_job.sh.tmpl, подставляя хеш коммита регистрации.
# Запускать только когда в ветке есть вывод всех десяти частей теста:  bash experiments/2026-11-30_CHILD-03/make_analyze_job.sh <хеш коммита регистрации>
set -euo pipefail
REG="$1"; H="$(dirname "$(realpath "$0")")"
[[ "$REG" =~ ^[0-9a-f]{7,40}$ ]] || { echo "нужен хеш коммита регистрации, а не «$REG»"; exit 1; }
git cat-file -e "$REG^{commit}" || { echo "в репозитории нет коммита $REG"; exit 1; }
for k in 0 1 2 3 4 5 6 7 8 9; do grep -q '^конец:' "gha_out/child03_test_$k/machine.txt" || { echo "нет вывода части $k теста"; exit 1; }; done
sed "s/REG_HASH/$REG/g" "$H/test_analyze_job.sh.tmpl" > gha_par/child03_test_analyze.sh
grep -q REG_HASH gha_par/child03_test_analyze.sh && { echo "заглушка осталась"; exit 1; }
bash -n gha_par/child03_test_analyze.sh && echo "gha_par/child03_test_analyze.sh: регистрация $REG"
