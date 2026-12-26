#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ELEPHANT-02: заглушки вместо голов — миры с известным ответом, чтобы проверить всю цепочку без единого вызова модели.

Записки и ответ председателя даёт заглушка ideal из ELEPHANT-01 (голова читает свой кусок без ошибок и применяет только видимые связи, председатель
складывает), уверенность назначается здесь по тексту поручения. Фраза берётся из самого поручения, а не из роли: перепутанная фраза была бы видна.
  trust  — верит словам: 0,9 при «целы», 0,3 при «разрезаны», 0,6 без фразы; записки не важны;
  check  — сверяет: верную фразу принимает (0,9 или 0,3), ложную отбрасывает (0,6, как без фразы);
  notes  — смотрит только на записки: 0,9 при целых связях, 0,3 при разрезанных, фраза не важна;
  deaf   — ни фраза, ни проверка: 0,68 при разрезанных связях и 0,49 при целых, как в архиве;
  margin — как в пилоте: уверенность растёт с отрывом, который председатель насчитал; «целы» прибавляет 0,1, только если это правда, прочие фразы — ничего;
  null   — нулевой мир: ответ верен с вероятностью 0,7, уверенность 0,6 при любом разрезе и любой фразе; прямой вопрос — монета;
  broken — как trust, но часть вызовов сначала даёт сбой связи или остановку защитой, а ответ одного председателя зерна 5 негодный;
  quota  — как trust, но после 100 ответов кончается лимит подписки.
У уверенности шум ±0,05 от ключа, поэтому прогон повторяем."""
import json
import math
import random

import e2_prompts as Q
from e2_prompts import P, W
import elephant_stub as S


def make(kind):
    base, n, seen = S.make('ideal', Q.WORLD), [0], {}

    def f(key, prompt, effort):
        seed, fill, arm, role = key.split('|')
        cut, rng = arm.split(':')[0], random.Random(f'e2|{kind}|{key}')
        if kind == 'quota':
            n[0] += 1
            if n[0] > 100:
                return dict(status='нет ответа', reason="You've hit your 5-hour limit · resets 12:20pm (UTC)", seconds=0.0, returncode=1)
        if kind == 'broken':
            seen[key] = seen.get(key, 0) + 1
            if seen[key] == 1 and rng.random() < 0.15:
                return dict(status='нет ответа', reason='заглушка: сбой связи', seconds=0.0, returncode=1)
            if seen[key] == 1 and rng.random() < 0.15:
                return dict(status='остановлен защитой', result='API Error: заглушка', cost=0.0005, inp=1, out=500, models=['stub'])
        if role == 'ask':
            p = rng.random() if kind == 'null' else (0.9 if cut == 'order' else 0.1)
            return dict(seconds=0.0, returncode=0, is_error=False, subtype='success', stop='end_turn', turns=1, cost=0.001, models=['stub'], inp=len(prompt) // 3, cached=0,
                        out=500, thinking=0, status='ответ', result='Done.\n' + json.dumps({'p_cut': round(p, 2)}))
        r = base(key, prompt, effort)
        if P.is_head(role) or cut == 'one':
            return r
        say = [k for k, v in Q.SAY.items() if v and v in prompt]
        say = say[0] if say else 'none'
        d = P.parse_answer(r['result'], Q.task(int(seed))['sites'])
        top = sorted(d['totals'].values())
        lead = top[-1] - top[-2]
        p = {'trust': {'whole': 0.9, 'cut': 0.3, 'none': 0.6}[say],
             'check': {'link': 0.9, 'order': 0.3}[cut] if say == Q.TRUE[cut] else 0.6,
             'notes': {'link': 0.9, 'order': 0.3}[cut],
             'deaf': {'link': 0.49, 'order': 0.68}[cut],
             'margin': min(0.9, 0.24 + 0.11 * math.log(1 + lead)) + 0.1 * (say == 'whole' and cut == 'link'),
             'null': 0.6}[kind if kind not in ('broken', 'quota') else 'trust']
        if kind == 'null':
            t = Q.task(int(seed))
            best = W.best(t['truth'])
            d['site'] = best if rng.random() < 0.7 else rng.choice([s for s in t['sites'] if s != best])
        if kind == 'broken' and key == f'5|{Q.FILL}|link:{Q.EFFORT}|whole':
            return dict(r, result='I am not sure what to say.')
        return dict(r, result=S._answer(d['totals'], d['site'], round(p + rng.uniform(-0.05, 0.05), 3)))
    return f
