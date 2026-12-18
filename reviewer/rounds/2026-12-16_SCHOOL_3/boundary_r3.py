"""SCHOOL р3: точные границы для сравнений с допуском EPS, которых не касается test_school_boundary_r2.py (Б1–Б4 — Г4 у задачи, Г1 у задачи,
освоение на основных наборах, застой). Для каждого из остальных сравнений ищу точный случай в долях кода (k/300, k/800, m/200), где
равенство порогу верно в рациональных числах, а float без допуска решает наоборот. Потом — мутант этого сравнения (без «± EPS»)
против кода предмета на этом случае: дифференциальный зонд.
Запуск из корня репозитория: python3 reviewer/rounds/2026-12-16_SCHOOL_3/boundary_r3.py (код — из коммита предмета, через git show)."""
import json, os, subprocess, sys, tempfile, types
from fractions import Fraction as Fr
import numpy as np
REPO = "/home/user/Neu"; COMMIT = "34196400b6a8492eec24614ae4abcb5555803ad6"; HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.update(KID_CELL="gru", KID_LEN="7", KID_ORDER="msb", KID_DREAMFRESH="1", KID_EMA="0.999", KID_TASKS="matmul", KID_GROW="24", NOAH_SUBJ="2")
sys.path.insert(0, os.path.join(REPO, "kid"))
src = subprocess.run(["git", "--no-optional-locks", "-C", REPO, "show", f"{COMMIT}:kid/school_read.py"], check=True, capture_output=True, text=True).stdout
sys.path.insert(0, os.path.join(REPO, "kid")); import noah  # noqa: E402  (тот же модуль, что видит school_read)


def module(text, name):
    m = types.ModuleType(name); m.__file__ = os.path.join(REPO, "kid", "school_read.py"); exec(compile(text, m.__file__, "exec"), m.__dict__); return m


SR = module(src, "sr_base")
MUT = {"R03": ('gb["old"]["acc10"] >= gr["old"]["acc10"] - GATE2["old10_drop"] - EPS', 'gb["old"]["acc10"] >= gr["old"]["acc10"] - GATE2["old10_drop"]'),
       "R05": ('gb["mm"]["acc47"] >= gr["mm"]["acc47"] - GATE2["mm47_drop"] - EPS', 'gb["mm"]["acc47"] >= gr["mm"]["acc47"] - GATE2["mm47_drop"]'),
       "R06": ('wm <= GATE2["mm47_task_drop"] + EPS', 'wm <= GATE2["mm47_task_drop"]'),
       "R07": ('gb["self_open"] <= GATE2["self_max"] + EPS', 'gb["self_open"] <= GATE2["self_max"]'),
       "R08": ('gb[f"subj{cur}"]["over_len"] >= GATE2["cur_over_len"] - EPS', 'gb[f"subj{cur}"]["over_len"] >= GATE2["cur_over_len"]'),
       "R10": ('all(gb[f"subj{k}"]["over_len"] >= floor[k] - EPS for k in floor)', 'all(gb[f"subj{k}"]["over_len"] >= floor[k] for k in floor)'),
       "R12": ('(fresh_min is None or fresh_min >= SWITCH["mastery_min"] - EPS)', '(fresh_min is None or fresh_min >= SWITCH["mastery_min"])')}
F = SR.K.F; C1, C2 = SR.SUBJ_CODES[1], SR.SUBJ_CODES[2]


def per(acc10=None, ok47=None, mlen=None, self17=None):
    """Мера на задачу как в per_task: acc10 = k/300, acc47 = ok/800, guess47_len = среднее по 4 длинам m/200; self17 — как задано."""
    p = []
    for f in range(F):
        k10 = (acc10 or {}).get(f, 270); o = (ok47 or {}).get(f, 600); ms = (mlen or {}).get(f, [40, 40, 40, 40]); s = (self17 or {}).get(f, 0.)
        p.append({"acc17": .9, "self17": s, "self17s": s, "acc47": o / 800, "guess47": max(ms) / 200, "guess47_len": float(np.mean([m / 200 for m in ms])),
                  "acc10": float(np.mean(np.array([1] * k10 + [0] * (300 - k10), bool))), "guess10": .3})
    return p


def meas(**kw):
    p = per(**kw); return {"day": 1, "stage": F - 1, "H": 210, "sd": None, "kid": {"per": p, "groups": SR.groups(p, F - 1)}, "twin": {"per": p, "groups": SR.groups(p, F - 1)}}


def chk(g, prefix): return [v for k, v in g["checks"].items() if k.startswith(prefix)][0]


rng = np.random.default_rng(20261216); found = {}
# Г1 среднее: Σk_r − Σk_b = 144 (0,02 · 7200), 24 задачи по k/300
for _ in range(20000):
    kr = rng.integers(200, 300, 24); kb = kr.copy(); d = 144
    while d:
        i = rng.integers(0, 24); s = int(min(d, 25 - (kr[i] - kb[i]), rng.integers(1, 20))); kb[i] -= s; d -= s
    assert kr.sum() - kb.sum() == 144 and max(kr - kb) <= 25   # потеря задачи ≤ 25/300 < 0,1, чтобы решала только средняя
    r, b = meas(acc10=dict(enumerate(kr.tolist()))), meas(acc10=dict(enumerate(kb.tolist())))
    if not (b["kid"]["groups"]["old"]["acc10"] >= r["kid"]["groups"]["old"]["acc10"] - .02):
        found["R03"] = {"k_ref": kr.tolist(), "k_end": kb.tolist(), "exact": str(Fr(int(kb.sum()), 7200) - (Fr(int(kr.sum()), 7200) - Fr(1, 50))),
                        "float_end": b["kid"]["groups"]["old"]["acc10"], "float_floor": r["kid"]["groups"]["old"]["acc10"] - .02, "ref": r, "end": b}; break
# Г2 среднее: 5 матриц, Σok_r − Σok_b = 80 (0,02 · 4000)
for _ in range(20000):
    kr = rng.integers(300, 700, 5); kb = kr.copy(); d = 80
    while d:
        i = rng.integers(0, 5); s = int(min(d, rng.integers(1, 30))); kb[i] -= s; d -= s
    if max(kr - kb) > 70: continue   # потеря матрицы ≤ 70/800 < 0,1: решает только средняя
    r, b = meas(ok47=dict(zip(range(24, 29), kr.tolist()))), meas(ok47=dict(zip(range(24, 29), kb.tolist())))
    if not (b["kid"]["groups"]["mm"]["acc47"] >= r["kid"]["groups"]["mm"]["acc47"] - .02):
        found["R05"] = {"ok_ref": kr.tolist(), "ok_end": kb.tolist(), "float_end": b["kid"]["groups"]["mm"]["acc47"], "float_floor": r["kid"]["groups"]["mm"]["acc47"] - .02, "ref": r, "end": b}; break
# Г2 задача: ok_r − ok_b = 80 (0,1 · 800) у одной матрицы
for k1 in range(80, 801):
    if k1 / 800 - (k1 - 80) / 800 > .1:
        r, b = meas(ok47={26: k1}), meas(ok47={26: k1 - 80}); found["R06"] = {"ok_ref": k1, "ok_end": k1 - 80, "float_drop": k1 / 800 - (k1 - 80) / 800, "ref": r, "end": b}; break
# Г3: самообман на открытых ровно 0,01 (у непрерывной величины — только построенный случай)
for v in (.01, .07 / 7, .03 / 3):
    r = meas(); b = meas(self17={f: v for f in range(F)})
    if b["kid"]["groups"]["self_open"] > .01:
        found["R07"] = {"self17_each": v, "float_mean": b["kid"]["groups"]["self_open"], "ref": r, "end": b}; break
# Г4 среднее по предмету 2 (текущий): 6 задач, Σ(ok/800 − mean m/200) = 1,2 точно; у каждой задачи ≥ 0,05
for _ in range(50000):
    ms = {f: rng.integers(25, 60, 4).tolist() for f in C2}; tgt = Fr(6, 5); base = sum(Fr(sum(ms[f]), 800) for f in C2)
    need = (tgt + base) * 800   # Σok = 800·(1,2 + Σ угадывание)
    if need.denominator != 1: continue
    need = int(need); oks = rng.integers(200, 500, 6); oks = (oks * need // oks.sum()).tolist(); oks[0] += need - sum(oks)
    if not all(o - sum(ms[f]) >= 48 for o, f in zip(oks, C2)) or not all(0 <= o <= 800 for o in oks): continue   # у каждой задачи ≥ 0,06 > 0,05
    r = meas(); b = meas(ok47=dict(zip(C2, oks)), mlen=ms)
    if not (b["kid"]["groups"]["subj2"]["over_len"] >= .2):
        found["R08"] = {"ok": oks, "mlen": [ms[f] for f in C2], "exact": str(sum(Fr(o, 800) - Fr(sum(ms[f]), 800) for o, f in zip(oks, C2)) / 6),
                        "float_mean": b["kid"]["groups"]["subj2"]["over_len"], "ref": r, "end": b}; break
# Г4п: предмет 1 (прежний) — конец ровно на полу max(опора, уход) − 0,02; опора выше ухода
for _ in range(50000):
    ms = {f: rng.integers(25, 60, 4).tolist() for f in C1}
    okr = rng.integers(300, 700, 6).tolist(); okb = list(okr); d = 6 * 16   # Σ(ok_r − ok_b)/800/6 = 0,02 → Σ = 96
    while d:
        i = int(rng.integers(0, 6)); s = int(min(d, rng.integers(1, 20))); okb[i] -= s; d -= s
    r = meas(ok47=dict(zip(C1, okr)), mlen=ms); b = meas(ok47=dict(zip(C1, okb)), mlen=ms)
    if not (b["kid"]["groups"]["subj1"]["over_len"] >= r["kid"]["groups"]["subj1"]["over_len"] - .02):
        found["R10"] = {"ok_ref": okr, "ok_end": okb, "mlen": [ms[f] for f in C1], "float_end": b["kid"]["groups"]["subj1"]["over_len"],
                        "float_floor": r["kid"]["groups"]["subj1"]["over_len"] - .02, "ref": r, "end": b}; break
# освоение на свежих: минимум ровно 0,2 (376/800 − 4·54/800, как Б3, но в kid_fresh)
fr = 376 / 800 - float(np.mean([54 / 200] * 4))
found["R12"] = {"fresh_over_len": fr}

res = {}
for mid, (old, new) in MUT.items():
    if mid not in found: res[mid] = {"case": None}; continue
    assert src.count(old) == 1, mid
    MM = module(src.replace(old, new), "sr_" + mid)
    c = found[mid]
    if mid == "R12":
        a = meas(); b = meas(ok47={f: 700 for f in C2}, mlen={f: [40] * 4 for f in C2}); b["kid_fresh"] = {"codes": C2, "over_len": [.5] * 5 + [c["fresh_over_len"]]}
        base_v = SR.switch(a, b)["mastery"]; mut_v = MM.switch(a, b)["mastery"]
    else:
        pre = {"R03": "Г1 ", "R05": "Г2 ", "R06": "Г2 ", "R07": "Г3 ", "R08": "Г4 ", "R10": "Г4п"}[mid]
        base_v = chk(SR.gate_phone(c["ref"], c["end"]), pre); mut_v = chk(MM.gate_phone(c["ref"], c["end"]), pre)
    res[mid] = {"code_of_subject": base_v, "mutant": mut_v, "changes": base_v != mut_v, **{k: v for k, v in c.items() if k not in ("ref", "end")}}
json.dump(res, open(os.path.join(HERE, "boundary_r3.json"), "w"), ensure_ascii=False, indent=1, default=str)
print(json.dumps({k: {kk: v[kk] for kk in ("code_of_subject", "mutant", "changes") if kk in v} for k, v in res.items()}, ensure_ascii=False, indent=1))
