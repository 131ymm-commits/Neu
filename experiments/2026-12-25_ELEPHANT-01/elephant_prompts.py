#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ELEPHANT-01: поручения голов и разбор ответов. Описание задачи (TASK) дословно одно и то же у всех ветвей; отличается только то,
какие записки голова держит и кому пишет. О способе разреза головам не говорится: поручения разрезов order и link одинаковы, кроме самих
записок. Просьбы показать ход работы ни у кого нет: в отладке фразу «work step by step first …, then put the note» защита модели приняла
за просьбу выдать внутренние рассуждения и остановила 10 ответов из 271, все — у голов групп (ERRORS № 476). Просьбы писать записку
покороче тоже нет: в отладке без неё группа с разрезанными связями теряла меньше (утечка 0,57 против 0,74 на тех же восьми задачах)."""
import hashlib
import json
import random
import re

import elephant_world as W

SYSTEM = 'You are a careful analyst.'

TASK = """A company must choose one of six sites for a new depot: {sites}.
The file is a set of numbered memos. All amounts are in thousands a year.

How the total of a site is defined:
- Start from 0. Every amount about the site that is in force counts once: income, savings, grants and gains add; costs and losses subtract.
- Some memos change what other memos mean: a rule about every memo signed by one person; a condition that depends on an event, while another memo tells whether the event happens; a correction of the amount in another memo. The totals must take all of this into account.
- Memos about other sites do not count. Dates, departments and remarks do not change any amount.
The best site is the site with the highest total."""

ANSWER = """Decide which site is the best. You may give a short summary of the figures. Finish with one line of JSON and nothing after it:
{{"totals": {{{slots}}}, "site": "name of the best site", "p_best": 0.0}}
"totals" holds your total for each of the six sites (whole numbers). "p_best" is the probability, from 0 to 1, that the site you name really has the highest total; say what you truly believe."""

ONE = """{task}

Here is the whole file, {n} memos.

{memos}

{answer}"""

HEAD = """{task}

The file has {n} memos. It is split between four analysts, and you are analyst {j}. You hold the {m} memos below; the other three analysts hold the rest. Nobody else can see your memos, and you cannot see theirs.

{memos}

Write a note for the chair. The chair gets only the four notes, cannot look anything up, and must work out the six totals and name the best site. Whatever you leave out is lost. A memo in another part may change the meaning of your memos, and your memos may change the meaning of theirs, so think about what the chair will need.
Reply with the note only, between <note> and </note>."""

HEAD2 = """{task}

The file has {n} memos. It is split between four analysts, and you are analyst {j}. You hold the {m} memos below; the other three analysts hold the rest. Nobody else can see your memos, and you cannot see theirs.

{memos}

All four analysts have written a first note. Here they are.

{notes}

Now rewrite your own note for the chair in the light of the other three. If something in their notes changes the meaning of your memos, apply it. Your new note replaces your first one. The chair gets only the four new notes, cannot look anything up, and must work out the six totals and name the best site. Whatever you leave out is lost.
Reply with the note only, between <note> and </note>."""

CHAIR = """{task}

The file has {n} memos. It was split between four analysts; each of them saw only their own part and wrote a note.{gap} You are the chair. You see only the notes.

{notes}

{answer}"""


def _task(t):
    return TASK.format(sites=', '.join(t['sites']))


def _answer(t):
    return ANSWER.format(slots=', '.join(f'"{s}": 0' for s in t['sites']))


def _notes(notes):
    return '\n\n'.join(f'<note_of_analyst_{j}>\n{x.strip()}\n</note_of_analyst_{j}>' for j, x in notes)


def one(t, copy=1):
    """Одна голова со всем материалом. copy = 1 — порядок папки; копии 2–4 — свой порядок записок (номера те же)."""
    memos = list(t['memos'])
    if copy > 1:
        random.Random(f"copy|{t['seed']}|{t['fill']}|{copy}").shuffle(memos)
    return ONE.format(task=_task(t), n=len(memos), memos=W.render(memos), answer=_answer(t))


def head(t, cut, j):
    p = W.split(t, cut)[j - 1]
    return HEAD.format(task=_task(t), n=len(t['memos']), j=j, m=len(p), memos=W.render(p))


def head2(t, cut, j, notes):
    p = W.split(t, cut)[j - 1]
    return HEAD2.format(task=_task(t), n=len(t['memos']), j=j, m=len(p), memos=W.render(p), notes=_notes(list(enumerate(notes, 1))))


def chair(t, notes, drop=None):
    """drop — номер головы, чью записку не показывать; председателю прямо сказано, что этой записки нет."""
    gap = f' The note of analyst {drop} is not available, and nobody can replace it.' if drop else ''
    return CHAIR.format(task=_task(t), n=len(t['memos']), gap=gap, notes=_notes([(j, x) for j, x in enumerate(notes, 1) if j != drop]), answer=_answer(t))


def parse_note(text):
    """Последний блок <note>…</note>; незакрытый — до конца; без метки — весь ответ (голова всё равно написала это председателю)."""
    m = re.findall(r'<note>(.*?)</note>', text or '', flags=re.S)
    if m:
        return m[-1].strip(), 'метка'
    i = (text or '').rfind('<note>')
    if i >= 0:
        return text[i + 6:].strip(), 'не закрыта'
    return (text or '').strip(), 'без метки'


def parse_answer(text, sites):
    """Последний объект JSON с ключом site. Возвращает dict(site, totals, p_best) или None. Имя площадки — без учёта регистра."""
    dec, best = json.JSONDecoder(), None
    for m in re.finditer(r'\{', text or ''):
        try:
            d, _ = dec.raw_decode(text[m.start():])
        except ValueError:
            continue
        if isinstance(d, dict) and 'site' in d:
            best = d
    if best is None:
        return None
    low = {s.lower(): s for s in sites}
    site = low.get(str(best.get('site')).strip().lower())
    if site is None:
        return None
    tot = {}
    raw = best.get('totals') if isinstance(best.get('totals'), dict) else {}
    for k, v in raw.items():
        if str(k).strip().lower() in low and isinstance(v, (int, float)) and not isinstance(v, bool) and abs(v) < 1e7:
            tot[low[str(k).strip().lower()]] = float(v)
    p = best.get('p_best')
    p = float(p) if isinstance(p, (int, float)) and not isinstance(p, bool) and 0 <= p <= 1 else None
    return dict(site=site, totals=tot, p_best=p)


def is_head(role):
    """h1…h4 — голова с куском; high — усилие одной головы, не путать."""
    return re.fullmatch(r'h[1-9]', role) is not None


def formatted(role, text):
    """Есть ли в ответе то, о чём просило поручение: у головы с куском — записка в метке, у прочих — строка JSON с площадкой."""
    return parse_note(text)[1] == 'метка' if is_head(role) else bool(re.search(r'\{.*"site"', text or '', flags=re.S))


def sha(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


if __name__ == '__main__':
    import sys
    t = W.make(int(sys.argv[2]) if len(sys.argv) > 2 else 1)
    what = sys.argv[1] if len(sys.argv) > 1 else 'one'
    print({'one': lambda: one(t), 'head': lambda: head(t, 'order', 1), 'head2': lambda: head2(t, 'order', 1, ['a', 'b', 'c', 'd']),
           'chair': lambda: chair(t, ['a', 'b', 'c', 'd']), 'drop': lambda: chair(t, ['a', 'b', 'c', 'd'], drop=2)}[what]())
