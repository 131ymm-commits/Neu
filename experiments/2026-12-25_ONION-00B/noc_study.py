#!/usr/bin/env python3
"""ONION-00B, дополнение после данных: разбор приложений Android без файлов на C и C++. Вызов: noc_study.py <папка вывода> <noc.json> <programs_*.json.xz ...>
Тот же разбор (analyze.py, study), другие записи программ (run_noc.py). Ответ правила замера этим не меняется, числа печатаются рядом."""
import json, os, sys
import numpy as np, analyze as Z
if __name__ == '__main__':
    O, lst, files = sys.argv[1], json.load(open(sys.argv[2])), sys.argv[3:]; R = sorted(Z.complete(Z.load(files), lst), key=lambda r: r['n']); s, _ = Z.study('android', R, np.random.default_rng(Z.SEED))
    out = {q: s[q] for q in ('программ_взято', 'отсев', 'в_разборе', 'живых', 'наборов', 'правило', 'верх', 'порог', 'доли')}; out['общее'] = {m: x['того же назначения'] for m, x in s['общее'].items()}
    json.dump(out, open(os.path.join(O, 'noc_study.json'), 'w'), ensure_ascii=False, indent=1); print({q: out[q] for q in ('программ_взято', 'отсев', 'в_разборе', 'живых', 'наборов', 'правило')})
    for v, y in out['верх'].items(): print(f'{v:40s}', *(f'{a}: ' + ' '.join('-' if z is None else f'{z:.2f}' for z in b) for a, b in y.items()), sep=' | ')
    for m, x in out['общее'].items(): print(f'{m:20s}', json.dumps(x, ensure_ascii=False))
