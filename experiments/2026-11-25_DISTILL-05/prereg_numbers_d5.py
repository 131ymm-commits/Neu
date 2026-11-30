#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DISTILL-05: числа PREREG — только из json пилотов (ERRORS № 200, 226); счёт — в задании разбора пилота 3 на раннере (слова автора
29.11.2026: «Запускайся на сторонних мощностях. Гитхаб, Кагл, Колаб.»).

Решающая мера — 'star1': Δ1* = s1 − s10 на слое без переноса. На слое первый кусок суммы у OLMo — копия первого куска a, поэтому механизм
проверяется по второму куску: предсказание ±k, масштаб 1 (HYPOTHESIS.md, строки 19–20; повтор 1 критика 29.11, Н1). Контраст Р2 —
C1* = s1(OLMo) − среднее s1 голов CONTRAST_SET (головы с цифрами по одной, определённые во всех 10 средах пилота 3).
Правило «Пилот и мощность» (слова автора 29.11.2026: «правило принять.»): мощность — от наименьшего интересного эффекта (SESOI) и разброса
пилота 3 (10 свежих сред pilot7, в тест не входят). Пилот 2 (уже виденные пятизначные суммы) — архив для сверки.
- Правило активности — PREREG-DISTILL-02 §5 п. 1 (урок ERRORS № 231): решающая мощность при SESOI не меньше 0,2 и при τ пилота 3, и при τ
  из верхней границы (χ² 97,5 %); мера определена во всех 10 средах пилота 3. m — ожидаемое число сред теста, где мера определена
  (по числу «прочих» в средах пилота 3: при сверхрассеянии — отрицательное биномиальное, иначе Пуассон; повторы 1–2), не больше 24.
- Ожидания — 0,95 × P(ожидаемая сторона) при оценке пилота 3 (μ, τ); при τ из верхней границы — рядом.
- Вес — log₂(мощность ожидаемой стороны при SESOI / уровень), меньший из двух τ. Утверждение создаётся по решающему вердикту — это то же
  событие, что в мощности (проверка 29.11, Н2); величина эффекта — в тексте утверждения.
- Замок — сверка scales_d5.DECISIVE, RULES_ACTIVE (все ключи) и CONTRAST_SET.
  python3 prereg_numbers_d5.py --cset PILOT.json                     — состав контраста по первому проходу разбора (печатает json)
  python3 prereg_numbers_d5.py --pilot3 PILOT.json [--write [ПУТЬ]]  — на раннере: --write "$OUT/expect_d5.json"
  python3 prereg_numbers_d5.py                                       — до пилота 3: доли слоя по входам test7 и архив (пилот 2)"""
import json
import math
import os
import sys

import numpy as np
from scipy.stats import chi2, nbinom, norm, poisson, t as student_t

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import scales_d5 as S  # noqa: E402

P2 = os.path.join(ROOT, 'gha_out/distill05_pilot2/pilot.json')        # архив: пилот 2 (совет 80), уже виденные данные
SESOI = {'Р1': 0.20, 'Р2': 0.10}       # наименьший интересный эффект (PREREG §6): Δ1* = s1 − s10 и C1* = s1(OLMo) − ср. s1 голов контраста
POWER_MIN = 0.2
N_PILOT_MIN = 10          # правило автора «не меньше чем на 10»: мера определена во всех 10 средах пилота 3, иначе — описательно
VARS = ('star1', 'star', 'old1', 'old')
ZERO_BITS = ('old1', 'old')   # по всем пятизначным суммам направление смещения не определено (ERRORS № 246): 0 бит на обе стороны
SHORT = {'Falcon3-1B-Instruct': 'Falcon 1B', 'OLMo-2-0425-1B-Instruct': 'OLMo 1B', 'Qwen2.5-0.5B-Instruct': 'Qwen 0,5B',
         'Qwen2.5-1.5B-Instruct': 'Qwen 1,5B', 'SmolLM2-1.7B-Instruct': 'SmolLM 1,7B', 'SmolLM2-360M-Instruct': 'SmolLM 360M',
         'TinyLlama-1.1B-Chat-v1.0': 'TinyLlama 1,1B'}
KEYS = [f'Р1:{h}' for h in S.HEADS] + ['Р2']


def code_hashes():
    """Хеши кода разбора (повтор 2 критика, Н3): scales_d5 — без значений констант (S.code_hashes), и этот файл."""
    import hashlib
    return dict(S.code_hashes(), **{os.path.basename(__file__): hashlib.sha256(open(os.path.abspath(__file__), 'rb').read()).hexdigest()})


def r(x, n=4, sign=False):
    s = f'{x:+.{n}f}' if sign else f'{x:.{n}f}'
    return s.replace('-', '−').replace('.', ',')


def name(key):
    return 'Р2 (контраст)' if key == 'Р2' else f'Р1 {SHORT[key[3:]]}'


def power_at(mu, tau, s, m, level, seed):
    """Модель «новая среда»: m точек сред ~ N(μ, τ² + s²); правило — часть А (среднее ± z · s/√m) и часть Б (t по средам)."""
    g = np.random.default_rng(seed)
    X = g.normal(mu, math.sqrt(tau ** 2 + s ** 2), size=(200_000, m))
    mean, sd = X.mean(1), X.std(1, ddof=1)
    h = norm.ppf(1 - level) * s / math.sqrt(m)
    tt = mean / (sd / math.sqrt(m))
    crit = student_t.ppf(1 - level, m - 1)
    return float(((mean - h > 0) & (tt > crit)).mean()), float(((mean + h < 0) & (tt < -crit)).mean())


def points(p, var, key):
    out = []
    for v in p['envs'].values():
        if var not in v:
            continue
        x = v[var]['contrast'] if key == 'Р2' else v[var]['delta'].get(key[3:], float('nan'))
        if x is not None and math.isfinite(float(x)):
            out.append(float(x))
    return out


def tau_hi_of(pts, s):
    n = len(pts)
    var_hi = (n - 1) * float(np.var(pts, ddof=1)) / float(chi2.ppf(0.025, n - 1))
    return math.sqrt(max(0.0, var_hi - s ** 2))


def stratum_inputs(quiet=False):
    """Доли по входам test7 (без ответов): перенос в разряд сотен и слой без переноса в разряды 1 и 2 (S.in_stratum)."""
    import distill05_extract as X
    rows = []
    for e in X.envs_d5():
        n = len(e['problems'])
        c2 = sum(2 in S.XE.carry_positions(q['a'], q['b']) for q in e['problems'])
        st = sum(S.in_stratum(q) for q in e['problems'])
        rows.append((e['name'], n, c2 / n, st, st / n))
    if not quiet:
        print('## Доли по входам test7 (без ответов голов)')
        for nm, n, c2, st, sh in rows:
            print(f'- {nm}: задач {n}; перенос в разряд сотен {r(c2, 3)}; слой без переноса {st} ({r(sh, 3)})')
        print(f'- итог: перенос в разряд сотен от {r(min(x[2] for x in rows), 3)} до {r(max(x[2] for x in rows), 3)}; слой — от '
              f'{min(x[3] for x in rows)} до {max(x[3] for x in rows)} задач ({r(min(x[4] for x in rows), 3)}–{r(max(x[4] for x in rows), 3)})')
    return float(np.mean([x[3] for x in rows]))


def n_other(p, var, h):
    return [int(v[var]['shares'][h]['n_other']) for v in p['envs'].values() if var in v and h in v[var]['shares']]


def p_tail(mu, var_):
    """P(X ≥ MIN_OTHER): при сверхрассеянии (дисперсия больше среднего) — отрицательное биномиальное по моментам, иначе Пуассон
    (повтор 2 критика, Ж1: в пилоте 3 дисперсия числа «прочих» в 8–34 раза больше среднего)."""
    if var_ > mu > 0:
        r = mu * mu / (var_ - mu)
        return float(nbinom.sf(S.MIN_OTHER - 1, r, r / (r + mu)))
    return float(poisson.sf(S.MIN_OTHER - 1, mu))


def p_defined(p, var, h):
    """P(в среде теста у головы не меньше MIN_OTHER «прочих») по средам пилота; и наименьшее число в пилоте."""
    ns = n_other(p, var, h)
    if not ns:
        return 0.0, 0
    return p_tail(float(np.mean(ns)), float(np.var(ns, ddof=1)) if len(ns) > 1 else 0.0), int(min(ns))


def contrast_set(p):
    """Головы с цифрами по одной, у которых Δ1* определена во всех 10 средах пилота 3 (постоянный состав контраста; проверка 29.11, Ж1)."""
    return [h for h in S.HEADS if h != S.OLMO and len(points(p, 'star1', f'Р1:{h}')) >= N_PILOT_MIN]


def table(p, var, title):
    print(f'### {title}: точки сред, вариант {var} (мера s{"1" if S.NUM[var] == 0 else "100"} − s10; Р2 — контраст)')
    print('| среда | задач | ' + ' | '.join(SHORT[h] for h in S.HEADS) + ' | Р2 |')
    print('|---|---|' + '---|' * (len(S.HEADS) + 1))
    for k, e in p['envs'].items():
        if var not in e:
            continue
        v = e[var]
        cells = [r(v['delta'][h], 3, True) if h in v['delta'] and math.isfinite(v['delta'][h]) else '—' for h in S.HEADS]
        c = r(v['contrast'], 3, True) if math.isfinite(v['contrast']) else '—'
        print(f"| {e['env']} ({k.split(':')[0]}) | {v['n']} | " + ' | '.join(cells) + f' | {c} |')


def rules_of(p, var, m, cset):
    """Правила варианта меры var по пилоту p: активность при SESOI, ожидания при оценке пилота, вес при SESOI (меньший из двух τ)."""
    rules, act = {}, {}
    for key in KEYS:
        e = (p['power'].get(var) or {}).get(key)
        pts = points(p, var, key)
        if not e or len(pts) < 2:
            rules[key], act[key] = dict(defined=False, n_envs=len(pts)), False
            continue
        pd = [p_defined(p, var, h) for h in (([S.OLMO] + list(cset)) if key == 'Р2' else [key[3:]])]
        p_def = float(np.prod([x[0] for x in pd]))
        m_eff = max(2, min(m, int(round(m * p_def))))
        th, level = tau_hi_of(pts, e['s']), S.level_of(key)
        d = SESOI['Р2' if key == 'Р2' else 'Р1']
        sign = -1.0 if e['mu'] < 0 else 1.0                         # ожидаемая сторона — по знаку оценки пилота
        side = 'less' if sign < 0 else 'more'
        pick = (lambda mo, le: le) if side == 'less' else (lambda mo, le: mo)
        ms, ls = power_at(sign * d, e['tau'], e['s'], m_eff, level, S.SEED + 8)       # при SESOI
        ms_hi, ls_hi = power_at(sign * d, th, e['s'], m_eff, level, S.SEED + 8)
        me, le = power_at(e['mu'], e['tau'], e['s'], m_eff, level, S.SEED + 9)         # при оценке пилота (ожидания)
        me_hi, le_hi = power_at(e['mu'], th, e['s'], m_eff, level, S.SEED + 9)
        dec, dec_hi = ms + ls, ms_hi + ls_hi
        n_ok = len(pts) >= N_PILOT_MIN
        act[key] = n_ok and dec >= POWER_MIN and dec_hi >= POWER_MIN
        p_side, p_side_hi = pick(ms, ls), pick(ms_hi, ls_hi)
        zero = var in ZERO_BITS
        rules[key] = dict(defined=True, mu=e['mu'], tau=e['tau'], tau_hi=th, s=e['s'], n_envs=len(pts), n_ok=n_ok, level=level,
                          sesoi=sign * d, m_eff=m_eff, p_defined=p_def, min_other=min(x[1] for x in pd),
                          decisive_sesoi=dec, decisive_sesoi_tau_hi=dec_hi, side_sesoi=p_side, side_sesoi_tau_hi=p_side_hi, active=act[key],
                          expect_outcome='меньше' if side == 'less' else 'больше', expect=round(0.95 * pick(me, le), 4),
                          expect_tau_hi=round(0.95 * pick(me_hi, le_hi), 4),
                          bits=0.0 if zero else round(math.log2(max(min(p_side, p_side_hi), 1e-12) / level), 2),
                          bits_tau_pilot=0.0 if zero else round(math.log2(max(p_side, 1e-12) / level), 2))
    return rules, act


def print_rules(rules, var, title):
    print(f'## {title} — вариант {var} (SESOI: Р1 {r(SESOI["Р1"], 2)}, Р2 {r(SESOI["Р2"], 2)}; m не больше {len(S.TEST_ENVS)})')
    for key, x in rules.items():
        if not x['defined']:
            print(f'- {name(key)}: не определено (сред с ≥ {S.MIN_OTHER} «прочих» в пилоте: {x["n_envs"]}) → описательно')
            continue
        why = '' if x['n_ok'] else f" (определена в {x['n_envs']} средах из {N_PILOT_MIN})"
        print(f"- {name(key)}: μ {r(x['mu'], 4, True)}, τ {r(x['tau'], 4)} (верхняя {r(x['tau_hi'], 4)}), s {r(x['s'], 4)}, сред {x['n_envs']}, "
              f"наименьшее «прочих» {x['min_other']}, ожидаемых сред теста {x['m_eff']}, уровень {r(x['level'], 6)}; решающая при SESOI "
              f"{r(x['decisive_sesoi'], 4)}, при τ из верхней границы {r(x['decisive_sesoi_tau_hi'], 4)} → "
              f"{'решающее' if x['active'] else 'описательно'}{why}; ожидание «{x['expect_outcome']}» {r(x['expect'], 4)} "
              f"(при τ из верхней границы {r(x['expect_tau_hi'], 4)}); вес {r(x['bits'], 2)} бит (при τ пилота {r(x['bits_tau_pilot'], 2)})")


def archive_points(p2, key, cset):
    """Архив «тысяч» (пилот 2, слой, среды T_X): Δ1 = s1 − s10 из долей; Р2 — s1(OLMo) − среднее s1 голов контраста, какие есть в среде."""
    out = []
    for v in p2['envs'].values():
        if 'star' not in v or not v['env'].startswith('T_X'):
            continue
        sh = v['star']['shares']
        ok = {h: h in sh and sh[h]['n_other'] >= S.MIN_OTHER for h in S.HEADS}
        if key == 'Р2':
            cs = [h for h in cset if ok[h]]
            if ok[S.OLMO] and cs:
                out.append((v['env'], sh[S.OLMO]['0'] - float(np.mean([sh[h]['0'] for h in cs]))))
        elif ok[key[3:]]:
            out.append((v['env'], sh[key[3:]]['0'] - sh[key[3:]]['1']))
    return out


def archive(p2, p3, cset, m, rules, test_stratum):
    """Сверка пилота 3 с архивом (правило «Пилот и мощность»; критерий записан до пилота 3) и проверка переноса разброса (проверка 29.11, Ж3)."""
    print('## Сверка пилота 3 с архивом (пилот 2, слой, среды «тысяч»; мера Δ1* = s1 − s10)')
    flags = []
    for key in KEYS:
        a = archive_points(p2, key, cset)
        e3 = (p3['power'].get('star1') or {}).get(key)
        if not a or not e3:
            print(f"- {name(key)}: архив " + ', '.join(f'{n} {r(x, 3, True)}' for n, x in a) + '; сверка не определена')
            continue
        d = SESOI['Р2' if key == 'Р2' else 'Р1']
        far = not (min(x for _, x in a) - d <= e3['mu'] <= max(x for _, x in a) + d)
        print(f"- {name(key)}: архив " + ', '.join(f'{n} {r(x, 3, True)}' for n, x in a) + f"; пилот 3: μ {r(e3['mu'], 3, True)}"
              + ('; РАСХОЖДЕНИЕ С АРХИВОМ' if far else ''))
        if far and key == f'Р1:{S.OLMO}':
            flags.append('расхождение с архивом у OLMo')
    print('## Перенос разброса на тест (пилот 3 лежит выше теста по a): τ по 13 средам — пилот 3 и архив «тысяч»')
    for key in (f'Р1:{S.OLMO}', 'Р2'):
        # оценка m по архиву (повтор 2 критика, Ж2): «прочие» архива в пересчёте на размер слоя теста
        need = ([S.OLMO] + list(cset)) if key == 'Р2' else [key[3:]]
        ps = []
        for v in p2['envs'].values():
            if 'star' not in v or not v['env'].startswith('T_X'):
                continue
            sh, ratio = v['star']['shares'], test_stratum / max(1, v['star']['n'])
            # у архива одна точка на среду: разброс по средам здесь не оценить, поэтому Пуассон (повтор 3 критика, арбитраж Ж1)
            ps.append(float(np.prod([poisson.sf(S.MIN_OTHER - 1, sh[h]['n_other'] * ratio) if h in sh else 0.0 for h in need])))
        if ps:
            m_arch = int(round(m * float(np.mean(ps))))
            print(f'- {name(key)}: ожидаемых сред теста по архиву {m_arch}' + (' → ДОКЛАД АВТОРУ (меньше 16)' if m_arch < 16 else ''))
            if m_arch < 16:
                flags.append(f'мало сред по архиву: {name(key)} ({m_arch})')
            x = rules.get(key) or {}
            if x.get('defined') and m_arch >= 2:                     # повтор 3 критика, Ж3: мощность и вес при m по архиву
                d0, lv = SESOI['Р2' if key == 'Р2' else 'Р1'], S.level_of(key)
                sg = -1.0 if x['mu'] < 0 else 1.0
                ms_, ls_ = power_at(sg * d0, x['tau'], x['s'], m_arch, lv, S.SEED + 8)
                mh_, lh_ = power_at(sg * d0, x['tau_hi'], x['s'], m_arch, lv, S.SEED + 8)
                side = (ls_, lh_) if sg < 0 else (ms_, mh_)
                print(f"  при m = {m_arch}: решающая при SESOI {r(ms_ + ls_, 4)} и {r(mh_ + lh_, 4)}; вес {r(math.log2(max(min(side), 1e-12) / lv), 2)} бит")
        e3 = (p3['power'].get('star1') or {}).get(key)
        pts3, a = points(p3, 'star1', key), [x for _, x in archive_points(p2, key, cset)]
        if not e3 or len(pts3) < 2 or len(a) < 2:
            print(f'- {name(key)}: не определено')
            continue
        th3 = tau_hi_of(pts3, e3['s'])
        sd_a = float(np.std(a, ddof=1))
        pts13 = pts3 + a
        tau13 = math.sqrt(max(0.0, float(np.var(pts13, ddof=1)) - e3['s'] ** 2))
        th13 = tau_hi_of(pts13, e3['s'])
        d, sign, level = SESOI['Р2' if key == 'Р2' else 'Р1'], (-1.0 if e3['mu'] < 0 else 1.0), S.level_of(key)
        me = (rules.get(key) or {}).get('m_eff', m)                # повтор 2 критика, мелочь: m — ожидаемое, а не 24
        dec13 = sum(power_at(sign * d, tau13, e3['s'], me, level, S.SEED + 8))
        dec13_hi = sum(power_at(sign * d, th13, e3['s'], me, level, S.SEED + 8))
        bad = sd_a > th3 or not (dec13 >= POWER_MIN and dec13_hi >= POWER_MIN)
        print(f"- {name(key)}: ст. откл. архива {r(sd_a, 4)} против τ из верхней границы пилота 3 {r(th3, 4)}; τ по 13 средам {r(tau13, 4)} "
              f"(верхняя {r(th13, 4)}); решающая при SESOI {r(dec13, 4)} и {r(dec13_hi, 4)}" + (' → ДОКЛАД АВТОРУ' if bad else ' → в порядке'))
        if bad:
            flags.append(f'перенос разброса: {name(key)}')
    return flags


def main(a):
    m = len(S.TEST_ENVS)
    if '--cset' in a:
        print(json.dumps(contrast_set(json.load(open(a[a.index('--cset') + 1], encoding='utf-8'))), ensure_ascii=False))
        return 0
    print(f'## Сред теста: {m}')
    test_stratum = stratum_inputs()
    p2 = json.load(open(P2, encoding='utf-8'))
    if '--pilot3' not in a:
        print('## Пилот 3 ещё не прогнан: правила, ожидания и замок — после него')
        return 0
    path = a[a.index('--pilot3') + 1]
    p3 = json.load(open(path, encoding='utf-8'))
    cset = contrast_set(p3)
    print('## Состав контраста (головы с цифрами по одной, определённые во всех 10 средах пилота 3):', ', '.join(SHORT[h] for h in cset) or '—')
    same = p3.get('contrast_set') == cset
    print('- контраст пилота 3 посчитан с этим составом —', same)
    for var in VARS:
        table(p3, var, 'Пилот 3')
    res = {var: rules_of(p3, var, m, cset) for var in VARS}
    flags = archive(p2, p3, cset, m, res['star1'][0], test_stratum)
    for var in VARS:
        print_rules(res[var][0], var, 'Мощность и правило активности (пилот 3)' + (' — решающая мера' if var == S.DECISIVE else ' — описательно'))
    rules, act = res['star1']
    # повтор 3 критика, Ж5: что дал бы план из 8 сред (до решения автора о 24 средах) — тем же расчётом, на раннере
    r8, a8 = rules_of(p3, 'star1', 8, cset)
    print('## План из 8 сред (до решения автора о 24): ' + '; '.join(
        f"{name(k)} — решающая при SESOI {r(r8[k]['decisive_sesoi'], 4)} и {r(r8[k]['decisive_sesoi_tau_hi'], 4)} → {'решающее' if a8[k] else 'описательно'}"
        for k in (f'Р1:{S.OLMO}', 'Р2') if r8[k].get('defined')))
    olmo = act.get(f'Р1:{S.OLMO}', False)
    print(f"## Р1 OLMo по Δ1* решающее — {olmo}" + ('' if olmo else ' → по правилу автора (29.11) тест не ставится, DISTILL-05 закрывается описательно'))
    if flags:
        print('## Доклад автору до регистрации:', '; '.join(flags))
    ok = (S.DECISIVE == 'star1' and S.RULES_ACTIVE is not None and set(S.RULES_ACTIVE) == set(KEYS)
          and all(bool(S.RULES_ACTIVE[k]) == act[k] for k in KEYS) and S.CONTRAST_SET is not None and list(S.CONTRAST_SET) == cset and same)
    print('## Замок: scales_d5.DECISIVE, RULES_ACTIVE (все ключи) и CONTRAST_SET совпадают с правилами —', ok)
    if not ok:
        print('- для регистрации: RULES_ACTIVE =', json.dumps(act, ensure_ascii=False), '; CONTRAST_SET =', json.dumps(cset, ensure_ascii=False))
    fw = sum(2 * rules[k]['level'] for k in act if act[k])
    print(f'- решающих правил: {sum(act.values())}; ложный решающий вердикт в серии — не больше {r(fw, 4)} (Бонферрони, обе стороны)')
    if '--write' in a:
        i = a.index('--write')
        dst = a[i + 1] if i + 1 < len(a) and not a[i + 1].startswith('--') else os.path.join(HERE, 'expect_d5.json')
        json.dump(dict(rule='решающая мера — Δ1* = s1 − s10 на слое; активность и вес — при SESOI (правило «Пилот и мощность», 29.11.2026); '
                            'ожидания — 0,95 × P(стороны) при оценке пилота 3; правило активности — DISTILL-02 §5 п. 1',
                       sesoi=SESOI, power_min=POWER_MIN, level=S.LEVEL, level_six=S.LEVEL / 6, pilot=os.path.relpath(path, ROOT),
                       archive=os.path.relpath(P2, ROOT), m=m, decisive='star1', contrast_set=cset, flags=flags,
                       variants={var: dict(rules=res[var][0], active=res[var][1]) for var in res}, rules=rules, active=act, fwer=fw,
                       code=code_hashes()),
                  open(dst, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('записано', os.path.relpath(dst, ROOT))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
