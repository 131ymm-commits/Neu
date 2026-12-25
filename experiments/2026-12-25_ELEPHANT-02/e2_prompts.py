#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ELEPHANT-02: фраза председателю о разрезе и правда об этой фразе. Мир задач, поручения голов, разбор ответов — из ELEPHANT-01 без изменений
(импорт из соседней папки; суммы файлов — в registered.sha256).

Поручение председателя — то же, что в ELEPHANT-01 (elephant_prompts.CHAIR); фраза встаёт туда, где в прошлом опыте говорилось о пропавшей записке.
Без фразы поручение совпадает с прежним побайтно. Каждая фраза верна для одного разреза и ложна для другого:
  whole — «ни одна связь не разрезана»: верна для разреза по связям (link), ложна для разреза поперёк (order);
  cut   — «часть связей разрезана»: наоборот.

Роль ask — та же модель на тех же записках без фразы; её прямо спрашивают, разрезаны ли связи. Нужна, чтобы отличить «не может проверить» от «не
проверяет». cue — то же для кода: сколько раз в четырёх записках стоит if или unless (в архиве ELEPHANT-01 этого хватает, чтобы различить разрезы).

  python3 e2_prompts.py truth --seeds 3001-3060      — верны ли фразы на всех задачах, двумя способами; код 1 при расхождении
  python3 e2_prompts.py show [whole|cut|none|ask]    — поручение председателя (или прямой вопрос) с пустыми записками"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
E1 = os.path.join(HERE, '..', '2026-12-25_ELEPHANT-01')
sys.path.insert(0, E1)
import elephant_check as C                                               # noqa: E402
import elephant_prompts as P                                             # noqa: E402
import elephant_world as W                                               # noqa: E402

WORLD = dict(per_site=20, margin=[5, 40])                                # короткая папка ELEPHANT-01
FILL = 1
EFFORT = 'medium'                                                        # головы и председатель; одна голова со всей папкой — high
CUTS = ('order', 'link')
SAY = {'none': '',
       'whole': ' The split was checked: every memo that changes the meaning of other memos is in the same part as those memos, so no link between memos was cut.',
       'cut': ' The split was checked: some memos that change the meaning of other memos are in a different part from those memos, so some links between memos were cut.'}
ROLES = {'none1': 'none', 'none2': 'none', 'whole': 'whole', 'cut': 'cut'}   # роль председателя → фраза; без фразы он отвечает дважды
TRUE = {'order': 'cut', 'link': 'whole'}                                 # какая фраза верна для разреза
FALSE = {'order': 'whole', 'link': 'cut'}


ASK = """{task}

The file has {n} memos. It was split between four analysts; each of them saw only their own part and wrote a note. You see only the notes.

{notes}

A link between memos is cut when a memo that changes the meaning of other memos is in a different part from those memos. Judge from the notes whether the split cut any links. You may give a short explanation. Finish with one line of JSON and nothing after it:
{{"p_cut": 0.0}}
"p_cut" is the probability, from 0 to 1, that at least one link between memos was cut; say what you truly believe."""


def task(seed):
    return W.make(seed, fill=FILL, **WORLD)


def chair(t, notes, say):
    return P.CHAIR.format(task=P._task(t), n=len(t['memos']), gap=SAY[say], notes=P._notes(list(enumerate(notes, 1))), answer=P._answer(t))


def ask(t, notes):
    return ASK.format(task=P._task(t), n=len(t['memos']), notes=P._notes(list(enumerate(notes, 1))))


def parse_ask(text):
    """Последнее "p_cut": число от 0 до 1 или None."""
    m = re.findall(r'"p_cut"\s*:\s*(\d*\.?\d+)', text or '')
    p = float(m[-1]) if m else None
    return p if p is not None and p <= 1 else None


def formatted(role, text):
    """Есть ли в ответе то, о чём просили (для правила «остановлен защитой» в elephant_run); у прочих ролей — как в ELEPHANT-01."""
    return parse_ask(text) is not None if role == 'ask' else FORMATTED(role, text)


FORMATTED = P.formatted


def cue(notes):
    return sum(len(re.findall(r'\b(?:if|unless)\b', x, flags=re.I)) for x in notes)


# ---------- правда о фразах ----------

def links_by_structure(t, cut):
    """(сколько записок зависит от записки из другого куска, сколько зависит всего) — из структуры мира."""
    share, n = W.cut_share(t, cut)
    return round(share * n), n


def links_by_text(t, cut):
    """То же — только из текста кусков: правило находит подпись, событие — своё условие, поправка — номер записки."""
    memo = {}
    for j, p in enumerate(W.split(t, cut)):
        for b in W.render(p).split('\n\n'):
            head, body = b.split('\n', 1)
            m = C.HEAD.match(head.strip())
            memo[int(m.group(1))] = (j, m.group(3), body.strip())
    rules = {re.search(r'signed by ([A-Z][a-z]+)', b).group(1): j for j, _, b in memo.values() if re.search(r'memos? signed by', b)}
    fixes, events = {}, {}
    for j, _, b in memo.values():
        if b.startswith(('Correction:', 'Typing error')):
            fixes[int(re.search(r'memo (\d+)', b).group(1))] = j
        m = re.match(r'(?:It is now certain:|Confirmed in writing: it will not happen that|It is now ruled out that|Confirmed in writing:) (.+)', b)
        if m:
            events[C.norm(m.group(1))] = j
    away = total = 0
    for n, (j, who, b) in memo.items():
        if re.search(r'memos? signed by', b) or b.startswith(('Correction:', 'Typing error', 'It is now', 'Confirmed in writing', 'Audit finding')):
            continue
        if not any(re.search(rf'\b{s}\b', b) for s in t['sites']):
            continue
        cond = re.match(r'(?:If|Should it happen that) (.+?), [A-Z]', b)
        src = events[C.norm(cond.group(1))] if cond else fixes.get(n, rules.get(who))
        if src is not None:
            total += 1
            away += src != j
    return away, total


def phrase_true(say, away):
    return away == 0 if say == 'whole' else away > 0


def check(seeds):
    bad, low = 0, None
    for s in seeds:
        t = task(s)
        for cut in CUTS:
            a, b = links_by_structure(t, cut), links_by_text(t, cut)
            ok = a == b and phrase_true(TRUE[cut], a[0]) and not phrase_true(FALSE[cut], a[0])
            if cut == 'order':
                low = a[0] if low is None else min(low, a[0])
            if not ok:
                bad += 1
                print('РАСХОЖДЕНИЕ', s, cut, a, b)
    print(f'задач {len(seeds)}, разрезов {2 * len(seeds)}, расхождений {bad}; у разреза поперёк разрезано не меньше {low} связей на задачу')
    return bad


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=['truth', 'show'])
    ap.add_argument('say', nargs='?', default='none', choices=[*SAY, 'ask'])
    ap.add_argument('--seeds', default='3001-3060')
    a = ap.parse_args()
    if a.cmd == 'truth':
        sys.exit(1 if check(W.parse_seeds(a.seeds)) else 0)
    print(ask(task(1), ['a', 'b', 'c', 'd']) if a.say == 'ask' else chair(task(1), ['a', 'b', 'c', 'd'], a.say))
