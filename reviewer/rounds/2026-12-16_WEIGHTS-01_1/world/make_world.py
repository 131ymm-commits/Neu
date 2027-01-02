"""Мир настоящей формы для зонда живых мутантов (случайные веса, не снимки): 3 снимка школы —
s2 (IN 55, H 210, предмет 1) → s3 (тот же размер: «ровный» день) → s4 (IN 61, H 240, предмет 2: рост +30 нейронов и +6 строк входа).
Близнец — переставленная со знаками копия малыша (неподвижные точки в блоке 0–89) плюс шум; у обоих одни и те же постоянные
и почти постоянные нейроны (b_z велико): ст. откл. h от ~1e-8 до ~1e-4 — границы порога CONST.
python3 make_world.py ПАПКА"""
import json, os, sys
import numpy as np
sys.path.insert(0, "/home/user/Neu/kid")
import wsym
KEYS = ("Wz", "Uz", "bz", "Wr", "Ur", "br", "Wn", "Un", "bn", "Wo", "bo")
class N:  # то, что читает kid2.save
    K = KEYS
    def __init__(s, p, m, v, t, F=None, A=None, ema=None):
        s.p, s.m, s.v, s.t, s.fisher, s.anchor = p, m, v, t, F, A
        if ema is not None: s.ema = ema
def gru(rng, IN, H):
    g = lambda a, b: rng.normal(0, a ** -.5, (a, b))
    return {"Wz": g(IN, H), "Uz": g(H, H), "bz": rng.normal(0, .5, H), "Wr": g(IN, H), "Ur": g(H, H), "br": rng.normal(0, .5, H),
            "Wn": g(IN, H), "Un": g(H, H) * 3, "bn": rng.normal(0, .5, H), "Wo": g(H, 10) * 3, "bo": rng.normal(0, 1, 10)}
f32 = lambda d: {k: np.asarray(v, np.float32) for k, v in d.items()}
SLEEP = {5: 40., 17: 40., 33: 16.5, 61: 14.5, 120: 11.5, 150: 9.}  # z ≈ 1: постоянный и почти постоянные нейроны (одни номера у малыша и близнеца)
def sleepy(p):
    for i, b in SLEEP.items(): p["bz"][i] = b; p["Wz"][:, i] *= .05; p["Uz"][:, i] *= .05
    return p
def save(path, nets, meta):
    import kid2
    os.makedirs(path, exist_ok=True); kid2.save(path, nets, meta, None)
def adam_state(rng, p):
    return {k: rng.normal(0, 1e-3, np.shape(x)) for k, x in p.items()}, {k: rng.uniform(1e-8, 1e-5, np.shape(x)) for k, x in p.items()}
def main(out):
    rng = np.random.default_rng(20261216)
    kid = sleepy(gru(rng, 55, 210))
    perm = np.arange(210); perm[90:] = 90 + rng.permutation(120)
    sw = rng.choice(90, 40, replace=False); perm[sw] = sw[rng.permutation(40)]  # блок 0–89: часть нейронов на своих местах
    sign = np.where(rng.random(210) < .3, -1., 1.); sign[list(SLEEP)] = 1.; perm[list(SLEEP)] = list(SLEEP)
    twin = {k: v + rng.normal(0, .05 * np.std(v) + 1e-3, np.shape(v)) for k, v in wsym.transform(kid, perm, sign).items()}
    twin = sleepy(twin)
    days = []
    # s2
    pk, pt = kid, twin
    for day, stage, subj, IN, H in ((6782, 34, 1, 55, 210), (7414, 34, 1, 55, 210), (7864, 40, 2, 61, 240)):
        if H > pk["Uz"].shape[0]:  # рост: +строки входа нулями, +нейроны со случайными входами и нулевыми выходами
            def grow(p, r):
                H0, IN0 = p["Uz"].shape[0], p["Wz"].shape[0]; k = H - H0; q = {}
                for kk in ("Wz", "Wr", "Wn"): q[kk] = np.concatenate([np.concatenate([p[kk], np.zeros((IN - IN0, H0))]), r.normal(0, IN ** -.5, (IN, k))], 1)
                for kk in ("Uz", "Ur", "Un"): q[kk] = np.concatenate([np.concatenate([p[kk], np.zeros((k, H0))]), r.normal(0, H ** -.5, (H, k))], 1)
                for kk in ("bz", "br", "bn"): q[kk] = np.concatenate([p[kk], np.zeros(k)])
                q["Wo"] = np.concatenate([p["Wo"], np.zeros((k, 10))]); q["bo"] = p["bo"].copy(); return q
            pk, pt = grow(pk, rng), grow(pt, rng)
        if days:  # сдвиг дня: шум + малый ранг в U + калибровочный сдвиг (у малыша)
            def move(p, r, s):
                q = {k: v + r.normal(0, s * (np.std(v) + 1e-3), np.shape(v)) for k, v in p.items()}
                for g in "zrn": q["U" + g] = q["U" + g] + r.normal(0, s, (q["U" + g].shape[0], 2)) @ r.normal(0, 1, (2, q["U" + g].shape[0]))
                IN_, H_ = q["Wz"].shape
                for g in "zrn":
                    for lo, hi in wsym.blocks(IN_): c = r.normal(0, .3, H_); q["W" + g][lo:hi] += c; q["b" + g] -= c
                return sleepy(q)
            pk, pt = move(pk, rng, .1), move(pt, rng, .15)
        mk, vk = adam_state(rng, pk); mt, vt = adam_state(rng, pt)
        F = {k: rng.exponential(1e-4, np.shape(v)) for k, v in pk.items()}; ema = {k: v + rng.normal(0, 1e-3, np.shape(v)) for k, v in pk.items()}
        t = 1250 * day
        nets = {"kid": N(f32(pk), f32(mk), f32(vk), t, f32(F), f32(pk), f32(ema)), "twin": N(f32(pt), f32(mt), f32(vt), t)}
        meta = {"world": 2, "day": day, "stage": stage, "subj": subj, "sd": 1, "order": "msb", "dreamfresh": 1, "ema": .999, "H": H}
        d = os.path.join(out, f"s{len(days)}"); save(d, nets, meta); days.append(d)
    print(" ".join(days))
if __name__ == "__main__":
    main(sys.argv[1])
