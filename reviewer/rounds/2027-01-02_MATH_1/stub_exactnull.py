# Нуль N3c (OCDIV-04) — среднее по группе перестановок G = произведение симметрических групп (голова × страта).
# Среднее по группе считается точно: перестановки разных голов независимы, а значение на месте равномерно по своей страте (транзитивность).
# F0 = среднее по задачам P(какой-то неверный ответ набрал >= max(1, c) голосов | маска ошибок). Сверка с Монте-Карло кода опыта (K = 1000 и K = 10).
import json, sys, time, itertools, numpy as np
H = ['qwen05', 'qwen15', 'smol17', 'smol360', 'falcon1', 'olmo1', 'tinyllama']; NC = 10 ** 9; G = '/home/user/Neu/gha_out/'
def load(env):
    import glob
    col = []; key = None
    for h in H:
        d = json.load(open(glob.glob(f'{G}ocdiv4_test_{h}_{env}/answers_*.json')[0])); e = d['envs'][0]; c = d['cols'][e['name']] if 'cols' in d else d['answers'][e['name']]
        assert key is None or key == e['keys']; key = e['keys']; col.append(c['answer'] if isinstance(c, dict) else c); X = e['X']
    tr = np.array([a + b for a, b in key]); D = np.empty((len(key), len(H)), np.int64)
    for k, c in enumerate(col):
        for i, a in enumerate(c):
            try: v = int(a) - tr[i]; D[i, k] = v if abs(v) < 10 ** 8 else NC + k
            except Exception: D[i, k] = NC + k
    m = tr >= 100 * (X + 1); s = np.array([int(a % 10 + b % 10 >= 10) for a, b in key]); return D[m], s[m]   # вне диапазона: сумма перешла через 100(X+1)
def fm(D):
    num = D < NC; mult = (D[:, :, None] == D[:, None, :]).sum(2); c = (D == 0).sum(1); w = np.where(num & (D != 0), mult, 0).max(1); return (w >= 1) & (w >= c)
def perm(D, s, rng):
    o = D.copy()
    for g in (np.flatnonzero(s == 0), np.flatnonzero(s == 1)):
        for k in range(D.shape[1]):
            w = g[(D[g, k] != 0) & (D[g, k] < NC)]; o[w, k] = D[w[rng.permutation(len(w))], k]
    return o
def parts(x):
    if not x: yield []; return
    f, r = x[0], x[1:]
    for p in parts(r):
        yield [[f]] + p
        for i in range(len(p)): yield p[:i] + [[f] + p[i]] + p[i + 1:]
fact = [1, 1, 2, 6, 24, 120, 720, 5040]; PT = {m: [[tuple(sorted(b)) for b in p] for p in parts(list(range(m)))] for m in range(8)}
def coarser(p):                                           # разбиения, полученные слиянием блоков, с множителем Мёбиуса
    for q in PT[len(p)]: yield [sum((p[i] for i in b), ()) for b in q], np.prod([(-1) ** (len(b) - 1) * fact[len(b) - 1] for b in q])
COEF = {}
for m in range(1, 8):                                     # P(наибольшая кратность >= c) = сумма коэф * произведение S_B
    for c in range(2, m + 1):
        d = {}
        for p in PT[m]:
            if max(map(len, p)) >= c:
                for q, mu in coarser(p): key = tuple(sorted(tuple(sorted(b)) for b in q)); d[key] = d.get(key, 0) + mu
        COEF[(m, c)] = [(k, v) for k, v in d.items() if v]
def exact(D, s):
    tot = 0.0; n = len(D); num = D < NC; wr = num & (D != 0); cc = (D == 0).sum(1)
    for st in (0, 1):
        g = s == st; Dg, W = D[g], wr[g]; vals, inv = np.unique(np.where(W, Dg, 0), return_inverse=True); inv = inv.reshape(Dg.shape); Pm = np.zeros((len(vals), D.shape[1]))
        for k in range(D.shape[1]):
            w = W[:, k]
            if w.any(): Pm[:, k] = np.bincount(inv[w, k], minlength=len(vals)) / w.sum()
        S = {}
        def SB(b):
            if b not in S: S[b] = 1.0 if len(b) == 1 else float(Pm[:, b].prod(1).sum())
            return S[b]
        code = (W * (1 << np.arange(D.shape[1]))).sum(1) * 8 + cc[g]; u, cnt = np.unique(code, return_counts=True)
        for z, q in zip(u, cnt):
            hs = [k for k in range(D.shape[1]) if (z // 8) >> k & 1]; c = z % 8; m = len(hs)
            if m == 0 or m < c: continue
            tot += q * (1.0 if c <= 1 else sum(v * np.prod([SB(tuple(hs[i] for i in b)) for b in key]) for key, v in COEF[(m, c)]))
    return tot / n
rng = np.random.default_rng(5)
for env in sys.argv[1:]:
    D, s = load(env); F = fm(D).mean(); t = time.time(); e = exact(D, s); te = time.time() - t; t = time.time(); mc = np.array([fm(perm(D, s, rng)).mean() for _ in range(1000)]); tm = time.time() - t
    B = 300; dk, de = [], []; t10 = tx = 0
    for _ in range(B):
        r = rng.integers(0, len(D), len(D)); Db, sb = D[r], s[r]; Fb = fm(Db).mean(); t = time.time(); dk.append(Fb - np.mean([fm(perm(Db, sb, rng)).mean() for _ in range(10)])); t10 += time.time() - t; t = time.time(); de.append(Fb - exact(Db, sb)); tx += time.time() - t
    print(f'{env}: задач {len(D)}, F {F:.4f}; F0 точно {e:.5f}, Монте-Карло K=1000 {mc.mean():.5f} ± {mc.std()/1000**.5:.5f} (z {(mc.mean()-e)/(mc.std()/1000**.5):+.2f}); время {te*1e3:.0f} мс против {tm:.1f} с; бутстреп ст.откл. Δ: K=10 {np.std(dk):.5f}, точный нуль {np.std(de):.5f} (уже на {100*(1-np.std(de)/np.std(dk)):.1f} %), время на повтор {t10/B*1e3:.0f} и {tx/B*1e3:.0f} мс')
