#!/usr/bin/env python3
"""ONION-00B: список программ. Вызов: make_sample.py <candidates.json.gz> <папка>. Пишет sample_pilot.json и sample.json.
Порядок внутри назначения - по отпечатку «seed + id»; отбор идёт сверху вниз, один владелец в наборе не больше одного раза.
Android: берём, пока не наберётся PER живых; спящие, попавшиеся по пути, берутся тоже (их доля - как в каталоге). Командная строка: PER подряд."""
import collections, gzip, hashlib, json, os, sys
SEED, PER, MIN_A, MIN_C = '20261225', 40, 30, 20         # PER было 20; увеличено после пробы, до чтения историй замера (PLAN.md)
key = lambda x: hashlib.sha256((SEED + '|' + x['id']).encode()).hexdigest(); owner = lambda x: '/'.join(x['url'].lower().split('/')[2:4])

def draw(X, purposes, per, skip=()):
    """{адрес: программа с наборами}; per - число живых (или считать каждую, если пометки нет)"""
    out = {}
    for p in purposes:
        seen, n = set(), 0
        for x in sorted((x for x in X if p in x['виды']), key=key):
            if n >= per: break
            if x['url'].lower() in skip or owner(x) in seen: continue
            seen.add(owner(x)); n += x.get('живая', True); out.setdefault(x['url'].lower(), dict(id=x['id'], url=x['url'], живая=x.get('живая', True), снята=x.get('снята', False), виды=x['виды'], наборы=[]))['наборы'].append(p)
    return out

def build(C, S):
    wide = set(S['android_широкие']) | set(S['android_игры']); live = collections.Counter(v for x in C['android'] if x['живая'] for v in x['виды']); cli = collections.Counter(v for x in C['cli'] for v in x['виды'])
    narrow = lambda x: [v for v in x['виды'] if v not in wide]; pa, pc = S['проба_android'], S['проба_cli']
    A = sorted(p for p, n in live.items() if n >= MIN_A and p not in wide and p not in pa); B = sorted(p for p, n in cli.items() if n >= MIN_C and p not in pc)
    skip = {x['url'].lower() for x in C['android'] if set(pa) & set(x['виды'])} | {x['url'].lower() for x in C['cli'] if set(pc) & set(x['виды'])}
    row = lambda kind, D: [dict(n=n, род=kind, id=x['id'], url=x['url'], живая=x['живая'], снята=x['снята'], наборы=x['наборы'], назначения=narrow(x)) for n, x in enumerate(sorted(D.values(), key=key))]
    pilot = row('android', draw(C['android'], pa, 8)) + row('cli', draw(C['cli'], pc, 8)); main = row('android', draw(C['android'], A, PER, skip)) + row('cli', draw(C['cli'], B, PER, skip))
    return pilot, main, A, B

if __name__ == '__main__':
    C = json.loads(gzip.open(sys.argv[1]).read()); S = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sets.json'))); pilot, main, A, B = build(C, S)
    main.sort(key=lambda x: hashlib.sha256(('часть|' + x['род'] + x['url']).encode()).hexdigest())            # порядок частей не зависит от назначения
    assert not {x['url'].lower() for x in pilot} & {x['url'].lower() for x in main}
    for f, L in (('sample_pilot.json', pilot), ('sample.json', main)): open(os.path.join(sys.argv[2], f), 'w').write('[\n' + ',\n'.join(json.dumps(x, ensure_ascii=False) for x in L) + '\n]\n')
    c = collections.Counter((x['род'], 'живая' if x['живая'] else 'спящая', 'снята с каталога' if x['снята'] else 'в каталоге') for x in main); print('проба', len(pilot), '| замер', len(main), dict(c), '| наборов: приложения', len(A), 'командная строка', len(B)); print('приложения:', ', '.join(A)); print('командная строка:', ', '.join(B))
