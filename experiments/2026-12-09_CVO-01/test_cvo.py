#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CVO-01 (ред. 2): проверки кода на заглушках, до пилота (ворота CLAUDE.md: сухой прогон, второй способ правды, правда не в подсказках).
  1. Правда тремя путями: примитивы на целых Python (цифры строками), на numpy (цифры арифметикой), разбор формулы своим DSL.
  2. Однозначность: независимый перебор всех функций шаблонов T2 и T4 скалярным кодом совпадает с ambiguity(); построенный
     неоднозначный случай пойман.
  3. DSL: приоритеты как в Python, семантика // % ^ для отрицательных, чужие имена и вызовы отвергаются, деление на ноль — None.
  4. Сведение ответов: поточечное большинство, большинство по списку, заземлённый выбор только по учебным примерам.
  5. Совет на заглушке: протокол council.js — раунд 1, сводка, раунд 2, синтез, голосование, переписывание при < 3 «за».
  6. Правда не попадает в подсказки ветвей S1, SK, C (кроме контроля A — там формула дана по замыслу).
  7. Предел трат останавливает прогон; вывод сохраняется; tools/raw_status.py видит только белый список полей.
  8. Счёт: оракульная заглушка решает всё, заглушка-нуль — ничего; самообман и знаковый тест на известном случае.
  8а. Сбой API в задаче: задача не пишется и делается заново при следующем запуске; отказ головы — данные. Контроли правды (ворота 5).
  9. Настоящий AnthropicCaller (SDK anthropic) на подставном сетевом слое httpx2: тело запроса, разбор ответа, отказ, не JSON,
     не по схеме, ошибка 529, цена по usage; ключ не попадает в записи. Без пакета проверка пропускается, кроме CVO_REQUIRE_SDK=1.
  python3 test_cvo.py        печатает ✓/✗ и «провалов: N»."""
import contextlib
import io
import itertools
import json
import os
import subprocess
import sys
import tempfile
from collections import Counter

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, HERE)
import cvo  # noqa: E402

FAILS = []
N_CHECKS = [0]                # число проверок — для PREREG §0 и §10 (строка «проверок: N» в логе раннера)
SEEDS = (11, 12, 13)          # зёрна проверок кода — не пилот (900000+) и не тест (100000+)


def check(name, ok, info=''):
    N_CHECKS[0] += 1
    print(('✓ ' if ok else '✗ ') + name + (f' — {info}' if info else ''))
    if not ok:
        FAILS.append(name)


def fn_of(item):
    f = item['secret']['fn']
    return dict(f, s={k: tuple(v) for k, v in f['s'].items()})


def t_truth():
    bad = []
    for T in cvo.TEMPL:
        for s in SEEDS:
            it = cvo.make_item(T, s)
            sec = it['secret']
            X = np.array(sec['grid'], np.int64)
            y1 = sec['grid_y']
            y2 = cvo.f_np(fn_of(it), X).tolist()
            y3 = cvo.formula_values(sec['formula'], sec['grid'])
            yq = [cvo.f_scalar(fn_of(it), x) for x in it['public']['queries']]
            ye = [cvo.f_scalar(fn_of(it), x) for x, _ in it['public']['examples']]
            if not (y1 == y2 == y3 and yq == sec['truth'] and ye == [y for _, y in it['public']['examples']]):
                bad.append(it['id'])
            if any(x in {e for e, _ in it['public']['examples']} for x in it['public']['queries']):
                bad.append(it['id'] + ':запрос среди примеров')
    check('правда тремя путями совпадает на сетке, в запросах и примерах (5 шаблонов × 3 зерна)', not bad, str(bad))
    it = cvo.make_item('T3', 11)
    q = it['public']['queries']
    far = it['secret']['far']
    check('точек запроса 8: 3 в окне и 5 далёких (|x| от 1000 до 10000)', len(q) == 8 and sum(far) == 5
          and all(1000 <= abs(x) <= 10000 for x, f in zip(q, far) if f) and all(-60 <= x <= 60 for x, f in zip(q, far) if not f))


def brute_consistent_values(T, ex, xs):
    """Независимый перебор: все функции шаблона T (скалярно, без numpy), согласные с примерами; их значения в точках xs."""
    vals = set()
    P = cvo.PRIMS
    if T == 'T2':
        for m in (2, 3, 4):
            for t in range(m):
                for A in P:
                    if not all(cvo.ap(A, x) == y for x, y in ex if x % m == t):
                        continue
                    for B in P:
                        if all(cvo.ap(B, x) == y for x, y in ex if x % m != t):
                            vals.add(tuple(cvo.ap(A, x) if x % m == t else cvo.ap(B, x) for x in xs))
    elif T == 'T4':
        for A, B in itertools.product(P, P):
            if all(cvo.ap(A, cvo.ap(B, x)) == y for x, y in ex):
                vals.add(tuple(cvo.ap(A, cvo.ap(B, x)) for x in xs))
    return vals


def t_identifiability():
    ok_all, info = True, []
    for T in ('T2', 'T4'):
        it = cvo.make_item(T, 12)
        ex = it['public']['examples']
        xs = it['public']['queries'] + list(range(-100, 101))
        vals = brute_consistent_values(T, ex, xs)
        ok_all &= len(vals) == 1
        info.append(f'{T}: согласных значений {len(vals)}')
    check('независимый перебор T2 и T4: у задачи генератора ровно один набор значений', ok_all, '; '.join(info))
    # неоднозначный случай: T2, все примеры в одном классе остатка — вторая ветвь не задана
    fn = dict(T='T2', s={'A': ('lin', 3, 1), 'B': ('mod', 7)}, m=2, t=0)
    xe = np.array([-40, -20, -6, 0, 8, 14, 22, 36, 50], np.int64)
    n_ok, bad = cvo.ambiguity('T2', xe, cvo.f_np(fn, xe), np.arange(-100, 101))
    vals = brute_consistent_values('T2', [[int(x), int(y)] for x, y in zip(xe, cvo.f_np(fn, xe))], list(range(-100, 101)))
    check('неоднозначный случай пойман: ambiguity() и перебор согласны', bad.any() and len(vals) > 1,
          f'точек расхождения {int(bad.sum())}, наборов перебором {len(vals)}')
    # перебор и ambiguity() согласны и на однозначном случае с теми же функциями при полном окне примеров
    xe2 = np.arange(-60, 61, dtype=np.int64)
    n_ok2, bad2 = cvo.ambiguity('T2', xe2, cvo.f_np(fn, xe2), np.arange(-100, 101))
    check('полное окно примеров делает T2 однозначной', not bad2.any(), f'структур согласно {n_ok2}')


def t_dsl():
    py = {'x': 0}
    cases = ['x ^ 5 + 1', '-7 // 2', '-7 % 5', '-x % 7', '3*x + 5 if x < -4 else (dsum(x) if x % 3 == 1 else (x*x) % 17)',
             'rev(x // 2) - abs(x + 3)', '(x ^ 9) % 11', '-5 ^ 3', '2*-x', 'x if x != 0 else 7', 'dsum(rev(x)) ^ x']
    env = dict(dsum=cvo.dsum, rev=cvo.rev, abs=abs)
    bad = []
    for s in cases:
        for x in (-1234, -61, -7, -1, 0, 1, 5, 59, 4321):
            py['x'] = x
            want = eval(s, dict(env), dict(x=x))   # только для проверки самой грамматики на своих строках
            got = cvo.formula_values(s, [x])
            if got != [want]:
                bad.append((s, x, got, want))
    check('DSL совпадает с Python на 11 формулах и 9 точках (приоритеты, // % ^ для отрицательных)', not bad, str(bad[:3]))
    rej = ['__import__("os")', 'x.real', 'lambda: 1', 'open(1)', 'x ** 2', 'x; 1', 'x if x else 1', 'eval(x)', '1' * 600, '']
    check('чужие имена, вызовы и конструкции отвергаются', all(cvo.formula_values(s, [1]) is None for s in rej),
          str([s for s in rej if cvo.formula_values(s, [1]) is not None]))
    check('деление на ноль и огромные значения — None', cvo.formula_values('x // 0', [3]) is None
          and cvo.formula_values('x*x*x*x*x*x', [10 ** 4]) is None)
    check('юникодный минус и знак умножения понимаются', cvo.formula_values('3×x − 2', [5]) == [13])


def t_agg():
    n = 3
    a = dict(values=[1, 2, 3], confidence=0.9)
    b = dict(values=[1, 2, 4], confidence=0.2)
    c = dict(values=[1, 5, 4], confidence=0.6)
    p = cvo.agg_point([a, b, c, None], n)
    check('поточечное большинство: [1, 2, 4]; уверенность — у давших весь список', p['values'] == [1, 2, 4]
          and abs(p['confidence'] - 0.2) < 1e-12 and p['n_valid'] == 3, str(p))
    v = cvo.agg_vector([a, b, c], n)
    check('большинство по списку при ничьей 1:1:1 — по уверенности', v['values'] == [1, 2, 3], str(v))
    item = cvo.make_item('T2', 13)
    good = dict(formula=item['secret']['formula'], values=[0] * 8, confidence=0.3)
    wrong = dict(formula='x', values=item['secret']['truth'], confidence=0.99)
    g = cvo.agg_grounded([wrong, good], item)
    gf = cvo.agg_grounded([wrong, good], item, use_formula_values=True)
    check('заземлённый выбор берёт только формулу, верную на учебных примерах', g['values'] == [0] * 8 and gf['values'] == item['secret']['truth'],
          f'{g["values"]} / {gf["values"]}')


def programmed(answer_map):
    def ans(label, user, schema):
        for key, d in answer_map.items():
            if label.startswith(key):
                return d(label, user) if callable(d) else d
        return None
    return ans


def t_council():
    item = cvo.make_item('T3', 11)
    truth = item['secret']['truth']
    calls = {'votes': 0}

    def vote(label, user):
        calls['votes'] += 1
        if label.startswith('C:vote1:'):
            return {'vote': 'за' if label.endswith('Скептик') or label.endswith('Инженер') else 'против', 'reason': 'r', 'required_change': 'c'}
        return {'vote': 'за', 'reason': 'r', 'required_change': ''}
    rewrite = dict(formula=item['secret']['formula'], values=truth, confidence=0.8, note='переписано')
    b = cvo.Budget(10.0, cvo.MODEL_DEFAULT)
    call = cvo.StubCaller(b, programmed({'C:vote': vote, 'C:rewrite': rewrite}))
    out = cvo.arm_C(item, call, rounds=1)
    labels = [x['label'] for x in call.log]
    want = (['C:r1:'] * 4 + ['C:brief2'] + ['C:r2:'] * 4 + ['C:synth'] + ['C:vote1:'] * 4 + ['C:rewrite1'] + ['C:vote2:'] * 4)
    order_ok = len(labels) == len(want) and all(lb.startswith(w) for lb, w in zip(labels, want))
    check('совет: 4 + сводка + 4 + синтез + голосование 2/4 → переписывание → 4/4 «за»', out['status'] == 'принято единогласно'
          and out['final']['values'] == truth and len(labels) == 19 and order_ok, f'{out["status"]}; вызовов {len(labels)}')
    r2_user = next(x['user'] for x in call.log if x['label'].startswith('C:r2:'))
    check('раунд 2 видит ответы раунда 1 и сводку мозолистого тела', 'ВСЕ ОТВЕТЫ ПРЕДЫДУЩЕГО РАУНДА' in r2_user
          and 'сводка заглушки' in r2_user and r2_user.count('### ') == 4)
    call2 = cvo.StubCaller(cvo.Budget(10.0, cvo.MODEL_DEFAULT), programmed({'C:synth': {'_error': 'refusal'}}))
    out2 = cvo.arm_C(item, call2)
    check('без синтеза совет без ответа, голосования нет', out2['final'] is None and out2['status'].startswith('сбой')
          and not any(x['label'].startswith('C:vote') for x in call2.log))
    call3 = cvo.StubCaller(cvo.Budget(10.0, cvo.MODEL_DEFAULT), programmed({'C:vote': {'vote': 'против', 'reason': 'r', 'required_change': 'c'}}))
    out3 = cvo.arm_C(item, call3)
    check('три голосования «против» — не принято, два переписывания', out3['status'] == 'не принято (0 из 4)'
          and len(out3['votes']) == 3 and len(out3['rewrites']) == 2, out3['status'])


def t_no_truth_in_prompts():
    item = cvo.make_item('T5', 12)
    b = cvo.Budget(10.0, cvo.MODEL_DEFAULT)
    call = cvo.StubCaller(b)
    cvo.run_item(item, call, ['S1', 'SK', 'C', 'A'], k=3)
    sec = item['secret']
    leaks = []
    for rec in call.log:
        if rec['label'] == 'A':
            continue
        text = rec['system'] + rec['user']
        if sec['formula'] in text:
            leaks.append((rec['label'], 'формула'))
        for x, y in zip(item['public']['queries'], sec['truth']):
            if f'x = {x} → f(x) = {y}' in text:
                leaks.append((rec['label'], x))
    a_user = next(r['user'] for r in call.log if r['label'] == 'A')
    check('правда не в подсказках ветвей S1, SK, C; в контроле A формула есть по замыслу', not leaks and sec['formula'] in a_user,
          str(leaks[:3]))
    n_calls = {k: sum(1 for r in call.log if r['label'].startswith(k)) for k in ('S1', 'SK:', 'C:', 'A')}
    check('число вызовов на задачу: S1 1, SK k=3, A 1, совет 14 (всё «за»)', n_calls == {'S1': 1, 'SK:': 3, 'C:': 14, 'A': 1}, str(n_calls))


def t_budget_and_raw_status():
    with tempfile.TemporaryDirectory() as td:
        items = os.path.join(td, 'items.json')
        json.dump(dict(items=[cvo.make_item('T2', s) for s in SEEDS]), open(items, 'w', encoding='utf-8'))
        out = os.path.join(td, 'answers_stub.json')
        one = cvo.item_cost(cvo.run_item(cvo.make_item('T2', 14), cvo.StubCaller(cvo.Budget(9, cvo.MODEL_DEFAULT), max_tokens=16000),
                                         ['S1', 'SK', 'C', 'A'], 4))
        r_start = cvo.Budget(1, cvo.MODEL_DEFAULT).bound(cvo.START_IN_BYTES, 16000)
        cap = one * 1.05 + r_start          # первая задача помещается с резервом вызова; второй нужен запас 2 × цены — не помещается
        cvo.main(['run', '--items', items, '--arms', 'S1,SK,C,A', '--k', '4', '--cap-usd', str(cap), '--est-item-usd', str(one / 10),
                  '--stub', '--workers', '1', '--out', out])
        d = json.load(open(out, encoding='utf-8'))
        check('предел трат: вторая задача не начата (правило старта: потрачено + 2 × цены + граница вызова больше предела), сделанное '
              'сохранено, обе прочие — в cut с причиной, отброшенных нет, потрачено не больше предела',
              d['error'] is not None and 'предел трат' in d['error'] and len(d['answers']) == 1 and d['spent_usd'] <= cap
              and len(d.get('cut', [])) == 2 and not d.get('discarded') and all(c['attempt'] == 1 for c in d['cut']),
              f'задач {len(d["answers"])}, потрачено {d["spent_usd"]:.6f} $ из {cap:.6f} $; {d["error"]}; cut {d.get("cut")}')
        tiny = os.path.join(td, 'answers_tiny.json')
        cap_t = r_start + 2 * one / 100 + one / 50   # старт проходит (цена из регистрации мала), но задача в предел не помещается
        cvo.main(['run', '--items', items, '--arms', 'S1,SK,C,A', '--k', '4', '--cap-usd', str(cap_t), '--est-item-usd', str(one / 100),
                  '--stub', '--workers', '1', '--out', tiny])
        dt = json.load(open(tiny, encoding='utf-8'))
        check('предел внутри задачи: вызов, чей резерв не помещается при пустом полёте, останавливает задачу; она не пишется, лежит в '
              'discarded с потраченным на неё; потрачено не больше предела (резерв наибольшей цены вызова)', len(dt['answers']) == 0
              and 'внутри задачи' in (dt['error'] or '') and dt['spent_usd'] <= cap_t and dt['discarded'][0]['reason'] == 'предел трат внутри задачи'
              and abs(dt['discarded'][0]['cost'] - dt['spent_usd']) < 1e-12 and len(dt.get('cut', [])) == 2,
              f'{dt["spent_usd"]:.6f} $ из {cap_t:.6f}; {dt["error"]}; {dt.get("discarded")}')
        out2 = os.path.join(td, 'answers_full.json')
        cvo.main(['run', '--items', items, '--arms', 'S1,SK,C,A', '--k', '4', '--cap-usd', '5', '--stub', '--workers', '2', '--out', out2])
        d2 = json.load(open(out2, encoding='utf-8'))
        cvo.main(['run', '--items', items, '--arms', 'S1,SK,C,A', '--k', '4', '--cap-usd', '5', '--stub', '--workers', '2', '--out', out2])
        d3 = json.load(open(out2, encoding='utf-8'))
        check('повторный запуск продолжает с места и не тратит заново', len(d3['answers']) == 3 and d3['calls'] == d2['calls'] == 0 + d2['calls']
              and abs(d3['spent_usd'] - d2['spent_usd']) < 1e-12, f'вызовов {d2["calls"]} → {d3["calls"]}')
        check('вывод хранит max_tokens, тайм-аут и effort вызовов (по умолчанию 16 000, 300 с, не задан)', d2['max_tokens'] == 16000
              and d2['timeout_s'] == 300.0 and d2['effort'] is None)
        out3 = os.path.join(td, 'answers_mt.json')
        json.dump(d2, open(out3, 'w', encoding='utf-8'))
        cvo.main(['run', '--items', items, '--arms', 'S1,SK,C,A', '--k', '4', '--cap-usd', '5', '--stub', '--workers', '2', '--max-tokens', '32000',
                  '--timeout-s', '500', '--out', out3])
        d4 = json.load(open(out3, encoding='utf-8'))
        check('другой max_tokens — не продолжение: задачи считаются заново, в выводе 32 000 и 500 с', d4['max_tokens'] == 32000
              and d4['timeout_s'] == 500.0 and len(d4['answers']) == 3 and d4['calls'] == d2['calls'], f'вызовов {d4["calls"]}')
        cvo.main(['run', '--items', items, '--arms', 'S1,SK,C,A', '--k', '4', '--cap-usd', '5', '--stub', '--workers', '2', '--max-tokens', '32000',
                  '--timeout-s', '500', '--effort', 'low', '--out', out3])
        d5 = json.load(open(out3, encoding='utf-8'))
        check('другой effort — не продолжение: задачи считаются заново, в выводе effort low', d5['effort'] == 'low'
              and len(d5['answers']) == 3 and d5['calls'] == d2['calls'], f'вызовов {d5["calls"]}')
        r = subprocess.run([sys.executable, os.path.join(ROOT, 'tools', 'raw_status.py'), out2], capture_output=True, text=True)
        line = r.stdout.splitlines()[0] if r.stdout else ''
        shown = json.loads(line.split(': ', 1)[1]) if ': {' in line else {}
        check('raw_status видит только белый список полей вывода', r.returncode == 0 and set(shown) <= set(
            ('model', 'revision', 'commit', 'error', 'load_errors', 'versions', 'seconds'))
              and 'answers' not in json.dumps(shown, ensure_ascii=False), line[:200])
        sc = os.path.join(td, 'score.json')
        cvo.main(['score', '--items', items, '--answers', out2, '--out', sc])
        s = json.load(open(sc, encoding='utf-8'))
        check('счёт на заглушке идёт до конца: все ветви и парные сравнения', {'S1', 'S4', 'SK', 'R', 'R2', 'C', 'A'} <= set(s['summary'])
              and s['paired']['C-SK']['n'] == 3, str(sorted(s['summary']))[:200])


def t_budget_guard():
    """Рецензия ae1c97020ef4884ed, пп. 1, 4, 7: резерв наибольшей цены вызова (потрачено не выходит за предел, отказ — только при
    пустом полёте); правило старта бережёт начатые задачи (два потока, барьер); восемь сбоев подряд останавливают старт; заглушка
    со смешанными ответами и сбоями API, переделка при новом запуске; модель предела трат в мощности — то же правило старта."""
    import threading
    import time
    import analyze_cvo as an
    # (а) резерв: 8 потоков по 6 вызовов, резерв 0,02, «цена» 0,003; предел 0,05 — потрачено ≤ предела, отказ только при пустом полёте
    b = cvo.Budget(0.05, cvo.MODEL_DEFAULT)
    stops, peak = [], [0.0]

    def worker():
        for _ in range(6):
            try:
                b.reserve(0.02)
            except cvo.BudgetStop:
                with b.lock:
                    stops.append((b.inflight, b.spent))
                return
            with b.lock:
                peak[0] = max(peak[0], b.spent + b.reserved)
            time.sleep(0.005)                     # вызов «в полёте»: потоки перекрываются, иначе ожиданий нет
            with b.lock:
                b.spent += 0.003
            b.release(0.02)
    ths = [threading.Thread(target=worker) for _ in range(8)]
    for t in ths:
        t.start()
    for t in ths:
        t.join(timeout=20)
    check('резерв наибольшей цены: 8 потоков у предела — потрачено и резерв не выше предела, отказы только при пустом полёте '
          '(потрачено + 0,02 > 0,05), ожидания были',
          all(not t.is_alive() for t in ths) and b.spent <= 0.05 + 1e-12 and peak[0] <= 0.05 + 1e-12 and stops
          and all(f == 0 and s + 0.02 > 0.05 for f, s in stops) and b.waits > 0 and b.inflight == 0 and abs(b.reserved) < 1e-12,
          f'потрачено {b.spent:.4f}, пик {peak[0]:.4f}, отказы {stops[:3]}, ожиданий {b.waits}')
    big = cvo.Budget(1, cvo.MODEL_DEFAULT)
    check('граница цены вызова: байты подсказки и схемы + 4000 по цене входа, max_tokens по цене выхода; длинная подсказка — дорогая цена',
          abs(big.max_cost('аб', 'в', {}, 32000) - big.bound(len('аб'.encode()) + len('в'.encode()) + len('{}'), 32000)) < 1e-15
          and big.bound(10, 32000) < big.bound(10, 32001) and big.bound(200_000, 0) > 4 * big.bound(95_000, 0))
    # (б) два потока с барьером: обе задачи в полёте одновременно; правило старта пускает вторую (запас помещается), третью — нет
    items = [cvo.make_item('T2', s) for s in SEEDS]
    one = cvo.item_cost(cvo.run_item(items[0], cvo.StubCaller(cvo.Budget(9, cvo.MODEL_DEFAULT), max_tokens=16000), ['S1', 'SK', 'C', 'A'], 3))
    r_start = big.bound(cvo.START_IN_BYTES, 16000)
    bar = threading.Barrier(2)

    class Bar(cvo.StubCaller):
        def __init__(self, budget, answer=None, out_tok=800, **kw):
            def ans(label, user, schema):
                if label == 'S1':
                    try:
                        bar.wait(timeout=10)
                    except threading.BrokenBarrierError:
                        pass
                return None
            super().__init__(budget, ans, out_tok, **kw)
    with tempfile.TemporaryDirectory() as td:
        ip = os.path.join(td, 'items.json')
        json.dump(dict(items=items), open(ip, 'w', encoding='utf-8'))
        out = os.path.join(td, 'a.json')
        cap = 4.2 * one + r_start          # вторая стартует при первой в полёте (2 × 2 × цены + граница), третья — нет (5 × цены + граница)
        orig = cvo.StubCaller
        cvo.StubCaller = Bar
        try:
            cvo.main(['run', '--items', ip, '--arms', 'S1,SK,C,A', '--k', '3', '--cap-usd', str(cap), '--est-item-usd', str(one * 1.02),
                      '--stub', '--workers', '2', '--out', out])
        finally:
            cvo.StubCaller = orig
        d = json.load(open(out, encoding='utf-8'))
    check('два потока у предела (барьер: обе задачи в полёте разом): обе начатые дописаны, третья не начата (cut), отброшенных нет, '
          'потрачено не больше предела',
          len(d['answers']) == 2 and len(d.get('cut', [])) == 1 and not d.get('discarded') and d['spent_usd'] <= cap
          and not bar.broken, f"задач {len(d['answers'])}, cut {d.get('cut')}, discarded {d.get('discarded')}, {d['spent_usd']:.5f} из {cap:.5f}")
    # (в) восемь сбоев подряд: задача со сбоями отброшена, следующие не начаты
    with tempfile.TemporaryDirectory() as td:
        ip = os.path.join(td, 'items.json')
        json.dump(dict(items=items), open(ip, 'w', encoding='utf-8'))
        out = os.path.join(td, 'a.json')
        cvo.main(['run', '--items', ip, '--arms', 'S1,SK,C,A', '--k', '3', '--cap-usd', '5', '--stub', '--stub-mix', '0.5', '--stub-fail', '1.0',
                  '--workers', '1', '--out', out])
        d = json.load(open(out, encoding='utf-8'))
    check('сбои подряд: все вызовы — сбой API; первая задача отброшена (сбой API), две следующие не начаты по «восьми сбоям подряд»; '
          'ничего не оплачено', len(d['answers']) == 0 and len(d['discarded']) == 1 and d['discarded'][0]['reason'] == 'сбой API'
          and len(d['cut']) == 2 and all('восемь сбоев' in c['reason'] for c in d['cut']) and abs(d['spent_usd']) < 1e-12, str(d.get('cut')))
    # (г) смешанные ответы заглушки, сбои API в совете (3 % вызовов), новые запуски переделывают отброшенные
    it8 = [cvo.make_item('T2', s) for s in range(11, 19)]
    with tempfile.TemporaryDirectory() as td:
        ip = os.path.join(td, 'items.json')
        json.dump(dict(items=it8), open(ip, 'w', encoding='utf-8'))
        out = os.path.join(td, 'a.json')
        args = ['run', '--items', ip, '--arms', 'S1,SK,C,A', '--k', '3', '--cap-usd', '5', '--stub', '--stub-mix', '0.6', '--stub-fail', '0.03',
                '--stub-fail-prefix', 'C:', '--workers', '2', '--out', out]
        cvo.main(args)
        d1 = json.load(open(out, encoding='utf-8'))
        for _ in range(4):
            cvo.main(args)
        d2 = json.load(open(out, encoding='utf-8'))
        rows = cvo.score(it8, d2['answers'])
        sm = cvo.summary(rows)
        rewr = sum(1 for r in d2['answers'] if r['C']['rewrites'])
    check('смешанные ответы заглушки: доли решённых S1, SK и C строго между 0 и 1, есть переписывания совета; сбои в совете — '
          'отброшенные задачи в первой попытке переделаны новыми запусками (попытка в записи растёт), все 8 задач записаны',
          all(0 < sm[a]['solved'] < 1 for a in ('S1', 'SK', 'C')) and rewr > 0 and d1.get('discarded')
          and len(d2['answers']) == 8 and d2['attempt'] == 5 and all(x['attempt'] < 5 for x in d2['discarded']),
          f"решено {[round(sm[a]['solved'], 2) for a in ('S1', 'SK', 'C')]}, переписываний {rewr}, отброшено в 1-й "
          f"{len(d1.get('discarded', []))}, итог {len(d2['answers'])}, попытка {d2['attempt']}")
    # (д) модель предела трат: одна часть, цена задачи 1, один поток, граница вызова 0 — начато floor(предел) − 1 задач, потерь нет;
    # большой предел — всё сделано; предел меньше запаса — ничего не начато
    r = [an.cap_part(np.ones(10), cap_, 1.0, 0.0, 1) for cap_ in (5.5, 100.0, 1.5)]
    check('модель предела трат = правило старта cvo.start_need: предел 5,5 при цене 1 — 4 задачи, 6 не начаты, потерь нет; предел '
          '100 — все 10; предел 1,5 — ни одной', [(x['done'], x['cut'], x['lost']) for x in r] == [(4, 6, 0), (10, 0, 0), (0, 10, 0)],
          str([(x['done'], x['cut'], x['lost']) for x in r]))
    r2 = an.cap_part(np.array([1.0, 5.0, 1.0]), 6.0, 1.0, 0.5, 1)
    check('модель предела трат: задача дороже запаса (5 при запасе 2) доходит до предела − граница вызова — отброшена, следующая не начата',
          (r2['done'], r2['lost'], r2['cut']) == (1, 1, 1), str(r2))


def t_score_known():
    items = [cvo.make_item('T2', s) for s in SEEDS]
    by = {it['id']: it for it in items}

    def oracle(label, user, schema):
        it = next(i for i in items if f'x = {i["public"]["queries"][0]}\n' in user + '\n')
        if schema is cvo.VOTE:
            return {'vote': 'за', 'reason': 'r', 'required_change': ''}
        if schema is cvo.TEXT:
            return None
        if label.startswith('S1'):
            return dict(formula='x', values=[v + 1 for v in it['secret']['truth']], confidence=1.0, note='')
        return dict(formula=it['secret']['formula'], values=it['secret']['truth'], confidence=0.75, note='')
    b = cvo.Budget(10.0, cvo.MODEL_DEFAULT)
    call = cvo.StubCaller(b, oracle)
    answers = [cvo.run_item(it, call, ['S1', 'SK', 'C', 'A'], k=3) for it in items]
    rows = cvo.score(items, answers, best_head='Скептик')
    sm = cvo.summary(rows)
    check('оракульная заглушка: SK, S4, R, C, B1 решают всё, формула «верна»', all(sm[a]['solved'] == 1.0 for a in ('SK', 'S4', 'R', 'C', 'B1'))
          and sm['S4']['formula']['верна'] == 3, str({a: sm[a]['solved'] for a in ('SK', 'S4', 'R', 'C', 'B1')}))
    check('S1 с уверенностью 1 и неверными значениями: незнание 1, самообман 1, Брайер 1', sm['S1']['solved'] == 0.0
          and sm['S1']['self_deception'] == 1.0 and sm['S1']['brier'] == 1.0 and sm['S1']['formula']['неверна'] == 3)
    check('у C самообман 0 (уверенность 0,75 ≤ решено), Брайер 0,0625', sm['C']['self_deception'] == 0.0 and abs(sm['C']['brier'] - 0.0625) < 1e-12)
    pm = cvo.paired_m4(rows, 'C', 'S1', n_boot=2000)
    check('парная разность C − S1 = +1, знаковый тест 3:0 (p = 0,25 точно)', pm['point'] == 1.0 and pm['plus'] == 3 and abs(pm['p_sign_exact'] - 0.25) < 1e-12,
          str(pm))
    check('оракулы и единогласие K проходов посчитаны', sm['oracle_K'] == 1.0 and sm['unanimous_K'] == 1.0 and sm['oracle_R'] == 1.0)
    del by


def t_api_fail_redo():
    """Сбой API (после повторов SDK) в задаче: задача не пишется, траты учтены, следующий запуск делает её заново.
    Отказ головы — данные: задача с отказом пишется."""
    items = [cvo.make_item('T2', s) for s in SEEDS]
    q0 = items[1]['public']['queries'][0]
    state = dict(failed=False)

    class FailOnce(cvo.StubCaller):
        def __init__(self, budget, answer=None, out_tok=800, **kw):
            def ans(label, user, schema):
                if label == 'S1' and f'x = {q0}\n' in user + '\n' and not state['failed']:
                    state['failed'] = True
                    return {'_api_error': 'APIConnectionError'}
                if label == 'A' and f'x = {q0}\n' in user + '\n':
                    return {'_error': 'refusal'}
                return None
            super().__init__(budget, ans, out_tok, **kw)
    with tempfile.TemporaryDirectory() as td:
        ip = os.path.join(td, 'items.json')
        json.dump(dict(items=items), open(ip, 'w', encoding='utf-8'))
        out = os.path.join(td, 'answers_f.json')
        orig = cvo.StubCaller
        cvo.StubCaller = FailOnce
        try:
            args = ['run', '--items', ip, '--arms', 'S1,SK,C,A', '--k', '3', '--cap-usd', '5', '--stub', '--workers', '1', '--out', out]
            cvo.main(args)
            d1 = json.load(open(out, encoding='utf-8'))
            cvo.main(args)
            d2 = json.load(open(out, encoding='utf-8'))
        finally:
            cvo.StubCaller = orig
        fid = items[1]['id']
        ids1 = [r['id'] for r in d1['answers']]
        ids2 = [r['id'] for r in d2['answers']]
        check('сбой API: задача не записана, помечена в discarded, траты учтены', fid not in ids1 and len(ids1) == 2
              and d1.get('discarded', [{}])[0].get('id') == fid and d1['discarded'][0]['api_errors'] == 1 and d1['discarded'][0]['cost'] > 0,
              str(d1.get('discarded')))
        redo = next((r for r in d2['answers'] if r['id'] == fid), None)
        check('следующий запуск делает задачу заново; отказ головы записан как данные', sorted(ids2) == sorted(it['id'] for it in items)
              and len(set(ids2)) == 3 and redo is not None and redo['A'].get('error') == 'refusal' and len(d2['discarded']) == 1
              and d2['spent_usd'] > d1['spent_usd'], str(ids2))


def t_truth_controls():
    """Ворота 5 (CLAUDE.md): положительные контроли правды и заземления. Формула-заглушка с одной известной ошибкой каждого
    ожидаемого вида (целая константа ±1; < ↔ <=; == → !=; бинарные + ↔ −) против точной копии. Правда — значения на сетке
    проверки; «оценщик» — заземлённый отбор по учебным примерам (agg_grounded). Требуется: копия верна для обоих;
    правда ловит каждую заглушку, меняющую значения на сетке; «оценщик поймал, правда пропустила» = 0 (примеры лежат в сетке);
    оценщик ловит хотя бы одну. Головы и их ответы здесь не участвуют: правятся только наши строки-заглушки."""
    import re
    n_var = n_truth = n_ground = n_gr_not_truth = 0
    copy_ok = True
    for T in ('T2', 'T3', 'T4', 'T5', 'T6'):
        for s in (11, 12, 13, 14):
            it = cvo.make_item(T, s)
            sec, pub = it['secret'], it['public']
            xs = [x for x, _ in pub['examples']]
            ys = [y for _, y in pub['examples']]
            f0 = sec['formula']
            copy_ok &= cvo.formula_values(f0, sec['grid']) == sec['grid_y'] and cvo.formula_values(f0, xs) == ys
            variants = set()
            for m in re.finditer(r'(?<![\w])(\d+)', f0):
                for dv in (1, -1):
                    v = int(m.group(1)) + dv
                    if v >= 0:
                        variants.add(f0[:m.start()] + str(v) + f0[m.end():])
            for m in re.finditer(r'<(?!=)', f0):
                variants.add(f0[:m.start()] + '<=' + f0[m.end():])
            for m in re.finditer(r'==', f0):
                variants.add(f0[:m.start()] + '!=' + f0[m.end():])
            for m in re.finditer(r'(?<=[\w)]) ([+-]) ', f0):
                variants.add(f0[:m.start(1)] + ('-' if m.group(1) == '+' else '+') + f0[m.end(1):])
            variants.discard(f0)
            for v in variants:
                gv = cvo.formula_values(v, sec['grid'])
                if gv is None:
                    continue
                n_var += 1
                truth_kills = gv != sec['grid_y']
                ground_kills = cvo.agg_grounded([dict(formula=v, values=[0] * len(pub['queries']), confidence=0.5)], it) is None
                n_truth += truth_kills
                n_ground += ground_kills
                n_gr_not_truth += ground_kills and not truth_kills
    check('контроли правды (ворота 5): точная копия верна на сетке и на примерах', copy_ok)
    check('контроли правды: «заземление поймало, правда пропустила» = 0; правда и заземление ловят', n_gr_not_truth == 0 and n_truth > 0 and n_ground > 0,
          f'заглушек {n_var}; правда ловит {n_truth}; заземление ловит {n_ground}; заземление без правды {n_gr_not_truth}')


def t_anthropic_mock():
    """Настоящий вызывающий код (AnthropicCaller, SDK anthropic) на подставном сетевом слое: без сети, без ключа, без трат.
    На раннере пакет обязателен (CVO_REQUIRE_SDK=1); в сессии без пакета проверка пропускается с пометкой."""
    try:
        import anthropic
        import httpx2
    except ImportError as e:
        if os.environ.get('CVO_REQUIRE_SDK'):
            check('SDK anthropic установлен (CVO_REQUIRE_SDK=1)', False, str(e))
        else:
            print('— пропущено: нет пакета anthropic (на раннере обязателен: CVO_REQUIRE_SDK=1)')
        return
    seen, replies = [], []

    def handler(req):
        seen.append(json.loads(req.content))
        st, js = replies.pop(0)
        return httpx2.Response(st, json=js)

    fake_key = 'sk-ant-test-' + '0' * 20
    client = anthropic.Anthropic(api_key=fake_key, http_client=httpx2.Client(transport=httpx2.MockTransport(handler)), max_retries=0)
    b = cvo.Budget(1.0, cvo.MODEL_DEFAULT)
    caller = cvo.AnthropicCaller(b, client=client)
    item = cvo.make_item('T4', SEEDS[0])
    n = len(item['public']['queries'])

    def msg(content, stop='end_turn', it=1000, ot=500):
        return dict(id='msg_x', type='message', role='assistant', model=cvo.MODEL_DEFAULT, content=content, stop_reason=stop,
                    stop_sequence=None, usage=dict(input_tokens=it, output_tokens=ot))
    good = dict(formula='x', values=list(range(n)), confidence=0.4, note='n')
    recs = []
    replies.append((200, msg([dict(type='thinking', thinking='…', signature='s'), dict(type='text', text=json.dumps(good))])))
    recs.append(cvo.arm_S1(item, caller))
    body = seen[-1]
    check('SDK: запрос — модель, max_tokens, system, одна реплика user, output_config.format со схемой; без temperature, top_p, top_k',
          body['model'] == cvo.MODEL_DEFAULT and body['max_tokens'] == 16000 and body['system'] == cvo.SYS_S1
          and len(body['messages']) == 1 and body['messages'][0]['role'] == 'user'
          and body['output_config']['format'] == {'type': 'json_schema', 'schema': cvo.ANS}
          and not ({'temperature', 'top_p', 'top_k'} & set(body)), f'{anthropic.__version__}: {sorted(body)}')
    check('SDK: ответ «мышление + текст JSON» разобран, цена — по usage ответа', recs[-1]['ok'] and recs[-1]['data']['values'] == good['values']
          and abs(b.spent - (1000 * 0.10 + 500 * 0.50) / 1e6) < 1e-15 and b.calls == 1, f'{b.spent}')
    replies.append((200, msg([dict(type='text', text='')], stop='refusal', it=100, ot=5)))
    recs.append(cvo.arm_S1(item, caller))
    check('SDK: отказ (stop_reason refusal) — ошибка «refusal», вызов оплачен', not recs[-1]['ok'] and recs[-1]['error'] == 'refusal' and b.calls == 2)
    replies.append((200, msg([dict(type='text', text='не json')])))
    recs.append(cvo.arm_S1(item, caller))
    check('SDK: текст не JSON — ошибка, начало текста сохранено', not recs[-1]['ok'] and recs[-1]['error'] == 'не JSON' and recs[-1].get('raw') == 'не json')
    replies.append((200, msg([dict(type='text', text=json.dumps(dict(good, values=['1'] * n)))])))
    recs.append(cvo.arm_S1(item, caller))
    check('SDK: значения не целые — «ответ не по схеме»', not recs[-1]['ok'] and recs[-1]['error'] == 'ответ не по схеме')
    fs = caller.fail_streak
    replies.append((529, dict(type='error', error=dict(type='overloaded_error', message='Overloaded'))))
    recs.append(cvo.arm_S1(item, caller))
    check('SDK: ошибка 529 — запись без ответа, счётчик сбоев +1, трат нет', not recs[-1]['ok'] and '529' in recs[-1]['error']
          and caller.fail_streak == fs + 1 and b.calls == 4, recs[-1].get('error', ''))
    replies.append((200, msg([dict(type='text', text=json.dumps(good))])))
    recs.append(cvo.arm_S1(item, caller))
    check('SDK: удачный ответ обнуляет счётчик сбоев подряд', recs[-1]['ok'] and caller.fail_streak == 0)
    check('SDK: ключ не попал в записи ответов', fake_key not in json.dumps(recs, ensure_ascii=False) and not replies)
    # Пилот 1b: max_tokens 32 000 без потокового режима. SDK требует поток только при тайм-ауте клиента по умолчанию — проверка
    # с обеих сторон: тайм-аут 500 с — запрос уходит; тайм-аут по умолчанию — SDK отказывает (значит, условие проверено, а не пусто).
    c500 = anthropic.Anthropic(api_key=fake_key, http_client=httpx2.Client(transport=httpx2.MockTransport(handler)), max_retries=0, timeout=500.0)
    caller32 = cvo.AnthropicCaller(cvo.Budget(1.0, cvo.MODEL_DEFAULT), client=c500, max_tokens=32000)
    replies.append((200, msg([dict(type='text', text=json.dumps(good))])))
    r32 = cvo.arm_S1(item, caller32)
    check('SDK: max_tokens 32 000 при тайм-ауте клиента 500 с — запрос ушёл без потока, ответ разобран',
          r32['ok'] and seen[-1]['max_tokens'] == 32000, str(r32.get('error')))
    cdef = anthropic.Anthropic(api_key=fake_key, http_client=httpx2.Client(transport=httpx2.MockTransport(handler)), max_retries=0)
    try:
        cvo.arm_S1(item, cvo.AnthropicCaller(cvo.Budget(1.0, cvo.MODEL_DEFAULT), client=cdef, max_tokens=32000))
        refused = False
    except ValueError:
        refused = True
    check('SDK: при тайм-ауте по умолчанию и max_tokens 32 000 SDK требует поток (контроль условия)', refused and not replies)
    check('SDK: effort не задан — поля effort в запросе нет', 'effort' not in seen[0]['output_config'], str(seen[0]['output_config'])[:120])
    caller_low = cvo.AnthropicCaller(cvo.Budget(1.0, cvo.MODEL_DEFAULT), client=c500, max_tokens=32000, effort='low')
    replies.append((200, msg([dict(type='text', text=json.dumps(good))])))
    rl = cvo.arm_S1(item, caller_low)
    check('SDK: effort low — output_config = формат со схемой + effort low', rl['ok'] and seen[-1]['output_config'] ==
          {'format': {'type': 'json_schema', 'schema': cvo.ANS}, 'effort': 'low'}, str(seen[-1]['output_config'])[:160])


def t_pilot_report():
    """Разбор пилота (pilot_report.py) на заглушке с известными ответами: доли проходов и ролей, переходы совета, голосование
    как оценщик, K, пары, порядок B1. Мощность знакового теста — против полного перебора исходов с другим определением p."""
    import pilot_report as pr
    items = [cvo.make_item('T2', s) for s in SEEDS]
    n = len(items)

    def known(label, user, schema):
        it = next(i for i in items if f'x = {i["public"]["queries"][0]}\n' in user + '\n')
        good = dict(formula=it['secret']['formula'], values=list(it['secret']['truth']), confidence=0.8, note='')
        bad = dict(formula='x', values=[v + 1 for v in it['secret']['truth']], confidence=0.9, note='')
        if schema is cvo.VOTE:
            return {'vote': 'за', 'reason': 'r', 'required_change': ''}
        if schema is cvo.TEXT:
            return None
        if label == 'S1' or label == 'C:r1:Скептик' or label == 'C:r2:Правое (интуит)':
            return bad
        if label.startswith('SK:'):
            return good if int(label[3:]) % 2 == 0 else bad
        return good
    b = cvo.Budget(10.0, cvo.MODEL_DEFAULT)
    answers = [cvo.run_item(it, cvo.StubCaller(b, known), ['S1', 'SK', 'C', 'A'], k=3) for it in items]
    rep = pr.report(items, dict(model=cvo.MODEL_DEFAULT, answers=answers, spent_usd=b.spent, calls=b.calls, cap_usd=10.0), budget_left=1.0)
    st = rep['solved_by_template']['все']
    check('разбор: S1 0; S4, SK, R, R2, C_synth, C, A — 1', st['S1'] == 0.0 and all(st[a] == 1.0 for a in ('S4', 'SK', 'R', 'R2', 'C_synth', 'C', 'A')),
          str({a: st.get(a) for a in ('S1', 'S4', 'SK', 'R', 'R2', 'C_synth', 'C', 'A')}))
    pl = rep['pass_level']['все']
    check('разбор: проходов SK 3·n, решено 2/3; раунд 1 — Скептик 0, раунд 2 — интуит 0, остальные 1',
          pl['sk_passes'] == 3 * n and abs(pl['sk_pass_solved'] - 2 / 3) < 1e-12 and pl['r1_solved']['Скептик'] == 0.0
          and pl['r2_solved']['Правое (интуит)'] == 0.0 and pl['r1_solved']['Инженер'] == 1.0 and pl['r2_solved']['Скептик'] == 1.0, str(pl))
    tr = rep['council']['transitions']
    check('разбор: роль раунд 1 → 2 — исправлен n, испорчен n, сохранён 2n; R → R2 сохранён n',
          tr['роль: раунд 1 → раунд 2'] == {'исправлен': n, 'испорчен': n, 'сохранён': 2 * n} and tr['R → R2'] == {'сохранён': n}, str(tr))
    vj = rep['council']['vote_as_judge']['первое голосование']
    check('разбор: голосование — верное решение, «за» 4, принято 1; неверных 0',
          vj['решение верно'] == dict(n=n, za_mean=4.0, accepted=1.0) and vj['решение неверно']['n'] == 0, str(vj))
    k_raw = float(np.mean([cvo.arm_cost(r, 'C') for r in answers])) / float(np.mean([p['cost'] for r in answers for p in r['SK']]))
    check('разбор: K = округление (цена C / цена прохода S4), сверено вторым счётом', rep['cost']['K_eq'] == int(round(k_raw))
          and abs(rep['cost']['K_eq_raw'] - k_raw) < 1e-9, f"{rep['cost']['K_eq_raw']} против {k_raw}")
    check('разбор: пары C−S1 только C = n, C−SK обе = n', rep['pairs']['C-S1']['only_a'] == n and rep['pairs']['C-SK']['both'] == n)
    check('разбор: B1 — Скептик последним (решил 0 в раунде 1), остальные по порядку ролей',
          rep['b1_ranking'] == ['Левое (формалист)', 'Правое (интуит)', 'Инженер', 'Скептик'], str(rep['b1_ranking']))
    check('разбор: обрывов нет — по шаблону и виду вызова [0, вызовов]', rep['truncation_by_template']['T2']['SK'] == [0, 3 * n]
          and rep['truncation_by_template']['все']['C:r1'] == [0, 4 * n], str(rep['truncation_by_template']))
    answers[0]['SK'][1]['stop_reason'] = 'max_tokens'           # положительный контроль: один обрыв
    rep2 = pr.report(items, dict(model=cvo.MODEL_DEFAULT, answers=answers, spent_usd=b.spent, calls=b.calls, cap_usd=10.0))
    check('разбор: один обрыв SK посчитан в своём шаблоне и в «все»', rep2['truncation_by_template']['T2']['SK'] == [1, 3 * n]
          and rep2['truncation_by_template']['все']['SK'] == [1, 3 * n] and rep2['pairs_by_template']['T2']['C-S1']['only_a'] == n)
    check('разбор: SK(K) посчитан для всех задач, K ≤ 3 проходов пилота-заглушки', rep.get('SK_K') is not None
          and len(rep['SK_K']['items']) == n and all(r['K'] == min(rep['cost']['K_eq'], 3) for r in rep['SK_K']['items'])
          and rep['SK_K']['K_used'] == [min(rep['cost']['K_eq'], 3)] and rep['SK_K']['k_pilot'] == [3]
          and f"взято {rep['SK_K']['K_used']} из [3] проходов пилота" in pr.render(rep)
          and 'power_C_SKK' in rep, str(rep.get('SK_K', {}).get('pair')))
    ev = rep['SK_K']['evaluator']
    check('разбор: оценщик у ответа — в json (все задачи и по шаблону) и в выводе', ev is not None and ev['n'] == n
          and rep['SK_K']['evaluator_by_template']['T2']['n'] == n and 'оценщик у ответа, все' in pr.render(rep)
          and 'разности C − SK(K)' in pr.render(rep), str(ev))
    with tempfile.TemporaryDirectory() as td:                       # сквозь командную строку: два файла ответов и отбор шаблонов
        fi, fa1, fa2, fo = (os.path.join(td, x) for x in ('items.json', 'a1.json', 'a2.json', 'rep.json'))
        json.dump(dict(items=items, n0=None), open(fi, 'w', encoding='utf-8'))
        cfg = dict(model=cvo.MODEL_DEFAULT, arms=['S1', 'SK', 'C', 'A'], k=3, rounds=1, max_tokens=32000, effort='low', stub=True)
        json.dump(dict(cfg, answers=answers[:2], spent_usd=0.1, calls=1, cap_usd=1.0), open(fa1, 'w', encoding='utf-8'))
        json.dump(dict(cfg, answers=answers[2:], spent_usd=0.2, calls=2, cap_usd=1.0), open(fa2, 'w', encoding='utf-8'))
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()):
            pr.main(['--items', fi, '--answers', fa1, fa2, '--out', fo, '--templates', 'T2', '--budget-left-usd', '1.0'])
        r3 = json.load(open(fo, encoding='utf-8'))
        check('разбор из двух файлов ответов: все задачи, траты сложены, effort и шаблоны в meta', r3['n_items'] == n
              and abs(r3['meta']['spent_usd'] - 0.3) < 1e-12 and r3['meta']['effort'] == 'low' and r3['meta']['templates'] == ['T2']
              and r3['solved_by_template']['все']['C'] == 1.0, str(r3['meta'])[:200])
        json.dump(dict(cfg, effort=None, answers=answers[2:], spent_usd=0.2, calls=2, cap_usd=1.0), open(fa2, 'w', encoding='utf-8'))
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                pr.main(['--items', fi, '--answers', fa1, fa2, '--out', fo])
            stopped = False
        except SystemExit:
            stopped = True
        check('разбор из двух файлов разной настройки (effort) — остановка', stopped)
        check('разбор: n0 файла задач — в meta', r3['meta']['n0'] is None)
        fi2 = os.path.join(td, 'items2.json')
        json.dump(dict(items=items[2:], n0=12), open(fi2, 'w', encoding='utf-8'))
        json.dump(dict(items=items[:2], n0=20), open(fi, 'w', encoding='utf-8'))
        json.dump(dict(cfg, answers=answers[2:], spent_usd=0.2, calls=2, cap_usd=1.0), open(fa2, 'w', encoding='utf-8'))
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                pr.main(['--items', fi, fi2, '--answers', fa1, fa2, '--out', fo])
            stopped = False
        except SystemExit as e:
            stopped = 'разным n0' in str(e)
        check('разбор из двух файлов задач с разным n0 — остановка', stopped)
        json.dump(dict(items=items[2:], n0=20), open(fi2, 'w', encoding='utf-8'))
        with contextlib.redirect_stdout(io.StringIO()):
            pr.main(['--items', fi, fi2, '--answers', fa1, fa2, '--out', fo])
        check('разбор из двух файлов задач с одним n0 — идёт, n0 в meta', json.load(open(fo, encoding='utf-8'))['meta']['n0'] == 20)

    def brute(nn, p10, p01, al):
        """Полный перебор 3^nn исходов; p — по правилу «исходы не вероятнее наблюдаемого» (для симметричного бинома совпадает
        с удвоенным хвостом, но считается другим кодом)."""
        tot = 0.0
        for seq in itertools.product((1, -1, 0), repeat=nn):
            pr_ = float(np.prod([p10 if s == 1 else (p01 if s == -1 else 1 - p10 - p01) for s in seq]))
            plus, minus = seq.count(1), seq.count(-1)
            m = plus + minus
            p = sum(comb_(m, i) for i in range(m + 1) if comb_(m, i) <= comb_(m, plus)) / 2 ** m if m else 1.0
            if p <= al:
                tot += pr_
        return tot
    from math import comb as comb_
    errs = [abs(pr.power_sign(nn, p10, p01, al) - brute(nn, p10, p01, al)) for nn, p10, p01, al in
            ((6, 0.35, 0.05, 0.05), (7, 0.5, 0.1, 0.05), (8, 0.3, 0.0, 0.01), (7, 0.2, 0.2, 0.05), (9, 0.45, 0.02, 0.005))]
    check('мощность знакового теста = полный перебор исходов (5 случаев, в том числе α 0,005)', max(errs) < 1e-12, str(errs))
    check('разбор: мощность и при α 0,005 (0,0025 на сторону) — в json и в выводе', 'n_for_0.8_alpha_0.005' in rep['power_C_SKK']
          and 'α 0.005: N для 0,8 — ' in pr.render(rep))
    pw = [pr.power_sign(nn, 0.15, 0.05, 0.05) for nn in (20, 60, 120)]
    check('мощность растёт с N', pw[0] < pw[1] < pw[2], str(pw))


def t_pilot_report_k():
    """SK из K проходов (pilot_report.sk_at_k, discord_k) на ручной задаче с известным ответом, сведение файлов ответов и отбор
    шаблонов. Ожидания посчитаны вручную: 5 верных и 7 одинаково неверных проходов, K = 4, сочетаний C(12, 4) = 495.
    Ничья 2 : 2 решается суммой уверенностей: верные 0,9 → SK решает при ≥ 2 верных: (495 − 35 − 175) / 495 = 285/495;
    верные 0,3 → только при ≥ 3 верных: (C(5,3)·7 + C(5,4)) / 495 = 75/495."""
    import pilot_report as pr
    it = cvo.make_item('T2', SEEDS[0])
    good_idx = {0, 4, 5, 6, 7}                                         # первые 4 прохода: 1 верный, 3 неверных
    heads = list(cvo.HEADS)

    def vote(v, ok=True):
        return dict(ok=ok, data=dict(vote=v, reason='', required_change='') if ok else None)
    c_rec = dict(votes=[{h: vote('за' if i == 0 else 'против') for i, h in enumerate(heads)},          # 1-е: 1 «за»
                        {h: vote('за' if i < 3 else 'против') for i, h in enumerate(heads)}])         # последнее: 3 «за»

    def res_with(conf_good, item=it):
        tr = list(item['secret']['truth'])
        sk = [dict(ok=True, label=f'SK:{i}', data=dict(values=tr if i in good_idx else [v + 1 for v in tr],
                                                         confidence=conf_good if i in good_idx else 0.5, formula=None, note=''))
              for i in range(12)]
        return dict(id=item['id'], SK=sk, C=c_rec)
    rows = [dict(id=it['id'], T=it['T'], arms={'C': {'solved': 1, 'conf': 0.7}})]
    for conf_good, want in ((0.9, 285 / 495), (0.3, 75 / 495)):
        skk = pr.sk_at_k({it['id']: it}, [res_with(conf_good)], rows, 4)
        check(f'SK(K): K = 4, верные с уверенностью {conf_good} — первые 4 не решают, по сочетаниям {want:.4f}',
              len(skk) == 1 and skk[0]['first'] == 0 and skk[0]['K'] == 4 and abs(skk[0]['p'] - want) < 1e-12, str(skk))
        z = pr.discord_k(skk)
        check(f'C − SK(K) при уверенности {conf_good}: первые K — только C 1; ожидаемо только C = 1 − p, только SK 0',
              z['only_a'] == 1 and z['discord'] == 1.0 and abs(z['exp_only_a'] - (1 - want)) < 1e-12 and z['exp_only_b'] == 0.0
              and abs(z['exp_discord'] - (1 - want)) < 1e-12 and abs(z['exp_SK_solved'] - want) < 1e-12, str(z))
    skk = pr.sk_at_k({it['id']: it}, [res_with(0.9)], rows, 20)
    check('SK(K): K больше числа проходов — берутся все 12, сочетание одно; неверных 7 против 5 — не решено',
          skk[0]['K'] == 12 and skk[0]['p'] == 0.0 and skk[0]['first'] == 0, str(skk))
    check('SK(K): K не задан — пусто', pr.sk_at_k({it['id']: it}, [res_with(0.9)], rows, None) == [])
    # Оценщик у ответа. Сочетаний с j верными из 4: 35, 175, 210, 70, 5 (j = 0…4). Итог SK: j ≤ 1 — неверный список (уверенность
    # 0,5; доля согласных 1 и 3/4), j ≥ 2 — верный (уверенность 0,9; доля 1/2, 3/4, 1). Самообман заявленной = (35 + 175)·0,5/495;
    # Брайер заявленной = ((35 + 175)·0,25 + (210 + 70 + 5)·0,01)/495; самообман доли = (35·1 + 175·0,75)/495;
    # Брайер доли = (35·1 + 175·0,5625 + 210·0,25 + 70·0,0625)/495.
    r0 = pr.sk_at_k({it['id']: it}, [res_with(0.9)], rows, 4)[0]
    want = dict(sd_stated=105 / 495, br_stated=55.35 / 495, sd_share=166.25 / 495, br_share=190.3125 / 495)
    check('SK(K), оценщик: первые 4 (1 верный) — уверенность 0,5, согласных 3/4; совет — заявл. 0,7, «за» 3/4 на последнем голосовании',
          r0['first_conf'] == 0.5 and r0['first_share'] == 0.75 and r0['C_conf'] == 0.7 and r0['C_vote'] == 0.75, str(r0))
    check('SK(K), оценщик по сочетаниям: самообман и Брайер — заявленная уверенность и доля согласных, по ручному счёту',
          all(abs(r0['exp'][k] - v) < 1e-12 for k, v in want.items()), str(r0['exp']))
    it2 = cvo.make_item('T2', SEEDS[1])
    rows2 = rows + [dict(id=it2['id'], T=it2['T'], arms={'C': {'solved': 0, 'conf': 0.7}})]
    ev = pr.evaluator_summary(pr.sk_at_k({it['id']: it, it2['id']: it2}, [res_with(0.9), res_with(0.9, it2)], rows2, 4))
    s2 = 2 ** 0.5                                                      # ст. откл. двух чисел (ddof 1) = |a − b| / √2
    want = dict(n=2, C_sd_stated=0.35, C_sd_vote=0.375, C_br_stated=0.29, C_br_vote=0.3125, SK_sd_stated=105 / 495,
                SK_sd_share=166.25 / 495, SK_br_stated=55.35 / 495, SK_br_share=190.3125 / 495,
                diff_sd_stated=0.35 - 105 / 495, diff_sd_stated_sd=0.7 / s2, diff_sd_vote_share=0.375 - 166.25 / 495,
                diff_sd_vote_share_sd=0.75 / s2, diff_br_stated=0.29 - 55.35 / 495, diff_br_stated_sd=0.4 / s2,
                diff_br_vote_share=0.3125 - 190.3125 / 495, diff_br_vote_share_sd=0.5 / s2)
    check('оценщик, сводка двух задач (совет решил одну, заявл. 0,7, «за» 3/4 на обеих): средние, разности C − SK(K) и их ст. откл.',
          ev is not None and set(ev) == set(want) and all(abs(ev[k] - v) < 1e-12 for k, v in want.items()), str(ev))
    check('доля «за»: голосований нет — 0; сбой голоса не считается «за»', pr.vote_share(dict(votes=[])) == 0.0
          and pr.vote_share(dict(votes=[{h: vote('за', ok=(i != 0)) for i, h in enumerate(heads)}])) == 0.75)
    check('оценщик: нет задач с советом — сводки нет', pr.evaluator_summary(
        pr.sk_at_k({it['id']: it}, [dict(res_with(0.9), C=None)], [dict(rows[0], arms={})], 4)) is None)
    base = dict(model='m', arms=['S1', 'SK'], k=12, rounds=1, max_tokens=32000, effort='low', stub=False, spent_usd=0.5, calls=10,
                cap_usd=1.2, seconds=5.0, tokens=dict(input=1, output=2), answers=[dict(id='T6-1')])
    other = dict(base, spent_usd=0.25, calls=4, answers=[dict(id='T6-2')], cut=[dict(id='T6-4', reason='предел', attempt=2)],
                 discarded=[dict(id='T6-3', reason='сбой API', attempt=1)], attempt=2, budget_waits=3)
    m = pr.merge_answers([base, other])
    check('сведение ответов одной настройки: задачи подряд, траты и вызовы сложены; не начатые, отброшенные, попытки и ожидания '
          'резерва перенесены', [r['id'] for r in m['answers']] == ['T6-1', 'T6-2']
          and m['spent_usd'] == 0.75 and m['calls'] == 14 and m['effort'] == 'low' and m['max_tokens'] == 32000
          and [x['id'] for x in m['cut']] == ['T6-4'] and [x['id'] for x in m['discarded']] == ['T6-3'] and m['attempts'] == [1, 2]
          and m['budget_waits'] == 3, str(m)[:300])
    for bad, what in ((dict(other, effort=None), 'effort'), (dict(other, max_tokens=16000), 'max_tokens'), (dict(other, k=4), 'k'),
                      (dict(other, answers=[dict(id='T6-1')]), 'повтор задачи')):
        try:
            pr.merge_answers([base, bad])
            refused = False
        except ValueError:
            refused = True
        check(f'сведение ответов: отказ при разном «{what}»', refused)
    its = [cvo.make_item('T5', SEEDS[0]), cvo.make_item('T6', SEEDS[0])]
    ans = dict(base, answers=[dict(id=its[0]['id']), dict(id=its[1]['id'])])
    it2, an2 = pr.select_templates(its, ans, {'T6'})
    check('отбор шаблонов: остаются только задачи T6 — в задачах и в ответах', [i['T'] for i in it2] == ['T6']
          and [r['id'] for r in an2['answers']] == [its[1]['id']] and an2['templates'] == ['T6'] and len(ans['answers']) == 2)


def t_analyze():
    """Анализ теста (analyze_cvo.py): правила П1, П2 и П3 на точках с известным ответом, M4 = cvo.paired_m4 до бита, СТОП,
    сквозной разбор на заглушке; мощность — против полного перебора исходов и на совокупности с известным ответом."""
    import analyze_cvo as an
    import pilot_report as pr
    check('уровни: z(0,0025) = 2,80703…, z(0,005) = 2,57583…', abs(an.Z - 2.8070337683) < 1e-9 and abs(an.Z_D - 2.5758293035) < 1e-9)
    cases = [((0.2, 0.05, 30, 5), 'C больше'), ((-0.2, 0.05, 5, 30), 'C меньше'), ((0.0, 0.02, 3, 3), 'в пределах SESOI'),
             ((0.05, 0.05, 8, 4), 'не решено'), ((0.2, 0.05, 6, 1), 'не решено'),           # низ M4 > 0, но знаковый p = 0,125
             ((0.2, 0.05, 1, 6), 'не решено'),                                                   # знак не в ту сторону
             ((0.04, 0.012, 40, 30), 'в пределах SESOI'),     # низ M4 > 0, знаковый p = 0,28: «больше» нет, интервал внутри ±SESOI
             ((0.04, 0.00782, 100, 40), 'C больше')]          # N = 1500: оба условия, интервал внутри ±SESOI
    got = [an.rule_p1(*a)['verdict'] for a, _ in cases]
    check('П1: таблица вердиктов (интервал и знаковый тест вместе; знак не в ту сторону — не решено)', got == [v for _, v in cases], str(got))
    r = an.rule_p1(0.04, 0.00782, 100, 40)
    check('П1: «C больше» при интервале внутри ±SESOI помечается', r['inside_sesoi'] and 'меньше SESOI' in an.verdict_text('П1', r))
    cases2 = [((-0.1, 0.02), 'у C меньше'), ((0.1, 0.02), 'у C больше'), ((0.0, 0.015), 'в пределах SESOI'), ((0.0, 0.03), 'не решено')]
    got = [an.rule_p2(*a)['verdict'] for a, _ in cases2]
    check('П2: таблица вердиктов', got == [v for _, v in cases2], str(got))
    cases3 = [((-0.05, 0.01), 'голосование лучше'), ((0.05, 0.01), 'голосование хуже'), ((0.0, 0.005), 'в пределах SESOI'),
              ((0.0, 0.01), 'не решено'), ((-0.03, 0.01), 'голосование лучше')]  # верх −0,0019 < 0
    got = [an.rule_p3(*a)['verdict'] for a, _ in cases3]
    check('П3: таблица вердиктов (Брайер, SESOI 0,02)', got == [v for _, v in cases3], str(got))
    r = an.rule_p3(-0.01, 0.002)
    check('П3: «голосование лучше» при интервале внутри ±SESOI помечается', r['verdict'] == 'голосование лучше' and r['inside_sesoi']
          and 'меньше SESOI' in an.verdict_text('П3', r))
    # замок знаком (совет 90): направленный вердикт П2 и П3 — M4 и точный знаковый тест p ≤ 0,005 в ту же сторону
    lk = [((-0.1, 0.02, 5, 30), 'у C меньше'), ((-0.1, 0.02, 30, 5), 'не решено'), ((-0.1, 0.02, 10, 14), 'не решено'),
          ((0.1, 0.02, 30, 5), 'у C больше'), ((-0.03, 0.005, 10, 14), 'в пределах SESOI')]
    got = [an.rule_p2(*a, lock=True)['verdict'] for a, _ in lk]
    got_free = [an.rule_p2(*a)['verdict'] for a, _ in lk]
    check('П2 с замком знаком: знак в ту же сторону и p ≤ 0,005 — вердикт; против знака или p = 0,54 — «не решено»; без замка те же '
          'точки дают направленный вердикт; интервал внутри ±SESOI при неудаче знака — «в пределах SESOI»',
          got == [v for _, v in lk] and got_free == ['у C меньше', 'у C меньше', 'у C меньше', 'у C больше', 'у C меньше'], f'{got} {got_free}')
    lk3 = [((-0.05, 0.01, 2, 40), 'голосование лучше'), ((-0.05, 0.01, 40, 2), 'не решено'), ((0.05, 0.01, 40, 2), 'голосование хуже')]
    got = [an.rule_p3(*a, lock=True)['verdict'] for a, _ in lk3]
    r = an.rule_p3(-0.05, 0.01, 2, 40, lock=True)
    check('П3 с замком знаком: таблица вердиктов; в выводе — знаки и p', got == [v for _, v in lk3]
          and 'замок знаком: d > 0 у 2, d < 0 у 40' in an.verdict_text('П3', r), f'{got} {an.verdict_text("П3", r)}')
    check('знаки разностей: нули отдельно', an.sign_counts([0.1, -0.2, 0.0, 0.0, 3]) == (2, 1, 2))
    rng = np.random.default_rng(4)
    vv, cc, ss = rng.random(50), rng.random(50), rng.integers(0, 2, 50)
    check('П3 = g1 + g2 на каждой задаче (g1 — константа 1 против заявки, g2 — голосование против константы 1)',
          max(abs(an.d3_of(v, c, s) - an.g1_of(c, s) - an.g2_of(v, s)) for v, c, s in zip(vv, cc, ss)) < 1e-12)
    # PREREG §7 (совет 90, запуск 2, Б): «частые малые плюсы и редкие большие минусы — интервал узкий и сдвинут вверх». Заглушка
    # с известным знаком: нуль из двух точек, d = +0,05 с вероятностью 0,9 и −0,45 с вероятностью 0,1 (среднее 0), N = 101;
    # полный перебор числа минусов K по биному, правило П2 с ст. откл. предела бутстрепа (как в мощности). Ложный «у C больше»
    # выше номинала, ложный «у C меньше» — нет; замок знаком перекос не снимает (знаки тоже за плюс).
    from math import comb
    nsk = 101
    fp = {False: [0.0, 0.0], True: [0.0, 0.0]}
    for k in range(nsk + 1):
        w = comb(nsk, k) * 0.1 ** k * 0.9 ** (nsk - k)
        x = np.array([0.05] * (nsk - k) + [-0.45] * k)
        for lk in (False, True):
            v = an.rule_p2(float(x.mean()), an.sd_limit(x), nsk - k, k, lock=lk)['verdict']
            fp[lk][0] += w * (v == 'у C больше')
            fp[lk][1] += w * (v == 'у C меньше')
    check('скошенный нуль (частые малые плюсы, редкие большие минусы; полный перебор): ложный «у C больше» выше номинала 0,0025 '
          'вчетверо и больше — и без замка, и с замком знаком; ложный «у C меньше» не выше номинала',
          all(fp[lk][0] > 4 * an.LEVEL and fp[lk][1] <= an.LEVEL for lk in (False, True)),
          f"без замка {fp[False][0]:.5f} / {fp[False][1]:.5f}, с замком {fp[True][0]:.5f} / {fp[True][1]:.5f}")
    # задача без решения совета (заявка 0, доля «за» 0, не решено): константа там 0, g1 = g2 = 0 — ворота она не двигает
    # (до 10.12.2026 константа была 1 и давала g2 = −1 в пользу ворот; ERRORS № 374)
    check('задача без решения совета: g1 = g2 = 0 (константа 0), d П3 = 0; при решении — константа 1 (g2 неверного с «за» 0 = −1)',
          an.g1_of(0.0, 0, 0) == 0.0 and an.g2_of(0.0, 0, 0) == 0.0 and an.d3_of(0.0, 0.0, 0) == 0.0
          and an.g2_of(0.0, 0, 1) == -1.0 and abs(an.g1_of(0.3, 1, 1) - (0.0 - (0.3 - 1) ** 2)) < 1e-12,
          str((an.g1_of(0.0, 0, 0), an.g2_of(0.0, 0, 0), an.g2_of(0.0, 0, 1), an.g1_of(0.3, 1, 1))))
    base3 = dict(verdict='голосование лучше', point=-0.04)
    rd = [an.p3_reading(base3, dict(hi=-0.001)), an.p3_reading(base3, dict(hi=0.01)), an.p3_reading(dict(base3, verdict='не решено'), dict(hi=-0.1))]
    check('П3, правило чтения 5 (ворота названия): верх M4 g2 < 0 — «несёт сведения о неверных», вес идёт; ≥ 0 — «заявки ниже 1», '
          '0 бит; не «лучше» — без прочтения',
          rd[0][1] is True and 'несёт сведения' in rd[0][0] and rd[1][1] is False and 'ниже 1' in rd[1][0] and '0 бит' in rd[1][0]
          and rd[2] is None, str(rd))
    p2b = dict(verdict='у C меньше')
    rd2 = [an.p2_reading(p2b, -0.02, 0.6, 0.8), an.p2_reading(p2b, 0.05, 0.6, 0.8), an.p2_reading(p2b, -0.02, 0.9, 0.8),
           an.p2_reading(dict(verdict='у C больше'), 0.0, 0.9, 0.8), an.p2_reading(dict(verdict='у C больше'), -0.01, 0.9, 0.8),
           an.p2_reading(dict(verdict='не решено'), -0.02, 0.6, 0.8)]
    check('П2, правило чтения 6: «у C меньше» при заявке ниже и П1 ≤ 0 — «C осторожнее»; при П1 > 0 или заявке выше — нет; «у C больше» '
          'при заявке выше и П1 ≥ 0 — «C смелее»; при П1 < 0 — нет; прочие вердикты — нет',
          rd2[0].startswith('C осторожнее') and rd2[1] is None and rd2[2] is None and rd2[3].startswith('C смелее') and rd2[4] is None
          and rd2[5] is None, str(rd2))
    check('П3: разность на задаче — Брайер доли «за» минус Брайер заявки', abs(an.d3_of(1.0, 0.9, 0) - 0.19) < 1e-12
          and abs(an.d3_of(0.0, 0.4, 0) + 0.16) < 1e-12 and abs(an.d3_of(0.75, 0.75, 1)) < 1e-12)
    # AUC: ручные случаи и полный перебор пар; разложение Брайера по значениям — точное
    sc_, lb_ = rng.random(40).round(1), rng.integers(0, 2, 40)
    pairs = [(1.0 if a > b else 0.5 if a == b else 0.0) for a, ya in zip(sc_, lb_) for b, yb in zip(sc_, lb_) if ya == 1 and yb == 0]
    check('AUC: 1 при полном разделении, ½ при равных, None без неверных; = перебору пар с ничьими',
          an.auc([0.9, 0.8, 0.3], [1, 1, 0]) == 1.0 and an.auc([0.5, 0.5], [1, 0]) == 0.5 and an.auc([0.1, 0.2], [1, 1]) is None
          and abs(an.auc(sc_, lb_) - float(np.mean(pairs))) < 1e-12)
    f_ = np.array([0.0, 0.25, 0.75, 1.0, 1.0, 0.75, 1.0, 0.0])
    o_ = np.array([0, 0, 1, 1, 1, 0, 1, 1])
    mu = an.murphy(f_, o_)
    check('разложение Брайера по значениям прогноза: Брайер = надёжность − разрешение + неопределённость (точно)',
          abs(mu['brier'] - (mu['reliability'] - mu['resolution'] + mu['uncertainty'])) < 1e-12, str(mu))
    # заглушка с известным знаком для фразы PREREG §7 («интервал узкий и сдвинут вверх»): нуль с двумя значениями — частые малые
    # плюсы a и редкие большие минусы −1, среднее 0; точная вероятность ложного «у C больше» по числу минусов k (биномиально)
    from math import comb
    n_, q_ = 101, 0.05
    a_ = q_ / (1 - q_)
    tot, at_low, tot_lock = 0.0, 0.0, 0.0
    for k in range(n_ + 1):
        v = np.array([a_] * (n_ - k) + [-1.0] * k)
        pk = comb(n_, k) * q_ ** k * (1 - q_) ** (n_ - k)
        if an.rule_p2(float(v.mean()), an.sd_limit(v))['verdict'] == 'у C больше':
            tot += pk
            at_low += pk * (k < n_ * q_)
        if an.rule_p2(float(v.mean()), an.sd_limit(v), n_ - k, k, lock=True)['verdict'] == 'у C больше':
            tot_lock += pk
    check('заглушка с известным знаком (нуль: 95 % малых плюсов, 5 % минусов −1): ложное «у C больше» по M4 выше 0,0025, и все '
          'ложные — в выборках, где минусов меньше ожидаемых 5,05 (интервал узкий и сдвинут вверх); замок знаком их не снимает',
          tot > 0.0025 and abs(at_low - tot) < 1e-15 and abs(tot_lock - tot) < 1e-15, f'{tot:.5f} {at_low:.5f} {tot_lock:.5f}')
    # уверенность SK — у проходов, давших итоговый список (cvo.agg_point): нулевая и положительная заглушки
    good_l, bad_l = [1, 2, 3], [9, 9, 9]
    null_ = [dict(values=good_l, confidence=0.7)] * 4 + [dict(values=bad_l, confidence=0.7)] * 2
    pos_ = [dict(values=good_l, confidence=0.9)] * 4 + [dict(values=bad_l, confidence=0.3)] * 2
    a0, a1_ = cvo.agg_point(null_, 3), cvo.agg_point(pos_, 3)
    check('уверенность SK по согласным проходам: нулевая заглушка (уверенность не зависит от согласия) — сдвиг 0; положительная '
          '(согласные увереннее) — выше средней всех проходов на 0,2: при неверном итоге самообман SK выше, П2 сдвигается к «у C меньше»',
          a0['confidence'] == 0.7 and abs(a1_['confidence'] - 0.9) < 1e-12 and abs(a1_['confidence'] - np.mean([d['confidence'] for d in pos_]) - 0.2) < 1e-12,
          f"{a0['confidence']} {a1_['confidence']}")
    rows = [dict(T='T5', arms={'C': {'solved': c}, 'SK': {'solved': s}}) for c, s in ((1, 0), (0, 1), (1, 1), (1, 0), (0, 0), (1, 0))]
    a1 = an.m4_values(an.by_t(rows, lambda r: r['arms']['C']['solved'] - r['arms']['SK']['solved']), an.Z, 2000, 7)
    a2 = cvo.paired_m4(rows, 'C', 'SK', n_boot=2000, z=an.Z, seed=7)
    check('M4 анализа = cvo.paired_m4 до бита (тот же поток случайных чисел)', a1['sd'] == a2['sd_boot'] and a1['point'] == a2['point'], f'{a1} {a2}')
    x = [1, -1, 0, 1, 0, 0, 1, 1, -1, 0]
    a3 = an.m4_values({'T5': x}, an.Z, 40000, 3)
    check('бутстреп при B = 40 000 сходится к пределу sd_limit (2 %)', abs(a3['sd'] / an.sd_limit(x) - 1) < 0.02, f"{a3['sd']} {an.sd_limit(x)}")
    # мощность П1 — против полного перебора триномиального распределения (ст. откл. — sd_limit явного вектора исходов)
    from math import factorial
    n, pa, pb = 12, 0.3, 0.05
    exact = Counter()
    for a in range(n + 1):
        for b in range(n + 1 - a):
            pm = factorial(n) / (factorial(a) * factorial(b) * factorial(n - a - b)) * pa ** a * pb ** b * (1 - pa - pb) ** (n - a - b)
            v = [1] * a + [-1] * b + [0] * (n - a - b)
            exact[an.rule_p1(float(np.mean(v)), an.sd_limit(v), a, b)['verdict']] += pm
    mc = an.power_p1(pa, pb, n, sims=200_000, seed=5)
    check('мощность П1 = полный перебор исходов (Монте-Карло 200 000, допуск 0,005)', all(abs(mc[k] - exact[k]) < 0.005 for k in an.P1_VERDICTS),
          f'{mc} {dict(exact)}')
    check('мощность П1: всё совпало — «в пределах SESOI» с вероятностью 1; всё в пользу C — «C больше»',
          an.power_p1(0.0, 0.0, 30, 500)['в пределах SESOI'] == 1.0 and an.power_p1(1.0, 0.0, 20, 500)['C больше'] == 1.0)
    one = [dict(C_solved=1, C_conf=0.5, C_vote=1.0, sk=np.array([[0.0, 0.5]]))]   # значения точны в двоичной записи
    r0 = an.power_pool(one, 10, sims=300, lock=True)
    rs_ = an.power_pool(one, 10, sims=300, shift2=0.5, shift3=0.25)
    p1, p2, p3, p2s, p3s = r0['P1'], r0['P2'], r0['P3'], rs_['P2'], rs_['P3']
    check('мощность на совокупности из одной задачи: C решает, SK нет — «C больше» и «у C меньше» (−0,5); голосование 4/4 при '
          'заявке 0,5 — «голосование лучше» (−0,25); сдвиги +0,5 и +0,25 — «в пределах SESOI»; с замком знаком (10 из 10 минусов, '
          'p = 0,002) — те же вердикты',
          p1['C больше'] == 1.0 and p2['у C меньше'] == 1.0 and p3['голосование лучше'] == 1.0 and p2s['в пределах SESOI'] == 1.0
          and p3s['в пределах SESOI'] == 1.0 and r0['P2L']['у C меньше'] == 1.0 and r0['P3L']['голосование лучше'] == 1.0,
          f'{p1} {p2} {p3} {p2s} {p3s} {r0.get("P2L")}')
    sw = an.power_pool(one, 10, sims=20_000, seed=3, mode='swap', lock=True)
    nz = an.power_pool([dict(C_solved=1, C_conf=0.5, C_vote=1.0, sk=np.array([[0.0, 0.5], [1.0, 0.5]]))], 10, sims=300, shift2=0.5,
                       mode='nz')
    check('модели нуля: «swap» (d = ±0,5 с вероятностью ½, N 10) — M4 даёт «у C меньше» при 10 и 9 минусах, (1 + 10)/1024 ≈ 0,0107; '
          'с замком — только при 10 (знаковый p 0,002; при 9 — 0,021): 1/1024 ≈ 0,00098 (Монте-Карло 20 000, допуски 0,003 и 0,0007); '
          '«nz» — сдвиг только у d ≠ 0: при d ∈ {−0,5, 0} и сдвиге +0,5 все d = 0 — «в пределах SESOI»',
          abs(sw['P2']['у C меньше'] - 11 / 1024) < 0.003 and abs(sw['P2L']['у C меньше'] - 1 / 1024) < 0.0007
          and nz['P2']['в пределах SESOI'] == 1.0, f"{sw['P2']} {sw['P2L']} {nz['P2']}")
    sc_fake = {k: {'P2': dict.fromkeys(an.P2_VERDICTS, 0.0), 'P2L': dict.fromkeys(an.P2_VERDICTS, 0.0),
                   'P3': dict.fromkeys(an.P3_VERDICTS, 0.0), 'P3L': dict.fromkeys(an.P3_VERDICTS, 0.0)} for k in ('0', '0nz', 'swap', '+SESOI', '-SESOI')}
    sc_fake['0']['P2']['у C больше'], sc_fake['0']['P2L']['у C больше'] = 0.03, 0.03         # замок не снимает ложное «больше»
    sc_fake['-SESOI']['P2']['у C меньше'], sc_fake['-SESOI']['P2L']['у C меньше'] = 0.9, 0.8
    sc_fake['+SESOI']['P2']['у C больше'], sc_fake['+SESOI']['P2L']['у C больше'] = 0.66, 0.6
    sc_fake['0']['P3']['голосование хуже'], sc_fake['0']['P3L']['голосование хуже'] = 0.02, 0.0005   # замок снимает ложное «хуже»
    sc_fake['-SESOI']['P3']['голосование лучше'], sc_fake['-SESOI']['P3L']['голосование лучше'] = 0.97, 0.95
    sc_fake['+SESOI']['P3']['голосование хуже'], sc_fake['+SESOI']['P3L']['голосование хуже'] = 0.92, 0.9
    dec = an.lock_decision(sc_fake, 20_000)
    w_m4 = np.log2(0.9 / 0.0025) + np.log2(0.66 / 0.03)
    check('решение о замке: П2 — уровень тот же, мощность ниже — не берётся; П3 — ложное «хуже» 0,02 → 0,0005 (берётся 0,0025) — '
          'берётся; веса по log₂(мощность / max(0,0025, уровень))',
          dec['P2']['adopt'] is False and dec['P3']['adopt'] is True and abs(dec['P2']['M4']['bits'] - w_m4) < 1e-12, str(dec))
    two = [dict(C_solved=1, C_conf=0.9, sk=np.array([[1.0, 0.8], [0.0, 0.6]])), dict(C_solved=0, C_conf=0.4, sk=np.array([[1.0, 0.7], [1.0, 0.7]]))]
    ps = an.pool_stats(two)
    want = dict(p_a=0.25, p_b=0.5, discord=0.75, d1=-0.25, d2=0.05, d3=0.415, n_items=2, n_C_wrong=1,  # d3: (0,99 − 0,16) / 2 без голосов
                d3_from_correct=0.495, d3_from_wrong=-0.08)
    check('совокупность из двух задач: p_a, p_b, несовпавшие, d П1, П2 и П3 — по ручному счёту', all(abs(ps[k] - v) < 1e-12 for k, v in want.items()), str(ps))
    q1 = an.power_pool(two, 20, sims=40_000, seed=9)['P1']
    q2 = an.power_p1(0.25, 0.5, 20, sims=40_000, seed=10)
    check('П1 на совокупности = П1 по триномиальной модели с её p_a, p_b (допуск 0,01)', all(abs(q1[k] - q2[k]) < 0.01 for k in an.P1_VERDICTS), f'{q1} {q2}')
    # сквозной разбор на заглушке: задача 0 — совет неверен, SK верен; задача 1 — наоборот; задача 2 — оба верны
    items = [cvo.make_item('T2', s) for s in SEEDS]

    def known(label, user, schema):
        k = next(j for j, i in enumerate(items) if f'x = {i["public"]["queries"][0]}\n' in user + '\n')
        it = items[k]
        good = dict(formula=it['secret']['formula'], values=list(it['secret']['truth']), confidence=0.8, note='')
        bad = dict(formula='x', values=[v + 1 for v in it['secret']['truth']], confidence=0.9, note='')
        if schema is cvo.VOTE:
            return {'vote': 'за', 'reason': 'r', 'required_change': ''}
        if schema is cvo.TEXT:
            return None
        if label == 'C:synth':
            return bad if k == 0 else good
        if label.startswith('SK:'):
            return bad if k == 1 else good
        return good
    bud = cvo.Budget(10.0, cvo.MODEL_DEFAULT)
    answers = [cvo.run_item(it, cvo.StubCaller(bud, known), ['S1', 'SK', 'C', 'A'], k=3) for it in items]
    ans = dict(model=cvo.MODEL_DEFAULT, answers=answers, k=3, rounds=1, max_tokens=32000, effort='low', arms=['S1', 'SK', 'C', 'A'], stub=False)
    reg = dict(an.REG, template='T2', n0=20, seeds=(SEEDS[0], SEEDS[-1]), K=3, best_head='Скептик', sign_lock={'P2': False, 'P3': False})
    out = an.analyze(items, ans, reg, n_boot=2000)
    ok = not out.get('stop') and out['P1']['only_C'] == 1 and out['P1']['only_SK'] == 1 and out['P1']['point'] == 0.0
    check('анализ на заглушке: П1 — только C 1, только SK 1, точка 0', ok, str(out.get('stop') or out['P1']))
    if ok:
        ref = cvo.paired_m4(cvo.score(items, answers, best_head='Скептик'), 'C', 'SK', n_boot=2000, z=an.Z, seed=an.SEED)
        check('анализ на заглушке: ст. откл. П1 = cvo.paired_m4, вердикт по rule_p1', out['P1']['sd'] == ref['sd_boot']
              and out['P1']['verdict'] == an.rule_p1(0.0, ref['sd_boot'], 1, 1)['verdict'] == 'не решено', str(out['P1']))
        check('анализ на заглушке: П2 — разности СО 0,9, −0,9 и 0 → точка 0 (неверный ответ с 0,9 против верного с 0,8)',
              abs(out['P2']['point']) < 1e-12 and out['P2']['verdict'] == 'не решено', str(out['P2']))
        check('анализ на заглушке: П3 — голосование 4/4 везде: разности 1 − 0,81, −0,04, −0,04 → точка 0,11/3; неверных решений 1; '
              'вклад неверных 0,19/3, верных −0,08/3; g1 = (1 − 0,81 − 0,04 − 0,04)/3 = 0,11/3, g2 = 0 (доля «за» 1 = константа 1)',
              abs(out['P3']['point'] - 0.11 / 3) < 1e-12 and out['P3']['n_wrong'] == 1 and 'П3: «' in an.render(out)
              and abs(out['P3']['from_wrong'] - 0.19 / 3) < 1e-12 and abs(out['P3']['from_correct'] + 0.08 / 3) < 1e-12
              and abs(out['P3']['g1']['point'] - 0.11 / 3) < 1e-12 and out['P3']['g2']['point'] == 0.0, str(out['P3']))
        dsc = out['descr']
        check('анализ на заглушке: описательная таблица — неверных решений 1 (из ответивших), AUC доли «за» ½ (4/4 везде), заявки 0 '
              '(0,9 у неверного против 0,8 у верных), разложение Брайера точное; печатается',
              dsc['n_C_wrong'] == 1 and dsc['auc']['C_vote'] == 0.5 and dsc['auc']['C_stated'] == 0.0
              and all(abs(m['brier'] - (m['reliability'] - m['resolution'] + m['uncertainty'])) < 1e-12 for m in dsc['murphy'].values()
                      if m and m['bins'] == 'значения')
              and 'описательно' in an.render(out), str({k: dsc[k] for k in ('n_C_wrong', 'auc')}))
        out_l = an.analyze(items, ans, dict(reg, sign_lock={'P2': True, 'P3': True}), n_boot=2000)
        check('анализ на заглушке с замком знаком: в выводе П2 и П3 — знаки и p знакового теста, П1 без изменений',
              out_l['P2']['sign_lock'] and 'sign_p' in out_l['P3'] and 'замок знаком' in an.render(out_l)
              and out_l['P1']['verdict'] == out['P1']['verdict'], str(out_l['P3']))
        # другое положение замка — описательно, 0 бит (отступление от lock_decision, PREREG §8 п. 16)
        alt, alt_l = out['lock_alt'], out_l['lock_alt']
        check('анализ на заглушке: другое положение замка печатается описательно — без замка в разборе с замком в описании и наоборот; '
              'точка и интервал те же, вердикт описания совпал с разбором при этом положении замка',
              alt['P2']['sign_lock'] and alt['P3']['sign_lock'] and not alt_l['P2']['sign_lock'] and not alt_l['P3']['sign_lock']
              and all(alt[p]['point'] == out[p]['point'] and alt[p]['m4'] == out[p]['m4'] for p in ('P2', 'P3'))
              and all(alt_l[p] == {k: out[p][k] for k in alt_l[p]} and alt[p] == {k: out_l[p][k] for k in alt[p]} for p in ('P2', 'P3'))
              and 'описательно, 0 бит — другое положение замка знаком' in an.render(out), str(alt))
        e = out['evaluator']
        check('анализ на заглушке: оценщик — голосование «за» 4/4 везде: самообман C по голосованию 1/3, по заявке 0,9/3',
              abs(e['C_vote']['self_deception'] - 1 / 3) < 1e-12 and abs(e['C_stated']['self_deception'] - 0.3) < 1e-12, str(e))
        check('анализ на заглушке: вывод печатается, цена посчитана', 'П1: «не решено»' in an.render(out) and 'ratio' in out['cost'])
        rows = an.item_rows(items, answers, 'Скептик')
        nolock = {'P2': False, 'P3': False}
        mb = an.missing_bounds(rows, ['T2-99'], nolock, n_boot=500)
        check('пропуски на заглушке: одна пропавшая задача против C — П1 −0,25, П2 +0,25, П3 (0,11 + 1) / 4; за C — +0,25, −0,25 и '
              '(0,11 − 1) / 4; без пропусков — None',
              abs(mb['против C']['P1_point'] + 0.25) < 1e-12 and abs(mb['против C']['P2_point'] - 0.25) < 1e-12
              and abs(mb['за C']['P1_point'] - 0.25) < 1e-12 and abs(mb['за C']['P2_point'] + 0.25) < 1e-12
              and abs(mb['против C']['P3_point'] - 1.11 / 4) < 1e-12 and abs(mb['за C']['P3_point'] + 0.89 / 4) < 1e-12
              and an.missing_bounds(rows, [], nolock) is None, str(mb))
        # пропуски по причинам (совет 90): не начатая задача (cut) — без связи с задачей; отброшенная (discarded) — «по цене»
        old_frac = an.MIN_FRAC
        an.MIN_FRAC = 0.5
        try:
            miss_id = items[2]['id']
            base = dict(ans, answers=answers[:2])
            o_cut = an.analyze(items, dict(base, cut=[dict(id=miss_id, reason='предел трат', attempt=1)]), reg, n_boot=300)
            o_disc = an.analyze(items, dict(base, cut=[dict(id=miss_id, reason='предел трат', attempt=2)],
                                            discarded=[dict(id=miss_id, reason='сбой API', api_errors=1, cost=0.01, attempt=1)]), reg, n_boot=300)
            o_none = an.analyze(items, base, reg, n_boot=300)
        finally:
            an.MIN_FRAC = old_frac
        check('пропуски по причинам: только cut — «не начато», k* не считается; отброшена раньше и не начата потом — «по цене», k* '
              'считается; нет записи — «по цене»',
              o_cut['missing']['not_started'] == [miss_id] and o_cut['missing']['by_cost'] == [] and 'flip_k' not in o_cut
              and o_disc['missing']['by_cost'] == [miss_id] and 'flip_k' in o_disc and o_none['missing']['by_cost'] == [miss_id],
              str((o_cut['missing'], o_disc['missing'], o_none['missing'])))
    syn = [dict(T='T5', C_vote=1.0, arms=dict(C=dict(solved=1, conf=1.0), SK=dict(solved=0 if i < 20 else 1, conf=1.0))) for i in range(100)]
    st = an.m4_values(an.by_t(syn, lambda r: r['arms']['C']['solved'] - r['arms']['SK']['solved']), an.Z, 2000, an.SEED)
    main_v = an.rule_p1(st['point'], st['sd'], 20, 0)['verdict']
    nolock = {'P2': False, 'P3': False}
    mb = an.missing_bounds(syn, [f'T5-{200000 + i}' for i in range(15)], nolock, n_boot=2000)
    check('пропуски: 100 задач, только C 20 — «C больше»; 15 пропавших против C — П1 уже не «C больше» (точка 5/115); за C — «C больше»',
          main_v == 'C больше' and mb['против C']['P1'] != 'C больше' and abs(mb['против C']['P1_point'] - 5 / 115) < 1e-12
          and mb['за C']['P1'] == 'C больше', f"{main_v} {mb}")
    # k* П1 на той же совокупности: 20 «только C» против k заполненных «против C» — знаковый тест 20:5 ещё проходит, 20:6 уже нет
    main_syn = {'P1': an.rule_p1(st['point'], st['sd'], 20, 0), 'P2': dict(verdict='не решено'), 'P3': dict(verdict='не решено')}
    kk = an.flip_k(syn, main_syn, nolock, 12, n_boot=1000)
    k_sign = next(k for k in range(1, 30) if an.sign_p(20, k) > an.ALPHA_SIGN)
    check('k* П1 = первое k, при котором знаковый тест 20:k не проходит (здесь 6; M4 при k = 5 ещё выше нуля); П2 и П3 «не решено» — None',
          kk['P1'] == k_sign == 6 and kk['P2'] is None and kk['P3'] is None, f'{kk} {k_sign}')
    stops = []
    for bad, what in ((dict(reg, K=None), 'не задано K'), (dict(reg, K=4), 'проходов SK'), (dict(reg, seeds=(SEEDS[0], SEEDS[-1] + 1)), 'набор задач не тот'),
                      (dict(reg, effort='medium'), 'effort'), (dict(reg, sign_lock=None), 'не задано sign_lock')):
        o = an.analyze(items, ans, bad, n_boot=200)
        stops.append(bool(o.get('stop')) and any(what in s for s in o['stop']))
    it_bad = [dict(items[0], secret=dict(items[0]['secret'], truth=[0] * len(items[0]['secret']['truth'])))] + items[1:]
    o = an.analyze(it_bad, ans, reg, n_boot=200)
    stops.append(bool(o.get('stop')) and any('не совпала с генератором' in s for s in o['stop']))
    o = an.analyze(items, dict(ans, answers=answers[:2]), reg, n_boot=200)
    stops.append(bool(o.get('stop')) and any('меньше доли' in s for s in o['stop']))
    for rg in (reg, dict(reg, sign_lock=None)):
        o = an.analyze(items, dict(ans, stub=True), rg, n_boot=200)
        stops.append(bool(o.get('stop')) and 'ответы заглушки' in o['stop'])
    check('СТОП: нет K; K не тот; набор задач не тот; effort не тот; замок знаком не задан; задача не от генератора; задач меньше 90 %; '
          'ответы заглушки — и при заданной регистрации, и до неё (замок сухого прогона)', all(stops), str(stops))
    # мощность сквозь командную строку на заглушке
    with tempfile.TemporaryDirectory() as td:
        fi, fa, fo = (os.path.join(td, x) for x in ('items.json', 'a.json', 'power.json'))
        json.dump(dict(items=items, n0=20), open(fi, 'w', encoding='utf-8'))
        json.dump(dict(ans, spent_usd=bud.spent, calls=bud.calls, cap_usd=10.0), open(fa, 'w', encoding='utf-8'))
        with contextlib.redirect_stdout(io.StringIO()) as buf:
            code = an.main(['power', '--items', fi, '--answers', fa, '--templates', 'T2', '--k', '2', '--budget-usd', '1.0',
                            '--sims', '300', '--out', fo])
        rp = json.load(open(fo, encoding='utf-8'))
        check('мощность сквозь командную строку: совокупность 3 задачи, сочетаний C(3, 2) = 3, ожидания при N по бюджету',
              code == 0 and rp['pool']['n_items'] == 3 and rp['K'] == 2 and rp.get('expect', {}).get('n') == rp['n_max']
              and set(rp['expect'].get('P3', {})) == set(an.P3_VERDICTS) and 'ожидания при N' in buf.getvalue()
              and len(rp['pool_items']) == 3 and abs(sum(p['d3'] for p in rp['pool_items']) / 3 - rp['pool']['d3']) < 1e-12,
              buf.getvalue()[-300:])
        # power4 сквозь командную строку на заглушке (задание cvo01_power4): решение о замке знаком, ожидания, ворота П3, модель трат
        f4 = os.path.join(td, 'power4.json')
        with contextlib.redirect_stdout(io.StringIO()) as buf:
            code = an.main(['power4', '--items', fi, '--answers', fa, '--templates', 'T2', '--k', '2', '--n-test', '20', '--sims', '200',
                            '--out', f4])
        r4 = json.load(open(f4, encoding='utf-8'))
        import make_jobs_cvo as mj
        cap_keys = {'p_any_cut', 'p_any_lost', 'p_missing_over_10', 'mean_cut', 'mean_lost', 'cost_mean'}
        check('power4 сквозь командную строку: решение по П2 и П3 (берётся ли замок), выбранный вариант, ожидания П1–П3 по вердиктам, '
              'ворота названия П3, модель трат по частям регистрации (три модели цены); текст напечатан',
              code == 0 and set(r4['decision']) == {'P2', 'P3'} and all(isinstance(r4['decision'][k]['adopt'], bool) for k in ('P2', 'P3'))
              and r4['use']['P2'] in ('P2', 'P2L') and r4['use']['P3'] in ('P3', 'P3L')
              and set(r4['expect']['P1']) == set(an.P1_VERDICTS) and set(r4['expect']['P2']) == set(an.P2_VERDICTS)
              and set(r4['expect']['P3']) == set(an.P3_VERDICTS)
              and set(r4['scenarios']) == {'pilot', 'half', '+SESOI', '-SESOI', '0', '0nz', 'swap'}
              and {'better_and_gate', 'better_no_gate'} <= set(r4['p3_gate'])
              and all(cap_keys <= set(r4['cap'][m]) for m in ('boot', 'fixed', 'lognorm'))
              and r4['cap']['part_sizes'] == [b - a + 1 for a, b in mj.parts(an.REG)]
              and 'замок знаком' in buf.getvalue() and 'предел трат' in buf.getvalue(), buf.getvalue()[-400:])
        # числа PREREG из вывода power4 (power4_numbers.py): вес «у C меньше» и итог серии — пересчёт вручную по тому же выводу
        import power4_numbers as p4n
        nn = p4n.numbers(r4)
        k2 = r4['use']['P2']
        lvl = max(an.LEVEL, *(r4['scenarios'][n][k2]['у C меньше'] for n in an.NULLS))
        w_hand = np.log2(max(r4['scenarios']['-SESOI'][k2]['у C меньше'], 1 / (r4['sims'] + 1)) / lvl)
        ser = 2 * an.LEVEL + sum(max(r4['scenarios'][n][r4['use'][r]][v] for n in an.NULLS)
                                 for r, vs in (('P2', ('у C меньше', 'у C больше')), ('P3', ('голосование лучше', 'голосование хуже'))) for v in vs)
        txt = p4n.render(r4, nn)
        check('числа PREREG из power4 скриптом: шесть весов П2 и П3 по выбранному варианту; вес «у C меньше» и итог серии совпали с ручным '
              'пересчётом; десять ожиданий; текст с решением о замке и моделью трат',
              len(nn['weights']) == 6 and abs(nn['weights'][('P2', 'у C меньше')]['bits'] - w_hand) < 1e-12 and abs(nn['series'] - ser) < 1e-12
              and [e[0] for e in nn['E']] == [f'E{i}' for i in range(1, 11)] and 'Решение о замке' in txt and 'Модель предела трат' in txt,
              f"{nn['weights'].get(('P2', 'у C меньше'))} {w_hand} {nn['series']} {ser}")
        # выбор варианта вручную (отступление от lock_decision, PREREG §8 п. 16): П2 — другой вариант, П3 — как в выводе
        k2o = 'P2' if k2 == 'P2L' else 'P2L'
        nno = p4n.numbers(r4, use={'P2': k2o, 'P3': r4['use']['P3']})
        lvlo = max(an.LEVEL, *(r4['scenarios'][n][k2o]['у C больше'] for n in an.NULLS))
        w_o = np.log2(max(r4['scenarios']['+SESOI'][k2o]['у C больше'], 1 / (r4['sims'] + 1)) / lvlo)
        e4 = 0.95 * max(r4['scenarios']['pilot'][k2o]['у C меньше'], 1 / (r4['sims'] + 1))
        try:
            p4n.numbers(r4, use={'P2': k2, 'P3': 'P3' if r4['use']['P3'] == 'P3L' else 'P3L'})
            p3_refused = False
        except SystemExit:
            p3_refused = True
        with contextlib.redirect_stdout(io.StringIO()) as buf2:
            p4n.main([f4, '--use', f'{k2o},{r4["use"]["P3"]}'])
        cmp2 = p4n.compare(r4, 'P2')
        check('числа power4 при выборе варианта П2 вручную: вес «у C больше» и ожидание E4 — по другому варианту (ручной пересчёт); '
              'другой вариант П3 — отказ (ворота П3 посчитаны при выбранном замке); командная строка --use печатает вариант; сравнение '
              'вариантов П2 — доли pilot из вывода, итог серии каждого варианта = итог numbers() при нём',
              nno['use']['P2'] == k2o and abs(nno['weights'][('P2', 'у C больше')]['bits'] - w_o) < 1e-12
              and abs(dict((k, x) for k, _, x in nno['E'])['E4'] - e4) < 1e-12 and p3_refused
              and f"вариант: П2 {k2o}, П3 {r4['use']['P3']}" in buf2.getvalue()
              and all(cmp2[k]['dirs'][v]['pilot'] == r4['scenarios']['pilot'][k][v] for k in ('P2', 'P2L') for v in ('у C меньше', 'у C больше'))
              and cmp2[k2]['series'] == nn['series'] and cmp2[k2o]['series'] == nno['series']
              and 'Сравнение вариантов П2' in buf2.getvalue(),
              f"{nno['weights'][('P2', 'у C больше')]} {w_o} {p3_refused} {cmp2}")
        pool = an.pilot_pool(items, answers, 2)
        check('совокупность пилота: у каждой задачи 3 сочетания по 2 прохода; совет задачи 0 неверен; голосование 4/4', [len(p['sk']) for p in pool] == [3, 3, 3]
              and [p['C_solved'] for p in pool] == [0, 1, 1] and [p['C_vote'] for p in pool] == [1.0, 1.0, 1.0],
              str([(p['C_solved'], p['C_vote'], p['sk'].tolist()) for p in pool]))


def t_jobs_and_hashes():
    """Обвязка регистрации: опыт не грузит чужой код; хеши пишутся и сверяются (подмена, нехватка, калибровка); генератор
    заданий отвергает негодные константы; задания проходят bash -n; замок cmp пропускает строки «# попытка N» и ловит правку."""
    import ast
    import make_jobs_cvo as mj
    import prereg_hashes_cvo as ph
    own = {os.path.splitext(os.path.basename(p))[0] for p in ph.OWN if p.endswith('.py')}
    allowed = set(sys.stdlib_module_names) | {'numpy', 'anthropic', 'httpx2'} | own
    foreign = {}
    for p in ph.OWN:
        if not p.endswith('.py'):
            continue
        tree = ast.parse(open(os.path.join(ROOT, p), encoding='utf-8').read())
        mods = {a.name.split('.')[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        mods |= {n.module.split('.')[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module and not n.level}
        if mods - allowed:
            foreign[p] = sorted(mods - allowed)
    check('опыт не загружает чужой код: импорты — стандартная библиотека, numpy, anthropic, httpx2 и свои модули', not foreign, str(foreign))
    with tempfile.TemporaryDirectory() as td:
        def put(rel, text):
            os.makedirs(os.path.dirname(os.path.join(td, rel)), exist_ok=True)
            open(os.path.join(td, rel), 'w', encoding='utf-8').write(text)
        put('e/a.py', 'x = 1\n')
        put('e/jobs/j1.sh', 'echo 1\n')
        put('g/r1.sh', 'echo r\n')
        put('o/r1/out.json', '{}')
        put('o/r1/part1/run.log', 'x\n')
        e2 = repr(0.95 / 20001)                     # 4.749762511874406e-05 — так Python печатает малые числа
        row1 = "('CVO-01', 'E1', 'x', 'вероятность', 0.5, None, 'z'),"
        row2 = f"('CVO-01', 'E2', 'x', 'вероятность', {e2}, None, 'z'),"
        put('t/calib.py', f"{row1}\n{row2}\n('X-01', 'E1'),\n")
        kw = dict(own=['e/a.py'], run_jobs=['g/r1.sh'], run_dirs=['o/r1'], deps=[], jobs_dir='e/jobs')
        dst = os.path.join(td, 'h.json')
        vv = []
        with contextlib.redirect_stdout(io.StringIO()):
            w = ph.write(td, dst, calib='t/calib.py', **kw)
            vv.append(ph.verify(td, dst, calib='t/calib.py'))                                   # 0: всё как записано
            put('o/r1/out.json', '{"a": 1}')
            vv.append(ph.verify(td, dst, calib='t/calib.py'))                                   # 1: подмена вывода
            put('o/r1/out.json', '{}')
            put('o/r1/part1/run.log', 'y\n')
            vv.append(ph.verify(td, dst, calib='t/calib.py'))                                   # 1: подмена в подпапке
            put('o/r1/part1/run.log', 'x\n')
            for cal in (f"{row1.replace('0.5', '0.6')}\n{row2}\n",                             # 1: правка ожидания
                        f"{row1}\n{row2.replace(e2, '0.5')}\n",                                # 1: правка строки в e-записи
                        f"{row1.replace('None', '1')}\n{row2.replace('None, ' + chr(39) + 'z', '0, ' + chr(39) + 'исход')}\n",  # 0: исходы
                        f"{row1}\n",                                                           # 1: строка пропала
                        f"{row1}\n{row2}\n('CVO-01', 'E9', 'x', 'вероятность', 0.3, None, ''),\n",  # 1: новая строка
                        f"{row1}\n{row2}\n('X-01', 'E1'),\n"):                                # 0: как было
                put('t/calib.py', cal)
                vv.append(ph.verify(td, dst, calib='t/calib.py'))
            os.makedirs(os.path.join(td, 'o/r2'))
            w2 = ph.write(td, os.path.join(td, 'h2.json'), calib='t/calib.py', **dict(kw, run_dirs=['o/r1', 'o/r2']))
            w3 = ph.write(td, os.path.join(td, 'h3.json'), calib='t/calib.py', **dict(kw, own=['e/a.py', 'e/нет.py']))
        ref = json.load(open(dst, encoding='utf-8'))
        check('хеши: записаны 5 файлов (с подпапкой вывода) и 2 строки калибровки; сверка — 0; подмена вывода и файла подпапки — 1; '
              'правка ожидания (и в e-записи 4.7e-05) — 1; дописанные исходы — 0; пропала строка или добавлена новая — 1; возврат — 0; '
              'пустая папка вывода и нехватка файла — отказ записи',
              (w, vv, w2, w3) == (0, [0, 1, 1, 1, 1, 0, 1, 1, 0], 1, 1) and len(ref['files']) == 5 and len(ref['calib']) == 2,
              str((w, vv, w2, w3, len(ref['files']), len(ref['calib']))))
    import analyze_cvo as an
    reg = dict(an.REG, n0=12, seeds=(100000, 100149), K=7, best_head='формалист', parts=4, workers=2, est_item_usd=0.04, budget_left=7.6)
    check('константы годны: 150 задач по 4 частям 38/38/38/36, пределы частей 1,9/1,9/1,9/1,8 (сумма 7,5 ≤ 7,6), 150 × 0,04 × 1,25 ≤ 7,6, '
          'в полёте 8', mj.check_reg(reg) == [] and mj.parts(reg) == [(100000, 100037), (100038, 100075), (100076, 100113), (100114, 100149)]
          and mj.part_caps(reg) == [1.9, 1.9, 1.9, 1.8], str((mj.check_reg(reg), mj.parts(reg), mj.part_caps(reg))))
    r101 = dict(reg, seeds=(100000, 100100), est_item_usd=0.047511, budget_left=5.9995)
    check('константы при N = 101: части 26/26/26/23, пределы вверх до $0,0001 — 1,5442 × 3 и 1,3660, сумма 5,9986 ≤ 5,9995',
          mj.check_reg(r101) == [] and mj.part_caps(r101) == [1.5442, 1.5442, 1.5442, 1.366], str((mj.check_reg(r101), mj.part_caps(r101))))
    # «cap»: N оплачивается (150 × 0,04001 × 1,25 = 7,501875 = остаток), но пределы вверх до $0,0001 дают 7,5020 — больше остатка
    bads = dict(none=dict(reg, K=None), cap=dict(reg, est_item_usd=0.04001, budget_left=7.501875), n=dict(reg, seeds=(100000, 100159)),
                flight=dict(reg, workers=4))
    got = {k: mj.check_reg(r) for k, r in bads.items()}
    check('константы негодны: не задано K; сумма пределов частей больше остатка (при оплаченном N); N не оплачивается; в полёте 16',
          all(got.values()) and not any('не оплачивается' in b for b in got['cap']), str(got))
    jobs = dict(mj.all_jobs(reg))
    want = {'cvo01_test_1', 'cvo01_test_2', 'cvo01_test_3', 'cvo01_test_4', 'cvo01_test_an', 'cvo01_test_dry'}
    syn = {}
    with tempfile.TemporaryDirectory() as td:
        for n, text in jobs.items():
            f = os.path.join(td, n + '.sh')
            open(f, 'w', encoding='utf-8').write(text)
            r = subprocess.run(['bash', '-n', f], capture_output=True, text=True)
            syn[n] = r.returncode
    part1 = jobs.get('cvo01_test_1', '')
    dry = jobs.get('cvo01_test_dry', '')
    runs = [ln for ln in dry.splitlines() if 'cvo.py run ' in ln]
    check('задания: 4 части, разбор и сухой прогон; bash -n — 0; в частях ключ проверяется до установки пакетов, K 7, предел 1.9, '
          'сверка хешей обязательна; сухой прогон — 13 строк прогона (4 части, упор в предел, 4 части смешанных ответов × 2 попытки), '
          'все с --stub, без ключа, сверка хешей без остановки; упор в предел — с проверкой, смешанные — с разбором',
          set(jobs) == want and set(syn.values()) == {0} and part1.index('ANTHROPIC_API_KEY') < part1.index('pip install')
          and '--k 7 ' in part1 and '--cap-usd 1.9 ' in part1 and 'step "хеши регистрации" python3' in part1
          and len(runs) == 13 and all(' --stub ' in ln for ln in runs) and sum(mj.STUB_MIX in ln for ln in runs) == 8
          and sum(f'--limit {mj.CAP_ITEMS} ' in ln for ln in runs) == 1 and '--cap-check' in dry and 'analysis_mix.json' in dry
          and 'ANTHROPIC_API_KEY' not in dry
          and 'step "хеши регистрации"' not in dry and '--verify 2>&1 | tee -a "$OUT/steps.txt" || true' in dry,
          f'{syn}, строк прогона {len(runs)}')
    line = [ln for ln in mj.HEAD.splitlines() if ln.startswith('step "копия задания = шаблон"')][0]
    cmd = line.replace('step "копия задания = шаблон" ', '', 1).replace('{name}', 'x').replace('{{', '{').replace('}}', '}')
    with tempfile.TemporaryDirectory() as td:
        os.makedirs(os.path.join(td, 'jobs'))
        tpl = part1
        open(os.path.join(td, 'jobs', 'x.sh'), 'w', encoding='utf-8').write(tpl)
        res = {}
        for case, text in (('копия', tpl), ('попытка 2', tpl + '# попытка 2\n'), ('правка', tpl.replace('--k 7 ', '--k 8 '))):
            f = os.path.join(td, 'copy.sh')
            open(f, 'w', encoding='utf-8').write(text)
            r = subprocess.run(['bash', '-c', f'E={td}; ' + cmd, f], capture_output=True, text=True)
            res[case] = r.returncode
    check('замок cmp: точная копия — 0; копия со строкой «# попытка 2» — 0; правка строки прогона — не 0',
          res['копия'] == 0 and res['попытка 2'] == 0 and res['правка'] != 0, str(res))


def main():
    for t in (t_truth, t_identifiability, t_dsl, t_agg, t_council, t_no_truth_in_prompts, t_budget_and_raw_status, t_budget_guard,
              t_score_known, t_api_fail_redo, t_truth_controls, t_anthropic_mock, t_pilot_report, t_pilot_report_k, t_analyze,
              t_jobs_and_hashes):
        try:
            t()
        except Exception as e:                                       # noqa: BLE001
            check(f'{t.__name__}: исключение', False, f'{type(e).__name__}: {e}')
    print(f'проверок: {N_CHECKS[0]}')
    print(f'провалов: {len(FAILS)} {FAILS}')
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
