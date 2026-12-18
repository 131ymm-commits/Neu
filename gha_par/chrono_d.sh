#!/bin/bash
# Волна chrono (KIDLAB-01; поиск апгрейдов 15.12, № 36; поручение автора 13.12: «Каждый день в 12-00 проводит поиск в интернете и анализ апгрейдов»):
# задание проверки до регистрации. Обучения нет, кроме заглушек в 6 дней по 3200 шагов.
# Зачем: числа регистрации — мощность из пилота MATMUL-2 и ms60, мутанты сводки (убито / всего) — из лога раннера, а не из сессии;
# заглушки: база = код пилота 834cf39e (журнал бит в бит, итог — по полям пилота), ветви chrono и chronoc запускаются,
# сводка на настоящем json заглушки — замок (сиды не все, день не 800), но не «малыш не тот»; CFG_REG сводки сверен с lab.py. План — docs/2026-12-15_kid_chrono.md.
set -euo pipefail
OUT="$(realpath "$1")"
pip install -q numpy==2.5.5
{ echo "numpy $(python3 -c 'import numpy; print(numpy.__version__)')"; echo "ядер $(nproc --all)"; lscpu | grep -m1 'Model name' || true; git rev-parse HEAD; } | tee "$OUT/revision.txt"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 kid/tstat.py | tee "$OUT/tstat.txt"
python3 kid/test_matmul_tasks.py | tee "$OUT/test_matmul_tasks.txt"
python3 kid/chrono_read.py --selftest | tee "$OUT/read_selftest.txt"
{ time python3 kid/chrono_read_mutants.py --jobs 4; } > "$OUT/mutants.txt" 2>&1 || echo "МУТАНТЫ: есть живые или правка неприменима" >> "$OUT/mutants.txt"
cat "$OUT/mutants.txt"
# мощность: пилот MATMUL-2 и ms60 — две близкие ветви на сидах 90–99
python3 kid/chrono_power.py gha_out/matmul2_pilot_a gha_out/matmul2_pilot_b gha_out/matmul2_pilot_c \
  --ms60 gha_out/matmul2_x_ms60_a gha_out/matmul2_x_ms60_b gha_out/matmul2_x_ms60_c --json "$OUT/power.json" | tee "$OUT/power.txt"
# заглушки: нынешний код (три ветви) и код пилота (база), сид 98, 6 дней по 3200 шагов, на этой машине
export KID_TASKS=matmul LAB_DAY=3200 LAB_PAR=1
for b in base:g7_msb_df chrono:g7_msb_df_chrono chronoc:g7_msb_df_chronoc; do
  python3 kid/lab.py "${b#*:}" 98 98 6 "$OUT/stub/${b%%:*}" | tee -a "$OUT/stub.txt"
done
PC="$(mktemp -d)"; git archive 834cf39ed42cd5a724b65428e484d5964bba69a5 kid | tar -x -C "$PC"
( cd "$PC" && python3 kid/lab.py g7_msb_df 98 98 6 "$OUT/stub_pilotcode" ) | tee -a "$OUT/stub.txt"
python3 - "$OUT" <<'EOF' | tee "$OUT/stub_check.txt"
import json, sys
O = sys.argv[1]; a = json.load(open(f"{O}/stub_pilotcode/summary_s98.json")); b = json.load(open(f"{O}/stub/base/summary_s98.json"))
log = open(f"{O}/stub_pilotcode/log_s98.jsonl").read() == open(f"{O}/stub/base/log_s98.jsonl").read()
same = {k: b["final"].get(k) == v for k, v in a["final"].items()}
extra = sorted(set(b["final"]) - set(a["final"]))
print("база против кода пилота 834cf39e: журнал бит в бит —", log, "; поля итога пилота совпали —", all(same.values()), "; несовпавшие:", [k for k, v in same.items() if not v], "; лишние поля у нынешнего кода:", extra)
c = json.load(open(f"{O}/stub/chrono/summary_s98.json"))["cfg"]; cc = json.load(open(f"{O}/stub/chronoc/summary_s98.json"))["cfg"]
print("ветви: chrono", c.get("chrono"), c.get("chrono_const"), "| chronoc", cc.get("chrono"), cc.get("chrono_const"), "| база", b["cfg"].get("chrono"))
sys.path.insert(0, "kid"); import lab, chrono_read as cr
print("CFG_REG сводки = {**FULL, **CFG['g7_msb_df']} kid/lab.py —", cr.CFG_REG == {**lab.FULL, **lab.CFG["g7_msb_df"]},
      "; chrono и chronoc в lab.py — CFG_REG и свои ключи —", {**lab.FULL, **lab.CFG["g7_msb_df_chrono"]} == {**cr.CFG_REG, "chrono": 10}
      and {**lab.FULL, **lab.CFG["g7_msb_df_chronoc"]} == {**cr.CFG_REG, "chrono": 10, "chrono_const": 1},
      "; cfg заглушек: база = CFG_REG —", b["cfg"] == cr.CFG_REG, ", расхождений у трёх ветвей —", [cr.cfg_off(x) for x in (b["cfg"], c, cc)])
EOF
# сводка на настоящем json заглушки: сиды не все, день 6 — замок, все исходы None
python3 kid/chrono_read.py "$OUT/stub" --json "$OUT/stub_read.json" --pilot gha_out/matmul2_pilot_a gha_out/matmul2_pilot_b gha_out/matmul2_pilot_c | tee "$OUT/stub_read.txt"
python3 -c "import json,sys; A=json.load(open(sys.argv[1])); w=A['замок']; print('замок на заглушке: причин', len(w), '; «малыш не тот» —', sum('малыш не тот' in x for x in w), '(ждём 0); день или нет сидов —', sum(('день' in x) or ('нет сидов' in x) for x in w), '; Ch0 —', A['база против пилота MATMUL-2'])" "$OUT/stub_read.json" | tee -a "$OUT/stub_read.txt"
