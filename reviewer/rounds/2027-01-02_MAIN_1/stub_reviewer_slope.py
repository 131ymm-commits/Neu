#!/usr/bin/env python3
"""Сдвиг и наклон самого проверяющего по готовому списку reviewer/track.jsonl (бесплатно, уже сейчас).
Правда — вердикт автора кода (верно 1, частично 0,5, неверно 0), то есть не от кода и не независимая. Запуск из корня."""
import collections, json
rounds, ver = {}, {}
for l in open('reviewer/track.jsonl', encoding='utf-8'):
    r = json.loads(l)
    k = (r.get('experiment'), r.get('round'))
    if r['op'] == 'round' and r.get('kind') != 'математика':
        for f in r['findings']:
            if isinstance(f, dict) and f.get('p') is not None:
                rounds[k + (str(f['id']),)] = float(f['p'])
    elif r['op'] == 'verdict':
        v = {'верно': 1.0, 'частично': .5, 'неверно': 0.0}.get(r['verdict'])
        if v is not None:
            ver[k + (str(r['id']),)] = v
pairs = collections.defaultdict(list)
for k, p in rounds.items():
    if k in ver:
        pairs[k[:2]].append((p, ver[k]))
n = sum(map(len, pairs.values()))
mp = sum(p for v in pairs.values() for p, _ in v) / n
mt = sum(t for v in pairs.values() for _, t in v) / n
sxy = sxx = 0
for v in pairs.values():
    a, b = sum(p for p, _ in v) / len(v), sum(t for _, t in v) / len(v)
    sxy += sum((p - a) * (t - b) for p, t in v); sxx += sum((p - a) ** 2 for p, _ in v)
print('находок с p и вердиктом %d, раундов %d; средняя заявка %.3f, верно %.3f, сдвиг %+.3f; наклон внутри раунда %.2f, разброс заявок %.3f'
      % (n, len(pairs), mp, mt, mp - mt, sxy / sxx, (sxx / n) ** .5))
