# PRECOND-01: цена отбора «лучшая из 64 клеток» против «лучшая по аддитивной модели 8 ингредиентов».
# Сложение Минковского (meanWidth_add): набор вершин аддитивного плана — сумма 8 отрезков, его ширина = сумма 8 длин.
# Правда планов пересчитывается по опубликованной соли; сверка — средний регрет 0,475 и опора 0,323 из open_an.json.
import sys, os, json, numpy as np
E = '/home/user/Neu/experiments/'; S = '/home/user/Neu/reviewer/rounds/2027-01-02_MATH_1/precond_truth'
sys.path[:0] = [E + '2026-10-21_PRECOND-01', E + '2026-10-07_SELECT-01']
import sim, harness_precond as HP, analyze_precond as A
salt = open(E + '2026-10-21_PRECOND-01/salts/open_salt.txt').read().strip(); os.makedirs(S + '/truth', exist_ok=True)
for t in HP.tids('open'):
    p = f'{S}/truth/{t}.json'
    if not os.path.exists(p): json.dump([sim.truth(json.load(open(E + f'2026-10-21_PRECOND-01/tasks/{t}.json')), c['plan'], salt) for c in HP.pool(t)], open(p, 'w'))
A.HP.sec_for = lambda stage: S
R, OUT, REF, PB, excl = A.load('open', E + '2026-10-21_PRECOND-01/evals/open.jsonl')
T = sorted({t for t, a, i in R}); CELLS = A.CELLS; Y = np.array([[R.get((t, c, 0), 1.0) for c in CELLS] for t in T])
print('сверка: средний регрет', round(Y.mean(), 3), '(0,475); опора', round(Y[:, CELLS.index(A.ANCH)].mean(), 3), '(0,323); клеток', len(CELLS), 'задач', len(T))
DM = getattr(A, 'DESIGN', None)
X = None
for name in dir(A):
    o = getattr(A, name)
    if isinstance(o, np.ndarray) and o.ndim == 2 and o.shape[0] == 64: X = o; print('матрица плана', name, o.shape)
import prompts_precond as PP
print([n for n in dir(PP) if n.isupper()], [n for n in dir(A) if n.isupper()])
np.save(S + '/Y.npy', Y); json.dump(dict(cells=CELLS, tasks=T), open(S + '/meta.json', 'w'))
