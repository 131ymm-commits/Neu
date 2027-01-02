# Продолжение stub_precond.py: потолки самообмана двух правил отбора и наблюдённые провалы.
import json, sys, numpy as np
S = '/home/user/Neu/reviewer/rounds/2027-01-02_MATH_1/precond_truth'; E = '/home/user/Neu/experiments/'
sys.path[:0] = [E + '2026-10-21_PRECOND-01', E + '2026-10-07_SELECT-01']
import analyze_precond as A
Y = np.load(S + '/Y.npy'); X = A.X; C = A.CELLS; rng = np.random.default_rng(3); F = A.PP.F
Yc = Y - Y.mean(1, keepdims=True); nT = len(Y)
beta = X.T @ Yc.mean(0) / 64; print('ортогональность плана XtX/64 = I:', np.allclose(X.T @ X / 64, np.eye(8)), '| полуэффекты', dict(zip(F, np.round(beta, 3))))
def two(Yz):                                       # выигрыш победителя по клетке и по аддитивной модели (заявка), меньше регрет — лучше
    m = Yz.mean(0); b = X.T @ m / 64; return -m.min(), np.abs(b).sum()
obs = two(Yc); P = np.array([two(np.array([r[rng.permutation(64)] for r in Yc])) for _ in range(4000)])
print('заявленный выигрыш над средней клеткой: по клетке %.3f, по модели %.3f' % obs)
print('потолок по перестановкам внутри задач (ничто не действует): по клетке %.3f ± %.3f, по модели %.3f ± %.3f, отношение %.3f' % (P[:, 0].mean(), P[:, 0].std(), P[:, 1].mean(), P[:, 1].std(), P[:, 1].mean() / P[:, 0].mean()))
res = Yc - np.outer(np.ones(nT), X @ beta); sd = np.sqrt((res ** 2).sum() / (nT * 64 - nT - 8)); emax = rng.standard_normal((200000, 64)).max(1).mean()
print('по формуле: шум голоса %.3f; 64 независимые точки %.3f; сумма 8 отрезков 8*sd/sqrt(576)*sqrt(2/pi) = %.3f' % (sd, emax * sd / nT ** .5, 8 * sd / 576 ** .5 * np.sqrt(2 / np.pi)))
# ожидаемый провал при наблюдённых полуэффектах, сжатых в s раз: правда = s*X@beta (+ поклеточный остаток нулевой)
for s in (0.0, 0.5, 1.0):
    mu = s * (X @ beta); d = []
    for _ in range(4000):
        m = mu + sd / nT ** .5 * rng.standard_normal(64); b = X.T @ m / 64; i = m.argmin(); d.append((mu[i] - m[i], np.abs(b).sum() + (mu_corner := (s * beta * -np.sign(b)).sum())))
    d = np.array(d); print(f'правда = {s} от оценённых действий: ожидаемый самообман по клетке {d[:,0].mean():.3f}, по модели {d[:,1].mean():.3f}')
v = json.load(open(E + '2026-10-21_PRECOND-01/val_an.json')); f = json.load(open(E + '2026-10-21_PRECOND-01/final_facts.json'))['gain_open_raw']
for k in ('OBS', 'MODEL'): print(k, 'выигрыш над опорой: открытие %.3f -> проверка %.3f (ДИ %s); провал %.3f' % (f[k], v['gain_val'][k], [-x for x in v['vs_anchor'][k]['ci95']][::-1] if False else v['vs_anchor'][k]['ci95'], f[k] - v['gain_val'][k]))
