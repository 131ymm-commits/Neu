# Выпуклая оболочка и ширина (meanWidth_union_of_subset_convexHull) на 9 головах Pythia, десять сред OCSHIFT-01.
# Кандидат = вектор «верно/неверно»/sqrt(n). Добавляем: (а) 50 случайных СМЕСЕЙ голов (смесь = «с вероятностью w_h ответить как голова h»,
# балл линеен) — точки внутри оболочки: потолок W и настоящий самообман не должны вырасти; (б) 84 БОЛЬШИНСТВА из трёх (совпали двое — их ответ,
# иначе первая голова) — точки вне оболочки: W обязан вырасти. (в) W(k) для случайных наборов из k голов — убывающая отдача.
import json, itertools, numpy as np
d = json.load(open('/home/user/Neu/experiments/2026-11-15_OCSHIFT-01/run/out/answers.json')); rng = np.random.default_rng(20270103); n = 64
def W(X, M=6000):                               # E max_c <g, x_c>, общий сдвиг убран (ширины не меняет)
    Y = X - X.mean(0); w, V = np.linalg.eigh(Y @ Y.T / Y.shape[1]); A = V * np.sqrt(np.clip(w, 0, None))
    return float((np.random.default_rng(7).standard_normal((M, len(w))) @ A.T).max(1).mean()) / n ** .5
def bias(X, reps=2500):
    r = np.random.default_rng(11); T = X.mean(1); out = np.empty(reps); acc = np.empty(reps)
    for i in range(reps):
        c = X[:, r.integers(0, X.shape[1], n)].mean(1); j = r.choice(np.flatnonzero(c >= c.max() - 1e-12)); out[i], acc[i] = c[j] - T[j], T[j]
    return out.mean(), out.std() / reps ** .5, acc.mean()
S = []; K = []
print('среда | W: 9 голов, +50 смесей, +84 большинства | самообман выбора при n=64: те же три набора | точность выбранного')
for env in d['envs']:
    if env['kind'] == 'check' or len(env['problems']) < 500: continue
    e = env['name']; R = np.array([h['cols'][e]['correct'] for h in d['heads']], float); A = np.array([[str(x) for x in h['cols'][e]['answer']] for h in d['heads']])
    truth = np.array([str(p['a'] + p['b']) for p in env['problems']]); mix = rng.dirichlet(np.ones(len(R)) * .5, 50) @ R; maj = []
    for i, j, k in itertools.combinations(range(len(R)), 3):
        v = np.where(A[j] == A[k], A[j], A[i]); maj.append((v == truth).astype(float))
    maj = np.array(maj); sets = [R, np.vstack([R, mix]), np.vstack([R, maj])]; w = [W(x) for x in sets]; b = [bias(x) for x in sets]; S.append(w + [q[0] for q in b] + [q[2] for q in b] + [b[0][1]])
    print(f'{e:8s} | {w[0]:.4f} {w[1]:.4f} {w[2]:.4f} | {b[0][0]:.4f} {b[1][0]:.4f} {b[2][0]:.4f} (±{b[0][1]:.4f}) | {b[0][2]:.3f} {b[1][2]:.3f} {b[2][2]:.3f}')
    K.append([0.0] + [np.mean([W(R[rng.choice(len(R), k, False)], 3000) for _ in range(12)]) for k in range(2, 10)])
S = np.array(S); m = S.mean(0); K = np.array(K).mean(0)
print(f'среднее: W смеси/9 голов = {m[1]/m[0]:.4f} (ждём 1), большинства/9 голов = {m[2]/m[0]:.3f}; самообман: смеси − 9 голов = {m[4]-m[3]:+.4f}, большинства − 9 голов = {m[5]-m[3]:+.4f}')
print('наибольшее отклонение W(со смесями)/W − 1 по средам:', f'{np.abs(S[:,1]/S[:,0]-1).max():.1e}')
print('W(k), k=1..9:', np.round(K, 4), '| приращения:', np.round(np.diff(K), 4))
