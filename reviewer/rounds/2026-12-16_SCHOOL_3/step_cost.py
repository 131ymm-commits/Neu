"""SCHOOL р3: во сколько раз дороже шаг жизни при росте предмета 2 (IN 55 → 61; H 210 → 240 при росте 35:30) — время fwd + grads GRU
на пачке 32 настоящей длины (без обновления весов: не обучение). Только отношение времён; одна машина, один поток."""
import os, sys, time, json
os.environ.update(OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", KID_CELL="gru", KID_LEN="7", KID_TASKS="matmul")
sys.path.insert(0, "/home/user/Neu/kid"); import numpy as np, kid2
from gru import GRU
def cost(IN, H, reps=60, T=8):
    kid2.IN, kid2.H = IN, H; rng = np.random.default_rng(0); n = GRU(rng)
    X = rng.normal(0, 1, (T, 32, IN)).astype(np.float32); Y = rng.integers(0, 10, 32); w = np.ones(32, np.float32)
    n.grads(X, Y, w); t0 = time.process_time()
    for _ in range(reps): n.grads(X, Y, w)
    tg = (time.process_time() - t0) / reps
    Xe = rng.normal(0, 1, (T, 300, IN)).astype(np.float32); n.fwd(Xe); t0 = time.process_time()
    for _ in range(reps // 3): n.fwd(Xe)
    te = (time.process_time() - t0) / (reps // 3)
    return tg, te
res = {}
for nm, IN, H in (("subj1_H210", 55, 210), ("subj2_noGrow_H210", 61, 210), ("subj2_grow30_H240", 61, 240), ("subj3_grow30_H270", 66, 270), ("subj4_grow30_H300", 71, 300)):
    tg, te = cost(IN, H); res[nm] = {"IN": IN, "H": H, "grads_ms": round(tg * 1e3, 3), "fwd300_ms": round(te * 1e3, 3)}
b = res["subj1_H210"]
for k, v in res.items(): v["ratio_grads"] = round(v["grads_ms"] / b["grads_ms"], 3); v["ratio_fwd"] = round(v["fwd300_ms"] / b["fwd300_ms"], 3)
# день 2 (Intel Xeon 8573C): 493 дня за 155 мин при H 210, F 35 → 450 дней = 141,5 мин; день 1 (AMD EPYC 7763): 649 за 170 → 450 = 117,9 мин
for k, v in res.items():
    v["min_450_intel_est"] = round(450 / (493 / 155) * v["ratio_grads"], 1); v["min_450_amd_est"] = round(450 / (649 / 170) * v["ratio_grads"], 1)
json.dump(res, open("step_cost.json", "w"), ensure_ascii=False, indent=1); print(json.dumps(res, ensure_ascii=False, indent=1))
