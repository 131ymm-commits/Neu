"""Проверяющий, LADDER-01 р3, вопрос 4: ворота R90slow2/4 и отрицательный контроль R90alt — по сидам, по времени, TOST.
Запуск: PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 python3 gates_r3.py <корень>"""
import sys, os, io, contextlib, importlib.util, math
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = sys.argv[1]
spec = importlib.util.spec_from_file_location("rc", os.path.join(HERE, "recompute_r3.py")); rc = importlib.util.module_from_spec(spec)
sys.argv = [sys.argv[0], ROOT]
with contextlib.redirect_stdout(io.StringIO()): spec.loader.exec_module(rc)
SEEDS = rc.SEEDS; auc = rc.auc; t_q = rc.t_q; aa = rc.area_auc
def cv(s, arm, ar): return np.asarray(rc.ref(s, arm, ar)["curve"], float)

print("== 1. Отклонение ворот got − exp по сидам (AUC, задачи in_FT) и знак")
allpos = []
for ar in rc.AREAS:
    kf = rc.EXC[ar][0]
    for k in (2, 4):
        d = np.array([aa(cv(s, f"R90slow{k}", ar)[::k], kf) - aa(cv(s, "R90", ar)[: 120 // k + 1], kf) for s in SEEDS]); allpos += list(np.sign(d))
        print(f" slow{k}|{ar}: " + " ".join(f"{v:+.4f}" for v in d) + f"   (> 0: {int((d > 0).sum())} из 10)")
print(f" всего > 0: {int((np.array(allpos) > 0).sum())} из {len(allpos)} (6 сравнений связаны: общая R90)")

print("\n== 2. Отклонение по времени: средняя по сидам разность точек (замедленная каждая k-я − префикс R90), задачи in_FT")
for ar in rc.AREAS:
    kf = rc.EXC[ar][0]
    for k in (2, 4):
        D = np.mean([cv(s, f"R90slow{k}", ar)[::k][:, kf].mean(1) - cv(s, "R90", ar)[: 120 // k + 1][:, kf].mean(1) for s in SEEDS], 0)
        q = len(D) - 1; idx = [0, 1, 2, q // 8, q // 4, q // 2, 3 * q // 4, q]
        print(f" slow{k}|{ar}: " + " ".join(f"[{i}]{D[i]:+.4f}" for i in idx))

print("\n== 3. Известная величина: FT_exp и FT_got (из средних), относительная ошибка; доля ст. ош. от δ")
for ar in rc.AREAS:
    kf = rc.EXC[ar][0]; r90 = np.array([aa(cv(s, "R90", ar), kf) for s in SEEDS]); one = 1 - r90.mean()
    for k in (2, 4):
        got = np.array([aa(cv(s, f"R90slow{k}", ar)[::k], kf) for s in SEEDS]); exp = np.array([aa(cv(s, "R90", ar)[: 120 // k + 1], kf) for s in SEEDS])
        fg, fe = (got.mean() - r90.mean()) / one, (exp.mean() - r90.mean()) / one; d = got - exp; m = d.mean(); se = d.std(ddof=1) / math.sqrt(10)
        lo90, hi90 = m - t_q(.95, 9) * se, m + t_q(.95, 9) * se
        print(f" slow{k}|{ar}: FT_exp {fe:+.4f}, FT_got {fg:+.4f}, отн. ошибка {(fg - fe) / abs(fe):+.3f}; отклонение в FT {m / one:+.4f} "
              f"[90 %: {lo90 / one:+.4f}; {hi90 / one:+.4f}] (δ = 0,1)")

print("\n== 4. R90alt против R90: интервал FT (два линейных контраста, TOST) — какое ε ещё проходит при 90 % (α = 0,05)")
for ar in rc.AREAS:
    kf = rc.EXC[ar][0]; ao = np.array([aa(cv(s, "R90alt", ar), kf) for s in SEEDS]); ar_ = np.array([aa(cv(s, "R90", ar), kf) for s in SEEDS])
    def ok(eps):
        lo = ao - (1 + eps) * ar_ + eps; hi = ao - (1 - eps) * ar_ - eps      # FT > −ε ⟺ lo > 0; FT < ε ⟺ hi < 0
        tl = lo.mean() / (lo.std(ddof=1) / math.sqrt(10)); th = hi.mean() / (hi.std(ddof=1) / math.sqrt(10)); c = t_q(.95, 9)
        return tl > c and th < -c
    eps = next(e for e in np.arange(.001, .5, .001) if ok(e))
    # интервал FT по Филлеру (95 %): множество f, где контраст ao − (1+f)·ar... сводится к FT = f — перебор f
    fs = [f for f in np.arange(-.5, .5, .0005) if abs((ao - ar_ - f * (1 - ar_)).mean()) <= t_q(.975, 9) * (ao - ar_ - f * (1 - ar_)).std(ddof=1) / math.sqrt(10)]
    print(f" область {ar}: FT {(ao.mean() - ar_.mean()) / (1 - ar_.mean()):+.4f}; 95 % интервал FT (Филлер, перебор) [{min(fs):+.4f}; {max(fs):+.4f}]; наименьшее ε, при котором TOST 90 % проходит: {eps:.3f}")
