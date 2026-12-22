"""Мощность волны chrono из пилота MATMUL-2 (ворота 1; правило «Пилот и мощность»: архива для этих задач нет — пилот на 10 сидах).
Две ветви на одних сидах 90–99, 800 дней, уроки матриц: g7_msb_df (пилот) и g7_msb_df_ms60 (вторая разведка: ступень новых задач до 60 дней;
по всем клеткам ≈ пилот) — разброс парной разности двух близких ветвей. Меры — как в kid/chrono_read.py (meas).
python3 kid/chrono_power.py ПАПКИ_ПИЛОТА... --ms60 ПАПКИ_MS60... [--json out.json]
Наименьший заметный эффект (80 %, двусторонний 95 %, n = 10): (t₀,₉₇₅ + t₀,₈₀; df 9) · ст. откл. разности / √10. Мощность при δ — оценка
Монте-Карло: 20 000 выборок по 10 нормальных разностей со средним δ и тем же ст. откл., доля, где нижний край парного t-интервала выше 0."""
import json, math, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tstat import tq
from chrono_read import load, meas, SEEDS, SOLVED


def mc_power(delta, sd, n=10, reps=20000, seed=3636):
    g = np.random.default_rng(seed); d = g.normal(delta, sd, (reps, n)); t = tq(.975, n - 1)
    lo = d.mean(1) - t * d.std(1, ddof=1) / math.sqrt(n); return float((lo > 0).mean())


def main(argv):
    i = argv.index("--ms60"); pil = argv[:i]; rest = argv[i + 1:]; out = None
    if "--json" in rest: j = rest.index("--json"); out = rest[j + 1]; rest = rest[:j] + rest[j + 2:]
    P = load(pil, sub=False)["pilot"]; M = load(rest, sub=False)["pilot"]
    assert all(s in P and s in M for s in SEEDS) and not P.get("_dup") and not M.get("_dup"), "не все сиды 90–99 или сид в двух файлах"
    assert all(P[s]["days"] == 800 and M[s]["days"] == 800 for s in SEEDS) and all(M[s]["cfg"].get("maxstage_new") == 60 for s in SEEDS)
    k_mde = tq(.975, 9) + tq(.8, 9); res = {"сиды": SEEDS, "множитель (t₀,₉₇₅ + t₀,₈₀)": round(k_mde, 4)}
    for key in ("r4", "c00", "c01", "c10", "dot", "c11", "new", "old10"):
        a = np.array([meas(P[s])[key] for s in SEEDS]); b = np.array([meas(M[s])[key] for s in SEEDS]); sd = float((b - a).std(ddof=1))
        res[key] = {"пилот: среднее": round(float(a.mean()), 4), "пилот: ст. откл.": round(float(a.std(ddof=1)), 4),
                    "ms60 − пилот: ст. откл.": round(sd, 4), "наименьший заметный эффект (80 %)": round(k_mde * sd / math.sqrt(10), 4),
                    "мощность при 0,02": round(mc_power(.02, sd), 3), "мощность при 0,03": round(mc_power(.03, sd), 3)}
    res["c11 по сидам (пилот)"] = [round(meas(P[s])["c11"], 3) for s in SEEDS]
    res["c11 по сидам (ms60)"] = [round(meas(M[s])["c11"], 3) for s in SEEDS]
    res["c11 решена (≥ 0,9): пилот, ms60"] = [int(sum(meas(P[s])["c11"] >= SOLVED for s in SEEDS)), int(sum(meas(M[s])["c11"] >= SOLVED for s in SEEDS))]
    res["c11: значений в (0,72; 0,88)"] = int(sum(.72 < meas(X[s])["c11"] < .88 for X in (P, M) for s in SEEDS))
    for k, v in res.items(): print(k, json.dumps(v, ensure_ascii=False))
    if out: json.dump(res, open(out, "w"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main(sys.argv[1:])
