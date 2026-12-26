#!/usr/bin/env python3
"""ONION-00: сверка двух прогонов на одних файлах. Вызов: compare_runs.py <папка прежнего> <папка нового>
Печатает поля result.json, которые разошлись; код 1, если разошлось то, что от правки меняться не должно (список MAY — что вправе)."""
import json, os, re, sys
A, B = (json.load(open(os.path.join(d, 'result.json'))) for d in sys.argv[1:3])
MAY = re.compile(r"^B/(состав|состав_читаемых|повтор_по_видам|крупнейшие_корни)(/|$)|^ступени/(ступени_в_читаемых|по_сборке/[^/]+/(общие_библиотеки|редкое))(/|$)")
def flat(x, p=''):
    if isinstance(x, dict):
        for k, v in x.items(): yield from flat(v, f'{p}/{k}' if p else k)
    elif isinstance(x, list):
        for i, v in enumerate(x): yield from flat(v, f'{p}/{i}')
    else: yield p, x
a, b = dict(flat(A)), dict(flat(B)); com = [k for k in a if k in b]; dif = [k for k in com if a[k] != b[k]]; bad = [k for k in dif if not MAY.match(k)]; lost = [k for k in a if k not in b and not MAY.match(k)]
for d in sys.argv[1:3]: pass
ha, hb = ({x['id']: x.get('sha256') for x in json.load(open(os.path.join(d, 'apps.json')))} for d in sys.argv[1:3])
print(f'общих значений {len(com)}; разошлось {len(dif)}, из них не по праву {len(bad)}; пропало {len(lost)}; новых {len([k for k in b if k not in a])}; файлы те же: {ha == hb}')
for k in bad + lost: print('НЕ ПО ПРАВУ', k, a.get(k), b.get(k))
sys.exit(bool(bad or lost or ha != hb))
