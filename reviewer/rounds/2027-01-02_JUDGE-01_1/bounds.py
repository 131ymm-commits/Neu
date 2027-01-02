"""JUDGE-01, раунд 1: что следует из напечатанных чисел CVO-01 и слепого файла. Поле secret не читается, правда не открывается.
Напечатано (REPORT-CVO-01.md, §2): первый проход 74 из 101, заявка 0,6106, самообман 0,0199, Брайер 0,0564; большинство шести верно в 93 из 101; один проход в среднем 72 % (docs/EVALUATOR.md)."""
import contextlib, importlib.util, io, json, os, tempfile
import numpy as np
R = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..'))
sp = importlib.util.spec_from_file_location('j', R + '/experiments/2027-01-02_JUDGE-01/judge01.py'); j = importlib.util.module_from_spec(sp); sp.loader.exec_module(j)
with tempfile.TemporaryDirectory() as t, contextlib.redirect_stdout(io.StringIO()):
    j.cmd_blind(t + '/b'); j.cmd_home(t + '/h'); b, h = json.load(open(t + '/b')), json.load(open(t + '/h'))
rows, N = b['rows'], len(b['rows'])
C, A, V = (np.array([r['SK'][z] for r in rows], float) for z in ('claim', 'agree', 'valid')); W, cl = j.table(C); ag = j.chosen(W, A)
hc, hh, half = np.array(h['per_task']['claim']), np.array(h['per_task']['hit']), h['per_task']['half']; s = h['fulfilled']['6']; lift = cl[:, 5] - cl[:, 0]
print('1. Средняя заявка: пустой ответ = 0 (judge01.py) %.4f; по годным ответам (analyze_cvo.py, напечатано 0,6364) %.4f' % (C.mean(), np.mean([c[v > 0].mean() if v.any() else 0 for c, v in zip(C, V)])))
c, y, sd_, br = .6106, 74 / 101, .0199, .0564; ecy = c - sd_; ec2 = br + 2 * ecy - y
print('2. Первый проход: неверный заявлял %.3f, верный %.3f; средний квадрат заявки выведен %.4f, виден %.4f; наклон правды по заявке между задачами %.3f' % (sd_ / (1 - y), ecy / y, ec2, (C[:, 0] ** 2).mean(), (ecy - c * y) / (ec2 - c * c)))
r1, w1 = ecy / y, sd_ / (1 - y)
print('   Все проходы как первый дали бы среднюю заявку %.3f, видно %.3f. Шесть самообманов вместе: %.2f, если верные заявляют %.3f, как в первом; 0,12 — только если %.3f' % (.72 * r1 + .28 * w1, C.mean(), 6 * (C.mean() - .72 * r1), r1, (C.mean() - .02) / .72))
L = {}
for p in j.PARTS:
    for r in json.load(open(os.path.join(p, 'answers.json')))['answers']: L[r['id']] = [tuple(x['data']['values']) if x.get('ok') and x.get('data') and len(x['data'].get('values', [])) == 8 else None for x in r['SK']]
def other(i):
    """Большинство неверно: верен один из остальных списков или никакой."""
    l = L[rows[i]['id']]; return [np.zeros(6)] + [np.array([float(x == z) for x in l]) for z in sorted({x for x, a in zip(l, A[i]) if x is not None and not a})]
def put(key, sign):
    """Восемь неверных большинств там, где это сильнее всего двигает key."""
    best = [min(other(i), key=lambda q: sign * key(i, q)) for i in range(N)]; move = [sign * (key(i, best[i]) - key(i, A[i])) for i in range(N)]
    Y = A.copy()
    for i in np.argsort(move)[:8]: Y[i] = best[i]
    return Y
gain = lambda i, q: float((W[i, 5] * q).sum() - q.mean()); top = lambda i, q: float((W[i, 5] * q).sum())
print('3. Прибавка заявки при шести %.4f; доля со склада %.4f; выбранный совпал с большинством в %.4f задач' % (lift.mean(), s, ag[:, 5].mean()))
for nm, k, sg in (('правды у выбранного меньше всего', top, 1), ('больше всего', top, -1), ('прибавка правды наименьшая', gain, 1), ('прибавка правды наибольшая', gain, -1)):
    hit = j.chosen(W, put(k, sg)); m = j.miss(cl, hit, s, 6); sd = j.boot_miss(cl, hit, hc, hh, half, 6, 6, np.random.default_rng(1))
    print('   %-32s верных %.3f, завышение %+.3f, сбылось %.2f, промах %+.3f ± %.3f → %s' % (nm, hit[:, 5].mean(), (cl - hit)[:, 5].mean(), j.fulfilled(cl, hit, 6), m, sd, j.read(m, sd)))
rng = np.random.default_rng(7); can = [i for i in range(N) if len(other(i)) > 1]; res = {}
for _ in range(300):
    Y = A.copy()
    for n_, i in enumerate(rng.choice(can, 8, replace=False)): o = other(i); Y[i] = o[1 + rng.integers(len(o) - 1)] if n_ < 6 else 0
    hit = j.chosen(W, Y); r = j.read(j.miss(cl, hit, s, 6), j.boot_miss(cl, hit, hc, hh, half, 6, 6, rng, 200)); res[r] = res.get(r, 0) + 1
print('   300 случайных допустимых правд:', res)
un = A.sum(1) == 6; print('4. Все шесть списков одинаковы: %d из %d задач, на них %.0f %% прибавки заявки. Склад: верных планов всегда ровно половина: %s' % (un.sum(), N, 100 * lift[un].sum() / lift.sum(), bool(np.allclose(hh[:, 0], .5))))
d, e = hc[:, 0] - hh[:, 0], C.mean(1) - A.mean(1); x = C.mean() - .72 - d.mean(); q = np.hypot(e.std(ddof=1) / N ** .5, d.std(ddof=1) / len(d) ** .5)
print('5. Сдвиг: склад %.3f, CVO-01 %.3f, разность %.3f [%.3f; %.3f] (разброс CVO-01 — по совпадению с большинством вместо правды)' % (d.mean(), C.mean() - .72, x, x - 1.96 * q, x + 1.96 * q))
print('6. Доля склада по числу кандидатов 2…8:', {g: [round(v, 2) for v in h['fulfilled_half'][g].values()] for g in ('main', 'rep')}, '; наклоны в JUDGE-00 — 0,29 и 0,21')
rng = np.random.default_rng(3)
for s1 in (.5, .75, 1.0):
    mu = C.mean(1, keepdims=True); P = np.clip(mu + .08 + s1 * (C - mu), 0, 1); fe = []
    for _ in range(150):
        hit = j.chosen(W, rng.random(P.shape) < P); er = []
        for _ in range(60):
            z = rng.permutation(N); a, c_ = z[:N // 2], z[N // 2:]; sa = j.fulfilled(cl[a], hit[a], 6); er.append([j.miss(cl[c_], hit[c_], sa, k) for k in range(2, 7)])
        fe.append(np.sqrt(np.mean(np.square(er), 0)).max())
    print('7. Е13 на заглушке, где форма верна точно, наклон %.2f: ошибка в среднем %.3f, больше 0,05 в %.0f %% миров' % (s1, np.mean(fe), 100 * np.mean(np.array(fe) > .05)))
