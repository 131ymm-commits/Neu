#!/bin/bash
# CHILD-03: создаёт задания теста gha_par/child03_test_<k>.sh (10 частей по 198 прогонов). Запускать только после коммита регистрации:
#   bash experiments/2026-11-30_CHILD-03/make_test_jobs.sh <хеш коммита регистрации>
# Каждое задание проверяет, что код мира и состав задач совпадают с регистрацией (git diff против её коммита), и считает в копии каталога.
# Частей 10, а не 9: на сид приходится 99 заданий, и при 9 частях каждая часть считала бы одни и те же 11 клеток (задача, ветвь) на всех сидах —
# раннер совпал бы с клеткой (совет 81, п. 14). При 10 частях каждая клетка делит свои 20 сидов поровну между частями: по два сида в каждой.
set -euo pipefail
REG="$1"; N=10
[[ "$REG" =~ ^[0-9a-f]{7,40}$ ]] || { echo "нужен хеш коммита регистрации, а не «$REG»"; exit 1; }
for k in $(seq 0 $((N - 1))); do cat > gha_par/child03_test_$k.sh <<EOF
#!/bin/bash
# CHILD-03: тест, часть $k из $N (сиды 160–179; блок А — T1–T6, блок Б — T7–T9; 11 ветвей: 1980 прогонов на $N частей по 198). Регистрация — коммит $REG.
set -euo pipefail
OUT="\$(realpath "\$1")"; K=$k; N=$N; REG=$REG
E=experiments/2026-11-30_CHILD-03
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -m pip install -q numpy==2.5.3
python3 -c "import numpy, platform; print('версии: python', platform.python_version(), 'numpy', numpy.__version__)" | tee "\$OUT/versions.txt"
{ echo "начало: \$(date -u +%H:%M:%S)"; echo "процессоров: \$(grep -c ^processor /proc/cpuinfo)"; lscpu | grep 'Model name' || true; echo "GITHUB_SHA=\${GITHUB_SHA:-?} GITHUB_RUN_ID=\${GITHUB_RUN_ID:-?}"; sha256sum \$E/child03.py \$E/run_child03.py \$E/evo01.py \$E/evo02.py \$E/evo03.py \$E/evo04.py \$E/truth.py \$E/tasks_selected.json; } | tee "\$OUT/machine.txt"
git cat-file -e "\$REG^{commit}" || { echo "нет коммита регистрации \$REG — задание остановлено" | tee -a "\$OUT/steps.txt"; exit 1; }; echo "коммит регистрации есть: \$REG" | tee -a "\$OUT/steps.txt"
git diff --quiet "\$REG" -- "\$E/job_lib.sh" || { echo "job_lib.sh ИЗМЕНЁН после регистрации" | tee -a "\$OUT/steps.txt"; exit 1; }
source "\$E/job_lib.sh"
check_registered "\$REG" "\$E" job_lib.sh child03.py run_child03.py evo01.py evo02.py evo03.py evo04.py truth.py tasks_selected.json || exit 1
W=\$(mktemp -d); cp -r "\$E/." "\$W/"; cd "\$W"
T0=\$(date +%s); python3 run_child03.py test \$K \$N "\$W/runs" > "\$OUT/run.log" 2>&1 && c=0 || c=\$?; echo "run_child03.py test \$K \$N: код \$c, \$(( \$(date +%s) - T0 )) с" | tee -a "\$OUT/steps.txt"
tar --sort=name --mtime='2026-11-30 00:00Z' --owner=0 --group=0 --numeric-owner -cf - runs | gzip -n > "\$OUT/runs.tar.gz"
echo "файлов прогона: \$(ls runs | wc -l); sha256 архива: \$(sha256sum < "\$OUT/runs.tar.gz" | cut -c1-64)" | tee -a "\$OUT/steps.txt"
check_runs_code "\$W/runs" "\$W" && cc=0 || cc=\$?; c=\$(( c || cc ))
echo "конец: \$(date -u +%H:%M:%S)" | tee -a "\$OUT/machine.txt"
exit \$c
EOF
done
ls gha_par/child03_test_*.sh
