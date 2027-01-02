"""SOCIAL-3 — мощность до регистрации (CLAUDE.md, «Пилот и мощность»: от наименьшего интересного эффекта и разброса из архива).
Архив — лестница SOCIAL-2 при бюджете M (gha_out/klev_sum/levels_sum.json, 12 сидов, парный t): ст. откл. парных разностей по сидам
восстанавливается из полуширины интервала: s = полуширина · √12 / t₀,₉₇₅(11). Ветви SOCIAL-3 и их заместители в архиве:
- grow100 против cells — solo_M против cellsd_M (один мозг против двух клеток со своими весами; детства в архиве нет);
- cells против talk — cellsd_M против talk_M; cells против cellscut — cellsd_M против cellscut_M; talk против cut — talk_M против cut_M.
Мощность — оценка Монте-Карло: доля из 20 000 повторов 12 нормальных разностей (среднее δ, ст. откл. s), где весь 95-процентный
парный t-интервал выше порога. Наименьший интересный эффект — 0,02 точности (8 задач, длины 1–7); дальше — 0,03 и 0,05.
python3 kid/partner_power.py [levels_sum.json]"""
import json, math, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tstat import tq

N = 12; T = tq(.975, N - 1)
PROXY = {"grow100 − cells": "cellsd − solo, M, in", "cells − talk": "cellsd − talk, M, in", "cells − cellscut": "cellsd − cellscut, M, in",
         "talk − cut": "talk − cut, M, in"}


def sd_from(ci): return (ci[2] - ci[1]) / 2 * math.sqrt(N) / T


def power(delta, s, thr=0., reps=20000, seed=0):
    r = np.random.default_rng(seed); d = r.normal(delta, s, (reps, N)); m = d.mean(1); h = T * d.std(1, ddof=1) / math.sqrt(N)
    return float(((m - h) > thr).mean())


def mde(s, thr=0., target=.8):
    lo, hi = 0., 1.
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if power(thr + mid, s, thr, 4000) < target else (lo, mid)
    return round(hi, 4)


def main(path):
    C = json.load(open(path))["contrasts"]; print(f"t₀,₉₇₅({N - 1}) = {T:.4f}; мощность — оценка Монте-Карло, 20 000 повторов")
    print(f"{'сравнение SOCIAL-3':18s} {'заместитель в архиве':28s} {'архив: точка [инт.]':28s} {'ст. откл. разн.':>15s} {'эфф. при 80 %':>13s}  мощность при 0,02 / 0,03 / 0,05")
    out = {}
    for name, key in PROXY.items():
        ci = C[key]; s = sd_from(ci); row = {"proxy": key, "archive": ci, "sd": round(s, 4), "mde80": mde(s), "power": {str(d): round(power(d, s), 3) for d in (.02, .03, .05)}}
        out[name] = row
        print(f"{name:18s} {key:28s} {ci[0]:+.4f} [{ci[1]:+.4f}; {ci[2]:+.4f}]   {s:15.4f} {row['mde80']:13.4f}  " + " / ".join(f"{row['power'][str(d)]:.3f}" for d in (.02, .03, .05)))
    s = max(r["sd"] for r in out.values())
    print(f"наибольшее ст. откл. разностей в архиве — {s:.4f}: при нём эффект, видимый с мощностью 80 %, — {mde(s):.4f}")
    return out


def selftest():
    ok = True
    def chk(c, m):
        nonlocal ok; ok &= bool(c); print(("OK  " if c else "ПРОВАЛ ") + m)
    chk(abs(sd_from([0, -T * .1 / math.sqrt(N), T * .1 / math.sqrt(N)]) - .1) < 1e-9, "ст. откл. из полуширины: обратная формула")
    p0 = power(0., .03); chk(.01 < p0 < .04, f"при δ = 0 доля «весь интервал выше 0» — {p0:.3f} (ждём около 0,025)")
    m = mde(.03); p = power(m, .03); chk(.77 < p < .83, f"эффект при 80 %: {m:.4f}, мощность на нём {p:.3f}")
    chk(abs(m - (T + tq(.8, N - 1)) * .03 / math.sqrt(N)) < .004, f"сверка с формулой (t₀,₉₇₅ + t₀,₈)·s/√n = {(T + tq(.8, N - 1)) * .03 / math.sqrt(N):.4f}")
    print("ИТОГ:", "самопроверка прошла" if ok else "ЕСТЬ ПРОВАЛЫ"); return ok


if __name__ == "__main__":
    if "--selftest" in sys.argv: sys.exit(0 if selftest() else 1)
    main(sys.argv[1] if len(sys.argv) > 1 else "gha_out/klev_sum/levels_sum.json")
