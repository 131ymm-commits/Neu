#!/usr/bin/env python3
"""ONION-00B, дополнение после данных (DEVIATIONS.md, пункт 15): приложения Android без файлов на C и C++ и ещё без строк, которые слепые читатели сочли чужими или порождёнными.
Это самое строгое «собственное», какое можно получить из готовых записей: пометки на C и C++ уже ушли вместе с языком, остальные снимаются как в marked.py.
Вызов: nocmarked.py <папка вывода> <marks.json> <noc.json> <programs_*.json.xz счёта без C и C++ ...>. Ответ правила замера этим не меняется."""
import json, os, sys
import numpy as np, analyze as Z, marked
from run_noc import GONE

def rest(M): return [m for m in M if m['род'] == 'android' and '.' + m['путь'].rsplit('.', 1)[-1].lower() not in GONE and m['путь'].rsplit('.', 1)[-1].lower() not in GONE]
def total(R): return sum(r['L0']['own'] for r in R if Z.status(r) is None), sum(c[1] for r in R if Z.status(r) is None for c in r['commits'])

if __name__ == '__main__':
    O, M, lst, files = sys.argv[1], json.load(open(sys.argv[2])), json.load(open(sys.argv[3])), sys.argv[4:]; R = Z.complete(Z.load(files), lst); live = {(r['kind'], r['id']) for r in R if Z.status(r) is None}; m0 = rest(M); m = [x for x in m0 if (x['род'], x['программа']) in live]; print('пометок у программ, которые без C и C++ не прошли по размеру:', len(m0) - len(m), sorted({x['программа'] for x in m0} - {i for _, i in live})); N, done = marked.strip(R, m); assert done == len(m), f'пометок {len(m)}, а место нашли {done}'
    a, b = total(R), total(N); size = sum(x['строк'] for x in m if x['что'] == 'файл'); lines = sum(x['строк_в_файле'] for x in m if x['что'] == 'правка')
    print('пометок', len(m), 'из', len(M), '| из размера снято', a[0] - b[0], 'по пометкам', size, '| из добавленного', a[1] - b[1], 'по пометкам', lines); assert a[0] - b[0] == size and 0 <= lines - (a[1] - b[1]) <= .01 * lines
    s, _ = Z.study('android', sorted(N, key=lambda r: r['n']), np.random.default_rng(Z.SEED)); out = dict(пометок=len(m), правило=s['правило'], верх=s['верх']['все'], в_разборе=s['в_разборе'], живых=s['живых'], наборов=s['наборов'], общее={k: s['общее'][k]['того же назначения'] for k in ('версии', 'широко')})
    json.dump(out, open(os.path.join(O, 'nocmarked.json'), 'w'), ensure_ascii=False, indent=1); print(json.dumps(out, ensure_ascii=False))
