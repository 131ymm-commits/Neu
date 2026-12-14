"""MODLAB-6, пилот: динамика по снимкам и мощность главных сравнений по разбросу пилота (правило «где архива нет — пилот не меньше чем на 10 сидах»).
python3 kid/modlab6_power.py <папка прогонов со снимками>
Строки динамики: один знак на снимок (раз в 1000 шагов). Мера 17–28: '#' решено (каждая длина ≥ 0,9), '+' среднее ≥ 0,5, '.' ниже, 'x' не кандидат
(длины обучения 1–13 < 0,99). Зонд 14–16: '#' средняя точность 1,0, '+' ≥ 0,9, '.' ниже.
Мощность — нормальное приближение для парной разности: Φ(δ / (ст. откл. / √n) − 1,96), δ — наименьший интересный эффект в доле решённых (0,2);
ст. откл. разностей по сидам пилота, не меньше 0,3 (10 сидов могут его занизить; нижняя граница — суждение, не проверялась)."""
import glob, json, math, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import modlab as M

out = sys.argv[1]
R = [json.load(open(p)) for p in sorted(glob.glob(os.path.join(out, "count*_s*.json")))]
assert R and all("snaps" in r for r in R)
M.set_regime(13)
arms = {}
for r in sorted(R, key=lambda r: (r.get("wd", 0.), r["seed"])):
    w = r.get("wd", 0.); S = r["snaps"]; o = M.select(r); arms.setdefault(w, {})[r["seed"]] = o
    meas = "".join("x" if min(x["in"]) < .99 else "#" if min(x["meas"]) >= .9 else "+" if np.mean(x["meas"]) >= .5 else "." for x in S)
    prb = "".join("#" if np.mean(x["probe_acc"]) == 1 else "+" if np.mean(x["probe_acc"]) >= .9 else "." for x in S)
    print(f"wd {w:g} сид {r['seed']} ({r['seconds']:.0f} с): шаг выбора final {o['final']['step']}, probe_acc {o['probe_acc']['step']}, "
          f"probe_first {o['probe_first']['step']}, probe_nll {o['probe_nll']['step']}; кандидатов {o['rand']['n_cand']}")
    print(f"   мера  {meas}\n   зонд  {prb}")

Phi = lambda z: .5 * (1 + math.erf(z / math.sqrt(2)))
res = {}
def power(name, d):
    d = np.asarray(d, float); sd = float(np.std(d, ddof=1)) if len(d) > 1 else float("nan"); s = max(sd, .3)
    row = {"n_pilot": len(d), "mean_pilot": round(float(d.mean()), 4), "sd_pilot": round(sd, 4), "sd_used": round(s, 4),
           **{f"power_d02_n{n}": round(Phi(.2 / (s / math.sqrt(n)) - 1.96), 3) for n in (10, 20, 30, 40)},
           **{f"power_d03_n{n}": round(Phi(.3 / (s / math.sqrt(n)) - 1.96), 3) for n in (10, 20, 30, 40)}}
    res[name] = row
    print(f"{name}: пилот n = {row['n_pilot']}, среднее {row['mean_pilot']}, ст. откл. {row['sd_pilot']} (взято {row['sd_used']}); "
          f"мощность δ 0,2 при n 10/20/30/40: {row['power_d02_n10']}/{row['power_d02_n20']}/{row['power_d02_n30']}/{row['power_d02_n40']}; "
          f"δ 0,3: {row['power_d03_n10']}/{row['power_d03_n20']}/{row['power_d03_n30']}/{row['power_d03_n40']}")

A0 = arms.get(0.); W = [w for w in arms if w]
if A0:
    s0 = sorted(A0)
    power("P1 probe_nll − rand, решено, wd 0", [A0[s]["probe_nll"]["solved"] - A0[s]["rand"]["solved"] for s in s0])
    power("P2 probe_acc − rand, решено, wd 0", [A0[s]["probe_acc"]["solved"] - A0[s]["rand"]["solved"] for s in s0])
    power("rand − final, решено, wd 0 (описательно)", [A0[s]["rand"]["solved"] - A0[s]["final"]["solved"] for s in s0])
    for w in W:
        common = sorted(set(arms[w]) & set(A0))
        power(f"P3 final wd {w:g} − wd 0, решено", [arms[w][s]["final"]["solved"] - A0[s]["final"]["solved"] for s in common])
json.dump(res, open(os.path.join(out, "power.json"), "w"), ensure_ascii=False, indent=1)
