#!/usr/bin/env python3
"""ONION-00B: запасной способ «без помеченного» (PLAN.md, «Чужой код»). Вызов: marked.py <папка вывода> <marks.json> <список.json> <programs_*.json.xz ...>
marks.json - список помеченных строк largest.json: {"что": "правка"|"файл", "род", "программа", "правка" (для правок), "путь", "строк_в_файле" или "строк", "почему"}.
Помеченная правка теряет строки этого файла, помеченный файл уходит из размера. Главное число и ответ правила этим не меняются: результат печатается рядом."""
import json, os, sys
import numpy as np, analyze as Z

def strip(R, marks):
    """записи программ без помеченного; второй ответ - сколько пометок нашли своё место"""
    by = {(r['kind'], r['id']): r for r in R if Z.status(r) is None and r.get('окно_лет', 3) == 3}; done = 0; new = {}
    for m in marks:
        k = (m['род'], m['программа'])
        if k not in by: continue
        r = new.setdefault(k, dict(by[k], commits=[list(c) for c in by[k]['commits']], L0=dict(by[k]['L0']), Ly=list(by[k]['Ly'])))
        if m['что'] == 'правка':
            c = r['commits'][m['правка']]; n = min(m['строк_в_файле'], c[1])
            if c[1]: c[2] = round(c[2] * (1 - n / c[1]))
            c[1] -= n
        else: r['L0']['own'] -= m['строк']; r['Ly'][0] -= m['строк']
        done += 1
    return [new.get((r['kind'], r['id']), r) for r in R], done

if __name__ == '__main__':
    O, M, X, files = sys.argv[1], json.load(open(sys.argv[2])), json.load(open(sys.argv[3])), sys.argv[4:]; R, done = strip(Z.complete(Z.load(files), X), M); assert done == len(M), f'пометок {len(M)}, а место нашли {done}'; out = dict(пометок=len(M)); rng = np.random.default_rng(Z.SEED)
    for k in ('android', 'cli'):
        s, _ = Z.study(k, sorted((r for r in R if r['kind'] == k), key=lambda r: r['n']), rng); out[k] = dict(правило=s['правило'], верх=s['верх']['все'], в_разборе=s['в_разборе'], наборов=s['наборов']); print(k, json.dumps(out[k], ensure_ascii=False))
    json.dump(out, open(os.path.join(O, 'marked.json'), 'w'), ensure_ascii=False, indent=1)
