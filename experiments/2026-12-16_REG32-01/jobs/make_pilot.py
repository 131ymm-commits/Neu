"""Задания пилота REG32-01 (README §5): по заданию на сид 90–99 — 4 ветви параллельно на одной машине (пары сида — на одном
процессоре: повтор на разных машинах GitHub не бит в бит, ERRORS № 406), и задание сводки. Пишет файлы в папку <куда>;
в gha_par/ их копирую только после раунда проверяющего «замысел».
python3 experiments/2026-12-16_REG32-01/jobs/make_pilot.py <полный хеш коммита кода> <куда> [--steps 1000000]"""
import os, sys

SEEDS = range(90, 100)
ARMS = ("base", "reg", "regshuf", "regb")
LOCK = ("kid/reg32.py", "kid/reg32_read.py", "kid/gru.py", "kid/kid2.py", "kid/subjects.py", "kid/probe32.py", "kid/tstat.py")

HEAD = """#!/bin/bash
# REG32-01, {what} (план — experiments/2026-12-16_REG32-01/README.md §5; задания сделаны генератором jobs/make_pilot.py).
# Пилот: сиды 90–99 в тест не входят; {steps} шагов, H 210, λ голов 0,3. Замок: файлы кода — как в коммите CODE.
set -euo pipefail
OUT="$(realpath "$1")"; CODE={code}
pip install -q numpy
{{ python3 -c "import numpy, sys; print('numpy', numpy.__version__, 'python', sys.version.split()[0])"; echo "ядер $(nproc --all)"; lscpu | grep -m1 'Model name' || true; git rev-parse HEAD; }} | tee "$OUT/revision.txt"
echo "замок: попытка $(date -u +%FT%TZ)" | tee "$OUT/lock.txt"
git cat-file -e "$CODE^{{commit}}" || {{ echo "нет коммита кода $CODE — задание остановлено" | tee -a "$OUT/lock.txt"; exit 1; }}
for f in {lock}; do
  if git diff --quiet "$CODE" -- "$f"; then echo "$f — как в $CODE" | tee -a "$OUT/lock.txt"; else echo "$f ИЗМЕНЁН после $CODE — задание остановлено" | tee -a "$OUT/lock.txt"; exit 1; fi
done
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 TMPDIR="$(mktemp -d)"
"""

SEED = HEAD + """python3 kid/reg32.py --selftest > "$OUT/selftest.txt" 2>&1 || {{ echo "самопроверка не прошла"; cat "$OUT/selftest.txt"; exit 1; }}
tail -1 "$OUT/selftest.txt"
date -u +"жизни с %H:%M:%S UTC"
pids=()
for arm in {arms}; do python3 kid/reg32.py "$OUT/runs" --arm $arm --seeds {s}-{s} --steps {steps} > "$OUT/$arm.txt" 2>&1 & pids+=($!); done
rc=0; for p in "${{pids[@]}}"; do wait "$p" || rc=1; done
date -u +"конец %H:%M:%S UTC"
for arm in {arms}; do cat "$OUT/$arm.txt"; done
[ "$rc" -eq 0 ] || {{ echo "есть упавшая жизнь"; exit 1; }}
"""

SUM = HEAD + """python3 kid/reg32_read.py --selftest > "$OUT/selftest_read.txt" 2>&1 || {{ echo "самопроверка сводки не прошла"; cat "$OUT/selftest_read.txt"; exit 1; }}
tail -1 "$OUT/selftest_read.txt"
for s in {seeds}; do for arm in {arms}; do f="gha_out/reg32_p$s/runs/${{arm}}_s$s.json"; [ -f "$f" ] || {{ echo "нет $f — задание остановлено"; exit 1; }}; done; done
python3 kid/reg32_read.py "$OUT/pilot_sum.json" {dirs} | tee "$OUT/pilot_sum.txt"
"""


def main(code, out, steps):
    assert len(code) == 40 and all(c in "0123456789abcdef" for c in code), "нужен полный хеш коммита"
    os.makedirs(out, exist_ok=True); arms = " ".join(ARMS); lock = " ".join(LOCK)
    for s in SEEDS:
        open(os.path.join(out, f"reg32_p{s}.sh"), "w").write(SEED.format(what=f"пилот, сид {s}: 4 ветви на одной машине", steps=steps, code=code, lock=lock, arms=arms, s=s))
    dirs = " ".join(f"gha_out/reg32_p{s}/runs" for s in SEEDS)
    open(os.path.join(out, "reg32_pilot_sum.sh"), "w").write(SUM.format(what="сводка пилота (после всех 10 заданий сидов)", steps=steps, code=code, lock=lock,
                                                                        arms=arms, seeds=" ".join(map(str, SEEDS)), dirs=dirs))
    for f in os.listdir(out): os.chmod(os.path.join(out, f), 0o755)
    print(f"заданий: {len(SEEDS)} сидов + сводка → {out}")


if __name__ == "__main__":
    a = sys.argv[1:]; st = int(a[a.index("--steps") + 1]) if "--steps" in a else 1000000
    main(a[0], a[1], st)
