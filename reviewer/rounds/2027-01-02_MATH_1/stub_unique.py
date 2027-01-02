# Какой мерой считать силу отбора? Три меры на одних и тех же наборах голов (4, 6, 9 голов Pythia, десять сред OCSHIFT-01, n = 64).
# Точность голов уравнена (выбор по шуму c_h − T_h), поэтому завышение лучшего кандидата должно РАВНЯТЬСЯ W = meanWidth/sqrt(2 pi).
# Соперники: «k независимых кандидатов с обычной ошибкой доли» и «эффективное число по собственным значениям» (доля участия (Σλ)²/Σλ² + 1).
import json, numpy as np
d = json.load(open('/home/user/Neu/experiments/2026-11-15_OCSHIFT-01/run/out/answers.json')); rng = np.random.default_rng(20270104); n = 64
Z = np.random.default_rng(3).standard_normal((60000, 9)); e = [0.0] + [float(np.sort(Z[:, :k], 1)[:, -1].mean()) for k in range(1, 10)]
ek = lambda x: float(np.interp(x, range(1, 10), e[1:])); out = {4: [], 6: [], 9: []}
for env in d['envs']:
    if env['kind'] == 'check' or len(env['problems']) < 500: continue
    R = np.array([h['cols'][env['name']]['correct'] for h in d['heads']], float); T = R.mean(1); N = R.shape[1]
    for k in out:
        for _ in range(1 if k == 9 else 6):
            c = rng.choice(9, k, False); Y = R[c] - T[c, None]; Y = Y - Y.mean(0) * 0; r = np.random.default_rng(5); m = np.array([Y[:, r.integers(0, N, n)].mean(1).max() for _ in range(4000)])
            C = Y @ Y.T / N; J = np.eye(k) - 1 / k; lam, V = np.linalg.eigh(J @ C @ J); lam = np.clip(lam, 0, None); W = float((Z[:, :k] @ (V * lam ** .5).T).max(1).mean()) / n ** .5
            D = np.mean([C[i, i] + C[j, j] - 2 * C[i, j] for i in range(k) for j in range(i)]); pr = lam.sum() ** 2 / (lam ** 2).sum() + 1
            out[k].append((m.mean(), m.std() / 4000 ** .5, W, np.sqrt((T[c] * (1 - T[c])).mean() / n) * e[k], np.sqrt(D / 2 / n) * ek(pr), pr))
print('k  наборов | завышение / W: медиана [мин; макс], сумма/сумма | то же для «k независимых» | для «доли участия» | эффективное число (медиана)')
for k, v in out.items():
    v = np.array(v); f = lambda j: f'{np.median(v[:,0]/v[:,j]):.3f} [{(v[:,0]/v[:,j]).min():.3f}; {(v[:,0]/v[:,j]).max():.3f}] {v[:,0].sum()/v[:,j].sum():.3f}'
    print(k, len(v), '|', f(2), '|', f(3), '|', f(4), '|', f'{np.median(v[:,5]):.1f}', '| ошибка счёта', f'{np.median(v[:,1]/v[:,0]):.3f}')
