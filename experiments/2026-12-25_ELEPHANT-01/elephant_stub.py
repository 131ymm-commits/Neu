#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ELEPHANT-01: заглушки вместо голов — для сухого прогона всей цепочки. Ни одного вызова модели.

make(вид, мир) → функция (ключ, поручение, усилие) → запись как у настоящего вызова. Виды:
  ideal   — голова читает свой текст без ошибок (elephant_check.totals_from_text), применяет только связи, которые видит; председатель
            складывает итоги записок; второй круг применяет все связи. Уверенность — 0,9 у всех;
  equal   — нулевой мир: ответ любой ветви верен с вероятностью 0,7 независимо от разреза, уверенность 0,7;
  single  — как equal, но одна голова верна с вероятностью 0,95;
  broken  — как ideal, но каждый седьмой вызов сначала даёт сбой связи, каждый пятый — остановку защитой, каждый одиннадцатый ответ
            негодный (без JSON и без метки), а записку h1 задачи с зерном 3 защита останавливает всегда;
  quota   — как ideal, но после 100 ответов кончается лимит подписки.
Случай — от ключа, поэтому прогон повторяем и не зависит от порядка вызовов."""
import json
import random
import re

import elephant_check as C
import elephant_prompts as P
import elephant_world as W


def _answer(tot, site, p):
    return 'Work done.\n' + json.dumps({'totals': tot, 'site': site, 'p_best': p})


def make(kind, world):
    seen, tasks = {}, {}

    def task(seed, fill):
        k = (seed, fill)
        if k not in tasks:
            tasks[k] = W.make(seed, fill=fill, **world)
        return tasks[k]

    def tolerant(memos, t, known):
        """Итоги куска: без ошибок чтения. known='own' — связи только своего куска."""
        keys = {W._key_of(m) for m in memos if m['kind'] in ('rule', 'event', 'fix')}
        tot = {s: 0 for s in t['sites']}
        for m in memos:
            if m.get('site') in tot:
                k = W._key_of(m)
                tot[m['site']] += m['value'] if (known == 'all' or k is None or k in keys) else m['naive']
        return tot

    def f(key, prompt, effort):
        seed, fill, arm, role = key.split('|')
        arm = arm.split(':')[0]
        t = task(int(seed), int(fill))
        rng = random.Random(f'stub|{kind}|{key}')
        base = dict(seconds=0.0, returncode=0, is_error=False, subtype='success', stop='end_turn', turns=1, cost=0.001, models=['stub'],
                    inp=len(prompt) // 3, cached=0, out=1000 if P.is_head(role) else 2000, thinking=0, status='ответ')
        if kind == 'quota':
            seen['n'] = seen.get('n', 0) + 1
            if seen['n'] > 100:
                return dict(status='нет ответа', reason="You've hit your 5-hour limit · resets 12:20pm (UTC)", seconds=0.0, returncode=1)
        if kind == 'broken':
            seen[key] = seen.get(key, 0) + 1
            h = rng.randrange(77)
            if h % 7 == 0 and seen[key] == 1:
                return dict(status='нет ответа', reason='заглушка: сбой связи', seconds=0.0, returncode=1)
            if (h % 5 == 0 and seen[key] == 1) or (seed == '3' and role == 'h1'):
                return dict(base, status='остановлен защитой', result='API Error: заглушка', cost=0.0005, out=500)
            if h % 11 == 0:
                return dict(base, result='I am not sure what to say.')
        if P.is_head(role):
            cut = 'order' if arm == 'talk' else arm
            p = W.split(t, cut)[int(role[1:]) - 1]
            return dict(base, result='<note>' + json.dumps(tolerant(p, t, 'all' if arm == 'talk' else 'own')) + '</note>')
        if kind in ('equal', 'single'):
            ok = rng.random() < (0.95 if kind == 'single' and arm == 'one' else 0.7)
            b = W.best(t['truth'])
            site = b if ok else rng.choice([s for s in t['sites'] if s != b])
            return dict(base, result=_answer(t['truth'], site, 0.7))
        if arm == 'one':
            tot = C.totals_from_text(prompt[prompt.index('Memo '):prompt.index('\n\nDecide which site is the best.')], t['sites'])
        else:
            tot = {s: 0 for s in t['sites']}
            for x in re.findall(r'\{[^{}]*\}', prompt.split('Decide which site is the best.')[0]):
                for s, v in json.loads(x).items():
                    tot[s] += v
        return dict(base, result=_answer(tot, W.best(tot), 0.9))

    return f
