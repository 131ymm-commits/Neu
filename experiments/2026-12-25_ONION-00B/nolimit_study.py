#!/usr/bin/env python3
"""ONION-00B, сверка после данных: весь разбор, где записи программ из nolimit.json заменены счётом без предела 2 МБ.
Границы размера из плана (не меньше 500 строк; командная строка - не больше 20 000) применяются заново, к новому размеру.
Вызов: nolimit_study.py <папка вывода> <список.json> <папка с programs_*.json.xz без предела> <programs_*.json.xz замера ...>"""
import glob, json, os, sys
import numpy as np, analyze as Z
key = lambda r: (r['kind'], r['id'])
def merge(old, new):
    """записи замера, где пересчитанные программы заменены; второй ответ - что с ними стало"""
    N = {key(r): r for r in new}; assert len(N) == len(new); assert set(N) <= {key(r) for r in old}; what = lambda r: Z.status(r) or 'в разборе'; s = lambda r: r.get('L0', {}).get('own', 0); a = lambda r: sum(c[1] for c in r.get('commits', ()))
    ch = [dict(род=r['kind'], id=r['id'], было=[what(r), s(r), a(r)], стало=[what(N[key(r)]), s(N[key(r)]), a(N[key(r)])]) for r in old if key(r) in N]; return [N.get(key(r), r) for r in old], [c for c in ch if c['было'] != c['стало']]
if __name__ == '__main__':
    O, lst, D, files = sys.argv[1], json.load(open(sys.argv[2])), sys.argv[3], sys.argv[4:]; new = Z.load(sorted(glob.glob(os.path.join(D, 'programs_*.json.xz')))); R, ch = merge(Z.load(files), new); R = Z.complete(R, lst); out = dict(пересчитано=len(new), сбоев=[[r['id'], r['err']] for r in new if str(r.get('err', '')).startswith('сбой')], изменились=ch)
    for k in ('android', 'cli'):
        s, _ = Z.study(k, sorted((r for r in R if r['kind'] == k), key=lambda r: r['n']), np.random.default_rng(Z.SEED)); out[k] = {q: s[q] for q in ('правило', 'в_разборе', 'живых', 'наборов', 'отсев')}; out[k]['верх'] = s['верх']['все']; out[k]['общее'] = {m: s['общее'][m]['того же назначения'] for m in ('версии', 'широко')}
    json.dump(out, open(os.path.join(O, 'nolimit_study.json'), 'w'), ensure_ascii=False, indent=1); print(json.dumps(out, ensure_ascii=False, indent=1))
