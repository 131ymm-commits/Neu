"""Задания пилота REG32-01 (README §5): на сид 90–99 — два задания, ветви каждого параллельно на одной машине (пары сида — на одном
процессоре: повтор на разных машинах GitHub не бит в бит, ERRORS № 406): A — base, reg, regshuf, regb; B — base2, think, thinkpre
(base2 = base: опора ветвей шагов на машине B и повтор base между машинами). И задание сводки. Пишет файлы в папку <куда>;
в gha_par/ их копирую только после раунда проверяющего «замысел».
python3 experiments/2026-12-16_REG32-01/jobs/make_pilot.py <полный хеш коммита кода> <куда> [--steps 1000000]"""
import os, sys

SEEDS = range(90, 100)
JOBS = {"p": ("base", "reg", "regshuf", "regb"), "q": ("base2", "think", "thinkpre")}  # задание A — reg32_pNN, B — reg32_qNN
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
for s in {seeds}; do for f in {need}; do [ -f "$f" ] || {{ echo "нет $f — задание остановлено"; exit 1; }}; done; done
python3 kid/reg32_read.py "$OUT/pilot_sum.json" {dirs} | tee "$OUT/pilot_sum.txt"
"""


def main(code, out, steps):
    assert len(code) == 40 and all(c in "0123456789abcdef" for c in code), "нужен полный хеш коммита"
    os.makedirs(out, exist_ok=True); lock = " ".join(LOCK)
    for j, arms in JOBS.items():
        for s in SEEDS:
            open(os.path.join(out, f"reg32_{j}{s}.sh"), "w").write(SEED.format(what=f"пилот, сид {s}, задание {'A' if j == 'p' else 'B'}: ветви {', '.join(arms)} на одной машине",
                                                                              steps=steps, code=code, lock=lock, arms=" ".join(arms), s=s))
    dirs = " ".join(f"gha_out/reg32_{j}{s}/runs" for j in JOBS for s in SEEDS)
    need = " ".join(f"gha_out/reg32_{j}$s/runs/{a}_s$s.json" for j, arms in JOBS.items() for a in arms)
    open(os.path.join(out, "reg32_pilot_sum.sh"), "w").write(SUM.format(what=f"сводка пилота (после всех {len(JOBS) * len(SEEDS)} заданий сидов)", steps=steps, code=code, lock=lock,
                                                                        need=need, seeds=" ".join(map(str, SEEDS)), dirs=dirs))
    for f in os.listdir(out): os.chmod(os.path.join(out, f), 0o755)
    print(f"заданий: {len(JOBS) * len(SEEDS)} ({len(SEEDS)} сидов × {len(JOBS)}) + сводка → {out}")


if __name__ == "__main__":
    a = sys.argv[1:]; st = int(a[a.index("--steps") + 1]) if "--steps" in a else 1000000
    main(a[0], a[1], st)
