"""SCHOOL р3: Г4п по среднему ушедшего предмета не видит обвал одной его задачи (Г1, Г2, Г4 — видят худшую задачу; README §8.1, р1 № 2).
Заглушка настоящей формы: NOAH_SUBJ=2 (предмет 1 ушёл, предмет 2 текущий), опора — kid6-подобная (предмет 1 ниже угадывания),
уровень ухода предмета 1 — 0,5 у каждой задачи (subjects_left {"1": 0,5}). Конец дня: задача 34 упала до угадывания (0,0),
пять других выросли до 0,6 — среднее 0,5, пол 0,48. Код предмета, через git show."""
import json, os, subprocess, sys, types
import numpy as np
REPO = "/home/user/Neu"; COMMIT = "34196400b6a8492eec24614ae4abcb5555803ad6"; HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.update(KID_CELL="gru", KID_LEN="7", KID_ORDER="msb", KID_DREAMFRESH="1", KID_EMA="0.999", KID_TASKS="matmul", KID_GROW="24", NOAH_SUBJ="2")
sys.path.insert(0, os.path.join(REPO, "kid"))
src = subprocess.run(["git", "--no-optional-locks", "-C", REPO, "show", f"{COMMIT}:kid/school_read.py"], check=True, capture_output=True, text=True).stdout
SR = types.ModuleType("sr"); SR.__file__ = os.path.join(REPO, "kid", "school_read.py"); exec(compile(src, SR.__file__, "exec"), SR.__dict__)
F = SR.K.F; C1, C2 = SR.SUBJ_CODES[1], SR.SUBJ_CODES[2]


def meas(s1):
    p = [{"acc17": .9, "self17": 0., "self17s": 0., "acc47": .6, "guess47": .1, "guess47_len": .1, "acc10": .9, "guess10": .3} for _ in range(F)]
    for f, v in zip(C1, s1): p[f]["acc47"] = .1 + v
    for f in C2: p[f]["acc47"] = .1 + .5
    g = SR.groups(p, F - 1); return {"day": 1, "stage": F - 1, "H": 210, "sd": None, "kid": {"per": p, "groups": g}, "twin": {"per": p, "groups": g}}


ref = meas([-.184] * 6)
cases = {"уход 0,5 у всех; конец — то же": [.5] * 6,
         "задача 34 обвалилась до угадывания, пять выросли до 0,6": [.6, .6, .6, .6, .6, 0.],
         "задача 29 −0,45, остальные +0,07": [.05, .57, .57, .57, .57, .57]}
out = {}
for nm, s1 in cases.items():
    g = SR.gate_phone(ref, meas(s1), {"1": .5}); b = meas(s1)["kid"]["groups"]["subj1"]
    out[nm] = {"per_task_over_len": s1, "mean": b["over_len"], "min": b["min_over_len"], "floor": g["prev_subj_floor"]["1"],
               "Г4п": [v for k, v in g["checks"].items() if k.startswith("Г4п")][0], "worst_task_drop_vs_leave": max(.5 - x for x in s1)}
json.dump(out, open(os.path.join(HERE, "g4p_task_gap.json"), "w"), ensure_ascii=False, indent=1); print(json.dumps(out, ensure_ascii=False, indent=1))
