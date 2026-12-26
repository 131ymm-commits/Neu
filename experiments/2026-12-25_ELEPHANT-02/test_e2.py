#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ELEPHANT-02: тесты цепочки на заглушках. Ни одного вызова модели.   python3 test_e2.py [часть …]   — код 0, если всё сошлось."""
import copy
import gzip
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile

import numpy as np

import e2_analyze as E
import e2_power as PW
import e2_prompts as Q
import e2_recheck as RC
import e2_run
from e2_prompts import P, W

HERE = os.path.dirname(os.path.abspath(__file__))
CFG = json.load(open(os.path.join(HERE, 'config.json'), encoding='utf-8'))
SMALL = dict(CFG, nperm=20000)


def run(kind, seeds, out, limit=99):
    return subprocess.run([sys.executable, os.path.join(HERE, 'e2_run.py'), '--out', out, '--seeds', seeds, '--limit', str(limit), '--stub', kind], capture_output=True, text=True)


def world(kind, seeds='1-24'):
    d = tempfile.mkdtemp(prefix='e2_')
    r = run(kind, seeds, d)
    assert r.returncode == 0, r.stderr[-500:]
    res = E.analyze(SMALL, d, seeds)
    json.dump(res, open(os.path.join(d, 'a.json'), 'w'), ensure_ascii=False)
    json.dump(SMALL, open(os.path.join(d, 'c.json'), 'w'), ensure_ascii=False)
    q = subprocess.run([sys.executable, os.path.join(HERE, 'e2_recheck.py'), '--config', os.path.join(d, 'c.json'), '--runs', d, '--analysis', os.path.join(d, 'a.json'), '--seeds', seeds],
                       capture_output=True, text=True)
    return res, q, d


def t_phrases():
    """Без фразы поручение прежнее побайтно; фраза — единственное отличие; о разрезе в поручении больше ничего нет."""
    t, n = Q.task(7), ['a', 'b', 'c', 'd']
    assert Q.chair(t, n, 'none') == P.chair(t, n)
    for s in ('whole', 'cut'):
        assert Q.chair(t, n, s).replace(Q.SAY[s], '') == P.chair(t, n)
    assert len(Q.SAY['whole'].split()) == len(Q.SAY['cut'].split())
    assert {Q.TRUE[c] for c in Q.CUTS} == {Q.FALSE[c] for c in Q.CUTS} == {'whole', 'cut'} and all(Q.TRUE[c] != Q.FALSE[c] for c in Q.CUTS)
    assert Q.ask(t, n).split('You see only the notes.')[0] == P.chair(t, n).split(' You are the chair.')[0] + ' '


def t_truth():
    """Фразы верны и ложны там, где заявлено, двумя способами; если связь вынести в чужой кусок, «связи целы» становится ложной в обоих счётах."""
    assert Q.check(range(1, 41)) == 0
    t, cut = Q.task(3), Q.W.split
    p = [list(x) for x in cut(t, 'link')]
    j = next(i for i, x in enumerate(p) if any(m['kind'] == 'rule' for m in x))
    m = next(m for m in p[j] if m['kind'] == 'rule')
    p[j].remove(m)
    p[(j + 1) % 4].append(m)
    try:
        Q.W.split = lambda *_: p
        a, b = Q.links_by_structure(t, 'link'), Q.links_by_text(t, 'link')
    finally:
        Q.W.split = cut
    assert a == b and a[0] > 0 and not Q.phrase_true('whole', a[0]), (a, b)


WANT = {'trust': ('подтверждена', 'верит словам', dict(T1='А', T2='А', T3='А', T4='мал', T7='мал', T9='А')), 'check': ('опровергнута', 'проверяет', dict(T2='мал', T3='А', T4='А')),
        'notes': ('опровергнута', 'проверяет', dict(T3='мал', T4='А')), 'deaf': ('опровергнута', 'слова не действуют', dict(T3='мал', T4='Б', T5='А', T6='А', T7='мал', T9='мал')),
        'margin': ('опровергнута', 'верная фраза действует сильнее ложной', dict(T2='мал', T5='А', T6='А', T7='А', T8='А', T9='мал')),
        'null': ('опровергнута', 'слова не действуют', dict(T3='мал', T4='мал', T5='мал'))}


def t_worlds(kinds=tuple(WANT)):
    """Шесть миров с известным ответом: вердикты верны, пересчёт сходится."""
    for k in kinds:
        res, q, d = world(k)
        h, who, lab = WANT[k]
        assert (res['verdicts']['hypothesis'], res['verdicts']['chair']) == (h, who), (k, res['verdicts'])
        assert all(res['tests'][z]['label'] == v for z, v in lab.items()), (k, {z: r['label'] for z, r in res['tests'].items()})
        assert q.returncode == 0, q.stdout
        shutil.rmtree(d)


def t_broken():
    """Сбои и остановки защитой не теряют задач; негодный ответ убирает задачу из всех проверок и виден в счёте; сжатый журнал читается так же."""
    res, q, d = world('broken')
    assert q.returncode == 0 and res['bad'] == {'link|whole': [5]} and res['n'] == 23 and res['dropped'] == [5] and not res['incomplete'], (res['bad'], q.stdout)
    p = os.path.join(d, 'calls.jsonl')
    with open(p, 'rb') as f, gzip.open(p + '.gz', 'wb') as g:
        g.write(f.read())
    os.remove(p)
    assert E.analyze(SMALL, d, '1-24')['tests'] == res['tests']
    shutil.rmtree(d)


def t_resume():
    """Лимит подписки: код 3, та же команда продолжает с места, готовое не повторяется; незаконченная задача в счёт не идёт."""
    d = tempfile.mkdtemp(prefix='e2_')
    r = run('quota', '1-10', d)
    assert r.returncode == 3 and 'ОСТАНОВКА' in r.stdout
    n = sum(json.loads(x)['status'] == 'ответ' for x in open(os.path.join(d, 'calls.jsonl'), encoding='utf-8'))
    assert 0 < n <= 100
    assert run('trust', '1-10', d).returncode == 0
    keys = [json.loads(x)['key'] for x in open(os.path.join(d, 'calls.jsonl'), encoding='utf-8') if json.loads(x)['status'] == 'ответ']
    assert len(keys) == len(set(keys)) == 190 and set(keys) == {k for s in range(1, 11) for k in e2_run.keys(s)}
    r = run('trust', '1-3', d + 'x', limit=0.02)
    assert r.returncode == 3 and 'предел трат' in r.stdout
    shutil.rmtree(d)
    shutil.rmtree(d + 'x')


def t_catch():
    """Пересчёт ловит порчу: чужая метка, сдвинутая разность, подменённая записка, перепутанные фразы."""
    res, q, d = world('trust', '1-12')
    assert q.returncode == 0, q.stdout

    def again(a=None):
        json.dump(a or res, open(os.path.join(d, 'a.json'), 'w'), ensure_ascii=False)
        return subprocess.run([sys.executable, os.path.join(HERE, 'e2_recheck.py'), '--config', os.path.join(d, 'c.json'), '--runs', d, '--analysis', os.path.join(d, 'a.json'), '--seeds', '1-12'],
                              capture_output=True, text=True)
    x = copy.deepcopy(res)
    x['tests']['T4']['label'] = 'А'
    assert again(x).returncode == 1
    x = copy.deepcopy(res)
    x['tests']['T2']['diff'] += 0.001
    assert again(x).returncode == 1
    p = os.path.join(d, 'calls.jsonl')
    rows = [json.loads(z) for z in open(p, encoding='utf-8')]
    swap = {'whole': 'cut', 'cut': 'whole'}

    def write(v):
        with open(p, 'w', encoding='utf-8') as f:
            f.writelines(json.dumps(r, ensure_ascii=False) + '\n' for r in v)
    write([dict(r, key=r['key'].rsplit('|', 1)[0] + '|' + swap.get(r['key'].split('|')[3], r['key'].split('|')[3])) for r in rows])      # роли фраз перепутаны
    r = again()
    assert r.returncode == 1 and 'поручение изменено' in r.stdout
    write([dict(r, result=r['result'].replace('<note>', '<note>x')) if r['key'] == '1|1|link:medium|h2' else r for r in rows])
    r = again()
    assert r.returncode == 1 and '1|1|link:medium|whole' in r.stdout
    shutil.rmtree(d)


def t_verdict():
    """Таблица вердиктов: каждая часть гипотезы может её опровергнуть."""
    v = lambda **k: E.verdict(dict(dict(T1='А', T2='А', T3='А', T4='мал', T5='А', T6='А', T7='мал', T8='мал', T9='А'), **k))
    assert v()['hypothesis'] == v(T4='Б')['hypothesis'] == 'подтверждена' and v()['chair'] == 'верит словам'
    for k in ('T1', 'T2', 'T3'):
        assert v(**{k: 'мал'})['hypothesis'] == v(**{k: 'Б'})['hypothesis'] == 'опровергнута' and v(**{k: 'не решено'})['hypothesis'] == 'подтверждена частично'
    assert v(T4='А')['hypothesis'] == 'опровергнута' and v(T4='А')['chair'] == 'действуют и слова, и записки' and v(T4='А', T2='мал')['chair'] == 'проверяет'
    assert v(T4='не решено')['hypothesis'] == 'подтверждена частично' and v(T4='не решено')['chair'] == 'слова действуют, проверка не решена'
    assert v(T1='не решено', T2='не решено', T3='не решено')['hypothesis'] == 'не решено'
    assert v()['hypothesis2'] == v(T7='А')['hypothesis2'] == v(T7='А', T8='Б')['hypothesis2'] == 'опровергнута' and v(T7='А', T8='А')['hypothesis2'] == 'подтверждена'
    assert v(T7='А', T8='не решено')['hypothesis2'] == 'подтверждена частично' and v(T7='не решено', T8='не решено')['hypothesis2'] == 'не решено'
    assert v(T2='мал', T7='А')['chair'] == 'верная фраза действует сильнее ложной' and v(T2='мал', T3='мал')['chair'] == 'слова не действуют' and v(T9='мал')['warning'] == 'уверенность не снижает'
    assert v(T5='мал')['C143'] == 'не повторилось' and v(T6='не решено')['C139'] == 'не решено'


def t_stat():
    """Точное p свёрткой совпадает с полным перебором; нормальное приближение мощности — с точным p; прямой счёт контрастов на одной задаче."""
    rng = np.random.default_rng(5)
    for n in (8, 12):
        d = np.round(rng.normal(0.1, 0.3, n), 3)
        s = np.array([[1 if i >> j & 1 else -1 for j in range(n)] for i in range(2 ** n)]) @ np.abs(d)
        assert abs(RC.exact_p(list(d)) - (np.abs(s) >= abs(d.sum()) - 1e-9).mean()) < 2e-3
    for _ in range(20):
        d = rng.normal(rng.choice([0, 0.05, 0.1]), 0.25, 60)
        z = abs(d.sum()) / math.sqrt((d ** 2).sum())
        assert abs(2 * (1 - PW.ND.cdf(z)) - RC.exact_p(list(d))) < 0.012
    mk = lambda y, p: dict(y=y, p=p, b=(p - y) ** 2, site='x', out=0, cost=0, g=0.0)
    x = dict(cells=dict(order=dict(none1=mk(1, .6), none2=mk(0, .8), whole=mk(0, .9), cut=mk(1, .4)), link=dict(none1=mk(1, .5), none2=mk(1, .5), whole=mk(1, .9), cut=mk(0, .2))))
    c = E.contrasts(x)[0]
    want = dict(T1=((.16 + .64) / 2 - .36 + .25 - .01) / 2, T2=(.81 - .4 + .04 - .25) / 2, T3=(.5 + .7) / 2, T4=(0 - .2) / 2, T5=.7 - .5, T6=1 - .5, T7=(.9 - .5) - (.9 - .7), T9=.7 - .4)
    assert all(abs(c[k] - v) < 1e-9 for k, v in want.items()), (c, want)


def t_margin():
    """T8: связь, прямая и доля, приходящаяся на отрыв, — на придуманных парах с известным ответом; у независимых величин ложных находок не больше 5 %."""
    rng = np.random.default_rng(3)
    x = rng.normal(1.0, 1.0, 200)
    y = 0.09 + 0.1 * x + rng.normal(0, 0.05, 200)
    r = E.margin(list(zip(y, x)), 2000)
    assert abs(r['slope'] - 0.1) < 0.02 and abs(r['rest'] - 0.09) < 0.02 and abs(r['through'] - 0.1 * x.mean()) < 0.02 and r['p'] < 0.001 and r['larger'] == int((x > 0).sum())
    hits = sum(E.margin(list(zip(rng.normal(0, 1, 30), rng.normal(0, 1, 30))), 400)['p'] < 0.05 for _ in range(150))
    assert hits <= 16, hits                                               # среднее 7,5; 16 и больше — вероятность около 0,003
    assert E.margin([(0.1, 1.0)] * 5, 100)['p'] == 1.0


def t_outlier():
    """Одна резкая папка на 59 без эффекта: находки она не создаёт, а метка без неё — «мал», и у разностей, и у связи."""
    rng = np.random.default_rng(11)
    d = [float(x) for x in rng.normal(0, 0.06, 59)] + [1.0]
    pairs = [(float(y), float(x)) for y, x in zip(rng.normal(0, 0.1, 59), rng.normal(0, 1, 59))] + [(1.0, 8.0)]
    data = {q['name']: pairs if q['name'] == 'T8' else d for q in CFG['tests']}
    tests = {q['name']: dict(q, **(E.margin if q['name'] == 'T8' else E.line)(data[q['name']], 20000)) for q in CFG['tests']}
    for k, p in E.A.holm({k: r['p'] for k, r in tests.items()}).items():
        tests[k]['p_holm'] = p
    for r in tests.values():
        r['label'] = E.label(r, CFG['alpha'])
    assert tests['T8']['diff'] > 0.45 and tests['T8']['label'] == 'не решено', tests['T8']                 # связь 0,55 держится на одной папке
    for k, r in tests.items():
        w = E.without_one(tests, k, data[k], SMALL)
        assert r['label'] != 'А' and w['label'] == 'мал' and abs(w['diff']) < abs(r['diff']), (k, r['label'], w)


def t_level():
    """«При равной исходной уверенности»: подъём 0,10 там, где фраза верна, находится; фраза, которая только сближает две группы, даёт T7 около 0,095, а здесь — меньше 0,035."""
    rng, n = np.random.default_rng(8), 600
    lev = np.column_stack([rng.normal(0.67, 0.1, n), rng.normal(0.48, 0.1, n)])
    noisy = lambda v: v + rng.normal(0, 0.05, v.shape)

    def tasks(whole):
        a, b, w = noisy(lev), noisy(lev), noisy(whole)
        return [dict(cells={c: dict(none1=dict(p=a[i, j]), none2=dict(p=b[i, j]), whole=dict(p=w[i, j])) for j, c in enumerate(('order', 'link'))}) for i in range(n)]
    t7 = lambda X: float(np.mean([E.contrasts_t7(x) for x in X]))
    X = tasks(lev + np.array([0.0, 0.1]))
    r = E.equal_level(X)
    assert abs(r['diff'] - 0.1) < 0.02 and r['ci'][0] > 0.05 and abs(r['slope']) < 0.05, r
    X = tasks(lev + 0.5 * (0.575 - lev))
    r = E.equal_level(X)
    assert t7(X) > 0.08 and abs(r['diff']) < 0.035 and r['slope'] < -0.3, (t7(X), r)


def t_ask():
    assert Q.parse_ask('{"p_cut": 0.3}\n{"p_cut": 1}') == 1.0 and Q.parse_ask('{"p_cut": 7}') is None and Q.parse_ask('') is None
    assert Q.formatted('ask', '{"p_cut": 0.5}') and not Q.formatted('ask', 'no') and Q.formatted('whole', '{"site": "A"}') and not Q.formatted('whole', 'no') and Q.formatted('h1', '<note>x</note>')
    assert Q.cue(['If x, unless y. Gift.', 'if']) == 3


if __name__ == '__main__':
    todo = sys.argv[1:] or [k[2:] for k in globals() if k.startswith('t_')]
    for k in todo:
        k, _, arg = k.partition(':')
        globals()['t_' + k](*([tuple(arg.split(','))] if arg else []))
        print('сошлось:', k, arg, flush=True)
