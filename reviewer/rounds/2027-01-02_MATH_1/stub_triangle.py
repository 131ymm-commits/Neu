# Полупериметр (meanWidth_triangle) и отрезок (meanWidth_pair) на настоящих головах: пары и тройки, близкие по точности.
# Ожидание: самообман / [полупериметр/sqrt(2*pi)] около 1, когда разброс точности мал против расстояния (разброс <= 0,1 расстояния).
import json, itertools, numpy as np
d = json.load(open('/home/user/Neu/experiments/2026-11-15_OCSHIFT-01/run/out/answers.json')); rng = np.random.default_rng(7)
def actual(R, T, n, reps=20000):
    N = R.shape[1]; idx = rng.integers(0, N, (reps, n)); C = R[:, idx].mean(2)            # головы × повторы
    C = C + 1e-9 * rng.random(C.shape); j = C.argmax(0); x = C[j, np.arange(reps)] - T[j]; return x.mean(), x.std() / reps ** .5
out = {2: [], 3: []}; n = 64
for env in d['envs']:
    if env['kind'] == 'check' or len(env['problems']) < 500: continue
    R = np.array([h['cols'][env['name']]['correct'] for h in d['heads']], float); T = R.mean(1)
    for k in (2, 3):
        for c in itertools.combinations(range(9), k):
            c = list(c); dist = [np.std(R[i] - R[j]) / n ** .5 for i, j in itertools.combinations(c, 2)]; w = (dist[0] if k == 2 else sum(dist) / 2) / np.sqrt(2 * np.pi)
            if np.ptp(T[c]) <= 0.1 * max(dist) * (1 if k == 2 else 1) and T[c].min() > 0.05:
                b, se = actual(R[c], T[c], n); out[k].append((env['name'], c, round(float(np.ptp(T[c])), 4), b, se, w))
for k, v in out.items():
    if not v: print(k, 'нет подходящих'); continue
    q = np.array([x[3] / x[5] for x in v]); s = sum(x[3] for x in v) / sum(x[5] for x in v)
    print(f'k={k}: наборов {len(v)}, самообман/ширина: медиана {np.median(q):.3f} [{q.min():.3f}; {q.max():.3f}], сумма/сумма {s:.3f}')
    for x in v[:6]: print('   ', x[0], x[1], 'разброс точности', x[2], f'самообман {x[3]:.4f} ± {x[4]:.4f} предсказано {x[5]:.4f}')
# Тройки: точность уравнена удалением случайных задач, где лучшие головы верны (ошибки остаются настоящими).
res = []
for env in d['envs']:
    if env['kind'] == 'check' or len(env['problems']) < 500: continue
    R0 = np.array([h['cols'][env['name']]['correct'] for h in d['heads']], float); T0 = R0.mean(1)
    for c in itertools.combinations(np.flatnonzero(T0 > 0.1), 3):
        R = R0[list(c)]; keep = np.ones(R.shape[1], bool)
        for _ in range(4000):
            T = R[:, keep].mean(1)
            if np.ptp(T) < 5e-4: break
            hi, lo = T.argmax(), T.argmin(); cand = np.flatnonzero(keep & (R[hi] == 1) & (R[lo] == 0))
            if not len(cand): break
            keep[rng.choice(cand)] = False
        Q = R[:, keep]; T = Q.mean(1)
        if np.ptp(T) > 1e-3 or keep.sum() < 800: continue
        per = sum(np.std(Q[i] - Q[j]) for i, j in itertools.combinations(range(3), 2)) / 2 / 8 / np.sqrt(2 * np.pi); b, se = actual(Q, T, 64, 8000); res.append((b, se, per))
res = np.array(res); q = res[:, 0] / res[:, 2]
print(f'тройки с уравненной точностью: {len(res)}; самообман / полупериметр: медиана {np.median(q):.3f} [{q.min():.3f}; {q.max():.3f}], сумма/сумма {res[:,0].sum()/res[:,2].sum():.3f}, средняя ошибка счёта {np.mean(res[:,1]/res[:,2]):.3f}')
