#!/usr/bin/env python3
"""ONION-00B, вопросы, заданные после данных (DEVIATIONS.md, пункт 10). Вызов: posthoc.py <папка вывода> <список.json> <programs_*.json.xz ...>
1) сколько даёт одна самая большая программа и что выйдет без неё; 2) у скольких программ до порога доходят сами общие перемены; 3) сколько общего у быстрых программ.
Ответ правила этим не меняется."""
import json, os, sys
import numpy as np, analyze as Z
MAIN = os.environ.get('O00B_MAIN', '')

def one(kind, R, rng):
    R = [r for r in R if r['kind'] == kind and r.get('окно_лет', 3) == 3 and Z.status(r) is None]; fam = Z.families(R); live = [Z.alive(r) for r in R]; lv = np.flatnonzero(live); n = len(R)
    num = np.array([sum(c[1] for c in r['commits']) for r in R], float); den = np.array([r['L0']['own'] for r in R], float); order = lv[np.argsort(-num[lv], kind='stable')]; cum = np.cumsum(num[order]) / num[lv].sum()
    out = dict(живых=len(lv), половину_строк_дают=int((cum < .5).sum() + 1), первые=[dict(id=R[i]['id'], доля_строк=float(num[i] / num[lv].sum()), размер=int(den[i]), добавлено=int(num[i])) for i in order[:3]])
    def without(gone):
        k = [i for i in range(n) if i not in gone]; Q = [R[i] for i in k]; f = [fam[i] for i in k]; l = [live[i] for i in k]; s = list(Z.sets_of(Q, f, range(len(Q)), sorted({p for r in Q for p in r['наборы']}), l).values()); v = np.flatnonzero(l)
        W = np.zeros((Z.BOOT, len(Q))); W[:, v] = rng.multinomial(len(v), np.full(len(v), 1 / len(v)), Z.BOOT); a, b, t, _ = Z.summaries(num[k], den[k] * np.array(l, float), s, W); return dict(по_наборам=Z.interval(*a), по_программам=Z.interval(*b), все_вместе=Z.interval(*t), наборов=len(s))
    out['никто_не_убран'] = without(set()); out['без_самой_большой'] = without({order[0]}); out['без_десяти_самых_больших'] = without(set(order[:10])) if len(lv) > 20 else None
    sets = Z.sets_of(R, fam, range(n), sorted({p for r in R for p in r['наборы']}), live); sh = Z.Shared(R); m = {}
    for p, s in sets.items():
        for i in s: m.setdefault(i, []).append(sh.lines(i, [j for j in s if j != i], rng))
    u = np.array(sorted(m)); g = {q: np.array([np.mean([x[q] for x in m[i]]) for i in u]) for q in ('версии', 'версии по шагам', 'широко')}; r = num[u] / den[u]; out['в_наборах'] = len(u)
    out['общего_не_меньше_порога'] = {q: {t: dict(программ=int((x / den[u] >= c).sum()), доля=float((x / den[u] >= c).mean())) for t, c in Z.PRICE.items()} for q, x in g.items()}
    fast = r > Z.LO; out['быстрые'] = dict(программ=int(fast.sum()), доля_общего={q: float(x[fast].sum() / num[u][fast].sum()) for q, x in g.items()}, доля_общего_у_остальных={q: float(x[~fast].sum() / num[u][~fast].sum()) for q, x in g.items()}, общего_в_размерах={q: float(np.median(x[fast] / den[u][fast])) for q, x in g.items()},
                          прибавка_к_добавленному=float(sum(R[i]['L1'].get('own', 0) - R[i]['L0']['own'] for i in u[fast]) / num[u][fast].sum()), прибавка_у_остальных=float(sum(R[i]['L1'].get('own', 0) - R[i]['L0']['own'] for i in u[~fast]) / num[u][~fast].sum())) if fast.any() and (~fast).any() else None
    return out

if __name__ == '__main__':
    O, lst, files = sys.argv[1], json.load(open(sys.argv[2])), sys.argv[3:]; R = sorted(Z.complete(Z.load(files), lst), key=lambda r: (r['kind'], r['n'])); rng = np.random.default_rng(Z.SEED)
    out = {k: one(k, R, rng) for k in ('android', 'cli')}
    if os.path.exists(MAIN):                                 # тем же способом без единого исключения обязаны выйти главные числа
        M = json.load(open(MAIN))
        for k in out: assert all(abs(out[k]['никто_не_убран'][q][0] - M[k]['верх']['все'][q][0]) < 1e-9 for q in ('по_наборам', 'по_программам', 'все_вместе')), 'главные числа не повторились'
        print('главные числа повторены')
    json.dump(out, open(os.path.join(O, 'posthoc.json'), 'w'), ensure_ascii=False, indent=1); print(json.dumps(out, ensure_ascii=False, indent=1))
