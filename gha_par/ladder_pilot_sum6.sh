#!/bin/bash
# LADDER-01, сводка 6 пилота (16.12.2026) — числа PREREG после раунда 5 проверяющего (регистрация):
# 1) время и исход проверок на раннере: самопроверка и три проверки кода сводки (р5 № 1, 2 — проверка проверяющего test_ladder_read_r5.py),
#    две проверки файла области 4 (р5 № 12), стенд генератора заданий (р5 № 4–6);
# 2) граница утверждения c* по разрыву (р5 № 3): мир power_b3 со средним разрывом g (ковариация пилота), таблица c*(g) по сетке 0,08–0,40;
# 3) сверка мощности при закрытии 1 и контроле 0 с power_b3 сводки 5 при n = 20, где мощность не насыщена (р5 № 10);
# 4) запас мощности нулевых ворот В3 по разбросу нуля (р5 № 11) и интервалы 90 % и 95 % нуля замены на пилоте (р5 № 8).
# Вход — json 30 заданий пилота (сиды 900–909; в тест не входят) и сводка 5.
set -euo pipefail
OUT="$(realpath "$1")"; CODE=30307740fb97926678276b9b29b85d62809c7393; E=experiments/2026-12-15_LADDER-01
pip install -q numpy==2.5.5
{ echo "numpy $(python3 -c 'import numpy; print(numpy.__version__)')"; echo "ядер $(nproc --all)"; lscpu | grep -m1 'Model name' || true; git rev-parse HEAD; } | tee "$OUT/revision.txt"
echo "замок: попытка $(date -u +%FT%TZ)" | tee "$OUT/lock.txt"
git cat-file -e "$CODE^{commit}" || { echo "нет коммита кода $CODE — задание остановлено" | tee -a "$OUT/lock.txt"; exit 1; }
for f in kid/ladder_read.py kid/tstat.py kid/test_ladder_read.py kid/test_ladder_read_r4.py kid/test_ladder_read_r5.py kid/ladder_hidden_check.py kid/test_ladder_hidden_check.py \
         kid/test_ladder_hidden_check_r5.py tools/raw_status.py tools/test_raw_status.py $E/exclusions_pilot.json $E/jobs_test/gen_test_jobs.py $E/jobs_test/test_gen_test_jobs.py \
         gha_out/ladder_pilot_sum5/pilot_sum5.json gha_out/ladder_pilot_sum5/power_cstar.json; do
  if git diff --quiet "$CODE" -- "$f"; then echo "$f — как в $CODE" | tee -a "$OUT/lock.txt"; else echo "$f ИЗМЕНЁН после $CODE — задание остановлено" | tee -a "$OUT/lock.txt"; exit 1; fi
done
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
tm() { local o="$1"; shift; local s e rc=0; s=$(date +%s.%N); "$@" > "$o" 2>&1 || rc=$?; e=$(date +%s.%N); python3 -c "print(f'{$e - $s:.1f} с, код выхода $rc')"; }
W="$(mktemp -d)"
for x in "ladder_read_selftest:kid/ladder_read.py --selftest" "test_ladder_read:kid/test_ladder_read.py kid" "test_ladder_read_r4:kid/test_ladder_read_r4.py kid" \
         "test_ladder_read_r5:kid/test_ladder_read_r5.py kid" "test_ladder_hidden_check:kid/test_ladder_hidden_check.py kid" "test_ladder_hidden_check_r5:kid/test_ladder_hidden_check_r5.py kid" \
         "test_raw_status:tools/test_raw_status.py" "test_gen_test_jobs:$E/jobs_test/test_gen_test_jobs.py $E/jobs_test/gen_test_jobs.py $W/stand $OUT/stand.json"; do
  echo "${x%%:*}: $(tm "$OUT/${x%%:*}.txt" python3 ${x#*:})" | tee -a "$OUT/check_times.txt"
done
for f in ladder_read_selftest test_ladder_read test_ladder_read_r4 test_ladder_read_r5 test_ladder_hidden_check test_ladder_hidden_check_r5 test_gen_test_jobs; do
  grep -q "ИТОГ: всё прошло" "$OUT/$f.txt" || { echo "$f — ЕСТЬ ПРОВАЛЫ, задание остановлено" | tee -a "$OUT/check_times.txt"; exit 1; }
done
grep -q "^провалов: 0$" "$OUT/test_raw_status.txt" || { echo "test_raw_status — ЕСТЬ ПРОВАЛЫ, задание остановлено" | tee -a "$OUT/check_times.txt"; exit 1; }
echo "проверки: всё прошло" | tee -a "$OUT/check_times.txt"
for s in $(seq 900 909); do for p in lifeA lifeB cause; do f="gha_out/ladder_p${s}_${p}/${p}.json"; [ -f "$f" ] || { echo "нет $f — задание остановлено" | tee -a "$OUT/lock.txt"; exit 1; }; done; done
python3 - "$OUT" <<'PY' | tee "$OUT/power_cstar6.txt"
import json, math, sys
import numpy as np
sys.path.insert(0, "kid"); import ladder_read as R
from tstat import tq
o = sys.argv[1]; fx = json.load(open("experiments/2026-12-15_LADDER-01/exclusions_pilot.json"))["exclusions"]
Cz = [json.load(open(f"gha_out/ladder_p{s}_cause/cause.json")) for s in range(900, 910)]
L = R.merge_life([json.load(open(f"gha_out/ladder_p{s}_{p}/{p}.json")) for s in range(900, 910) for p in ("lifeA", "lifeB")])
codes1 = Cz[0]["areas"]["1"]; kf = [codes1.index(c) for c in fx["1"]["in_FT"]]
cur = lambda d, nm: next(x for x in d["refs"] + d["arms"] if x["arm"] == nm)["curve"]
G = np.array([R.logk_sym_mean(cur(d, "L_base_L3"), cur(d, "LR90"), kf) for d in Cz])
K = {nm: np.array([R.logk_sym_mean(cur(d, nm), cur(d, rf), kf) for d in Cz]) for nm, rf in R.CAUSE_ARMS}
s5 = json.load(open("gha_out/ladder_pilot_sum5/pilot_sum5.json")); pc5 = json.load(open("gha_out/ladder_pilot_sum5/power_cstar.json"))
g0 = float(G.mean()); sg = float(G.std(ddof=1)); n0 = len(G); chk = {}
chk["разрыв = сводка 5"] = abs(round(g0, 4) - s5["gap_L3_logkappa_sym"][0]) < 1e-4
# 1) c*(g) — р5 № 3. Мир power_b3: средний разрыв g, ковариация пилота; меняется только среднее разрыва (G − ḡ + g), как у проверяющего.
lo90 = g0 - tq(.9, n0 - 1) * sg / math.sqrt(n0); lo975 = g0 - tq(.975, n0 - 1) * sg / math.sqrt(n0)
grid_c = [round(.5 + .01 * i, 2) for i in range(51)]; grid_g = [round(.08 + .02 * i, 2) for i in range(17)]
named = [("пилот", g0), ("нижняя одностор. 90 % пилота", lo90), ("¾ пилота", .75 * g0), ("нижняя одностор. 97,5 % пилота", lo975), ("½ пилота", .5 * g0)]
cs_reg = {nm: pc5["hyp"][nm]["ctl0"]["c_star_0.8"] for nm, _ in R.B3_HYP}
res = {"alpha_one_sided": R.ALPHA_B3, "n": 60, "grid_c": grid_c, "g_pilot": round(g0, 4), "g_sd_pilot": round(sg, 4), "c_star_registered": cs_reg, "named": {}, "grid": {}}
def row(g):
    Gs = G if g is None else G - g0 + g; out = {}
    for nm, cn in R.B3_HYP:
        C = K[cn] if cn else None; pw = [R.power_b3(Gs, K[nm], C, 60, close_x=c, close_c=0.) for c in grid_c]
        out[nm] = {"c_star": next((c for c, p in zip(grid_c, pw) if p >= .8), None), "power_at_1": round(pw[-1], 3), "power_at_c_star_registered": None if cs_reg[nm] is None else round(pw[grid_c.index(cs_reg[nm])], 3)}
    return out
for tag, g in named:
    res["named"][tag] = {"g": round(g, 4), "hyp": row(None if tag == "пилот" else g)}
    print(f"{tag} (g = {g:.4f}):", "; ".join(f"{nm} c* {v['c_star']} (мощность при c* регистрации {v['power_at_c_star_registered']})" for nm, v in res["named"][tag]["hyp"].items()))
chk["c* при разрыве пилота = сводка 5"] = all(res["named"]["пилот"]["hyp"][nm]["c_star"] == cs_reg[nm] for nm, _ in R.B3_HYP)
for g in grid_g:
    res["grid"][f"{g:.2f}"] = {nm: v["c_star"] for nm, v in row(g).items()}
print("таблица c*(g), g — средний разрыв log κ теста (сетка 0,08–0,40):"); print("g     " + "  ".join(nm for nm, _ in R.B3_HYP))
for g, r in res["grid"].items(): print(g, "  ".join(f"{str(r[nm]):>6}" for nm, _ in R.B3_HYP))
# 2) сверка мощности при закрытии 1 и контроле 0 с power_b3 сводки 5 при n = 20 (там не насыщено; р5 № 10)
res["check_n20"] = {}
for nm, cn in R.B3_HYP:
    p = round(R.power_b3(G, K[nm], K[cn] if cn else None, 20, close_x=1., close_c=0.), 3); q = s5["power_b3"]["hyp"][nm]["alt"]["20"]
    res["check_n20"][nm] = [p, q]
chk["мощность n = 20 = power_b3 сводки 5"] = all(abs(p - q) < 1e-9 for p, q in res["check_n20"].values())
print("сверка n = 20 (здесь, сводка 5):", res["check_n20"])
# 3) запас нулевых ворот В3 по разбросу нуля (р5 № 11): мир без смещения (среднее нуля 0), ст. откл. ×k к замене R90alt/R90 «жизни»
r1 = lambda d, nm: next(r for r in d["refs"] if r["arm"] == nm and r["area"] == 1)["curve"]
x0 = np.array([R.logk_sym_mean(r1(d, "R90alt"), r1(d, "R90"), kf) for d in L]); e = R.EPS_B3; m0, s0 = float(x0.mean()), float(x0.std(ddof=1))
chk["нуль замены = сводка 5"] = [round(m0, 4), round(s0, 4)] == pc5["gates_b3_power"]["null_pilot"]
Phi = lambda z: .5 * (1 + math.erf(z / math.sqrt(2))); zc = (x0 - m0) / s0; res["null_margin"] = {"null_pilot": [round(m0, 4), round(s0, 4)], "mult": {}}
for k in (1., 1.5, 2., 2.5, 3.):
    xs = zc * s0 * k
    res["null_margin"]["mult"][str(k)] = {str(n): {"sim": round(R.tost_power(np.c_[xs + e, xs - e], [e, -e], n), 3),
                                                   "formula": round(max(0., 2 * Phi(e * math.sqrt(n) / (s0 * k) - tq(.95, n - 1)) - 1), 3)} for n in (20, 60)}
s80 = e * math.sqrt(60) / (tq(.95, 59) + 1.2815515655446004); xs = zc * s80
res["null_margin"]["sd_at_power_0.8_n60"] = {"sd": round(s80, 4), "mult": round(s80 / s0, 2), "sim": round(R.tost_power(np.c_[xs + e, xs - e], [e, -e], 60), 3)}
chk["мощность нуля ×1 = сводка 5"] = all(res["null_margin"]["mult"]["1.0"][str(n)]["sim"] == pc5["gates_b3_power"]["null"][str(n)] for n in (20, 60))
print("запас нуля ворот В3:", json.dumps(res["null_margin"], ensure_ascii=False))
# 4) интервалы нуля замены на пилоте (n = 10): 90 % — решение TOST; 95 % — для сравнения (р5 № 8)
h90 = tq(.95, 9) * s0 / math.sqrt(10); h95 = tq(.975, 9) * s0 / math.sqrt(10)
res["null_pilot_ci"] = {"90": [round(m0 - h90, 4), round(m0 + h90, 4)], "95": [round(m0 - h95, 4), round(m0 + h95, 4)], "inside_eps_90": bool(m0 - h90 > -e and m0 + h90 < e)}
print("нуль замены на пилоте, n = 10:", res["null_pilot_ci"])
res["checks"] = chk; print("сверки:", chk)
json.dump(res, open(f"{o}/power_cstar6.json", "w"), ensure_ascii=False, indent=1); sys.exit(0 if all(chk.values()) else 1)
PY
echo "мощность: $OUT/power_cstar6.json"
