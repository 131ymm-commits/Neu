"""Мутанты judge01.py (Независимый проверяющий, JUDGE-01, раунд 1): одна механическая правка каждый.
  python3 mutants.py author            — на проверках автора: selftest, home, проверки из judge01_blind.sh (утечка, цепочка); меняет ли мутант поведение
  python3 mutants.py mine ИСПРАВЛЕННЫЙ — на test_judge01.py поверх исправленного judge01.py
Правда CVO-01 не открывается: команда open получает выдуманные метки."""
import json, os, re, shutil, subprocess, sys, tempfile
R = '/home/user/Neu'; HERE = os.path.dirname(os.path.abspath(__file__)); SRC = R + '/experiments/2027-01-02_JUDGE-01/judge01.py'; JOB = R + '/gha_cache/judge01_blind.sh'
M = [  # волна 1 — до чтения ответа самопроверки
('m01', 'weights', "w[s[t]] += 1 / len(top)", "w[s[t]] += 1"),
('m02', 'boot_miss: склад не пересэмплируется', "j = np.concatenate([g[rng.integers(0, len(g), len(g))] for g in groups])", "j = np.arange(len(hl))"),
('m03', 'boot_miss: половины склада слиты', "groups = [np.flatnonzero(half == g) for g in sorted(set(half.tolist()))]", "groups = [np.arange(len(half))]"),
('m04', 'read: граница ±0,10 только сверху', "max(-lo, hi) < 0.10", "hi < 0.10"),
('m05', 'read: 1,96 → 1,64', "lo, hi = m - 1.96 * sd, m + 1.96 * sd", "lo, hi = m - 1.64 * sd, m + 1.64 * sd"),
('m06', 'slope: разброс заявки вокруг среднего задачи, а не метки', "b += float(((c[m] - c[m].mean()) ** 2).sum())", "b += float(((c[m] - c.mean()) ** 2).sum())"),
('m07', 'head: пустой ответ заявляет 0,5', "return dict(values=None, claim=0.0, fit=0)", "return dict(values=None, claim=0.5, fit=0)"),
('m08', 'head: сверка = формула читается', "fit=int(cvo.formula_values(d.get('formula') or '', xs) == ys)", "fit=int(cvo.formula_values(d.get('formula') or '', xs) is not None)"),
('m09', 'blind: согласие с первым проходом', "h['values'] == maj['values']", "h['values'] == hs[0]['values']"),
('m10', 'blind: утечка — сверка с ветвью A, которой дана верная формула', "maj = cvo.agg_point([h.get('raw') for h in hs], len(pub['queries']))", "maj = cvo.valid_values(r['A'], len(pub['queries']))"),
('m11', 'forecasts: 1 − s → s', "'склад': SHIFT + (1 - s) * lift", "'склад': SHIFT + s * lift"),
('m12', 'forecasts: «как на складе» при 8 вместо 6', "h['claim'][K - 1] - h['hit'][K - 1]", "h['claim'][-1] - h['hit'][-1]"),
('m13', 'truth: роли в другом порядке', "R1=[f(r['C']['r1'][h]) for h in cvo.HEADS]", "R1=[f(r['C']['r1'][h]) for h in sorted(cvo.HEADS)]"),
('m14', 'open: своих 16 → деление на 16', "d['over_task_sd'] / 4 ", "d['over_task_sd'] / 16 "),
('m15', 'open: форма проверяется на той же половине', "a, c = q[:len(q) // 2], q[len(q) // 2:]", "a, c = q[:len(q) // 2], q[:len(q) // 2]"),
('m16', 'open: наклон внутри сверки без сверки', "slope_same_fit=slope(C, y, fit)", "slope_same_fit=slope(C, y)"),
('m17', 'open: знак ошибки прогноза', "error=v - o", "error=o - v"),
('m18', 'expect: Е11 без модуля', "s['own16'] < abs(s['miss'])", "s['own16'] < s['miss']"),
# волна 2 — против своей проверки
('n01', 'fulfilled: среднее отношений', "return float((hit[:, k - 1] - hit[:, 0]).mean() / (claim[:, k - 1] - claim[:, 0]).mean())", "return float(np.nanmean((hit[:, k - 1] - hit[:, 0]) / np.where(claim[:, k - 1] > claim[:, 0], claim[:, k - 1] - claim[:, 0], np.nan)))"),
('n02', 'boot_miss: прибавка заявки не пересэмплируется', "lift[i].mean() - gain[i].mean()", "lift.mean() - gain[i].mean()"),
('n03', 'boot_miss: заявка и правда из разных выборок', "lift[i].mean() - gain[i].mean()", "lift[i].mean() - gain[rng.integers(0, len(gain), len(gain))].mean()"),
('n04', 'read: 0,05 → 0,045', "abs(m) >= 0.05", "abs(m) >= 0.045"),
('n05', 'open: у ролей доля склада при 6, а не при 4', "s, m, over = fulfilled(hc, hh, kk), None, cl - hit", "s, m, over = fulfilled(hc, hh, 6), None, cl - hit"),
('n06', 'open: разброс завышения по всем k', "over_task_sd=float(over[:, kk - 1].std(ddof=1))", "over_task_sd=float(over.std(ddof=1))"),
('n07', 'open: разброс по задачам вместо разброса среднего', "float(x[i].mean(1).std(ddof=1))", "float(x.std(ddof=1))"),
('n08', 'open: знак ошибки замены правды', "bands((hit - e)[:, j])", "bands((e - hit)[:, j])"),
('n09', 'open: смешанные задачи', "((y.mean(1) > 0) & (y.mean(1) < 1)).sum()", "(y.mean(1) > 0).sum()"),
('n10', 'check: самообман первого прохода без нуля снизу', "first_over=float(np.maximum(0, C[:, 0] - y[:, 0]).mean())", "first_over=float((C[:, 0] - y[:, 0]).mean())"),
('n11', 'expect: Е12 без половины', "s['slope_same_fit'] < s['slope'] / 2", "s['slope_same_fit'] < s['slope']"),
('n12', 'expect: Е13 min вместо max', "max(s['form_error']) <= .05", "min(s['form_error']) <= .05"),
('n13', 'expect: Е9 наоборот', "abs(f['согласие с большинством']) < abs(f['склад'])", "abs(f['согласие с большинством']) > abs(f['склад'])"),
('n14', 'truth: верен, если верны точки внутри окна', "cvo.valid_values(x, n))['solved']", "cvo.valid_values(x, n))['acc_in']"),
('n15', 'home: две руки из трёх', "ARMS = ('LOG', 'WIN', 'NONE')", "ARMS = ('LOG', 'WIN')"),
('n16', 'open: доля сбывшегося — разброс без пересэмплирования заявки', "/ (cl[j, kk - 1] - cl[j, 0]).mean()) for j in i]", "/ (cl[:, kk - 1] - cl[:, 0]).mean()) for j in i]"),
]
PROBE = r'''
import importlib.util, io, contextlib, json, os, sys, tempfile
import numpy as np
s = importlib.util.spec_from_file_location('j', sys.argv[1]); j = importlib.util.module_from_spec(s); s.loader.exec_module(j); t = sys.argv[2]
out = {}
with contextlib.redirect_stdout(io.StringIO()):
    j.cmd_home(t + '/h.json'); j.cmd_blind(t + '/b.json')
b = json.load(open(t + '/b.json')); n = b['tasks']
for z, (p, q) in enumerate(((.7, .6), (.3, .9))):
    rng = np.random.default_rng(5 + z); Y = {'SK': (rng.random((n, 6)) < p).astype(float), 'R1': (rng.random((n, 4)) < q).astype(float)}
    with contextlib.redirect_stdout(io.StringIO()): j.cmd_open(t + '/b.json', t + '/h.json', t + '/o.json', Y)
    e = io.StringIO()
    with contextlib.redirect_stdout(e): j.cmd_expect(t + '/o.json')
    out[f'o{z}'] = json.load(open(t + '/o.json')); out[f'e{z}'] = e.getvalue()
out['b'] = b; out['h'] = json.load(open(t + '/h.json')); out['read'] = [j.read(m, sd) for m in np.arange(-.2, .2, .0037) for sd in (.01, .02, .03, .05)]
print(json.dumps(out, sort_keys=True))
'''
def tree(code):
    t = tempfile.mkdtemp(); x = t + '/experiments/2027-01-02_JUDGE-01'; os.makedirs(x)
    for d in ('2026-12-09_CVO-01', '2026-10-28_SCORE-01'): os.symlink(f'{R}/experiments/{d}', f'{t}/experiments/{d}')
    os.symlink(R + '/gha_out', t + '/gha_out'); open(x + '/judge01.py', 'w').write(code); return t, x + '/judge01.py'
def run(a): return subprocess.run([sys.executable, '-B'] + a, capture_output=True, text=True, env=dict(os.environ, OMP_NUM_THREADS='1', PYTHONDONTWRITEBYTECODE='1'))
def probe(f, t):
    r = run(['-c', PROBE, f, t]); return r.stdout if r.returncode == 0 else 'упал: ' + r.stderr[-200:]
if __name__ == '__main__':
    mode = sys.argv[1]; src = open(SRC if mode == 'author' else sys.argv[2]).read(); res = {}
    block = re.search(r"<<'PY'[^\n]*\n(.*?)\nPY\n", open(JOB).read(), re.S).group(1)
    t0, f0 = tree(src); base = probe(f0, t0) if mode == 'author' else None
    ids = sys.argv[2:] if mode == 'author' else []
    for mid, what, a, b in [('исходный', '', '', '')] + [x for x in M if not ids or x[0] in ids]:
        if mid != 'исходный': assert src.count(a) == 1, (mid, src.count(a))
        t, f = tree(src.replace(a, b) if a else src)
        if mode == 'author':
            o = t + '/out'; os.mkdir(o)
            st = [run([f, 'selftest']).returncode, run([f, 'home', o + '/home.json']).returncode, run([f, 'blind', o + '/blind.json']).returncode, run(['-c', block, f, o]).returncode]
            p = probe(f, t); res[mid] = dict(what=what, killed_by=[n for n, c in zip(('selftest', 'home', 'blind', 'утечка и цепочка'), st) if c], alive=not any(st), changes=p != base)
        else:
            r = run([HERE + '/test_judge01.py', f]); bad = [l[4:] for l in r.stdout.splitlines() if l.startswith('НЕТ')]; res[mid] = dict(what=what, killed=r.returncode != 0, by=bad[:3] or r.stderr[-160:])
        print(mid, json.dumps(res[mid], ensure_ascii=False)); shutil.rmtree(t)
    k = [m for m in res if m != 'исходный']
    if mode == 'author': print('мутантов', len(k), '| живых', sum(res[m]['alive'] for m in k), '| живых и меняют поведение', sum(res[m]['alive'] and res[m]['changes'] for m in k))
    else: print('мутантов', len(k), '| убито', sum(res[m]['killed'] for m in k), '| исходный', 'падает' if res['исходный']['killed'] else 'проходит')
    json.dump(res, open(f'{HERE}/mutants_{mode}.json', 'w'), ensure_ascii=False, indent=1)
