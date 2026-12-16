#!/bin/bash
# LADDER-01, сводка 5 пилота (16.12.2026; прогон 2 — прогон 1 упал на ключе файла исключений, 9097ff60) — числа PREREG после раунда 4 проверяющего (регистрация):
# 1) время проверок кода сводки на раннере (р4 № 6); 2) пилот новым кодом (p_upper точным хвостом — № 1; ворота по неокруглённым
# границам — № 7; ворота В3 — № 3): все прежние ключи сводки 4 — те же, кроме decision_b3 (новые поля ворот) и нового gates_b3;
# 3) мощность В3 у границы утверждения (№ 2): закрытие c* (мощность 0,8 при n = 60) по каждой гипотезе, контроль 0 и на пилотном
# закрытии; 4) мощность ворот В3 (мир без смещения, ковариация пилота). Вход — json 30 заданий пилота (сиды 900–909; в тест не входят).
set -euo pipefail
OUT="$(realpath "$1")"; CODE=0bb13d11a53c9bc069eef49692ec439bef1bedea
pip install -q numpy==2.5.5
{ echo "numpy $(python3 -c 'import numpy; print(numpy.__version__)')"; echo "ядер $(nproc --all)"; lscpu | grep -m1 'Model name' || true; git rev-parse HEAD; } | tee "$OUT/revision.txt"
git cat-file -e "$CODE^{commit}" || { echo "нет коммита кода $CODE — задание остановлено" | tee "$OUT/lock.txt"; exit 1; }
for f in kid/ladder_read.py kid/tstat.py kid/test_ladder_read.py kid/test_ladder_read_r4.py tools/raw_status.py tools/test_raw_status.py experiments/2026-12-15_LADDER-01/exclusions_pilot.json experiments/2026-12-15_LADDER-01/pilot_job_times.json; do
  if git diff --quiet "$CODE" -- "$f"; then echo "$f — как в $CODE" | tee -a "$OUT/lock.txt"; else echo "$f ИЗМЕНЁН после $CODE — задание остановлено" | tee -a "$OUT/lock.txt"; exit 1; fi
done
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
tm() { local o="$1"; shift; local s e rc=0; s=$(date +%s.%N); "$@" > "$o" 2>&1 || rc=$?; e=$(date +%s.%N); python3 -c "print(f'{$e - $s:.1f} с, код выхода $rc')"; }
for x in "ladder_read_selftest:kid/ladder_read.py --selftest" "test_ladder_read:kid/test_ladder_read.py kid" "test_ladder_read_r4:kid/test_ladder_read_r4.py kid"; do
  echo "${x%%:*}: $(tm "$OUT/${x%%:*}.txt" python3 ${x#*:})" | tee -a "$OUT/check_times.txt"
done
echo "test_raw_status: $(tm "$OUT/test_raw_status.txt" python3 tools/test_raw_status.py)" | tee -a "$OUT/check_times.txt"
for f in ladder_read_selftest test_ladder_read test_ladder_read_r4; do grep -q "ИТОГ: всё прошло" "$OUT/$f.txt" || { echo "$f — ЕСТЬ ПРОВАЛЫ, задание остановлено" | tee -a "$OUT/check_times.txt"; exit 1; }; done
echo "самопроверки и проверка проверяющего: всё прошло" | tee -a "$OUT/check_times.txt"
L=(); C=()
for s in $(seq 900 909); do
  for p in lifeA lifeB; do f="gha_out/ladder_p${s}_${p}/${p}.json"; [ -f "$f" ] || { echo "нет $f — задание остановлено" | tee -a "$OUT/lock.txt"; exit 1; }; L+=("$f"); done
  f="gha_out/ladder_p${s}_cause/cause.json"; [ -f "$f" ] || { echo "нет $f — задание остановлено" | tee -a "$OUT/lock.txt"; exit 1; }; C+=("$f")
done
echo "файлов: life ${#L[@]}, cause ${#C[@]}" | tee -a "$OUT/lock.txt"
python3 kid/ladder_read.py --life "${L[@]}" --cause "${C[@]}" --fixed-exclusions experiments/2026-12-15_LADDER-01/exclusions_pilot.json --job-times experiments/2026-12-15_LADDER-01/pilot_job_times.json --json "$OUT/pilot_sum5.json" > /dev/null
python3 - "$OUT" <<'PY' | tee "$OUT/sum4_check.txt"
import json, sys
o = sys.argv[1]; a = json.load(open(f"{o}/pilot_sum5.json")); b = json.load(open("gha_out/ladder_pilot_sum4/pilot_sum4_fx.json"))
diff = sorted(k for k in set(a) | set(b) if json.dumps(a.get(k), sort_keys=True) != json.dumps(b.get(k), sort_keys=True))
print("ключи, отличные от сводки 4 (списки exclusions_pilot.json):", diff)
ok = set(diff) <= {"decision_b2", "decision_b3", "gates_b3"}; print("прочие ключи — бит в бит:", "да" if ok else "НЕТ")
# p при t в сотни: прежний 1 − _cdf (Симпсон) ошибался до ~1e-6, новый — точный хвост (р4 № 1); поэтому p — с допуском 5e-6, остальное — точно
def same_dec(x, y, pkeys):
    bad = []
    for arm in set(x) | set(y):
        u, v = x.get(arm, {}), y.get(arm, {})
        for k in set(u) | set(v):
            if k in pkeys:
                pu, pv = u.get(k), v.get(k)
                if isinstance(pu, dict) and isinstance(pv, dict) and set(pu) == set(pv): bad += [f"{arm}.{k}.{q}" for q in pu if abs(pu[q] - pv[q]) > 5e-6]
                elif not (isinstance(pu, (int, float)) and isinstance(pv, (int, float)) and abs(pu - pv) <= 5e-6): bad.append(f"{arm}.{k}")
            elif json.dumps(u.get(k), sort_keys=True) != json.dumps(v.get(k), sort_keys=True): bad.append(f"{arm}.{k}")
    return bad
b2 = same_dec(a["decision_b2"], b["decision_b2"], ("p_one_sided",)); print("decision_b2 = сводка 4 (p до 5e-6):", "да" if not b2 else f"НЕТ {b2}")
b3 = same_dec(a["decision_b3"]["hyp"], b["decision_b3"]["hyp"], ("p", "p_X")); print("decision_b3.hyp = сводка 4 (p до 5e-6):", "да" if not b3 else f"НЕТ {b3}")
print("decision_b3: ворота применены", a["decision_b3"]["gates_applied"], "; провалы", a["decision_b3"]["gates_failed"])
print("ожидание: на пилоте ворота В3 не применены (LR90alt нет):", "да" if a["decision_b3"]["gates_applied"] is False and a["gates_b3"]["applied"] is False else "НЕТ")
print("gates_b3 (пилот, описательно):", json.dumps(a["gates_b3"], ensure_ascii=False))
sys.exit(0 if ok and not b2 and (not b3 or a["decision_b3"]["gates_failed"]) else 1)
PY
python3 - "$OUT" <<'PY' | tee "$OUT/power_cstar.txt"
import json, math, sys
import numpy as np
sys.path.insert(0, "kid"); import ladder_read as R
o = sys.argv[1]; fx = json.load(open("experiments/2026-12-15_LADDER-01/exclusions_pilot.json"))["exclusions"]  # {"source", "exclusions": {"1": …}} (прогон 1 упал на fx["1"])
Cz = [json.load(open(f"gha_out/ladder_p{s}_cause/cause.json")) for s in range(900, 910)]
L = R.merge_life([json.load(open(f"gha_out/ladder_p{s}_{p}/{p}.json")) for s in range(900, 910) for p in ("lifeA", "lifeB")])
codes1 = Cz[0]["areas"]["1"]; kf = [codes1.index(c) for c in fx["1"]["in_FT"]]
cur = lambda d, nm: next(x for x in d["refs"] + d["arms"] if x["arm"] == nm)["curve"]
G = np.array([R.logk_sym_mean(cur(d, "L_base_L3"), cur(d, "LR90"), kf) for d in Cz]); ref = dict(R.CAUSE_ARMS)
K = {nm: np.array([R.logk_sym_mean(cur(d, nm), cur(d, rf), kf) for d in Cz]) for nm, rf in R.CAUSE_ARMS}
s5 = json.load(open(f"{o}/pilot_sum5.json")); chk = abs(round(float(G.mean()), 4) - s5["gap_L3_logkappa_sym"][0]) < 1e-4
print("сверка: средний разрыв log κ здесь", round(float(G.mean()), 4), "= сводка", s5["gap_L3_logkappa_sym"][0], ":", "да" if chk else "НЕТ")
grid = [round(.5 + .01 * i, 2) for i in range(51)]; res = {"alpha_one_sided": R.ALPHA_B3, "n": 60, "grid": grid, "hyp": {}}
for nm, cn in R.B3_HYP:
    C = K[cn] if cn else None; row = {"control": cn}
    for tag, cc in (("ctl0", 0.), ("ctl_pilot", None)):
        if tag == "ctl_pilot" and C is None: continue
        if cc is None: cc = float(1 - C.mean() / G.mean()); row["control_closure_pilot"] = round(cc, 4)
        pw = [R.power_b3(G, K[nm], C, 60, close_x=c, close_c=cc) for c in grid]
        cs = next((c for c, p in zip(grid, pw) if p >= .8), None)
        row[tag] = {"power": {str(c): round(p, 3) for c, p in zip(grid, pw) if round(c * 10, 6) == round(c * 10) or c == .55 or c == .65 or c == .75},
                    "c_star_0.8": cs, "power_at_half": round(pw[0], 4), "power_at_1": round(pw[-1], 3)}
    # вторая сверка: мощность при закрытии 1 и контроле 0 здесь = power_b3.hyp[X].alt["60"] сводки (те же сид, sims и входы)
    row["check_alt60"] = s5["power_b3"]["hyp"][nm]["alt"]["60"]; chk = chk and abs(row["ctl0"]["power_at_1"] - row["check_alt60"]) < 1e-9
    res["hyp"][nm] = row
    print(nm, "контроль", cn, "| c* (0,8) при контроле 0:", row["ctl0"]["c_star_0.8"], "; мощность при ½:", row["ctl0"]["power_at_half"], "; при 1:", row["ctl0"]["power_at_1"],
          *( ["| при пилотном закрытии контроля", row["control_closure_pilot"], ": c*", row["ctl_pilot"]["c_star_0.8"], "; при 1:", row["ctl_pilot"]["power_at_1"]] if cn else []))
# мощность ворот В3: мир без смещения (нуль — среднее 0; калибровка — отклонение 0), ковариация пилота
# в «причинах» пилота LR90alt нет (ветвь добавлена после пилота, р3) — разброс нуля берём у его замены: R90alt против R90 области 1 «жизни»
# (как проверяющий, р4 № 3, b3_gates_r4.py); на пилоте ворота В3 поэтому не применены, а их мощность — оценка по замене
r1 = lambda d, nm: next(r for r in d["refs"] if r["arm"] == nm and r["area"] == 1)["curve"]
x0 = np.array([R.logk_sym_mean(r1(d, "R90alt"), r1(d, "R90"), kf) for d in L]); e = R.EPS_B3; gp = {"null_source": "R90alt против R90, «жизнь», область 1 (замена LR90alt)"}
gp["null"] = {str(n): round(R.tost_power(np.c_[x0 + e, x0 - e], [e, -e], n), 3) for n in (20, 60)}
for k in (2, 4):
    xk = np.array([R.logk_sym_mean(r1(d, f"R90slow{k}"), r1(d, "R90"), kf) for d in L]) - math.log(k); w = R.RHO_B3 * math.log(k)
    gp[f"slow{k}"] = {str(n): round(R.tost_power(np.c_[xk + w, xk - w], [w, -w], n), 3) for n in (20, 60)}
    gp[f"slow{k}_pilot_dev"] = [round(float(xk.mean()), 4), round(float(xk.std(ddof=1)), 4)]
gp["null_pilot"] = [round(float(x0.mean()), 4), round(float(x0.std(ddof=1)), 4)]
res["gates_b3_power"] = gp; print("мощность ворот В3 (TOST 90 %, мир без смещения):", json.dumps(gp, ensure_ascii=False))
print("сверка: разрыв и мощность при закрытии 1 = сводка (по всем пяти):", "да" if chk else "НЕТ")
json.dump(res, open(f"{o}/power_cstar.json", "w"), ensure_ascii=False, indent=1); sys.exit(0 if chk else 1)
PY
echo "сводка: $OUT/pilot_sum5.json; мощность: $OUT/power_cstar.json"
