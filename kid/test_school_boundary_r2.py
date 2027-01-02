"""Ворота второй редакции и смена предмета на точных границах (Независимый проверяющий, SCHOOL р2, к патчу patch_school_read_eps.diff).
Ставится рядом: kid/test_school_boundary_r2.py; запуск из корня: NOAH_SUBJ=1 python3 kid/test_school_boundary_r2.py
Ответы — по букве README §8.1–8.2 («≥ 0,05», «≥ 0,2», «не ниже … больше чем на 0,1», «выросло меньше чем на 0,01»), доли — как в коде
(точность = верных/800 или /300; угадывание по длинам = среднее 4 долей k/200). Пары — из find_boundary_cases.py. На коде 274798af все четыре
расходятся с README (сравнение float); после патча — совпадают."""
import json, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
os.environ.setdefault("NOAH_SUBJ", "1")
import school_read as SR
gl = lambda k: float(np.mean([k / 200] * 4))


def meas(acc10=None, ok47=None, k=None, stage=34):
    per = [{"acc17": .9, "self17": 0., "self17s": 0., "acc47": .6, "guess47": .3, "guess47_len": .3, "acc10": 270 / 300, "guess10": .3} for _ in range(35)]
    for f, v in (acc10 or {}).items(): per[f]["acc10"] = v / 300
    for f in range(29, 35): per[f]["acc47"], per[f]["guess47_len"] = 640 / 800, gl(50)   # остальные задачи предмета: 0,55 над угадыванием
    for f, v in (ok47 or {}).items(): per[f]["acc47"], per[f]["guess47_len"] = v / 800, gl(k[f])
    return {"kid": {"per": per, "groups": SR.groups(per, stage)}}


ok = True
def check(name, cond, extra=""):
    global ok
    ok &= bool(cond); print(("OK  " if cond else "ПРОВАЛ ") + name + (f"  [{extra}]" if extra != "" else ""), flush=True)


r = meas(); b = meas(ok47={34: 240}, k={34: 50})
g = SR.gate_phone(r, b)["checks"]; g4 = [v for kk, v in g.items() if kk.startswith("Г4 ")][0]
check("Б1. Г4: у задачи 34 точность 240/800, угадывание 4·50/800 — разность ровно 0,05 (≥ 0,05) — пройден", g4 is True, b["kid"]["groups"]["subj1"]["min_over_len"])
r = meas(acc10={5: 64}); b = meas(acc10={5: 34})
g1 = [v for kk, v in SR.gate_phone(r, b)["checks"].items() if kk.startswith("Г1 ")][0]
check("Б2. Г1: задача 5 потеряла ровно 30/300 = 0,1 (не больше 0,1) — пройден", g1 is True, 64 / 300 - 34 / 300)
a = meas(); b = meas(ok47={29: 376}, k={29: 54})
check("Б3. освоение: минимум по задачам ровно 0,2 (376/800 − 4·54/800) — освоен", SR.switch(a, b)["mastery"] is True, b["kid"]["groups"]["subj1"]["min_over_len"])
o_s, o_e = [501, 541, 306, 542, 440, 454], [501, 589, 306, 542, 440, 454]
a = meas(ok47=dict(zip(range(29, 35), o_s)), k={f: 113 for f in range(29, 35)}); b = meas(ok47=dict(zip(range(29, 35), o_e)), k={f: 113 for f in range(29, 35)})
s = SR.switch(a, b)
check("Б4. застой: среднее выросло ровно на 48/800/6 = 0,01 (не меньше 0,01) — не застой", s["stall_today"] is False and s["mastery"] is False, s["delta"])
print("ИТОГ:", "всё прошло" if ok else "ЕСТЬ ПРОВАЛЫ"); sys.exit(0 if ok else 1)
