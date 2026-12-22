"""LADDER-01: задания теста (сиды 1000–1059 × lifeA, lifeB, cause) и задание сводки. python3 gen_test_jobs.py <REG> <папка>
Шаблоны — с подстановкой __REG__, __E__, __LOCK__, __SEED__, __PART__ (без str.format: в коде на Python свои фигурные скобки)."""
import os, sys
REG, OUTD = sys.argv[1], sys.argv[2]; os.makedirs(OUTD, exist_ok=True)
assert len(REG) == 40 and all(c in "0123456789abcdef" for c in REG), "REG — полный хеш коммита"
E = "experiments/2026-12-15_LADDER-01"
LOCK = ("kid/ladder.py kid/kid2.py kid/gru.py kid/tstat.py kid/ladder_read.py kid/test_ladder.py kid/test_ladder_wiring.py kid/test_ladder_read.py "
        "kid/test_ladder_read_r4.py kid/test_ladder_read_r5.py kid/ladder_hidden_check.py kid/test_ladder_hidden_check.py kid/test_ladder_hidden_check_r5.py "
        f"{E}/PREREG-LADDER-01.md {E}/exclusions_pilot.json {E}/jobs_test/gen_test_jobs.py {E}/jobs_test/test_gen_test_jobs.py")
# генератор — в замке (проверяющий, р4 № 4); проверка р5 кода сводки, проверка файла области 4 и стенд генератора — тоже (р5 № 1, 2, 6, 12)
JOB = r'''#!/bin/bash
# LADDER-01, тест: сид __SEED__, часть «__PART__». Регистрация — коммит __REG__ (__E__/PREREG-LADDER-01.md).
# До счёта — самопроверки и проверки проверяющего; файлы кода, сводки, проверок и PREREG сверяются с коммитом регистрации.
set -euo pipefail
OUT="$(realpath "$1")"; REG=__REG__
pip install -q numpy==2.5.5
{ echo "numpy $(python3 -c 'import numpy; print(numpy.__version__)')"; echo "ядер $(nproc --all)"; lscpu | grep -m1 'Model name' || true; git rev-parse HEAD; echo "начало $(date -u +%FT%TZ)"; } | tee "$OUT/revision.txt"
echo "замок: попытка $(date -u +%FT%TZ)" | tee "$OUT/lock.txt"  # замок — только этой попытки; прежняя — в истории git (проверяющий, р5 № 4)
git cat-file -e "$REG^{commit}" || { echo "нет коммита регистрации $REG — задание остановлено" | tee -a "$OUT/lock.txt"; exit 1; }
for f in __LOCK__; do
  if git diff --quiet "$REG" -- "$f"; then echo "$f — как в $REG" | tee -a "$OUT/lock.txt"; else echo "$f ИЗМЕНЁН после $REG — задание остановлено" | tee -a "$OUT/lock.txt"; exit 1; fi
done
# само задание — как из генератора регистрации (сид, часть, аргументы ladder.py, порядок проверок); имя — то же, что из генератора:
# сводка читает только gha_out/ladder_t<сид>_<часть>/, поэтому повтор — под тем же именем (PREREG §2; рецепт — jobs_test/README.md; проверяющий, р5 № 5)
SEED=__SEED__; PART=__PART__; G="$(mktemp -d)"; python3 __E__/jobs_test/gen_test_jobs.py "$REG" "$G" > /dev/null
[ "$(basename "$0")" = "ladder_t${SEED}_${PART}.sh" ] || { echo "имя задания $(basename "$0") — не ladder_t${SEED}_${PART}.sh — остановлено" | tee -a "$OUT/lock.txt"; exit 1; }
if cmp -s "$0" "$G/ladder_t${SEED}_${PART}.sh"; then echo "задание — как из генератора $REG" | tee -a "$OUT/lock.txt"; else echo "задание ОТЛИЧАЕТСЯ от генератора $REG — остановлено" | tee -a "$OUT/lock.txt"; exit 1; fi
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 kid/test_ladder.py > "$OUT/test_ladder.txt"
python3 kid/test_ladder_wiring.py kid > "$OUT/test_ladder_wiring.txt"
python3 kid/ladder_read.py --selftest > "$OUT/ladder_read_selftest.txt"
# test_ladder_read.py, test_ladder_read_r4.py и test_ladder_read_r5.py проверяют код сводки — они в задании сводки, не здесь (проверяющий, р4 № 6)
python3 kid/ladder.py __PART__ __SEED__ "$OUT/__PART__.json" 1 4
echo "конец $(date -u +%FT%TZ)" | tee -a "$OUT/revision.txt"
'''
SUM = r'''#!/bin/bash
# LADDER-01, сводка теста (регистрация — коммит __REG__; PREREG §2). Вход — json 180 заданий gha_out/ladder_t{1000..1059}_{lifeA,lifeB,cause}/.
# Вердикты — поля decision_b2 и decision_b3; остальное — описательно. Списки задач — exclusions_pilot.json (не пересчитываются).
set -euo pipefail
OUT="$(realpath "$1")"; REG=__REG__; E=__E__
pip install -q numpy==2.5.5
{ echo "numpy $(python3 -c 'import numpy; print(numpy.__version__)')"; echo "ядер $(nproc --all)"; lscpu | grep -m1 'Model name' || true; git rev-parse HEAD; } | tee "$OUT/revision.txt"
git cat-file -e "$REG^{commit}" || { echo "нет коммита регистрации $REG — задание остановлено" | tee "$OUT/lock.txt"; exit 1; }
for f in __LOCK__ tools/raw_status.py tools/test_raw_status.py; do
  if git diff --quiet "$REG" -- "$f"; then echo "$f — как в $REG" | tee -a "$OUT/lock.txt"; else echo "$f ИЗМЕНЁН после $REG — задание остановлено" | tee -a "$OUT/lock.txt"; exit 1; fi
done
G="$(mktemp -d)"; python3 $E/jobs_test/gen_test_jobs.py "$REG" "$G" > /dev/null
if cmp -s "$0" "$G/ladder_test_sum.sh"; then echo "задание сводки — как из генератора $REG" | tee -a "$OUT/lock.txt"; else echo "задание сводки ОТЛИЧАЕТСЯ от генератора $REG — остановлено" | tee -a "$OUT/lock.txt"; exit 1; fi
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 tools/test_raw_status.py > "$OUT/test_raw_status.txt" 2>&1
python3 kid/ladder_read.py --selftest > "$OUT/ladder_read_selftest.txt" 2>&1
python3 kid/test_ladder_read.py kid > "$OUT/test_ladder_read.txt" 2>&1
python3 kid/test_ladder_read_r4.py kid > "$OUT/test_ladder_read_r4.txt" 2>&1
python3 kid/test_ladder_read_r5.py kid > "$OUT/test_ladder_read_r5.txt" 2>&1
L=(); C=(); miss=()
for s in $(seq 1000 1059); do
  ok=1; for p in lifeA lifeB; do f="gha_out/ladder_t${s}_${p}/${p}.json"; [ -f "$f" ] || { ok=0; miss+=("$f"); }; done
  if [ $ok = 1 ]; then L+=("gha_out/ladder_t${s}_lifeA/lifeA.json" "gha_out/ladder_t${s}_lifeB/lifeB.json"); fi
  f="gha_out/ladder_t${s}_cause/cause.json"; if [ -f "$f" ]; then C+=("$f"); else miss+=("$f"); fi
done
{ echo "файлов: life ${#L[@]}, cause ${#C[@]}"; echo "нет: ${#miss[@]}"; printf '%s\n' "${miss[@]}"; } | tee -a "$OUT/lock.txt"
# json и замки заданий: сид, часть и масштаб 1 в json — как в пути и в задании; замок задания — с тем же REG и без изменённых файлов (проверяющий, р4 № 4)
python3 - "$REG" <<'PY' | tee -a "$OUT/lock.txt"
import json, os, sys
reg = sys.argv[1]; bad = []
for s in range(1000, 1060):
    for p in ("lifeA", "lifeB", "cause"):
        d = f"gha_out/ladder_t{s}_{p}"; f = f"{d}/{p}.json"
        if not os.path.exists(f): continue
        j = json.load(open(f))
        if j.get("seed") != s or j.get("part") != p or j.get("scale") != 1: bad.append(f"{f}: сид {j.get('seed')}, часть {j.get('part')}, масштаб {j.get('scale')}")
        lk = open(f"{d}/lock.txt", encoding="utf-8").read() if os.path.exists(f"{d}/lock.txt") else ""
        if "ИЗМЕНЁН" in lk or "ОТЛИЧАЕТСЯ" in lk or f"как в {reg}" not in lk: bad.append(f"{d}/lock.txt: замок не {reg}")
print("сверка json и замков заданий:", "да" if not bad else "НЕТ"); print("\n".join(bad))
sys.exit(1 if bad else 0)
PY
python3 kid/ladder_read.py --life "${L[@]}" --cause "${C[@]}" --fixed-exclusions $E/exclusions_pilot.json --json "$OUT/test_sum.json" > /dev/null
python3 - "$OUT" <<'PY' | tee "$OUT/verdicts.txt"
import json, sys
d = json.load(open(sys.argv[1] + "/test_sum.json"))
print("сиды «жизни»:", len(d["seeds_life"]), "; «причины»:", len(d["seeds_cause"]))
for arm, v in d["decision_b2"].items(): print("В2", arm, v["verdict"], "провалы", v["fail"], "ворота", v["gates_failed"])
b3 = d["decision_b3"]; print("В3 ворота: применены", b3["gates_applied"], "; провалы", b3["gates_failed"])
for nm, v in b3["hyp"].items(): print("В3", nm, v["verdict"] if b3["gates_applied"] else "нет вердикта (ворота В3 не применены, PREREG §3.3)", "p_X", v["p_X"])
PY
python3 - "$OUT" <<'PY' | tee "$OUT/job_minutes.txt"
import json, sys, datetime as dt
o = sys.argv[1]; per = {}; bad = []
for s in range(1000, 1060):
    for p in ("lifeA", "lifeB", "cause"):
        try:
            L = open(f"gha_out/ladder_t{s}_{p}/revision.txt", encoding="utf-8").read().splitlines()
            t = {k: dt.datetime.strptime(ln.split()[1], "%Y-%m-%dT%H:%M:%SZ") for ln in L for k in ("начало", "конец") if ln.startswith(k + " ")}
            per[f"{s}|{p}"] = round((t["конец"] - t["начало"]).total_seconds() / 60, 2)
        except Exception as e: bad.append(f"{s}|{p}: {type(e).__name__}")
tot = round(sum(per.values()) / 60, 2); json.dump({"per_job_min": per, "missing": bad, "total_h": tot}, open(f"{o}/job_minutes.json", "w"), ensure_ascii=False, indent=1)
print("заданий со временем:", len(per), "; без:", len(bad), "; сумма (конец − начало):", tot, "ч")
PY
echo "сводка: $OUT/test_sum.json"
'''
sub = lambda t, **kw: __import__("functools").reduce(lambda a, kv: a.replace(f"__{kv[0]}__", str(kv[1])), kw.items(), t)
n = 0
for seed in range(1000, 1060):
    for part in ("lifeA", "lifeB", "cause"):
        open(os.path.join(OUTD, f"ladder_t{seed}_{part}.sh"), "w", encoding="utf-8").write(sub(JOB, REG=REG, E=E, LOCK=LOCK, SEED=seed, PART=part)); n += 1
open(os.path.join(OUTD, "ladder_test_sum.sh"), "w", encoding="utf-8").write(sub(SUM, REG=REG, E=E, LOCK=LOCK))
left = [f for f in os.listdir(OUTD) if any(f"__{k}__" in open(os.path.join(OUTD, f), encoding="utf-8").read() for k in ("REG", "E", "LOCK", "SEED", "PART"))]
assert not left, f"неподставленные метки: {left[:3]}"
print("заданий:", n, "+ сводка")
