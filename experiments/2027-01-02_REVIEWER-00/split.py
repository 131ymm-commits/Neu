"""Журнал ошибок → отдельные пункты: нумерованный пункт записи, а где номеров нет — запись целиком.

Запуск: python3 -B split.py [ВЫХОД.json]. Пункт: id «№/п», заголовок записи, вводные строки («Что случилось», кто нашёл), текст.
"""
import json
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))


def items(text):
    out = []
    parts = [p for p in re.split(r'(?m)^(?=## № ?\d)', text) if re.match(r'## № ?\d', p)]
    for p in parts:
        title, _, body = p.partition('\n')
        n = re.match(r'## № ?(\d+)', title).group(1)
        cut = list(re.finditer(r'(?m)^(\d{1,2})\. ', body))
        # пункты подряд от 1; второй список в записи («Что сделал», «Уроки») — это уже не ошибки, а меры: он идёт в общий хвост
        seq = []
        for m in cut:
            if int(m.group(1)) == len(seq) + 1:
                seq.append(m)
            elif seq:
                break
        if len(seq) < 2:
            out.append(dict(id=f'{n}', title=title[3:].strip(), lead='', text=body.strip()))
            continue
        lead = body[:seq[0].start()].strip()
        ends = [m.start() for m in seq[1:]]
        rest = body[seq[-1].start():]
        stop = re.search(r'\n\s*\n|\n\*\*|\n- \*\*(?:Урок|Исправ|Правил|Замок|Мера)', rest)
        ends.append(seq[-1].start() + (stop.start() if stop else len(rest)))
        tail = body[ends[-1]:].strip()
        for i, m in enumerate(seq):
            out.append(dict(id=f'{n}/{i + 1}', title=title[3:].strip(), lead=lead, text=body[m.start():ends[i]].strip(), tail=tail[:600]))
    return out


if __name__ == '__main__':
    it = items(open(os.path.join(ROOT, 'journal', 'ERRORS.md'), encoding='utf-8').read())
    print('записей', len({x['id'].split('/')[0] + x['title'] for x in it}), 'пунктов', len(it), 'знаков', sum(len(x['text']) for x in it))
    if len(sys.argv) > 1:
        json.dump(it, open(sys.argv[1], 'w'), ensure_ascii=False, indent=0)
