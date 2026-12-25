#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ELEPHANT-01: тесты кода. Запуск: python3 test_elephant.py (без сети и без голов, меньше минуты)."""
import gzip
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import unittest

import elephant_analyze as A
import elephant_check as C
import elephant_prompts as P
import elephant_run as R
import elephant_world as W

WORLD = dict(per_site=10, margin=(15, 100))
TASKS = [W.make(s, fill=f, **WORLD) for s in range(1, 21) for f in (1, 4)]


class World(unittest.TestCase):
    def test_truth_from_text(self):
        for t in TASKS:
            self.assertEqual(C.totals_from_text(W.render(t['memos']), t['sites']), t['truth'])

    def test_splits(self):
        for t in TASKS:
            for cut in ('order', 'link'):
                parts = W.split(t, cut)
                self.assertEqual(sorted(m['n'] for p in parts for m in p), [m['n'] for m in t['memos']])
            self.assertEqual(W.cut_share(t, 'link')[0], 0)
            self.assertGreater(W.cut_share(t, 'order')[0], 0.4)
            sizes = [len(p) for p in W.split(t, 'order')]
            self.assertLessEqual(max(sizes) - min(sizes), 1)

    def test_same_core_in_short_and_long(self):
        for s in range(1, 11):
            a, b = W.make(s, fill=1, **WORLD), W.make(s, fill=4, **WORLD)
            self.assertEqual(a['truth'], b['truth'])
            strip = lambda t: sorted((m['dept'], m['author'], re.sub(r'\bmemo \d+', 'memo N', m['text'])) for m in t['memos'] if m['kind'] in ('plain', 'cond', 'fixed', 'rule', 'event'))
            self.assertEqual(strip(a), strip(b))

    def test_repeatable_and_margin(self):
        for t in TASKS[:10]:
            self.assertEqual(json.dumps(W.make(t['seed'], fill=t['fill'], **WORLD), sort_keys=True), json.dumps(t, sort_keys=True))
            v = sorted(t['truth'].values())
            self.assertTrue(15 <= v[-1] - v[-2] <= 100)
        for s in range(1, 21):                                                                # мир теста: близкие варианты
            v = sorted(W.make(s)['truth'].values())
            self.assertTrue(5 <= v[-1] - v[-2] <= 40)


class Prompts(unittest.TestCase):
    def test_no_truth_in_prompts(self):
        """Правда не попадает в поручение: число итога лучшей площадки встречается не чаще, чем среди самих записок."""
        for t in TASKS:
            for x in (P.one(t), P.head(t, 'order', 1), P.chair(t, ['a', 'b', 'c', 'd'])):
                rest = x.replace(W.render(t['memos']), '')
                for p in W.split(t, 'order'):
                    rest = rest.replace(W.render(p), '')
                self.assertNotIn('truth', rest)
                for v in t['truth'].values():
                    if abs(v) > 6 and v not in (len(t['memos']), len(W.split(t, 'order')[0])):
                        self.assertIsNone(re.search(rf'(?<!\d){abs(v)}(?!\d)', rest), (v, t['seed'], t['fill']))

    def test_cut_not_disclosed(self):
        """Поручения двух разрезов одинаковы, кроме самих записок и их числа."""
        for t in TASKS[:10]:
            for j in range(1, 5):
                a = P.head(t, 'order', j).replace(W.render(W.split(t, 'order')[j - 1]), '#').replace(f"the {len(W.split(t, 'order')[j - 1])} memos", 'the N memos')
                b = P.head(t, 'link', j).replace(W.render(W.split(t, 'link')[j - 1]), '#').replace(f"the {len(W.split(t, 'link')[j - 1])} memos", 'the N memos')
                self.assertEqual(a, b)

    def test_no_request_for_reasoning(self):
        """Просьбы показать ход работы нет ни в одном поручении (защита модели останавливает такие ответы)."""
        t = TASKS[0]
        for x in (P.one(t), P.head(t, 'order', 1), P.head2(t, 'order', 1, ['a'] * 4), P.chair(t, ['a'] * 4)):
            self.assertIsNone(re.search(r'step by step|think aloud|show your (work|reasoning)|scratch|as short as', x, flags=re.I))

    def test_copies_same_memos(self):
        t = TASKS[0]
        for i in (2, 3, 4):
            x = P.one(t, i)
            self.assertNotEqual(x, P.one(t))
            self.assertEqual(sorted(x.split('\n\n')), sorted(P.one(t).split('\n\n')))

    def test_drop(self):
        """Без одной записки: её текста нет, остальные на месте, о пропаже сказано; с полным составом о пропаже не говорится."""
        t, notes = TASKS[0], ['alpha', 'beta', 'gamma', 'delta']
        x = P.chair(t, notes, drop=2)
        self.assertNotIn('beta', x)
        self.assertTrue(all(q in x for q in ('alpha', 'gamma', 'delta', 'note_of_analyst_4', 'The note of analyst 2 is not available')))
        self.assertNotIn('not available', P.chair(t, notes))

    def test_parse(self):
        s = TASKS[0]['sites']
        ok = 'text {"x": 1}\n' + json.dumps({'totals': {x: i for i, x in enumerate(s)}, 'site': s[5], 'p_best': 0.6})
        self.assertEqual(P.parse_answer(ok, s)['site'], s[5])
        self.assertEqual(P.parse_answer(ok, s)['p_best'], 0.6)
        self.assertIsNone(P.parse_answer('no json', s))
        self.assertIsNone(P.parse_answer('{"site": "Atlantis"}', s))
        self.assertIsNone(P.parse_answer(json.dumps({'site': s[0], 'p_best': 7}), s)['p_best'])
        self.assertEqual(P.parse_note('a <note>one</note> b <note> two </note>'), ('two', 'метка'))
        self.assertEqual(P.parse_note('a <note>one'), ('one', 'не закрыта'))
        self.assertEqual(P.parse_note('plain'), ('plain', 'без метки'))
        self.assertTrue(P.is_head('h1') and not P.is_head('high') and not P.is_head('chair'))
        self.assertTrue(P.formatted('h1', 'a <note>x</note>') and not P.formatted('h1', "I can't continue") and not P.formatted('h2', 'x <note> y'))
        self.assertTrue(P.formatted('chair', ok) and not P.formatted('1', 'I cannot continue') and not P.formatted('drop1', None))


class Stats(unittest.TestCase):
    def test_mcnemar(self):
        self.assertAlmostEqual(A.mcnemar(5, 0), 2 / 32)
        self.assertEqual(A.mcnemar(0, 0), 1.0)
        self.assertEqual(A.mcnemar(3, 3), 1.0)
        self.assertAlmostEqual(A.mcnemar(10, 2), 2 * sum(math.comb(12, i) for i in range(3)) / 2 ** 12)

    def test_holm(self):
        h = A.holm({'a': 0.01, 'b': 0.04, 'c': 0.03})
        self.assertAlmostEqual(h['a'], 0.03)
        self.assertAlmostEqual(h['c'], 0.06)
        self.assertAlmostEqual(h['b'], 0.06)

    def test_signflip(self):
        self.assertLess(A.signflip([1.0] * 12, 20000, 1), 0.001)
        self.assertGreater(A.signflip([1.0, -1.0] * 6, 20000, 1), 0.9)

    def test_mark(self):
        r = dict(p_holm=0.01, diff=0.2, budget=True, cost_a=0.01, cost_b=0.02)
        self.assertEqual(A.mark(r, 0.05), 'А')
        self.assertEqual(A.mark(dict(r, cost_a=0.0209), 0.05), 'А')                       # в пределах 1,05
        self.assertEqual(A.mark(dict(r, cost_a=0.03), 0.05), 'А, но дороже')
        self.assertEqual(A.mark(dict(r, cost_a=0.03, budget=False), 0.05), 'А')
        self.assertEqual(A.mark(dict(r, diff=-0.2), 0.05), 'Б')                           # победа Б засчитана, хотя Б дороже
        self.assertEqual(A.mark(dict(r, p_holm=0.2), 0.05), 'не различены')

    def test_same(self):
        q = dict(margin=0.15)
        self.assertEqual(A.same(q, dict(ci=[-0.1, 0.1])), 'разницы нет')
        self.assertEqual(A.same(q, dict(ci=[-0.2, 0.1])), 'не решено')
        self.assertEqual(A.same(q, dict(ci=[0.05, 0.3])), 'разница есть')

    def test_leak(self):
        """Читатель, который теряет долю w поправки от разрезанных связей, даёт утечку w; точный — 0."""
        for w in (0.0, 0.5, 1.0):
            rows = []
            for t in TASKS:
                g = A.cut_shift(t)
                self.assertGreater(sum(abs(x) for x in g.values()), 0)
                rows.append(A.judge(t, dict(site=t['sites'][0], p_best=0.5, totals={s: t['truth'][s] + w * g[s] for s in t['sites']})))
            self.assertAlmostEqual(A.leak(rows)['value'], w)
        rows = [A.judge(t, dict(site=t['sites'][0], p_best=0.5, totals={s: t['truth'][s] + 7 for s in t['sites']})) for t in TASKS]
        self.assertLess(abs(A.leak(rows)['value']), 0.15)                                   # ошибка, не связанная со связями

    def test_without_best(self):
        """Семь побед без поражений: p = 0,016, метка «А»; без одной задачи — шесть, p = 0,031, метка держится. Шесть без одной — 0,0625, падает."""
        row = lambda y: dict(y=y, p=0.5, over=0.0, out=1, cost=1.0, base=1.0)
        for wins, after in ((7, 'А'), (6, 'не различены')):
            tab = {'a': {i: row(1) for i in range(10)}, 'b': {i: row(0 if i < wins else 1) for i in range(10)}}
            tests = {'T': dict(A.compare(tab, 'solved', 'a', 'b', 100))}
            tests['T']['p_holm'] = tests['T']['p']
            self.assertEqual(A.mark(tests['T'], 0.05), 'А')
            x = A.without_best(tab, tests, 'T', dict(nperm=100, alpha=0.05))
            self.assertEqual((x['mark'], x['seed'] < wins), (after, True))

    def test_self_guard(self):
        """Самообман засчитывается только ветви, которая сама себя завышает: «меньше себя недооценивает» — не самообман (заседание 97)."""
        def tab(ya, pa, yb, pb, n=30):
            row = lambda y, p, i: dict(y=int(i < y * n), p=p, over=0.0, out=1, cost=1.0, base=1.0)
            return {'a': {i: row(ya, pa, i) for i in range(n)}, 'b': {i: row(yb, pb, i) for i in range(n)}}
        def look(*x):
            r = dict(A.compare(tab(*x), 'selfdec', 'a', 'b', 20000), hyp='H')
            r['p_holm'] = r['p']
            self.assertAlmostEqual(r['part_solved'] + r['part_conf'], r['diff'])
            return A.mark(r, 0.05), A.verdicts({'T': r}, 0.05)['H']
        self.assertEqual(look(0.9, 0.75, 0.9, 0.45), ('А, но без завышения', 'не решено'))         # обе себя недооценивают
        self.assertEqual(look(0.9, 0.45, 0.9, 0.75), ('Б, но без завышения', 'не решено'))
        self.assertEqual(look(0.5, 0.75, 0.9, 0.75), ('А', 'подтверждена'))
        self.assertEqual(look(0.9, 0.75, 0.5, 0.75), ('Б', 'опровергнута'))
        self.assertEqual(look(0.9, 0.75, 0.9, 0.75)[0], 'не различены')

    def test_self_guard_one_task(self):
        """Устойчивость к одной задаче считает завышение заново: оно держится на одной задаче — без неё метка «без завышения»."""
        row = lambda p, y: dict(y=y, p=p, over=0.0, out=1, cost=1.0, base=1.0)
        a = {i: row(0.99, 1) for i in range(20)} | {20: row(0.5, 0)}                               # p − y: двадцать по −0,01 и одна +0,5
        b = {i: row(0.3, 1) for i in range(21)}
        tests = {'T': A.compare({'a': a, 'b': b}, 'selfdec', 'a', 'b', 5000)}
        tests['T']['p_holm'] = tests['T']['p']
        self.assertEqual(A.mark(tests['T'], 0.05), 'А')
        self.assertEqual(A.without_best({'a': a, 'b': b}, tests, 'T', dict(nperm=5000, alpha=0.05))['mark'], 'А, но без завышения')

    def test_power_without_overconfidence(self):
        """Мир заседания 97: никто себя не завышает, у предсказанной ветви уверенность выше. Раньше H3 «подтверждалась» в 0,69 миров."""
        import elephant_power as Q
        with open('config_test.json', encoding='utf-8') as f:
            cfg = json.load(f)
        arms = {c: sorted({q[x] for q in cfg['tests'] + cfg['same'] if q['cell'] == c for x in 'ab'}) for c in cfg['cells']}
        up = {(q['cell'], q['a']) for q in cfg['tests'] if q['measure'] == 'selfdec'}
        sc = dict(solve={c: {a: 0.95 for a in v} for c, v in arms.items()}, cost={c: {a: 0.01 for a in v} for c, v in arms.items()},
                  conf={c: {a: [0.6, 0.6] if (c, a) in up else [0.3, 0.3] for a in v} for c, v in arms.items()})
        r = Q.run(cfg, sc, 60, 5)
        for k in ('S3', 'L3', 'X6'):
            self.assertEqual(r['marks'][k].get('А', 0), 0)
            self.assertGreater(r['marks'][k]['А, но без завышения'], 0.5)
        self.assertNotIn('подтверждена', r['verdicts']['H3'])

    def test_base_price(self):
        """Третий счёт расхода: цена каждого вызова пилота 2 — базовая ставка, а при входе длиннее 100 тыс. токенов — впятеро больше."""
        n = 0
        with gzip.open('pilot/calls.jsonl.gz', 'rt', encoding='utf-8') as f:
            for r in map(json.loads, f):
                if r['status'] == 'ответ':
                    n += 1
                    self.assertAlmostEqual(r['cost'], (r['inp'] * A.RATE[0] + r['out'] * A.RATE[1]) * (5 if r['inp'] > 100000 else 1), 9)
        self.assertEqual(n, 520)

    def test_partial_text(self):
        """Итоги кусков, прочитанные из текста, равны итогам из структуры: на них стоит вторая проверка потери связей."""
        for t in TASKS:
            for cut in ('order', 'link'):
                self.assertEqual([C.totals_from_text(W.render(p), t['sites'], partial=True) for p in W.split(t, cut)], W.part_totals(t, cut))

    def test_verdicts(self):
        def v(*diffs):
            return A.verdicts({i: dict(hyp='H', p_holm=0.01 if d else 1.0, diff=d, budget=False) for i, d in enumerate(diffs)}, 0.05)['H']
        self.assertEqual(v(0.2, 0.2), 'подтверждена')
        self.assertEqual(v(0.2, 0), 'подтверждена частично')
        self.assertEqual(v(0, 0), 'не решено')
        self.assertEqual(v(0.2, -0.2), 'опровергнута')

    def test_vote(self):
        s = ['A', 'B', 'C', 'D', 'E', 'F']
        mk = lambda x, p: dict(site=x, totals={x: 10.0}, p_best=p)
        self.assertEqual(A.vote([mk('A', 0.5), mk('B', 0.9), mk('A', 0.5), mk('C', 0.9)], s)['site'], 'A')
        self.assertEqual(A.vote([mk('A', 0.5), mk('B', 0.9)], s)['site'], 'B')              # поровну голосов → больше уверенность
        self.assertAlmostEqual(A.vote([mk('A', 0.8), mk('B', 0.5), mk('A', 0.6)], s)['p_best'], (0.8 + 0.1 + 0.6) / 3)
        self.assertIsNone(A.vote([None, None], s))

    def test_over(self):
        """Завышение: разность мер, обрезка выброса, отсутствие заявки."""
        x = lambda o: dict(y=1, p=1.0, over=o, out=1, cost=1.0, base=1.0)
        tab = dict(a={i: x(o) for i, o in enumerate([0.5, 9.0, None, 0.1])}, b={i: x(0.0) for i in range(4)})
        self.assertAlmostEqual(A.compare(tab, 'over', 'a', 'b', 100)['diff'], (0.5 + 3.0 + 0 + 0.1) / 4)

    def test_judge(self):
        t = TASKS[0]
        b = W.best(t['truth'])
        o = A.judge(t, dict(site=b, totals=dict(t['truth']), p_best=0.9))
        self.assertEqual((o['y'], o['exact'], o['regret'], o['over']), (1, 6, 0, 0))
        w = min(t['truth'], key=t['truth'].get)
        o = A.judge(t, dict(site=w, totals={w: t['truth'][b]}, p_best=None))
        self.assertEqual((o['y'], o['p']), (0, 0.0))
        self.assertGreater(o['over'], 0)
        self.assertEqual(A.judge(t, None)['regret'], 1.0)


def keys_of(d):
    with open(os.path.join(d, 'calls.jsonl'), encoding='utf-8') as f:
        return [json.loads(x)['key'] for x in f]


class Chain(unittest.TestCase):
    """Вся цепочка на заглушках: известный ответ, продолжение с места, предел трат."""
    CFG = {'alpha': 0.05, 'nperm': 2000, 'cells': {'S': dict(seeds='1-40', fill=1, world=dict(per_site=20), removal=['vote4:low', 'link:low'],
                                                               arms=['one:low', 'vote4:low', 'order:low', 'link:low', 'talk:low'])},
           'tests': [dict(name='T1', hyp='H1', cell='S', measure='solved', a='one:low', b='order:low', budget=True),
                     dict(name='T3', hyp='H2', cell='S', measure='solved', a='link:low', b='order:low', budget=False),
                     dict(name='T5', hyp='H3', cell='S', measure='selfdec', a='order:low', b='one:low', budget=False)],
           'same': [dict(name='E1', cell='S', a='link:low', b='one:low', margin=0.15)]}
    ARGS = ['--seeds', '1-40', '--arms', 'one:low,copy:low,order:low,link:low,talk:low,drop:low', '--world', '{"per_site": 20}']

    def run_stub(self, kind, d, limit='100'):
        return R.main(['--out', d, '--limit', limit, '--stub', kind] + self.ARGS)

    def test_known_answer(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(self.run_stub('ideal', d), 0)
            r = A.analyze(self.CFG, d)
            self.assertEqual(r['verdicts'], {'H1': 'подтверждена', 'H2': 'подтверждена', 'H3': 'подтверждена'})
            self.assertEqual(r['cells']['S']['link:low']['solved'], 1.0)
            self.assertEqual(r['cells']['S']['talk:low']['solved'], 1.0)
            self.assertEqual(r['incomplete'], {})
            self.assertEqual(r['same']['E1']['mark'], 'разницы нет')
            self.assertEqual(r['removal']['S']['vote4:low']['hurt'], 0)
            self.assertAlmostEqual(r['cells']['S']['link:low']['leak']['value'], 0)
            self.assertGreater(r['cells']['S']['order:low']['leak']['value'], 0.8)     # заглушка связи чужого куска не применяет
            self.assertEqual(r['cells']['S']['vote4:low']['any_right'], 1.0)

    def test_null_world(self):
        with tempfile.TemporaryDirectory() as d:
            self.run_stub('equal', d)
            self.assertEqual(set(A.analyze(self.CFG, d)['verdicts'].values()), {'не решено'})

    def test_resume_and_limit(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(self.run_stub('ideal', d, '0.05'), 3)
            self.assertLess(len(keys_of(d)), 100)
            self.assertEqual(self.run_stub('ideal', d), 0)
            keys = keys_of(d)
            self.assertEqual(len(keys), len(set(keys)))
            self.assertEqual(len(keys), 40 * (4 + 9 + 9 + 5))                    # одна и копии; два разреза с удалениями; второй круг

    def test_quota(self):
        """Лимит подписки: остановка без повторов, готовые ответы целы, та же команда продолжает с места."""
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(self.run_stub('quota', d), 3)
            with open(os.path.join(d, 'calls.jsonl'), encoding='utf-8') as f:
                x = [json.loads(l)['status'] for l in f]
            self.assertEqual(x.count('ответ'), 100)
            self.assertLessEqual(x.count('нет ответа'), 8)                         # не больше одного на каждый одновременный вызов
            self.assertEqual(self.run_stub('ideal', d), 0)
            self.assertEqual(A.analyze(self.CFG, d)['incomplete'], {})

    def test_share(self):
        """Сторож лимита подписки: при доле ниже предела и без сообщения CLI прогон идёт, на пределе новые вызовы не начинаются."""
        with tempfile.TemporaryDirectory() as d:
            ok = dict(status='ответ', result='x', out=1, inp=1, cost=0.0, models=[])
            c = R.Calls(d, 100, 'm', 2, lambda key, prompt, effort: dict(ok))
            for share in ({}, {'five_hour': None}, {'five_hour': 0.84, 'seven_day': 0.99}):
                c.guard(share, 0.85)
            self.assertEqual(c.call('1|1|one:low|1', 'p', 'low'), 'x')
            c.guard({'five_hour': 0.85}, 0.85)
            with self.assertRaises(R.Stop):
                c.call('2|1|one:low|1', 'p', 'low')
            self.assertEqual(c.call('1|1|one:low|1', 'p', 'low'), 'x')            # готовый ответ отдаётся и после остановки
            self.assertEqual(keys_of(d), ['1|1|one:low|1'])

    def test_status_blind(self):
        """Сводка до анализа не меняется, если подменить все ответы: точность и уверенность через неё не видны."""
        with tempfile.TemporaryDirectory() as d:
            self.run_stub('equal', d)
            one, p = R.status(d), os.path.join(d, 'calls.jsonl')
            with open(p, encoding='utf-8') as f:
                x = [dict(json.loads(l), result='другой ответ') for l in f]
            with open(p, 'w', encoding='utf-8') as f:
                f.write(''.join(json.dumps(r) + '\n' for r in x))
            self.assertEqual(one, R.status(d))
            self.assertIn('исходы вызовов', one)

    def test_failures_do_not_break(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(self.run_stub('broken', d), 0)
            r = A.analyze(self.CFG, d)
            self.assertEqual(r['incomplete'], {})
            self.assertGreater(r['calls']['lines'], r['calls']['answers'])
            self.assertGreater(r['calls']['failed'], 0)
            self.assertGreater(sum(r['calls']['blocked'].values()), 10)
            self.assertEqual(r['calls']['gave_up'], 3)                             # h1 задачи 3 у order, link и talk
            with open(os.path.join(d, 'calls.jsonl'), encoding='utf-8') as f:
                total = sum(json.loads(x).get('cost') or 0 for x in f)
            self.assertAlmostEqual(r['calls']['cost'], total)                      # расход считает и остановленные попытки
            self.assertGreater(r['cells']['S']['one:low']['lost'], 0)

    def test_second_code(self):
        """Пересчёт другим кодом сходится на трёх заглушках и ловит каждую порчу: числа, метки, вердикта, подмены поручения и ответа."""
        def recheck(d, res):
            f, c = os.path.join(d, 'a.json'), os.path.join(d, 'c.json')
            for path, x in ((f, res), (c, self.CFG)):
                with open(path, 'w', encoding='utf-8') as h:
                    json.dump(x, h)
            return subprocess.run([sys.executable, 'recheck.py', '--config', c, '--runs', d, '--analysis', f, '--reps', '4000'],
                                  capture_output=True, text=True, cwd=os.path.dirname(os.path.abspath(__file__)))
        for kind in ('ideal', 'equal', 'broken'):
            with tempfile.TemporaryDirectory() as d:
                self.run_stub(kind, d)
                res = A.analyze(self.CFG, d)
                r = recheck(d, res)
                self.assertEqual(r.returncode, 0, r.stdout[-600:] + r.stderr[-600:])
                if kind != 'ideal':
                    continue
                def spoil(change):
                    x = json.loads(json.dumps(res))
                    change(x)
                    return recheck(d, x).returncode
                self.assertEqual(spoil(lambda x: x['cells']['S']['order:low'].update(solved=0.999)), 1)
                self.assertEqual(spoil(lambda x: x['tests']['T1'].update(better=x['tests']['T1']['better'] + 1)), 1)
                self.assertEqual(spoil(lambda x: x['tests']['T3'].update(mark='Б')), 1)
                self.assertEqual(spoil(lambda x: x['verdicts'].update(H2='не решено')), 1)
                self.assertEqual(spoil(lambda x: x['same']['E1'].update(mark='не решено')), 1)
                self.assertEqual(spoil(lambda x: x['tests']['T5'].update(p=x['tests']['T5']['p'] + 0.05)), 1)
                self.assertEqual(spoil(lambda x: x['tests']['T5'].update(self_a=x['tests']['T5']['self_a'] + 0.01)), 1)
                self.assertEqual(spoil(lambda x: x['tests']['T5'].update(part_conf=0.123)), 1)
                self.assertEqual(spoil(lambda x: x['cells']['S']['order:low']['leak'].update(value=0.5)), 1)
                self.assertEqual(spoil(lambda x: x['cells']['S']['order:low'].update(base=1.0)), 1)
                self.assertEqual(spoil(lambda x: x['removal']['S']['link:low'].update(hurt=0)), 1)
                with open(os.path.join(d, 'calls.jsonl'), encoding='utf-8') as h:
                    lines = h.read().split('\n')
                i = next(i for i, x in enumerate(lines) if x and json.loads(x)['key'].endswith('order:low|chair'))
                q = json.loads(lines[i])
                for name, value in (('prompt_sha256', '0' * 64), ('result', 'no answer')):
                    with open(os.path.join(d, 'calls.jsonl'), 'w', encoding='utf-8') as h:
                        h.write('\n'.join(lines[:i] + [json.dumps(dict(q, **{name: value}))] + lines[i + 1:]))
                    self.assertEqual(recheck(d, res).returncode, 1, name)


if __name__ == '__main__':
    unittest.main()
