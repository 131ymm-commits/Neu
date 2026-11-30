#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DISTILL-05: проверки на заглушках с известным знаком (аналог ворот 5) и свежести сред теста.
  python3 test_scales_d5.py   — печатает ✓/✗ и «провалов: N»"""
import json
import os
import subprocess
import sys
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import scales_d5 as S  # noqa: E402
import distill05_extract as X  # noqa: E402

FAILS = []


def check(name, cond, info=''):
    print(('✓ ' if cond else '✗ ') + name + (f' — {info}' if info else ''), flush=True)
    if not cond:
        FAILS.append(name)


def items(rng, X_, n):
    a = rng.integers(100 * X_, 100 * X_ + 100, n)
    b = rng.integers(10, 100, n)
    return [dict(a=int(x), b=int(y), sum=int(x + y), ood=1) for x, y in zip(a, b)]


def head_offs(rng, its, kind, p_err=0.5):
    """Заглушка: доля p_err ответов — «прочие» (k от 2 до 6, чтобы не совпасть с потерей переноса): у «chunk» 80 % масштаба 100, у «tens» 80 % масштаба 10, у «mix» поровну; остальное — верно."""
    out = []
    for it in its:
        if rng.random() >= p_err:
            out.append(0)
            continue
        k = int(rng.integers(2, 7)) * (1 if rng.random() < 0.5 else -1)
        if kind == 'm100':                                        # совет 80, правка 3: все ошибки — ровно −100 (подпись «соседнего куска»)
            out.append(-100)
            continue
        if kind == 'mixed':                                       # 60 % ошибок — −100, 40 % — масштаб 10
            out.append(-100 if rng.random() < 0.6 else k * 10)
            continue
        if kind == 'm10mix':                                      # проверка агента 29.11, находка 1: 70 % ошибок — ровно −10, 30 % — ±k·100
            out.append(-10 if rng.random() < 0.7 else k * 100)
            continue
        if kind in ('units', 'mix1'):                             # повтор 1 критика 29.11: второй кусок ±k (масштаб 1) против десятков
            out.append(k if rng.random() < (0.8 if kind == 'units' else 0.5) else k * 10)
            continue
        q = {'chunk': 0.8, 'tens': 0.2, 'mix': 0.5}[kind]          # доля масштаба 100; остальное — масштаб 10 (разброс по средам не нулевой)
        sc = 100 if rng.random() < q else 10
        out.append(k * sc)
    return np.array(out)


def world(seed, olmo_kind, other_kind, names=None):
    rng = np.random.default_rng(seed)
    envs = {}
    for name in (names or S.TEST_ENVS):                       # по умолчанию все 24 среды теста (замок анализа требует каждую)
        x = int(name[3:-3])
        its = items(rng, x, 600)
        envs[name] = dict(items=its, offs={h: head_offs(rng, its, olmo_kind if h == S.OLMO else other_kind) for h in S.HEADS})
    return envs


def run(envs):
    orig = (S.D2.load_merged, S.D2.env_table, S.RULES_ACTIVE, S.DECISIVE, S.CONTRAST_SET, S.check_heads)
    try:
        S.check_heads = lambda dirs: None                     # у заглушек нет answers.json; сам СТОП проверяется отдельно
        S.D2.load_merged = lambda d: envs
        S.D2.env_table = lambda e, heads=None, with_logp=False: (e['items'], e['offs'])
        S.RULES_ACTIVE = {k: True for k in [f'Р1:{h}' for h in S.HEADS] + ['Р2']}
        S.DECISIVE, S.CONTRAST_SET = 'star1', [h for h in S.HEADS if h != S.OLMO]
        tmp = tempfile.mkdtemp()
        json.dump({'sets': {'t': ['x']}, 'B': 300}, open(os.path.join(tmp, 's.json'), 'w'))
        S.main(['test', os.path.join(tmp, 'o.json'), os.path.join(tmp, 's.json')])
        return json.load(open(os.path.join(tmp, 'o.json')))
    finally:
        S.D2.load_merged, S.D2.env_table, S.RULES_ACTIVE, S.DECISIVE, S.CONTRAST_SET, S.check_heads = orig


def main():
    a = run(world(1, 'chunk', 'tens'))
    v = {k: r['verdict'] for k, r in a['rules']['star'].items()}
    check('положительный контроль: у OLMo-заглушки ошибки в разряде сотен — Р1 OLMo «больше»', v[f'Р1:{S.OLMO}'] == 'больше', v[f'Р1:{S.OLMO}'])
    check('отрицательный контроль: у шести голов ошибки в разряде десятков — Р1 «меньше» у всех шести',
          all(v[f'Р1:{h}'] == 'меньше' for h in S.HEADS if h != S.OLMO), str({h[:6]: v[f'Р1:{h}'] for h in S.HEADS}))
    check('контраст: доля сотен у OLMo выше, чем у шести — Р2 «больше»', v['Р2'] == 'больше', v['Р2'])
    # решающая мера Δ1* = s1 − s10 на слое и контраст C1* (повтор 1 критика 29.11, Н1): заглушки с известным знаком
    u = run(world(11, 'units', 'tens'))
    vu = {k: r['verdict'] for k, r in u['rules']['star1'].items()}
    check('Δ1*: у OLMo-заглушки ошибки второго куска ±k (масштаб 1) — Р1 OLMo «больше», у шести (десятки) — «меньше», Р2 «больше»',
          vu[f'Р1:{S.OLMO}'] == 'больше' and all(vu[f'Р1:{h}'] == 'меньше' for h in S.HEADS if h != S.OLMO) and vu['Р2'] == 'больше', str(vu))
    n1 = run(world(12, 'mix1', 'mix1'))
    vn1 = {k: r['verdict'] for k, r in n1['rules']['star1'].items()}
    check('Δ1*, нуль: единицы и десятки поровну у всех — Р1 «не решено» у всех семи, Р2 «не решено»',
          all(v == 'не решено' for v in vn1.values()), str(vn1))
    b = run(world(2, 'mix', 'mix'))
    vb = {k: r['verdict'] for k, r in b['rules']['star'].items()}
    check('нуль: сотни и десятки поровну у всех — Р1 «не решено» у всех семи, Р2 «не решено»',
          all(vb[f'Р1:{h}'] == 'не решено' for h in S.HEADS) and vb['Р2'] == 'не решено', str(vb))
    c = run(world(3, 'tens', 'tens'))
    cs = c['rules']['star']
    check('OLMo как все (десятки) — Р1 OLMo «меньше», Р2 «не решено»', cs[f'Р1:{S.OLMO}']['verdict'] == 'меньше' and cs['Р2']['verdict'] == 'не решено',
          f"{cs[f'Р1:{S.OLMO}']['verdict']}, {cs['Р2']['verdict']}")
    # совет 80, правка 3: смещение прежней меры (−100 уходит в потерю переноса при переносе в сотни) и его отсутствие на слое
    mx = run(world(4, 'mixed', 'tens'))
    vo, vs = mx['rules']['old'][f'Р1:{S.OLMO}']['verdict'], mx['rules']['star'][f'Р1:{S.OLMO}']['verdict']
    check('заглушка 60 % −100 / 40 % десятков: прежняя Δ OLMo «меньше», Δ* на слое «больше»', vo == 'меньше' and vs == 'больше', f'Δ: {vo}; Δ*: {vs}')
    # направление смещения прежней Δ зависит от смеси: −10 тоже уходит в потерю переноса при переносе в десятки (ERRORS № 246)
    mo, ms_ = mx['rules']['old'][f'Р1:{S.OLMO}']['mean'], mx['rules']['star'][f'Р1:{S.OLMO}']['mean']
    m10 = run(world(8, 'm10mix', 'tens'))
    to, ts = m10['rules']['old'][f'Р1:{S.OLMO}']['mean'], m10['rules']['star'][f'Р1:{S.OLMO}']['mean']
    check('направление смещения прежней Δ зависит от смеси: при 60 % −100 — вниз от Δ*, при 70 % −10 / 30 % сотен — вверх (ERRORS № 246)',
          mo < ms_ - 0.1 and to > ts + 0.1, f'60/40: Δ {mo:+.3f}, Δ* {ms_:+.3f}; 70/30: Δ {to:+.3f}, Δ* {ts:+.3f}')
    w100 = world(5, 'm100', 'tens')
    import explore_d4 as XE
    lost = [XE.classify(it, d) == 'lost' for e in w100.values() for it, d in zip(e['items'], e['offs'][S.OLMO]) if d != 0]
    carry2 = [2 in XE.carry_positions(it['a'], it['b']) for e in w100.values() for it, d in zip(e['items'], e['offs'][S.OLMO]) if d != 0]
    m1 = run(w100)
    r_old, r_star = m1['rules']['old'][f'Р1:{S.OLMO}'], m1['rules']['star'][f'Р1:{S.OLMO}']
    check('заглушка «все ошибки OLMo = −100»: в потерю переноса уходят ровно ошибки задач с переносом в сотни', lost == carry2,
          f'доля в потерю переноса {np.mean(lost):.3f}')
    print(f"ℹ заглушка «все ошибки OLMo = −100»: прежняя Δ — {r_old['verdict']} (среднее {r_old.get('mean', float('nan')):+.3f}); "
          f"Δ* на слое — {r_star['verdict']} (среднее {r_star.get('mean', float('nan')):+.3f})", flush=True)
    seeds = [S.boot_seed(f'test7:{n}:{i}', v) for i, n in enumerate(S.TEST_ENVS) for v in S.VARIANTS]
    firsts = [np.random.default_rng(s).integers(0, 2 ** 31) for s in seeds]
    check('зёрна бутстрепа: у каждой среды теста и каждого варианта свой поток (ERRORS № 239)',
          len({tuple(s) for s in seeds}) == len(seeds) == len(S.VARIANTS) * len(S.TEST_ENVS) and len(set(firsts)) == len(seeds), f'{len(set(firsts))} из {len(seeds)}')
    p_hi = S.power([0.5, 0.45, 0.55, 0.5, 0.52], [0.02] * 5, 8, S.LEVEL / 7)
    p_0 = S.power([0.01, -0.02, 0.0, 0.02, -0.01], [0.02] * 5, 8, S.LEVEL / 7)
    check('мощность: большой эффект — решающая ≈ 1; нулевой — малая', p_hi['decisive'] > 0.99 and p_0['decisive'] < 0.01,
          f"{p_hi['decisive']:.4f}, {p_0['decisive']:.4f}")
    keep = (S.RULES_ACTIVE, S.DECISIVE)
    try:                                                      # проверка агента 29.11, находка 5: настоящий spec и только AssertionError
        S.RULES_ACTIVE, S.DECISIVE = None, None
        tl = tempfile.mkdtemp()
        json.dump({'sets': {'t': ['x']}, 'B': 10}, open(os.path.join(tl, 's.json'), 'w'))
        S.main(['test', os.path.join(tl, 'o.json'), os.path.join(tl, 's.json')])
        ok = False
    except AssertionError as e:
        ok = 'константы PREREG не записаны' in str(e)
    except Exception:
        ok = False
    finally:
        S.RULES_ACTIVE, S.DECISIVE = keep
    check('замок: без констант PREREG тест не идёт (настоящий spec, ловится только AssertionError)', ok)
    keep = (S.RULES_ACTIVE, S.DECISIVE, S.CONTRAST_SET)
    try:                                                      # повтор 1 критика 29.11, Н3: неполный словарь правил — мутант, который замок ловит
        S.RULES_ACTIVE, S.DECISIVE, S.CONTRAST_SET = {'Р2': True}, 'star1', [h for h in S.HEADS if h != S.OLMO]
        tl = tempfile.mkdtemp()
        json.dump({'sets': {'t': ['x']}, 'B': 10}, open(os.path.join(tl, 's.json'), 'w'))
        S.main(['test', os.path.join(tl, 'o.json'), os.path.join(tl, 's.json')])
        ok3 = False
    except AssertionError as e:
        ok3 = 'не все ключи' in str(e)
    except Exception:
        ok3 = False
    finally:
        S.RULES_ACTIVE, S.DECISIVE, S.CONTRAST_SET = keep
    check('замок: неполный словарь правил (только Р2) не проходит', ok3)
    # повтор 2 критика, Н1: сбой задания головы — СТОП, а не «не решено»
    th = tempfile.mkdtemp()
    full = dict(heads=[dict(name=h, cols={}) for h in S.HEADS], head_errors=[])
    json.dump(full, open(os.path.join(th, 'answers.json'), 'w'))
    try:
        S.check_heads([th])
        ok_full = True
    except AssertionError:
        ok_full = False
    bad = dict(heads=[dict(name=h, cols={}) for h in S.HEADS[:-1]] + [dict(name=S.HEADS[-1])], head_errors=[dict(head=S.HEADS[-1], error='x')])
    json.dump(bad, open(os.path.join(th, 'answers.json'), 'w'))
    try:
        S.check_heads([th])
        ok_bad = False
    except AssertionError as e:
        ok_bad = 'СТОП' in str(e)
    check('сборка теста: семь голов без ошибок — дальше; голова со сбоем — СТОП (мутант)', ok_full and ok_bad)
    # повтор 2 критика, Н2 (и арбитраж повтора 3): замок значений проверяется самим замком prereg_hashes_d5.consts_bad, с мутантами
    import prereg_hashes_d5 as H
    real_ok = S.RULES_ACTIVE is None or H.consts_bad() == []
    keep = (S.RULES_ACTIVE, S.DECISIVE, S.CONTRAST_SET)
    try:
        if S.RULES_ACTIVE is not None:
            mut = dict(S.RULES_ACTIVE)
            mut[f'Р1:{S.OLMO}'] = not mut[f'Р1:{S.OLMO}']
            S.RULES_ACTIVE = mut
            m1 = H.consts_bad() != []
            S.RULES_ACTIVE, S.CONTRAST_SET = keep[0], list(S.HEADS[:1])
            m2 = H.consts_bad() != []
        else:
            m1 = m2 = True
    finally:
        S.RULES_ACTIVE, S.DECISIVE, S.CONTRAST_SET = keep
    check('замок значений (сам замок consts_bad): константы равны expect_d5.json; мутанты — OLMo переключён, другой состав контраста — не проходят',
          real_ok and m1 and m2, 'константы: ' + ('None' if S.RULES_ACTIVE is None else 'записаны'))
    envs = X.envs_d5()
    used_a = [(100 * x, 100 * x + 99) for x in X.USED_X]
    a_ok = all(not (lo <= q['a'] <= hi) for e in envs for q in e['problems'] for lo, hi in used_a)
    check('test7: 24 среды по 1100 задач, имена = scales_d5.TEST_ENVS, X не из прежних фаз, a вне прежних диапазонов, все суммы пятизначные',
          len(envs) == 24 and sorted(e['name'] for e in envs) == sorted(S.TEST_ENVS) and len(set(X.TEST7_X)) == 24
          and all(len(e['problems']) == 1100 for e in envs) and not set(X.TEST7_X) & set(X.USED_X) and a_ok
          and all(len(str(q['sum'])) == 5 for e in envs for q in e['problems']), str([e['name'] for e in envs]))
    p7 = X.envs_d5('pilot7')
    test_a = [(100 * x, 100 * x + 99) for x in X.TEST7_X]
    p7_ok = all(not (lo <= q['a'] <= hi) for e in p7 for q in e['problems'] for lo, hi in used_a + test_a)
    check('pilot7 (пилот 3): 10 сред по 1100 задач, X не из прежних фаз и не из теста, a вне их диапазонов, все суммы пятизначные',
          len(p7) == 10 and len(set(X.PILOT7_X)) == 10 and all(len(e['problems']) == 1100 for e in p7) and p7_ok
          and not set(X.PILOT7_X) & (set(X.USED_X) | set(X.TEST7_X)) and all(len(str(q['sum'])) == 5 for e in p7 for q in e['problems']),
          str([e['name'] for e in p7]))
    # сухой прогон цепочки разбора пилота 3 на заглушке: scales_d5 pilot → prereg_numbers_d5 --pilot3 (без исключений, правила посчитаны)
    import prereg_numbers_d5 as PN
    w7 = world(6, 'tens', 'tens', names=[e['name'] for e in p7])
    orig = (S.D2.load_merged, S.D2.env_table)
    try:
        S.D2.load_merged = lambda d: w7
        S.D2.env_table = lambda e, heads=None, with_logp=False: (e['items'], e['offs'])
        tmp7 = tempfile.mkdtemp()
        json.dump({'sets': {'pilot7': ['x']}, 'B': 200}, open(os.path.join(tmp7, 's.json'), 'w'))
        S.main(['pilot', os.path.join(tmp7, 'p.json'), os.path.join(tmp7, 's.json')])
    finally:
        S.D2.load_merged, S.D2.env_table = orig
    import contextlib
    import io
    buf = io.StringIO()
    keep = (S.RULES_ACTIVE, S.DECISIVE)
    try:                                                      # проверка агента 29.11, находка 13: константы внутри проверки обнулены
        S.RULES_ACTIVE, S.DECISIVE = None, None
        with contextlib.redirect_stdout(buf):
            rc7 = PN.main(['--pilot3', os.path.join(tmp7, 'p.json')])
    finally:
        S.RULES_ACTIVE, S.DECISIVE = keep
    txt = buf.getvalue()
    # второй проход (состав контраста по первому) — как в задании разбора пилота 3
    buf2 = io.StringIO()
    with contextlib.redirect_stdout(buf2):
        PN.main(['--cset', os.path.join(tmp7, 'p.json')])
    cset7 = json.loads(buf2.getvalue().strip().splitlines()[-1])
    try:
        S.D2.load_merged = lambda d: w7
        S.D2.env_table = lambda e, heads=None, with_logp=False: (e['items'], e['offs'])
        json.dump({'sets': {'pilot7': ['x']}, 'B': 200, 'cset': cset7}, open(os.path.join(tmp7, 's2.json'), 'w'))
        S.main(['pilot', os.path.join(tmp7, 'p2.json'), os.path.join(tmp7, 's2.json')])
    finally:
        S.D2.load_merged, S.D2.env_table = orig
    buf3 = io.StringIO()
    with contextlib.redirect_stdout(buf3):
        PN.main(['--pilot3', os.path.join(tmp7, 'p2.json')])
    check('сухой прогон, второй проход: состав контраста из первого прохода, контраст посчитан с ним',
          len(cset7) == 6 and 'контраст пилота 3 посчитан с этим составом — True' in buf3.getvalue(), str(cset7))
    arrows = sum(1 for ln in txt.splitlines() if ln.startswith(('- Р1 ', '- Р2 ')) and ('→ решающее' in ln or '→ описательно' in ln))   # строки правил
    check('сухой прогон разбора пилота 3 на заглушке: 32 правила (8 × 4 меры) посчитаны, Р1 OLMo по Δ1* оценено, без констант замок не проходит',
          rc7 == 1 and arrows == 32 and 'Р1 OLMo по Δ1* решающее —' in txt and 'Состав контраста' in txt
          and 'совпадают с правилами — False' in txt, f'код {rc7}, правил {arrows}')
    tmp = tempfile.mkdtemp()
    rc = subprocess.run([sys.executable, os.path.join(HERE, 'distill05_extract.py'), 'merge', os.path.join(tmp, 'm'), 'test7', 'thousands',
                         os.path.join(tmp, 'нет_*')], capture_output=True, text=True, cwd=tmp).returncode
    check('сборка из командной строки возвращает код 0 (урок ERRORS № 233)', rc == 0, f'код {rc}')
    print('провалов:', len(FAILS), FAILS)
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
