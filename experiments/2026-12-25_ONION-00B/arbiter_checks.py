#!/usr/bin/env python3
"""ONION-00B: пересчёты по находкам арбитра (REVIEW-REPORT.md, «Арбитр»). Всё это сделано после данных; ответ правила от них не меняется.
1) Трети программ по размеру: все перемены вместе с интервалом, без трёх самых больших вкладов, и общее по коду (точная вероятность вместо случайных семёрок).
2) Ответ правила, если поставить в него второй порог плана: 1,18 вместо 3. 3) Насколько верхние края зависят от ряда случайных чисел бутстрепа.
4) Какую долю строк помеченных правок снял каждый способ. Вызов: arbiter_checks.py <папка вывода> <папка gha_out>"""
import glob, json, os, sys
import numpy as np, analyze as Z, marked, review_checks as V
HERE = os.path.dirname(os.path.abspath(__file__)); NAMES = ('малые', 'средние', 'большие'); SHARED = ('версии', 'широко', V.STEPS)

def thirds(kind, R, k3=3):
    """трети живых программ по размеру в начале окна, границы - как в analyze.study"""
    X = sorted((r for r in R if r['kind'] == kind and Z.status(r) is None and r.get('окно_лет', 3) == 3), key=lambda r: r['n']); fam = Z.families(X); live = [Z.alive(r) for r in X]; n = len(X); lv = np.flatnonzero(live); rng = np.random.default_rng(Z.SEED)
    W = np.zeros((Z.BOOT, n)); W[:, lv] = rng.multinomial(len(lv), np.full(len(lv), 1 / len(lv)), Z.BOOT); num, den = np.array([sum(c[1] for c in r['commits']) for r in X], float), np.array([r['L0']['own'] for r in X], float)
    sets = Z.sets_of(X, fam, range(n), sorted({p for r in X for p in r['наборы']}), live); sh = V.Exact(X); g = np.digitize(den, np.quantile(den[lv], [1 / 3, 2 / 3])); out = {}
    def ratio(a, I, log):
        with np.errstate(invalid='ignore'): return Z.interval(float(a[I].sum() / den[I].sum()), (W[:, I] @ a[I]) / (W[:, I] @ den[I]), log)
    for t, name in enumerate(NAMES):
        I = lv[g[lv] == t]; o = I[np.argsort(-num[I], kind='stable')]; U = np.array([i for i in I if any(i in s for s in sets.values())], int); m = {k: np.zeros(n) for k in SHARED}
        for i in U:
            y = [sh.lines(i, [j for j in s if j != i]) for s in sets.values() if i in s]
            for k in SHARED: m[k][i] = np.mean([x[k] for x in y])
        out[name] = dict(программ=len(I), строк=[float(den[I].min()), float(den[I].max())], все=ratio(num, I, True), первые=[X[i]['id'] for i in o[:k3]], доля_первых=float(num[o[:k3]].sum() / num[I].sum()), без_первых=float(num[o[k3:]].sum() / den[o[k3:]].sum()), в_назначениях=len(U), общее={k: ratio(m[k], U, False) for k in SHARED})
    return out

def second_rule(S):
    """ответ правила с порогом кода статей; S - summary.json замера"""
    old, Z.LO = Z.LO, Z.PRICE['код статей']
    try: return {k: Z.verdict(list(S[k]['верх']['все'].values()), [S[k]['общее']['версии']['того же назначения'][q] for q in ('размеров', 'размеров_по_программам', 'размеров_все_вместе')], S[k]['доля_сбоев']) for k in ('android', 'cli')}
    finally: Z.LO = old

def seeds(kind, R, L, variants=('все', 'темп последнего года ×3')):
    """верхние края при других рядах случайных чисел"""
    old, o = Z.SEED, {v: [] for v in variants}
    try:
        for q in L:
            Z.SEED = q; e = V.top(kind, R)['верхний_край']
            for v in variants: o[v].append(e[v])
    finally: Z.SEED = old
    return {v: dict(рядов=len(x), наименьший=min(x), наибольший=max(x)) for v, x in o.items()}

def main(O, G):
    J = lambda *p: json.load(open(os.path.join(*p))); R = Z.complete(Z.load(sorted(glob.glob(os.path.join(G, 'onion00b_run_*', 'programs_*.json.xz')))), J(HERE, 'sample.json')); S, M = J(G, 'onion00b_analysis', 'summary.json'), J(HERE, 'blind', 'marks.json')
    out = dict(трети={k: thirds(k, R) for k in ('android', 'cli')}, правило_при_пороге_статей=second_rule(S), ряды={k: seeds(k, R, range(1, 21)) for k in ('android', 'cli')})
    for k, v in out['трети'].items():                           # сверка с замером: те же трети и те же точки
        for t, x in v.items(): y = S[k]['по_размеру'][t]; assert (x['программ'], x['строк']) == (y['программ'], y['строк']) and abs(x['все'][0] - y['вместе']) < 1e-9, (k, t, x, y)
    rv = J(G, 'onion00b_review', 'review.json')['помеченные_правки']; out['снято_из_помеченных_правок'] = {k: dict(правок=x['правок'], строк_в_них=x['строк_в_них'], крупнейшие_файлы=x['снято_было'], доля=x['снято_было'] / x['строк_в_них']) for k, x in rv.items()}
    json.dump(out, open(os.path.join(O, 'arbiter.json'), 'w'), ensure_ascii=False, indent=1); print(json.dumps(out, ensure_ascii=False, indent=1))

if __name__ == '__main__': main(*sys.argv[1:3])
