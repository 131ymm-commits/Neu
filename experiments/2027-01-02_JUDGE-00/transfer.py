"""Разошлись ли модели по переносу с первой сотни задач на вторую: наклон и самообман выбранного при k = 8. После итогов, вердикта не меняет.

Ошибка — складной нож по задачам (второй способ к бутстрепу проверяющего, reviewer/rounds/2027-01-02_MAIN_2/stub_recheck.py).
Запуск: python3 -I experiments/2027-01-02_JUDGE-00/transfer.py
"""
import json, math, os
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "2026-10-28_SCORE-01", "evals", "")
def table(s, m):
    d = json.load(open(R + f'{s}_{m}.json'))['rows']; out = {}
    for r in (d.values() if isinstance(d, dict) else d):
        if not r['valid']: continue
        c, y = [float(x) for x in r['p']], [float(x) for x in r['labels']]
        mc, my = sum(c) / len(c), sum(y) / len(y)
        t = out.setdefault(r['task'], [0.0, 0.0, [], []])
        t[0] += sum((a - mc) * (b - my) for a, b in zip(c, y)); t[1] += sum((a - mc) ** 2 for a in c)
        top = max(c); best = [i for i, a in enumerate(c) if a == top]
        t[2].append(top - sum(y[i] for i in best) / len(best))          # самообман выбранного (план из лучшей половины)
    return out
D = {(s, m): table(s, m) for s in ('main', 'rep') for m in ('haiku', 'opus')}
def slope(T, skip=None):
    a = sum(v[0] for k, v in T.items() if k != skip); b = sum(v[1] for k, v in T.items() if k != skip); return a / b
def over(T, skip=None):
    v = [sum(x[2]) / len(x[2]) for k, x in T.items() if k != skip]; return sum(v) / len(v)
for name, f in (('наклон', slope), ('самообман k=8', over)):
    full = {k: f(v) for k, v in D.items()}
    diff = (full['rep', 'opus'] - full['main', 'opus']) - (full['rep', 'haiku'] - full['main', 'haiku'])
    var = 0
    for s, sg in (('main', -1), ('rep', 1)):
        K = sorted(set(D[s, 'haiku']) & set(D[s, 'opus'])); n = len(K)
        v = [sg * (f(D[s, 'opus'], k) - f(D[s, 'haiku'], k)) for k in K]; mv = sum(v) / n
        var += (n - 1) / n * sum((x - mv) ** 2 for x in v)
    print(name, {k: round(x, 3) for k, x in full.items()}, f'разность моделей {diff:+.3f} ± {math.sqrt(var):.3f}, z = {diff / math.sqrt(var):.2f}')
