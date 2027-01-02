# Средняя ширина как потолок самообмана от отбора: 9 голов Pythia, десять сред OCSHIFT-01 (архив ответов).
# Отбор: n размеченных задач среды, берём голову с наибольшей долей верных; самообман = доля на этих n минус доля на всей среде.
# Потолок W = E max_h <g, x_h> = meanWidth/sqrt(2*pi), где x_h — голова как вектор «верно/неверно», делённый на sqrt(n).
# U — то же без правды: расстояния между головами по доле РАЗНЫХ ответов (правда не нужна). Треугольник: (d12+d23+d31)/2/sqrt(2*pi).
# Запуск: PYTHONPYCACHEPREFIX=... python3 -B stub_width.py
import json, itertools, numpy as np
d = json.load(open('/home/user/Neu/experiments/2026-11-15_OCSHIFT-01/run/out/answers.json'))
rng = np.random.default_rng(20270102); Z = rng.standard_normal((40000, 9))
def emax(G):                                   # E max гауссова вектора с матрицей Грама G
    w, V = np.linalg.eigh((G + G.T) / 2); A = V * np.sqrt(np.clip(w, 0, None))
    return float((Z[:, :len(G)] @ A.T).max(1).mean())
def gram(D2):                                  # расстояния² -> матрица Грама (центрирование ширины не меняет: meanWidth_translate)
    J = np.eye(len(D2)) - 1 / len(D2); return -0.5 * J @ D2 @ J
def actual(R, T, n, reps=6000):
    N = R.shape[1]; out = np.empty(reps); gain = np.empty(reps)
    for i in range(reps):
        c = R[:, rng.integers(0, N, n)].mean(1); best = np.flatnonzero(c == c.max()); j = rng.choice(best); out[i] = c[j] - T[j]; gain[i] = T[j]
    return out.mean(), out.std() / reps ** .5, gain.mean()
rows = []; trip = []; kmax = [0] + [float(np.sort(rng.standard_normal((200000, k)), 1)[:, -1].mean()) for k in range(1, 41)]
for env in d['envs']:
    if env['kind'] == 'check' or len(env['problems']) < 500: continue
    R = np.array([h['cols'][env['name']]['correct'] for h in d['heads']], float)
    A = np.array([[str(x) for x in h['cols'][env['name']]['answer']] for h in d['heads']])
    T = R.mean(1); H = len(R)
    D2r = np.array([[np.var(R[i] - R[j]) for j in range(H)] for i in range(H)])
    D2a = np.array([[np.mean(A[i] != A[j]) for j in range(H)] for i in range(H)])
    Wr, Wa = emax(gram(D2r)), emax(gram(D2a)); s = np.sqrt((T * (1 - T)).mean()); ke = np.interp(Wr / s, kmax[1:], range(1, 41))
    for n in (16, 64, 256):
        b, se, t = actual(R, T, n); rows.append((env['name'], n, b, se, Wr / n ** .5, Wa / n ** .5, ke, T.min(), T.max()))
    for c in itertools.combinations(range(H), 3):
        c = list(c)
        if np.ptp(T[c]) <= 0.01:
            b, se, _ = actual(R[c], T[c], 64, 3000); per = sum(D2r[i, j] ** .5 for i, j in itertools.combinations(c, 2)) / 2 / 8 / np.sqrt(2 * np.pi)
            trip.append((env['name'], tuple(c), b, se, per))
print('среда  n  самообман ± ош.  потолок W  без правды U  доля от потолка  число независимых голов (из 9)  точность мин..макс')
for r in rows: print(f'{r[0]:8s} {r[1]:4d}  {r[2]:.4f} ± {r[3]:.4f}  {r[4]:.4f}  {r[5]:.4f}  {r[2]/r[4]:.2f}  {r[6]:.1f}  {r[7]:.3f}..{r[8]:.3f}')
B = np.array([[r[2], r[3], r[4], r[5]] for r in rows])
print('нарушений потолка W (самообман > W + 2 ош.):', int((B[:, 0] > B[:, 2] + 2 * B[:, 1]).sum()), 'из', len(B), '| потолка U:', int((B[:, 0] > B[:, 3] + 2 * B[:, 1]).sum()))
for n in (16, 64, 256):
    q = np.array([r[2] / r[4] for r in rows if r[1] == n]); u = np.array([r[2] / r[5] for r in rows if r[1] == n]); print(f'n={n}: самообман/W медиана {np.median(q):.2f} [{q.min():.2f}; {q.max():.2f}]; самообман/U медиана {np.median(u):.2f}')
t = np.array([[x[2], x[4]] for x in trip])
if len(t): print(f'тройки голов с разбросом точности <= 0,01: {len(t)}; отношение самообман / полупериметр: медиана {np.median(t[:,0]/t[:,1]):.3f} [{(t[:,0]/t[:,1]).min():.3f}; {(t[:,0]/t[:,1]).max():.3f}]; сумма/сумма {t[:,0].sum()/t[:,1].sum():.3f}')
