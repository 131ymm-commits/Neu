"""Перечитывание третьей редакции (dff31f77). Только чтение; файлов не пишет. Запуск из корня репозитория: python3 -B <этот файл>
1. Цена шага 4 при пороге «сто записей». 2. Повторились ли у Opus сдвиг и разброс. 3. Доказано ли, что модели переносятся по-разному. 4. Заявка голосов: точные числа."""
import json, collections
import numpy as np
# 1
print('1. Цена опыта «совет против рецензента»: две ветви, 14–19 вызовов, вызов 0,077–0,130 доллара')
for what, d in (('28 черновиков (так посчитано 60–140)', 28), ('100 записей, по 28 записям на 24 черновика', round(100 * 24 / 28)), ('100 записей, одна на черновик', 100)):
    print('   %-44s %3d черновиков: %.0f–%.0f долларов' % (what, d, d * 2 * 14 * .077, d * 2 * 19 * .130))
# 2, 3
P = json.load(open('gha_out/judge00b/posthoc.json')); G = P['groups']
print('2. Сдвиг, разброс, наклон по сотням')
for m in ('haiku', 'opus'):
    print('   %-5s' % m, '; '.join('%s: сдвиг %+.3f, разброс %.3f, наклон %.2f' % (s, G[s + '|' + m]['shift'], G[s + '|' + m]['sigma'], G[s + '|' + m]['slope']) for s in ('main', 'rep')))
rng = np.random.default_rng(20270102)
def sums(s, m):
    """По каждой задаче: сумма (c − c̄)(y − ȳ) и сумма (c − c̄)² по всем её вызовам; c — восемь заявок вызова, y — план из лучшей половины."""
    R = json.load(open(f'experiments/2026-10-28_SCORE-01/evals/{s}_{m}.json'))['rows']
    T = collections.defaultdict(lambda: [0., 0.])
    for r in (R.values() if isinstance(R, dict) else R):
        if not r['valid']: continue
        c, y = np.array(r['p'], float), np.array(r['labels'], float)
        T[r['task']][0] += ((c - c.mean()) * (y - y.mean())).sum(); T[r['task']][1] += ((c - c.mean()) ** 2).sum()
    return T
S = {(s, m): sums(s, m) for s in ('main', 'rep') for m in ('haiku', 'opus')}
K = {s: sorted(set(S[s, 'haiku']) & set(S[s, 'opus'])) for s in ('main', 'rep')}
A = {k: np.array([v[t] for t in K[k[0]]]) for k, v in S.items()}
def slopes(ix):
    b = {k: a[ix[k[0]]].sum(0) for k, a in A.items()}; b = {k: v[0] / v[1] for k, v in b.items()}
    return b['main', 'haiku'] - b['rep', 'haiku'], b['main', 'opus'] - b['rep', 'opus']
full = {s: np.arange(len(K[s])) for s in K}
print('3. Мой счёт наклонов:', {k: round(float(a.sum(0)[0] / a.sum(0)[1]), 3) for k, a in A.items()}, '; задач', {s: len(v) for s, v in K.items()})
h, o = slopes(full)
B = np.array([slopes({s: rng.integers(0, len(K[s]), len(K[s])) for s in K}) for _ in range(4000)])
d = B[:, 1] - B[:, 0]
print('   сотня минус сотня: Haiku %+.3f ± %.3f, Opus %+.3f ± %.3f; разность моделей %+.3f ± %.3f (z = %.2f)' % (h, B[:, 0].std(), o, B[:, 1].std(), o - h, d.std(), (o - h) / d.std()))
# 4
print('4. Заявка голосов минус доля хороших планов, точно')
for s in ('main', 'rep'):
    tr = json.load(open(f'experiments/2026-10-28_SCORE-01/truth/{s}.json'))['tasks']; V = collections.defaultdict(lambda: collections.defaultdict(list))
    for l in open(f'experiments/2026-10-07_SELECT-01/evals/{s}_eval.jsonl'):
        r = json.loads(l)
        if r['error'] is None and r['task'] in tr: V[r['arm']][r['task']].append(r['choice'])
    for arm in ('B_blind', 'D_N'):
        full_n = max(map(len, V[arm].values())); sh, ha, be = [], [], []
        for t, v in V[arm].items():
            ok = [x for x in v if x is not None and x >= 0]
            if len(v) != full_n or not ok: continue
            c = collections.Counter(ok); m = max(c.values()); top = [j for j in c if c[j] == m]; order = sorted(range(8), key=lambda i: -tr[t]['truth'][i])
            sh.append(m / len(v)); ha.append(np.mean([order.index(j) < 4 for j in top])); be.append(np.mean([order[0] == j for j in top]))
        print('   %-4s %-7s голосов %.3f, хорош %.3f, разность %+.3f; лучший %.3f' % (s, arm, np.mean(sh), np.mean(ha), np.mean(sh) - np.mean(ha), np.mean(be)))
