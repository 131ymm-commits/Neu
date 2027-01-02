#!/bin/bash
# SOCIAL-3, проверка сводки после второго раунда проверки кода (15.12.2026; слова автора: «Да, начинай опыт с партнёром»).
# До регистрации. Обучения нет: самопроверки сводки и потолка (знак поправки Монте-Карло с запасом в две ст. ош.), мутанты сводки (187 проверяющего
# и 9 моих к правкам после второго раунда; два эквивалентных — отдельно, --eq),
# сводка на настоящем json сухого прогона gha_out/kpartd/runs (сиды 12–14, детство 3 000, уроки 4 000) — урок ERRORS № 421.
# Зачем: числа для регистрации (мутанты: убито / всего; «МК − перебор») — из лога раннера; замки цепочки на настоящем json.
set -euo pipefail
OUT="$(realpath "$1")"
pip install -q numpy==2.5.5
{ echo "numpy $(python3 -c 'import numpy; print(numpy.__version__)')"; echo "ядер $(nproc --all)"; lscpu | grep -m1 'Model name' || true; git rev-parse HEAD; } | tee "$OUT/revision.txt"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 kid/tstat.py | tee "$OUT/tstat.txt"
python3 kid/partner_ceiling.py --selftest | tee "$OUT/ceiling_selftest.txt"
python3 kid/partner_read.py --selftest | tee "$OUT/read_selftest.txt"
{ time python3 kid/partner_read_mutants.py --jobs 4; } > "$OUT/mutants.txt" 2>&1 || echo "МУТАНТЫ: есть живые или правка неприменима" >> "$OUT/mutants.txt"
cat "$OUT/mutants.txt"
# эквивалентные (в счёт не идут): ожидается, что оба живы — индексы краёв интервала при B = 2000 и 400 те же
python3 kid/partner_read_mutants.py --eq --jobs 2 > "$OUT/mutants_eq.txt" 2>&1 || true
# сводка сухого прогона: шаги и длина детства сухого прогона заданы явно, сиды 12–14
python3 kid/partner_read.py gha_out/kpartd/runs --seeds 12,13,14 --final 4000 --early 1000 --steps1 3000 --ceiling gha_out/kpartd/ceiling.json --json "$OUT/read.json" | tee "$OUT/read.txt"
# замок цепочки на настоящем json: без --steps1 длина детства 3 000 не как в PREREG — все исходы None, «в калибровку: НЕТ»
python3 kid/partner_read.py gha_out/kpartd/runs --seeds 12,13,14 --final 4000 --early 1000 --ceiling gha_out/kpartd/ceiling.json | grep -E '^(замок|шаги|в калибровку|ожиданий)' | tee "$OUT/read_lock.txt"
# без --seeds шаги, отличные от PREREG, сводка не принимает
if python3 kid/partner_read.py gha_out/kpartd/runs --final 4000 > "$OUT/read_noseeds.txt" 2>&1; then echo "ОШИБКА: шаги 4 000 приняты без --seeds" | tee -a "$OUT/read_noseeds.txt"; else echo "без --seeds шаги 4 000 не приняты — как задумано" | tee -a "$OUT/read_noseeds.txt"; fi
