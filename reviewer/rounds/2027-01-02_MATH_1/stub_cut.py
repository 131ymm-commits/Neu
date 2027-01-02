# Ранг через разрез в мире ELEPHANT-01. Правда площадки — функция F(часть A, остальные части). Сколько чисел обязана передать голова,
# чтобы председатель мог посчитать F при ЛЮБОМ содержимом остальных частей (сообщения одновременные, переспросить нельзя)?
# Разрез по отделам (link): F = f(A) + g(остальные), матрица разреза ранга <= 2 на площадку -> 6 чисел на голову.
# Разрез по порядку (order): правило об авторе, событие и поправка могут лежать в другой части -> слагаемое на каждую пару (площадка, автор)
# без правила в своей части + каждое условие без своего события. Считаем это число и сверяем с числом чисел в настоящих записках.
import sys, gzip, json, re, collections, numpy as np
sys.dont_write_bytecode = True; E = '/home/user/Neu/experiments/2026-12-25_ELEPHANT-01/'; sys.path.insert(0, E)
import elephant_world as W, elephant_analyze as EA, elephant_prompts as P
recs = {}
for l in gzip.open(E + 'test/calls.jsonl.gz', 'rt'):
    r = json.loads(l)
    if r.get('status') == 'ответ': recs[r['key']] = r
arms = collections.Counter(k.split('|')[2] for k in recs); print('ветви:', dict(arms))
cfg = json.load(open(E + 'config_test.json')); T = {}
def task(seed, fill):
    if (seed, fill) not in T: T[(seed, fill)] = W.make(seed, fill=fill)
    return T[(seed, fill)]
out = collections.defaultdict(list)
for arm in [a for a in arms if a.split(':')[0] in ('order', 'link', 'talk')]:
    cut = 'link' if arm.startswith('link') else 'order'
    for key in {tuple(k.split('|')[:2]) for k in recs if k.split('|')[2] == arm}:
        if int(key[1]) != 1: continue
        t = task(int(key[0]), 1); o = EA.outcome(t, recs, arm)
        if o is None or o['lost']: continue
        parts = W.split(t, cut); need = []; got = []
        for j, part in enumerate(parts):
            ruled = {m.get('about') for m in part if m['kind'] == 'rule'}; pairs = {(m['site'], m['author']) for m in part if m.get('site') and m['kind'] not in ('rule', 'event', 'fix', 'cond')}
            need.append(6 if cut == 'link' else len(pairs)); r = recs.get(f'{key[0]}|1|{arm}|h{j+1}')
            if r: got.append(len(re.findall(r'(?<![\w.])\d[\d,]*', P.parse_note(r['result'])[0] or '')))
        if got: out[arm].append((o['y'], np.mean(need), np.mean(got), np.mean([len(p) for p in parts])))
for a, v in sorted(out.items()):
    v = np.array(v, float); y = v[:, 0]; g = v[:, 2]
    print(f'{a:12s} папок {len(v):3d} решено {y.mean():.2f} | чисел нужно на голову {v[:,1].mean():.1f}, в записке {g.mean():.1f} (записок в куске {v[:,3].mean():.0f}) | решено при записке длиннее медианы {y[g > np.median(g)].mean():.2f}, короче {y[g <= np.median(g)].mean():.2f}')
