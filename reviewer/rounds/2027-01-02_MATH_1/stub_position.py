# Есть ли эффект позиции плана в SELECT-01 (порядок — одна перестановка на задачу для всех голосов).
# Если позиция не действует, средняя по задачам доля голосов за каждую из 8 позиций равна 1/8. Кластер — задача.
# Запуск: PYTHONPYCACHEPREFIX=/tmp/x python3 -B stub_position.py
import json, collections, numpy as np
D = '/home/user/Neu/experiments/2026-10-07_SELECT-01/evals/'
def shares(stages, arm):
    V = collections.defaultdict(lambda: np.zeros(8))
    for st in stages:
        for l in open(D + f'{st}_eval.complete.jsonl', encoding='utf8'):
            r = json.loads(l); c = r['shown_choice']
            if r['arm'] == arm and isinstance(c, int) and 0 <= c < 8: V[(st, r['task'])][c] += 1
    M = np.array([v / v.sum() for v in V.values() if v.sum() > 0]); return M
rng = np.random.default_rng(1)
for arm in ('B_blind', 'C_N', 'D_N', 'B_zayavka'):
    for stages in (('main',), ('rep',), ('main', 'rep')):
        M = shares(stages, arm); n = len(M); d = M.mean(0) - 1/8
        S = np.cov(M[:, :7].T) / n; chi = float(d[:7] @ np.linalg.solve(S, d[:7]))
        # нуль: в каждой задаче позиции переставлены случайно (группа S8 на каждую задачу)
        T0 = (d ** 2).sum(); R = np.array([((np.array([row[rng.permutation(8)] for row in M]).mean(0) - 1/8) ** 2).sum() for _ in range(2000)])
        # несмещённая оценка дисперсии эффекта позиции: сумма d^2 минус то, что даёт случай
        print(f'{arm:10s} {"+".join(stages):9s} задач {n:3d} доли {np.round(M.mean(0), 3)} хи2(7)={chi:5.1f} p_перест={(1 + (R >= T0).sum()) / 2001:.3f} ст.откл. эффекта позиции = {np.sqrt(max(0, (T0 - R.mean()) / 7)):.3f}')
