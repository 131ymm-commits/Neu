#!/bin/bash
# CHILD-03: создаёт задание таблиц отчёта gha_par/child03_report.sh из шаблона report_job.sh.tmpl, подставляя хеш коммита регистрации.
# Запускать только когда в ветке есть вывод анализа теста:  bash experiments/2026-11-30_CHILD-03/make_report_job.sh <хеш коммита регистрации>
set -euo pipefail
REG="$1"; H="$(dirname "$(realpath "$0")")"
[[ "$REG" =~ ^[0-9a-f]{7,40}$ ]] || { echo "нужен хеш коммита регистрации, а не «$REG»"; exit 1; }
git cat-file -e "$REG^{commit}" || { echo "в репозитории нет коммита $REG"; exit 1; }
grep -q '^конец:' gha_out/child03_test_analyze/machine.txt || { echo "нет вывода анализа теста"; exit 1; }
sed "s/REG_HASH/$REG/g" "$H/report_job.sh.tmpl" > gha_par/child03_report.sh
grep -q REG_HASH gha_par/child03_report.sh && { echo "заглушка осталась"; exit 1; }
bash -n gha_par/child03_report.sh && echo "gha_par/child03_report.sh: регистрация $REG"
