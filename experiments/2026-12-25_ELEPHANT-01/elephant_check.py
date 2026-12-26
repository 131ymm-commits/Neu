#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ELEPHANT-01: вторая проверка правды. Читает ТОЛЬКО текст папки (то же, что видит голова) и считает итоги заново, без структур
elephant_world.py: из него берётся лишь готовый текст. Смысл фраз разбирается по словам, а не по шаблонам генератора.

  python3 elephant_check.py --seeds 1-300 --fills 1,12 --world JSON      — сверка с правдой; код 1 при расхождении
  python3 elephant_check.py --config CONFIG.json                         — то же на всех задачах опыта
"""
import argparse
import json
import re
import sys

HEAD = re.compile(r'^Memo (\d+) \| [^|]+ \| ([A-Za-z]+) \| signed ([A-Za-z]+)$')
MINUS = ('cost', 'costs', 'replaced for', 'needs repairs', 'compensated', 'loses', 'worse off')
PLUS = ('bring in', 'worth', 'adds', 'saves', 'pays', 'sold for', 'earns', 'spares', 'rented out', 'discount', 'refund', 'gains', 'better off')


def norm(s):
    return re.sub(r'\s+', ' ', s.strip().rstrip('.').lower())


def totals_from_text(text, sites, partial=False):
    """partial=True — текст одного куска: условие, о событии которого в куске ничего нет, читается так, будто событие случилось (читатель связь не применил)."""
    blocks = [b.split('\n', 1) for b in text.strip().split('\n\n')]
    memo = {}
    for h, body in blocks:
        m = HEAD.match(h.strip())
        assert m, f'шапка не разобрана: {h!r}'
        memo[int(m.group(1))] = (m.group(3), body.strip())
    # 1. поправки: номер → верная сумма
    fixed = {}
    for n, (_, b) in memo.items():
        if b.startswith(('Correction:', 'Typing error')):
            nums = [int(x) for x in re.findall(r'\d+', b)]
            assert len(nums) == 3, b
            target = nums[0]
            right = nums[1] if b.startswith('Correction:') else nums[2]          # «should read B, not A» / «says A, the right amount is B»
            assert target not in fixed, 'две поправки к одной записке'
            fixed[target] = right
    # 2. события: случилось или нет
    happened = {}
    for _, b in memo.values():
        m = re.match(r'(?:It is now certain|Confirmed in writing): (?!it will not happen)(.+)', b)
        if m:
            happened[norm(m.group(1))] = True
        m = re.match(r'(?:It is now ruled out that|Confirmed in writing: it will not happen that) (.+)', b)
        if m:
            happened[norm(m.group(1))] = False
    # 3. правила о подписи
    factor = {}
    for _, b in memo.values():
        if 'memos signed by' in b or 'memo signed by' in b:
            who = re.search(r'signed by ([A-Z][a-z]+)', b).group(1)
            low = b.lower()
            factor[who] = 2 if 'double' in low else 0 if ('ignore' in low or 'count none' in low) else 0.5 if 'halve' in low else None
            assert factor[who] is not None, b
    # 4. суммы
    out = {s: 0 for s in sites}
    for n, (who, b) in memo.items():
        if b.startswith(('Correction:', 'Typing error', 'It is now', 'Confirmed in writing', 'Audit finding')) or 'signed by' in b:
            continue
        first = b.split('. ')[0]
        hit = [s for s in sites if re.search(rf'\b{s}\b', b)]
        if not hit:
            continue
        assert len(hit) == 1, b
        nums = [int(x) for x in re.findall(r'\d+', b)]
        assert len(nums) == 1, b
        a = fixed.get(n, nums[0]) * factor.get(who, 1)
        cond = re.match(r'(?:If|Should it happen that) (.+?), ' + hit[0], b)
        low = first.lower()
        neg, pos = any(w in low for w in MINUS), any(w in low for w in PLUS)
        if cond:
            assert partial or norm(cond.group(1)) in happened, f'нет записки о событии: {b}'
            if not happened.get(norm(cond.group(1)), True):
                continue
            low = low[low.index(hit[0].lower()):]
            neg, pos = ('loses' in low or 'worse' in low), ('gains' in low or 'better' in low)
        assert neg != pos, f'знак не определён: {b}'
        out[hit[0]] += -a if neg else a
    return out


if __name__ == '__main__':
    import elephant_world as W
    ap = argparse.ArgumentParser()
    ap.add_argument('--seeds', default='1-300')
    ap.add_argument('--fills', default='1')
    ap.add_argument('--world', default='{}')
    ap.add_argument('--config', help='настройка опыта: проверить все задачи всех её папок')
    a = ap.parse_args()
    if a.config:
        with open(a.config, encoding='utf-8') as f:
            todo = [(c['seeds'], c['fill'], c['world']) for c in json.load(f)['cells'].values()]
    else:
        todo = [(a.seeds, int(f), json.loads(a.world)) for f in a.fills.split(',')]
    bad = n = 0
    for seeds, fill, world in todo:
        for s in W.parse_seeds(seeds):
            t = W.make(s, fill=fill, **world)
            got = totals_from_text(W.render(t['memos']), t['sites'])
            n += 1
            if got != t['truth']:
                bad += 1
                print('РАСХОЖДЕНИЕ', s, fill, got, t['truth'])
                if bad > 5:
                    sys.exit(1)
    print(f'задач {n}, расхождений {bad}')
    sys.exit(1 if bad else 0)
