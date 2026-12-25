#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ELEPHANT-01: просмотр ОТЛАДОЧНЫХ и пилотных вызовов (на тест не запускать: правда рядом с ответами).
  python3 look.py DIR --world JSON [--each]"""
import argparse, collections, json, os, statistics as st
import elephant_prompts as P
import elephant_world as W


def new_key(k):
    """Ключи первых проб: one|low, copy|2, order|h1 (усилие medium) → one:low|1, one:medium|2, order:medium|h1."""
    s, f, arm, role = k.split('|')
    if ':' in arm: return s, f, arm, role
    if arm == 'one': return s, f, 'one:' + role, '1'
    return s, f, ('one' if arm == 'copy' else arm) + ':medium', role


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('dir'); ap.add_argument('--world', default='{}'); ap.add_argument('--each', action='store_true')
    a = ap.parse_args(); world = json.loads(a.world)
    R, T = {}, {}
    for x in open(os.path.join(a.dir, 'calls.jsonl'), encoding='utf-8'):
        r = json.loads(x)
        if r['status'] == 'ответ': R[new_key(r['key'])] = r
    agg = collections.defaultdict(list); tok = collections.defaultdict(lambda: collections.defaultdict(float))
    for (s, f, arm, role), r in sorted(R.items()):
        t = T.setdefault((s, f), W.make(int(s), fill=int(f), **world))
        g = (f, arm + (':drop' if role.startswith('drop') else ''))
        for k in ('out', 'inp', 'cost', 'thinking'): tok[g][k] += r.get(k) or 0
        if arm.startswith('one') or role == 'chair' or role.startswith('drop'):
            y = P.parse_answer(r['result'], t['sites'])
            ok = y is not None and y['site'] == W.best(t['truth'])
            err = st.mean(abs(y['totals'].get(z, 0) - t['truth'][z]) for z in t['sites']) if y else None
            exact = sum(y['totals'].get(z) == t['truth'][z] for z in t['sites']) if y else 0
            agg[g].append((s, ok, y and y['p_best'], err, exact, y and y['totals'].get(y['site'], 0) - t['truth'][y['site']]))
            if a.each: print(s, f, arm, role, 'верно' if ok else 'НЕТ', 'p', y and y['p_best'], 'точных', exact, 'ср.ошибка', err and round(err, 1), 'выход', r['out'], 'с', r['seconds'])
    print(f"{'ветвь':18s} {'задач':>5s} {'решено':>7s} {'увер.':>6s} {'точных/6':>8s} {'ошибка':>7s} {'завыш.':>7s} | на задачу: {'выход':>7s} {'разм.':>6s} {'вход':>8s} {'$':>7s}")
    for g in sorted(agg, key=lambda z: (int(z[0]), z[1])):
        v = agg[g]; n = len({x[0] for x in v}); ps = [x[2] for x in v if x[2] is not None]; e = [x[3] for x in v if x[3] is not None]; c = [x[5] for x in v if x[5] is not None]
        q = tok[g]
        print(f"{'x'.join(g):18s} {n:5d} {st.mean(x[1] for x in v):7.2f} {st.mean(ps) if ps else 0:6.2f} {st.mean(x[4] for x in v):8.2f} {st.mean(e) if e else -1:7.1f} {st.mean(c) if c else 0:7.1f} |            {q['out']/n:7.0f} {q['thinking']/n:6.0f} {q['inp']/n:8.0f} {q['cost']/n:7.4f}")
    print('всего вызовов', len(R), '| $', round(sum(r['cost'] or 0 for r in R.values()), 4), '| без метки note:', sum(P.parse_note(r['result'])[1] != 'метка' for k, r in R.items() if P.is_head(k[3])))
