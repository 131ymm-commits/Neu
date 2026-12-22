# LADDER-01, замысел, раунд 1 проверяющего. Архив SOCIAL-3 после итогов (отчёт 15.12). Запуск: python3 <файл> gha_out (из корня репозитория).
# FT ≥ −δ (отношение средних) ⇔ среднее по сидам D = AUC_o − (1 + δ)·AUC_r + δ ≥ 0. Архив SOCIAL-3: D, его разброс, n для мощности 0,8 при истинном FT = 0.
import json, sys
import numpy as np
from statistics import NormalDist
root = sys.argv[1]; rep = {0, 2, 4, 8, 9}; d = .1; N = NormalDist()
def load(arm, s):
    p = f"{root}/kpart_s{s}r" if s in rep else f"{root}/kpart_s{s}"
    return json.load(open(f"{p}/{arm}_s{s}.json"))
def auc(curve):
    st = np.array([c["step"] for c in curve], float); A = np.array([c["new_in"] for c in curve], float)
    return np.trapezoid(A, st, axis=0) / (st[-1] - st[0])
R = np.array([auc(load("scratch", s)["curve"]) for s in range(12)]); O = np.array([auc(load("grow100", s)["curve"]) for s in range(12)])
names = load("scratch", 0)["new"]
for j in (5, 6, 7):
    r, o = R[:, j], O[:, j]; D = o - (1 + d) * r + d; mu = r.mean()
    ft_rom = (o.mean() - mu) / (1 - mu); ft_mor = np.mean((o - r) / (1 - r))
    sdD = np.sqrt(np.var(o, ddof=1) + (1 + d) ** 2 * np.var(r, ddof=1))   # разброс D при истинном FT = 0: старый и свежий независимы (corr в архиве −0,39…0,00)
    for a in (.025, .05 / 7):
        z = N.inv_cdf(1 - a) + N.inv_cdf(.8); n = int(np.ceil((z * sdD / (d * (1 - mu))) ** 2))
        print(f"{names[j][:24]:24s} AUC_ref {mu:.3f} | FT: отношение средних {ft_rom:+.3f}, среднее отношений {ft_mor:+.3f} | запас по AUC δ(1−AUC_ref) = {d * (1 - mu):.4f}, "
              f"ст. откл. D при FT = 0 ≈ {sdD:.3f} → n при α {a:.4f}: {n}")
