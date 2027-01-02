"""Конкретные пары на точных границах (в счётах), где сравнение float в school_read.py (274798af) расходится с «≥ / ≤ / меньше» README §8.1–8.2.
Доли — как в коде: acc47 = ok/800, угадывание по длинам = среднее по 4 длинам k_L/200 (major_len), acc10 = ok/300. Вывод — find_boundary_cases.json."""
import json, itertools
def ml(ks): return float(sum(k / 200 for k in ks) / 4)   # как np.mean списка из 4 долей (порядок сложения тот же)
import numpy as np
def ml_np(ks): return float(np.mean([k / 200 for k in ks]))
out = {}
# Г4 у задачи: acc47 − угадывание = 0,05 ровно (40 из 800), а float меньше
for ok in range(200, 700):
    for k in range(50, 151):
        ks = [k, k, k, k + 0]; ks2 = [k, k, k + 1, k - 1]
        for kk in (ks, ks2):
            if ok - sum(kk) == 40 and ok / 800 - ml_np(kk) < .05: out.setdefault("g4_task", {"ok47": ok, "k_len": kk, "over": ok / 800 - ml_np(kk)})
    if "g4_task" in out: break
# освоение: минимум = 0,2 ровно (160 из 800), а float меньше
for ok in range(300, 800):
    for k in range(50, 151):
        kk = [k, k, k, k]
        if ok - sum(kk) == 160 and ok / 800 - ml_np(kk) < .2: out.setdefault("mastery", {"ok47": ok, "k_len": kk, "over": ok / 800 - ml_np(kk)}); break
    if "mastery" in out: break
# Г1 у задачи: потеря 30 из 300 = 0,1 ровно, а float больше
for a in range(30, 300):
    if a / 300 - (a - 30) / 300 > .1: out["g1_task"] = {"ref": a, "end": a - 30, "drop": a / 300 - (a - 30) / 300}; break
# застой: рост среднего по 6 задачам ровно 0,01 (по счётам: Σ ok_конец − Σ ok_начало = 48 из 800 при тех же угадываниях), а float меньше 0,01
rng = np.random.default_rng(5)
for _ in range(20000):
    oks = rng.integers(300, 600, 6); k = int(rng.integers(50, 150)); kk = [k] * 4; g = ml_np(kk)
    oke = oks.copy(); oke[int(rng.integers(0, 6))] += 48
    a = float(np.mean([o / 800 - g for o in oks])); b = float(np.mean([o / 800 - g for o in oke]))
    if b - a < .01: out["stall"] = {"ok_start": oks.tolist(), "ok_end": oke.tolist(), "k_len": kk, "delta": b - a}; break
json.dump(out, open("find_boundary_cases.json", "w"), ensure_ascii=False, indent=1); print(json.dumps(out, ensure_ascii=False))
