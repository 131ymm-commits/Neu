# LADDER-01, замысел, раунд 1 проверяющего. Архив SOCIAL-3 после итогов (отчёт 15.12). Запуск: python3 <файл> gha_out (из корня репозитория).
# «Свежая против свежей» на архиве SOCIAL-3: FT между scratch разных сидов (нуль без потери), среднее отношений против отношения средних.
import json, sys, itertools
import numpy as np
root = sys.argv[1]; rep = {0, 2, 4, 8, 9}
def load(arm, s):
    d = f"{root}/kpart_s{s}r" if s in rep else f"{root}/kpart_s{s}"
    return json.load(open(f"{d}/{arm}_s{s}.json"))
def auc(curve):
    st = np.array([c["step"] for c in curve], float); A = np.array([c["new_in"] for c in curve], float)
    return np.trapezoid(A, st, axis=0) / (st[-1] - st[0])
R = np.array([auc(load("scratch", s)["curve"]) for s in range(12)]); O = np.array([auc(load("grow100", s)["curve"]) for s in range(12)])
names = load("scratch", 0)["new"]
for j, n in enumerate(names):
    r = R[:, j]; o = O[:, j]
    pairs = [(a, b) for a, b in itertools.permutations(range(12), 2)]
    ftn = np.array([(r[b] - r[a]) / (1 - r[a]) for a, b in pairs])
    print(f"{n[:26]:26s} AUCref {r.mean():.3f} sd {r.std(ddof=1):.3f} | old sd {o.std(ddof=1):.3f} corr(o,r) {np.corrcoef(o, r)[0,1]:+.2f} | нуль: среднее отношений {ftn.mean():+.3f}, отношение средних 0")
