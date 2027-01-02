#!/usr/bin/env python3
"""Какие числа двух текстов не ловит check_texts.py: в каждом числе меняется одна цифра, сверка запускается заново.

Запуск: python3 -B docs/2027-01-02_course/coverage.py — печатает числа, порчу которых сверка не замечает (их проверяют глазами).
Не трогаются: даты, номера утверждений и опытов, ссылки, номера пунктов и разделов.
"""
import importlib.util
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location('ct', os.path.join(HERE, 'check_texts.py'))
ct = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ct)
assert ct.check(ct.DOC, ct.COURSE) == [], 'без порчи сверка не проходит'
SKIP = re.compile(r'\]\([^)]*\)|`[^`]*`|\b[CМНRТА]-\d+\b|№ ?\d+|§ ?\d+|[A-ZА-ЯЁ]{2,}[A-ZА-ЯЁ]*-\d+[A-Z]?|\d\d\.\d\d(?:\.\d{4})?|\d+ (?:сентября|октября|ноября|декабря|января)'
                  r'|\d+–\d+ (?:сентября|октября|ноября|декабря)|20\d\d|^\d+\. |^#+ \d+\.|^\| \d \|', re.M)


def holes(text, check):
    masked = SKIP.sub(lambda m: '_' * len(m.group()), text)
    out, n = [], 0
    for m in re.finditer(r'\d+(?:,\d+)?', masked):
        n += 1
        k = m.end() - 1
        bad = text[:k] + str((int(text[k]) + 3) % 10) + text[k + 1:]
        if not check(bad):
            line = text.count('\n', 0, k) + 1
            out.append(f'  строка {line}: …{text[max(0, m.start() - 45):m.end() + 25]}…'.replace('\n', ' '))
    return n, out


for name, text, check in (('основа', ct.DOC, lambda t: ct.check(t, ct.COURSE)), ('курс', ct.COURSE, lambda t: ct.check(ct.DOC, t))):
    n, out = holes(text, check)
    print(f'{name}: чисел {n}, не ловится {len(out)}')
    print('\n'.join(out))
