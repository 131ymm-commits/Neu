#!/bin/bash
# LADDER-01, второй сухой прогон (16.12.2026; слова автора: «две серии, запускай пилот»). Причина — правка кода по раунду 3 проверяющего
# (ERRORS № 438): поправка Adam двумя скалярами, ветвь LR90alt в «причине», угадывание ood, сводка с новыми мерами.
# Сид 899 (вне пилота и теста), масштаб 1/10. Каждая часть (lifeA, lifeB, cause) — дважды: повтор бит в бит, кроме полей времени.
# Прежний код пилота (CODE_OLD) на тех же частях: новый код обязан дать те же числа бит в бит, кроме времени, новой ветви LR90alt
# и нового поля chance_ood. Время ветвей старого и нового кода — запись для модели времени (поправка te).
set -euo pipefail
OUT="$(realpath "$1")"; CODE=4404a1b0de3045fda0901a04bb498b042ab32141; CODE_OLD=1c7e97b0b395dbfbf1b6be3e0f6f4c9fba282d12
pip install -q numpy==2.5.5
{ echo "numpy $(python3 -c 'import numpy; print(numpy.__version__)')"; echo "ядер $(nproc --all)"; lscpu | grep -m1 'Model name' || true; git rev-parse HEAD; } | tee "$OUT/revision.txt"
for c in "$CODE" "$CODE_OLD"; do git cat-file -e "$c^{commit}" || { echo "нет коммита $c — задание остановлено" | tee "$OUT/lock.txt"; exit 1; }; done
for f in kid/ladder.py kid/kid2.py kid/gru.py kid/tstat.py kid/ladder_read.py kid/test_ladder.py kid/test_ladder_wiring.py kid/test_ladder_read.py; do
  if git diff --quiet "$CODE" -- "$f"; then echo "$f — как в $CODE" | tee -a "$OUT/lock.txt"; else echo "$f ИЗМЕНЁН после $CODE — задание остановлено" | tee -a "$OUT/lock.txt"; exit 1; fi
done
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 kid/test_ladder.py > "$OUT/test_ladder.txt"
python3 kid/test_ladder_wiring.py kid > "$OUT/test_ladder_wiring.txt"
python3 kid/ladder_read.py --selftest > "$OUT/ladder_read_selftest.txt"
python3 kid/test_ladder_read.py kid > "$OUT/test_ladder_read.txt"
for part in lifeA lifeB cause; do
  for rep in a b; do python3 kid/ladder.py $part 899 "$OUT/${part}_${rep}.json" 10 4 | tee -a "$OUT/runs.txt"; done
done
OLD="$(mktemp -d)"; git archive "$CODE_OLD" kid | tar -x -C "$OLD"
for part in lifeA lifeB cause; do (cd "$OLD" && python3 kid/ladder.py $part 899 "$OUT/old_${part}.json" 10 4) | tee -a "$OUT/runs.txt"; done
python3 kid/ladder_read.py --life "$OUT/lifeA_a.json" "$OUT/lifeB_a.json" --cause "$OUT/cause_a.json" --json "$OUT/dry2_sum.json" > /dev/null
python3 - "$OUT" <<'PY' | tee "$OUT/dry_check.txt"
import json, sys
o = sys.argv[1]; bad = 0
def strip(x, new=False):
    if isinstance(x, dict): return {k: strip(v, new) for k, v in x.items() if k != "sec" and not (new and k == "chance_ood")}
    if isinstance(x, list): return [strip(v, new) for v in x if not (new and isinstance(v, dict) and v.get("arm") == "LR90alt" and "area" not in v)]
    return x
def secs(d):
    s = {}
    for key in ("refs", "chains", "noarea", "arms"):
        for r in d.get(key, []): s[f"{key}:{r['arm']}:{r.get('area', '')}"] = r["sec"]
    s["child"] = d["child"]["sec"]
    if "child_nb" in d: s["child_nb"] = d["child_nb"]["sec"]
    return s
for part in ("lifeA", "lifeB", "cause"):
    a, b, old = (json.load(open(f"{o}/{n}.json")) for n in (f"{part}_a", f"{part}_b", f"old_{part}"))
    rep, same = strip(a) == strip(b), strip(a, True) == strip(old)
    bad += (not rep) + (not same)
    print(f"{part}: повтор бит в бит — {'да' if rep else 'НЕТ'}; с прежним кодом {('1c7e97b0')} бит в бит (без LR90alt «причины» и chance_ood) — {'да' if same else 'НЕТ'}")
    print(f"  время задания: новый {a['sec']:.0f} и {b['sec']:.0f} с, прежний {old['sec']:.0f} с; полное задание ≈ {10 * max(a['sec'], b['sec']) / 60:.0f} мин (допуск 170)")
    sn, so = secs(a), secs(old)
    print("  время ветвей, с (новый / прежний):", {k: (round(v), round(so[k]) if k in so else None) for k, v in sorted(sn.items(), key=lambda kv: -kv[1])})
    if part == "cause": print("  LR90alt в «причине»:", [r["arm"] for r in a["refs"]], "; chance_ood есть:", "chance_ood" in a)
print("ИТОГ:", "всё сошлось" if not bad else f"РАСХОЖДЕНИЙ: {bad}")
sys.exit(1 if bad else 0)
PY
