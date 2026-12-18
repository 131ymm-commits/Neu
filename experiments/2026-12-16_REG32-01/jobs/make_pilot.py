"""Задания пилота REG32-01 (README §5): на сид 90–99 — три задания, ветви каждого параллельно на одной машине (пары сида — на одном
процессоре: повтор на разных машинах GitHub не бит в бит, ERRORS № 406): A — base, reg, regshuf, regb; B — base2, think, thinkpre, endmark;
C — base3, reg1, regshuf1, regb1 (λ = 1, р1 № 5). base2 и base3 = base: опоры своих машин и повтор base между машинами.
Задания сидов пишутся в <куда>, сводка — в <куда>/hold: её пушу отдельно, после итогов всех заданий сидов (р1 № 17; neu-par
запускает все изменённые задания пуша разом, а сводка без всех json останавливается).
python3 experiments/2026-12-16_REG32-01/jobs/make_pilot.py <полный хеш коммита кода> <куда> [--steps 1000000] [--mseed 3240]"""
import os, sys

SEEDS = range(90, 100)
JOBS = {"p": ("base", "reg", "regshuf", "regb"), "q": ("base2", "think", "thinkpre", "endmark"), "l": ("base3", "reg1", "regshuf1", "regb1")}  # A — reg32_pNN, B — reg32_qNN, C — reg32_lNN
LOCK = ("kid/reg32.py", "kid/reg32_read.py", "kid/gru.py", "kid/kid2.py", "kid/subjects.py", "kid/probe32.py", "kid/tstat.py",
        "kid/construct_gru.py", "kid/test_reg32_r1.py", "kid/test_reg32_read_r1.py", "kid/test_reg32_boundary_r1.py",
        "kid/test_reg32_r2.py", "kid/test_reg32_read_r2.py",
        "kid/test_reg32_r3.py", "kid/test_reg32_read_r3.py", "experiments/2026-12-16_REG32-01/jobs/test_make_pilot_r3.py")  # р1 № 7–10, р2 № 4, р3 № 4: проверки проверяющего — тоже под замком (16 файлов)

HEAD = """#!/bin/bash
# REG32-01, {what} (план — experiments/2026-12-16_REG32-01/README.md §5; задания сделаны генератором jobs/make_pilot.py).
# Пилот: сиды 90–99 в тест не входят; {steps} шагов, H 210, λ голов 0,3 (ветви reg1, regshuf1, regb1 — 1,0), зерно мерных наборов {mseed}.
# Замок: файлы кода и проверок — как в коммите CODE. numpy закреплён (р1 № 19).
set -euo pipefail
OUT="$(realpath "$1")"; CODE={code}
pip install -q numpy==2.5.5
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
python3 kid/test_reg32_r1.py > "$OUT/test_r1.txt" 2>&1 || {{ echo "проверка проверяющего (р1) не прошла"; cat "$OUT/test_r1.txt"; exit 1; }}
tail -1 "$OUT/test_r1.txt"
python3 kid/test_reg32_r2.py > "$OUT/test_r2.txt" 2>&1 || {{ echo "проверка проверяющего (р2) не прошла"; cat "$OUT/test_r2.txt"; exit 1; }}
tail -1 "$OUT/test_r2.txt"
python3 kid/test_reg32_r3.py > "$OUT/test_r3.txt" 2>&1 || {{ echo "проверка проверяющего (р3) не прошла"; cat "$OUT/test_r3.txt"; exit 1; }}
tail -1 "$OUT/test_r3.txt"
date -u +"жизни с %H:%M:%S UTC"
pids=()
for arm in {arms}; do python3 kid/reg32.py "$OUT/runs" --arm $arm --seeds {s}-{s} --steps {steps} --mseed {mseed} > "$OUT/$arm.txt" 2>&1 & pids+=($!); done
rc=0; for p in "${{pids[@]}}"; do wait "$p" || rc=1; done
date -u +"конец %H:%M:%S UTC"
for arm in {arms}; do cat "$OUT/$arm.txt"; done
[ "$rc" -eq 0 ] || {{ echo "есть упавшая жизнь"; exit 1; }}
"""

SUM = HEAD + """python3 kid/reg32_read.py --selftest > "$OUT/selftest_read.txt" 2>&1 || {{ echo "самопроверка сводки не прошла"; cat "$OUT/selftest_read.txt"; exit 1; }}
tail -1 "$OUT/selftest_read.txt"
for t in test_reg32_read_r1 test_reg32_boundary_r1 test_reg32_read_r2 test_reg32_read_r3; do python3 kid/$t.py > "$OUT/$t.txt" 2>&1 || {{ echo "проверка $t не прошла"; cat "$OUT/$t.txt"; exit 1; }}; tail -1 "$OUT/$t.txt"; done
for s in {seeds}; do for f in {need}; do [ -f "$f" ] || {{ echo "нет $f — задание остановлено"; exit 1; }}; done; done
for s in {seeds}; do for j in p q l; do echo "reg32_$j$s: $(grep -m1 'Model name' gha_out/reg32_$j$s/revision.txt || echo 'процессор не записан')"; done; done | tee "$OUT/machines.txt"  # р3 № 8: строка 11 — рядом с моделями процессоров заданий
python3 kid/reg32_read.py "$OUT/pilot_sum.json" {dirs} --mseed {mseed} | tee "$OUT/pilot_sum.txt"
"""


def main(code, out, steps, mseed=3240):
    assert len(code) == 40 and all(c in "0123456789abcdef" for c in code), "нужен полный хеш коммита"
    os.makedirs(os.path.join(out, "hold"), exist_ok=True); lock = " ".join(LOCK)
    for j, arms in JOBS.items():
        for s in SEEDS:
            open(os.path.join(out, f"reg32_{j}{s}.sh"), "w").write(SEED.format(what=f"пилот, сид {s}, задание {dict(p='A', q='B', l='C')[j]}: ветви {', '.join(arms)} на одной машине",
                                                                              steps=steps, code=code, lock=lock, arms=" ".join(arms), s=s, mseed=mseed))
    dirs = " ".join(f"gha_out/reg32_{j}{s}/runs" for j in JOBS for s in SEEDS)
    need = " ".join(f"gha_out/reg32_{j}$s/runs/{a}_s$s.json" for j, arms in JOBS.items() for a in arms)
    open(os.path.join(out, "hold", "reg32_pilot_sum.sh"), "w").write(SUM.format(what=f"сводка пилота (после всех {len(JOBS) * len(SEEDS)} заданий сидов; пушится отдельно)", steps=steps,
                                                                        code=code, lock=lock, need=need, seeds=" ".join(map(str, SEEDS)), dirs=dirs, mseed=mseed))
    for d in (out, os.path.join(out, "hold")):
        for f in os.listdir(d):
            if f.endswith(".sh"): os.chmod(os.path.join(d, f), 0o755)
    print(f"заданий: {len(JOBS) * len(SEEDS)} ({len(SEEDS)} сидов × {len(JOBS)}) → {out}; сводка → {out}/hold (пушить после итогов всех)")


if __name__ == "__main__":
    a = sys.argv[1:]; st = int(a[a.index("--steps") + 1]) if "--steps" in a else 1000000; ms = int(a[a.index("--mseed") + 1]) if "--mseed" in a else 3240
    main(a[0], a[1], st, ms)
