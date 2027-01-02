#!/usr/bin/env python3
"""Проверки указателя математика: ложная строка таблицы должна быть отклонена, верная — пройти.

Запуск: python3 -B tools/test_math_index.py  (код ответа 0 — все проверки прошли)
"""
import io
import json
import os
import sys
import tempfile
from contextlib import redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import math_index as m  # noqa: E402

LEAN = '''import Mathlib.Foo
/-! # Заголовок файла -/
namespace Alpha
/-- Первая теорема. Вторая фраза. -/
theorem one (n : ℕ) (h : 0 < n) : n ≠ 0 := by
  omega
private theorem hidden : True := trivial
section Inner
@[simp] protected lemma two {a b : ℕ}
    (hab : a = b) :
    b = a := hab.symm
end Inner
theorem _root_.Beta.three : 1 + 1 = 2 := rfl
def four : ℕ := 4
/- theorem commented : False := by sorry -/
end Alpha
theorem five : 2 + 2 = 4 := rfl
'''
NAMES = {
    'Alpha.one': ('mathlib', 'F.lean', '5', 'theorem', 'Alpha.one', ''),
    'Alpha.two': ('mathlib', 'F.lean', '9', 'lemma', 'Alpha.two', ''),
}


def src(lib, rel):
    return LEAN


def find_name(name):
    return [NAMES[name]] if name in NAMES else []


FULL = {'ours': 'а', 'question': 'б', 'breaks': 'в', 'saves': 'г', 'check': 'д',
        'map': [['n', 'число голов'], ['h', 'голов больше нуля']], 'p': 0.5}


def row(name, quote):
    return {'id': 'x', 'theorems': [{'name': name, 'quote': quote}]}


def run():
    done = []

    def ok(what, cond):
        done.append((what, bool(cond)))

    got = {n: (k, line, doc) for n, k, line, doc in m.parse(LEAN)}
    ok('разбор: имена с пространством имён', set(got) == {
        'Alpha.one', 'Alpha.two', 'Beta.three', 'Alpha.four', 'five'})
    ok('разбор: закрытое имя не берётся', not any('hidden' in n for n in got))
    ok('разбор: закомментированное имя не берётся', not any('commented' in n for n in got))
    ok('разбор: пояснение при своей теореме', got['Alpha.one'][2].startswith('Первая теорема')
       and got['Alpha.two'][2] == '')
    ok('разбор: номер строки', got['Alpha.one'][1] == 5 and got['five'][1] == 17)

    good = 'theorem one (n : ℕ) (h : 0 < n) : n ≠ 0'
    ok('верная строка проходит', m.check_row(row('Alpha.one', good), src, find_name) == [])
    ok('пробелы и переносы не мешают', m.check_row(
        row('Alpha.two', 'lemma two {a b : ℕ}   (hab : a = b) : b = a'), src, find_name) == [])
    ok('выдуманное имя отклонено', m.check_row(row('Alpha.six', good), src, find_name))
    ok('изменённое утверждение отклонено', m.check_row(
        row('Alpha.one', good.replace('n ≠ 0', 'n = 0')), src, find_name))
    ok('изменённое условие отклонено', m.check_row(
        row('Alpha.one', good.replace('0 < n', '0 ≤ n')), src, find_name))
    ok('цитата соседней теоремы отклонена', m.check_row(
        row('Alpha.one', 'lemma two {a b : ℕ} (hab : a = b) : b = a'), src, find_name))
    ok('короткая цитата отклонена', m.check_row(row('Alpha.one', 'n ≠ 0'), src, find_name))
    ok('пустая цитата отклонена', m.check_row(row('Alpha.one', ''), src, find_name))
    ok('строка без теорем отклонена', m.check_row({'id': 'x'}, src, find_name))
    two = {'id': 'x', 'theorems': [{'name': 'Alpha.one', 'quote': good},
                                   {'name': 'Alpha.six', 'quote': good}]}
    ok('одна ложная теорема из двух — строка отклонена', m.check_row(two, src, find_name))
    cov = []
    m.check_row(row('Alpha.one', '(h : 0 < n) : n ≠ 0 :='), src, find_name, cov)
    ok('доля цитаты считается', len(cov) == 1 and 0.3 < cov[0][1] < 0.9)

    ok('полные поля проходят', m.check_fields(FULL) == [])
    for f in ('ours', 'question', 'breaks', 'saves', 'check', 'map', 'p'):
        ok('без поля %s — отклонена' % f, m.check_fields({k: v for k, v in FULL.items() if k != f}))
        ok('пустое поле %s — отклонена' % f, m.check_fields({**FULL, f: '  ' if f != 'p' else None}))
    ok('одно соответствие — мало', m.check_fields({**FULL, 'map': [['n', 'число голов']]}))
    ok('соответствие без пары отклонено', m.check_fields({**FULL, 'map': [['n', 'число голов'], ['h', ' ']]}))
    ok('p вне отрезка отклонено', m.check_fields({**FULL, 'p': 1.2}) and m.check_fields({**FULL, 'p': True}))

    # Настоящая библиотека на закреплённом коммите: клон, если есть, иначе сеть.
    burnside = 'MulAction.sum_card_fixedBy_eq_card_orbits_mul_card_group'
    tri = 'OAI.LinearAlgebra.SpectralBooks.meanWidth_triangle'
    real = [
        {'id': 'В1', 'theorems': [{'name': burnside, 'quote':
         '(∑ g : G, Fintype.card (fixedBy X g)) = Fintype.card Ω * Fintype.card G'}]},
        {'id': 'В2', 'theorems': [{'name': tri, 'quote':
         'meanWidth {a, b, c} (Finset.insert_nonempty _ _) = (dist a b + dist b c + dist c a) / 2'}]},
    ]
    fake = [
        {'id': 'Л1', 'theorems': [{'name': tri, 'quote':
         'meanWidth {a, b, c} (Finset.insert_nonempty _ _) = (dist a b + dist b c + dist c a) / 3'}]},
        {'id': 'Л2', 'theorems': [{'name': burnside + '_of_selection', 'quote':
         '(∑ g : G, Fintype.card (fixedBy X g)) = Fintype.card Ω * Fintype.card G'}]},
    ]
    for r in real:
        ok('настоящая теорема проходит: ' + r['id'], m.check_row(r) == [])
    for r in fake:
        ok('подделка под настоящую отклонена: ' + r['id'], m.check_row(r))

    def table(obj):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, 't.json')
            with open(p, 'w', encoding='utf-8') as fh:
                fh.write(obj if isinstance(obj, str) else json.dumps(obj, ensure_ascii=False))
            buf = io.StringIO()
            with redirect_stdout(buf):
                code = m.check(type('A', (), {'table': p}))
            return code, buf.getvalue()

    real = [{**FULL, **r} for r in real]
    fake = [{**FULL, **r} for r in fake]
    ok('таблица верных строк — код 0', table({'rows': real})[0] == 0)
    ok('верная теорема без перевода — код 1', table({'rows': [{k: v for k, v in real[0].items() if k != 'map'}]})[0] == 1)
    ok('таблица с подделкой — код 1', table({'rows': real + fake})[0] == 1)
    ok('в таблице отклонены ровно подделки', table({'rows': real + fake})[1].count('ОТКЛОНЕНА') == 2)
    ok('испорченная таблица — код 2', table('{')[0] == 2)
    ok('пустая таблица — код 2', table({'rows': []})[0] == 2)
    return done


def main():
    bad = 0
    res = run()
    for what, good in res:
        if not good:
            bad += 1
            print('НЕ ПРОШЛА:', what)
    print('проверок %d, не прошло %d' % (len(res), bad))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
