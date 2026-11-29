#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DISTILL-05: числа PREREG — только из json пилота (ERRORS № 200, 226). Правило активности — PREREG-DISTILL-02 §5 п. 1 (сверено по
тексту, урок ERRORS № 231): правило решающее, если решающая мощность («больше» + «меньше», двусторонние правила) не меньше 0,2 и при τ
пилота, и при τ из верхней границы (дисперсия точек сред — верхняя граница 97,5 % по χ², минус s²). Мощность — модель «новая среда»,
m = len(scales_d5.TEST_ENVS) сред теста (24 — решение автора 29.11.2026 после пилота 2). Правило выбора меры (PREREG §4) — по Р1 OLMo
варианта 'star'. Доли слоя без переноса по входам test7 — без ответов голов. Ожидания — 0,95 × мощность ожидаемой стороны при τ пилота, при τ из верхней границы — рядом. Вес —
log₂(мощность стороны / уровень). Замок — сверка с scales_d5.RULES_ACTIVE.
  python3 prereg_numbers_d5.py [--write]"""
import json
import math
import os
import sys

import numpy as np
from scipy.stats import chi2

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import scales_d5 as S  # noqa: E402

P = os.path.join(ROOT, 'gha_out/distill05_pilot2/pilot.json')      # пилот 2 (совет 80): варианты 'star' и 'old'
POWER_MIN = 0.2
SHORT = {'Falcon3-1B-Instruct': 'Falcon 1B', 'OLMo-2-0425-1B-Instruct': 'OLMo 1B', 'Qwen2.5-0.5B-Instruct': 'Qwen 0,5B',
         'Qwen2.5-1.5B-Instruct': 'Qwen 1,5B', 'SmolLM2-1.7B-Instruct': 'SmolLM 1,7B', 'SmolLM2-360M-Instruct': 'SmolLM 360M',
         'TinyLlama-1.1B-Chat-v1.0': 'TinyLlama 1,1B'}


def r(x, n=4, sign=False):
    s = f'{x:+.{n}f}' if sign else f'{x:.{n}f}'
    return s.replace('-', '−').replace('.', ',')


def power_at(mu, tau, s, m, level, seed):
    g = np.random.default_rng(seed)
    X = g.normal(mu, math.sqrt(tau ** 2 + s ** 2), size=(200_000, m))
    mean, sd = X.mean(1), X.std(1, ddof=1)
    from scipy.stats import norm, t as st
    h = norm.ppf(1 - level) * s / math.sqrt(m)
    tt = mean / (sd / math.sqrt(m))
    crit = st.ppf(1 - level, m - 1)
    return float(((mean - h > 0) & (tt > crit)).mean()), float(((mean + h < 0) & (tt < -crit)).mean())


def activity(p, var, m):
    """Правило активности для варианта меры var: мощность при τ пилота и при τ из верхней границы (уровни — S.level_of)."""
    envs, rules, act = p['envs'], {}, {}
    for key in [f'Р1:{h}' for h in S.HEADS] + ['Р2']:
        e = (p['power'].get(var) or {}).get(key)
        if not e:
            rules[key], act[key] = dict(defined=False), False
            continue
        pts = [float(v[var]['contrast']) if key == 'Р2' else float(v[var]['delta'][key[3:]]) for v in envs.values()
               if var in v and (key == 'Р2' or key[3:] in v[var]['delta'])]
        pts = [x for x in pts if math.isfinite(x)]
        n = len(pts)
        var_hi = (n - 1) * float(np.var(pts, ddof=1)) / float(chi2.ppf(0.025, n - 1))
        tau_hi = math.sqrt(max(0.0, var_hi - e['s'] ** 2))
        level = S.level_of(key)
        more, less = power_at(e['mu'], e['tau'], e['s'], m, level, S.SEED + 8)
        more_hi, less_hi = power_at(e['mu'], tau_hi, e['s'], m, level, S.SEED + 8)
        dec, dec_hi = more + less, more_hi + less_hi
        act[key] = dec >= POWER_MIN and dec_hi >= POWER_MIN
        side = 'less' if less >= more else 'more'
        p_side, p_side_hi = (less, less_hi) if side == 'less' else (more, more_hi)
        rules[key] = dict(defined=True, mu=e['mu'], tau=e['tau'], tau_hi=tau_hi, s=e['s'], n_envs=e['n_envs'], level=level, more=more, less=less,
                          decisive=dec, more_tau_hi=more_hi, less_tau_hi=less_hi, decisive_tau_hi=dec_hi, active=act[key],
                          expect_outcome='меньше' if side == 'less' else 'больше', expect=round(0.95 * p_side, 4),
                          expect_tau_hi=round(0.95 * p_side_hi, 4), bits_side=round(math.log2(max(p_side, 1e-12) / level), 2),
                          bits_side_tau_hi=round(math.log2(max(p_side_hi, 1e-12) / level), 2),
                          p_mean_side=float(__import__('scipy.stats', fromlist=['norm']).norm.cdf(abs(e['mu']) / math.sqrt((e['tau'] ** 2 + e['s'] ** 2) / m))))
    return rules, act


def stratum_inputs():
    """Доли по входам test7 (без ответов): перенос в разряд сотен и слой без переноса в разряды 1 и 2 (S.in_stratum)."""
    import distill05_extract as X
    rows = []
    for e in X.envs_d5():
        n = len(e['problems'])
        c2 = sum(2 in S.XE.carry_positions(q['a'], q['b']) for q in e['problems'])
        st = sum(S.in_stratum(q) for q in e['problems'])
        rows.append((e['name'], n, c2 / n, st, st / n))
    print('## Доли по входам test7 (без ответов голов)')
    for name, n, c2, st, sh in rows:
        print(f'- {name}: задач {n}; перенос в разряд сотен {r(c2, 3)}; слой без переноса {st} ({r(sh, 3)})')
    print(f'- итог: перенос в разряд сотен от {r(min(x[2] for x in rows), 3)} до {r(max(x[2] for x in rows), 3)}; слой — от '
          f'{min(x[3] for x in rows)} до {max(x[3] for x in rows)} задач ({r(min(x[4] for x in rows), 3)}–{r(max(x[4] for x in rows), 3)})')


def main(a):
    p = json.load(open(P, encoding='utf-8'))
    m = len(S.TEST_ENVS)
    print(f'## Сред теста: {m}')
    stratum_inputs()
    print('## Пилот 2 (уже виденные пятизначные суммы): точки сред по вариантам меры (Δ = доля сотен − доля десятков)')
    for var in ('star', 'old'):
        print(f'### вариант {var}')
        print('| среда | задач | ' + ' | '.join(SHORT[h] for h in S.HEADS) + ' | Р2 |')
        print('|---|---|' + '---|' * (len(S.HEADS) + 1))
        for k, e in p['envs'].items():
            if var not in e:
                continue
            v = e[var]
            print(f"| {e['env']} ({k.split(':')[0]}) | {v['n']} | " + ' | '.join(r(v['delta'][h], 3, True) if h in v['delta'] and math.isfinite(v['delta'][h]) else '—'
                                                                       for h in S.HEADS) + f" | {r(v['contrast'], 3, True) if math.isfinite(v['contrast']) else '—'} |")
    res = {var: activity(p, var, m) for var in ('star', 'old')}
    for var in ('star', 'old'):
        rules, act = res[var]
        print(f'## Мощность и правило активности — вариант {var}')
        for key, x in rules.items():
            name = 'Р2 (контраст)' if key == 'Р2' else f'Р1 {SHORT[key[3:]]}'
            if not x['defined']:
                print(f'- {name}: не определено (в пилоте меньше двух сред с ≥ {S.MIN_OTHER} «прочих») → описательно')
                continue
            print(f"- {name}: μ {r(x['mu'], 4, True)}, τ {r(x['tau'], 4)} (верхняя {r(x['tau_hi'], 4)}), s {r(x['s'], 4)}, сред пилота {x['n_envs']}, уровень "
                  f"{r(x['level'], 6)}; решающая {r(x['decisive'], 4)}, при τ из верхней границы {r(x['decisive_tau_hi'], 4)} → "
                  f"{'решающее' if x['active'] else 'описательно'}; ожидание «{x['expect_outcome']}» {r(x['expect'], 4)} (при τ из верхней границы "
                  f"{r(x['expect_tau_hi'], 4)}); вес {r(x['bits_side'], 2, True)} бит (при τ из верхней границы {r(x['bits_side_tau_hi'], 2, True)}); "
                  f"P(среднее по ту же сторону) {r(x['p_mean_side'], 4)}")
    r8 = activity(p, 'star', 8)[0][f'Р1:{S.OLMO}']          # для записи в §8: план из 8 сред (до решения автора 29.11.2026)
    print(f"## План из 8 сред (до решения автора): Р1 OLMo по Δ* — решающая {r(r8['decisive'], 4)}, при τ из верхней границы "
          f"{r(r8['decisive_tau_hi'], 4)} → {'решала бы Δ*' if r8['active'] else 'решала бы прежняя Δ («меньше» — 0 бит)'}")
    star_olmo = res['star'][1].get(f'Р1:{S.OLMO}', False)
    chosen = 'star' if star_olmo else 'old'
    print(f"## Правило выбора меры (PREREG §4): Р1 OLMo по Δ* решающее при обеих τ — {star_olmo} → решающий вариант '{chosen}'")
    rules, act = res[chosen]
    ok = S.DECISIVE == chosen and S.RULES_ACTIVE is not None and all(bool(S.RULES_ACTIVE.get(k)) == v for k, v in act.items())
    print('## Замок: scales_d5.DECISIVE и RULES_ACTIVE совпадают с правилами —', ok)
    fw = sum(2 * rules[k]['level'] for k in act if act[k])
    print(f'- решающих правил: {sum(act.values())}; ложный решающий вердикт в серии — не больше {r(fw, 4)} (Бонферрони, обе стороны)')
    if '--write' in a:
        json.dump(dict(rule='0,95 × мощность ожидаемой стороны при τ пилота (DISTILL-02 §6); правило активности — DISTILL-02 §5 п. 1; выбор меры — PREREG §4',
                       power_min=POWER_MIN, level=S.LEVEL, level_six=S.LEVEL / 6, pilot='gha_out/distill05_pilot2/pilot.json', decisive=chosen,
                       variants={var: dict(rules=res[var][0], active=res[var][1]) for var in res}, rules=rules, active=act, fwer=fw),
                  open(os.path.join(HERE, 'expect_d5.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('записано expect_d5.json')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
