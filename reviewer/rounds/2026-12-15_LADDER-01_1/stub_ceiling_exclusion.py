"""LADDER-01, замысел, раунд 1 проверяющего. Заглушка: смещение FT_i (Continual World, 2105.10919, §4.1, ур. 2) от правила
исключения задач у потолка и от среднего по сидам отношений (Йенсен). Без обучения: AUC — логит-нормальные числа.

Мир без эффекта: у старого и свежего мозга одно и то же распределение AUC на каждой задаче (истинная потеря пластичности 0).
Задачи — истинные AUC свежего около порога 0,95 и ниже; шум сида tau на логит-шкале; общий поток уроков даёт корреляцию rho
между шумом старого и свежего одного сида (парный план).

Правила исключения (порог 0,95):
  none      — ничего не исключать (у CW исключены только AUC_ref = 1);
  ref_seed  — по свежей ссылке, на каждую пару (задача, сид);
  ref_mean  — по свежей ссылке, по задаче: среднее по тем же сидам теста;
  old_seed  — по старой сети, на каждую пару (задача, сид);
  pilot     — по свежей ссылке на 10 других сидах (пилот вне теста), по задаче.
Мера: среднее по оставленным парам FT = (AUC_o − AUC_r)/(1 − AUC_r) (среднее отношений по сидам, как σ_FT по сидам в решении);
и «отношение средних» по задаче (FT от средних AUC по сидам), затем среднее по задачам.
"""
import numpy as np

def sig(x): return 1 / (1 + np.exp(-x))
def logit(p): return np.log(p / (1 - p))

def run(mu, tau, rho, n=20, reps=4000, thr=.95, seed=0):
    rng = np.random.default_rng(seed); J = len(mu); L = logit(np.array(mu))[None, :, None]
    out = {k: [] for k in ("none", "ref_seed", "ref_mean", "old_seed", "pilot")}; rom = {k: [] for k in out}
    for _ in range(reps // 100):
        z_r = rng.normal(size=(100, J, n)); z_o = rho * z_r + np.sqrt(1 - rho ** 2) * rng.normal(size=(100, J, n))
        r = sig(L + tau * z_r); o = sig(L + tau * z_o)
        pil = sig(L + tau * rng.normal(size=(100, J, 10))).mean(2, keepdims=True)  # пилот: 10 своих сидов, только ссылка
        ft = (o - r) / (1 - r)
        masks = {"none": np.ones_like(r, bool), "ref_seed": r < thr, "ref_mean": np.broadcast_to(r.mean(2, keepdims=True) < thr, r.shape),
                 "old_seed": o < thr, "pilot": np.broadcast_to(pil < thr, r.shape)}
        for k, m in masks.items():
            for b in range(100):
                mm = m[b]
                if mm.any(): out[k].append(ft[b][mm].mean())
                keep_t = [j for j in range(J) if mm[j].any()]
                if keep_t:
                    rom[k].append(np.mean([(o[b, j][mm[j]].mean() - r[b, j][mm[j]].mean()) / (1 - r[b, j][mm[j]].mean()) for j in keep_t]))
    return {k: (float(np.mean(v)), float(np.std(v) / np.sqrt(len(v)))) for k, v in out.items()}, {k: float(np.mean(v)) for k, v in rom.items()}

if __name__ == "__main__":
    print("Истинная потеря пластичности = 0 во всех мирах. Ниже — среднее FT по оставленным (задача, сид), ± ст. ош. Монте-Карло;")
    print("в скобках — FT как отношение средних по задаче.\n")
    worlds = [
        ("6 задач 0,85…0,975, tau 0,5, rho 0,5", [.85, .90, .93, .95, .965, .975], .5, .5),
        ("то же, rho 0 (без общего потока)", [.85, .90, .93, .95, .965, .975], .5, 0.),
        ("6 задач 0,85…0,975, tau 0,3, rho 0,5", [.85, .90, .93, .95, .965, .975], .3, .5),
        ("3 задачи далеко от потолка 0,60/0,70/0,80, tau 0,5, rho 0,5", [.60, .70, .80], .5, .5),
    ]
    for name, mu, tau, rho in worlds:
        res, rom = run(mu, tau, rho)
        print(name)
        for k in res: print(f"   {k:9s} FT {res[k][0]:+.4f} ± {res[k][1]:.4f}   (отношение средних {rom[k]:+.4f})")
        print()
