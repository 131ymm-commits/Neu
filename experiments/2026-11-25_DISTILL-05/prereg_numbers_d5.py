#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DISTILL-05: числа PREREG — только из json пилотов (ERRORS № 200, 226); счёт — в задании на раннере (слова автора 29.11.2026:
«Запускайся на сторонних мощностях. Гитхаб, Кагл, Колаб.»).

Правило «Пилот и мощность» (слова автора 29.11.2026: «правило принять.»): мощность считается от наименьшего интересного эффекта
(SESOI) и разброса пилота не меньше чем на 10 средах той же семьи, что и тест. Это пилот 3: 10 свежих сред pilot7, в тест не входят.
Пилот 2 (уже виденные пятизначные суммы; на слое 3 среды «тысяч» и 2 среды «длины») — архив для сверки.
- Правило активности — PREREG-DISTILL-02 §5 п. 1 (урок ERRORS № 231): решающая мощность («больше» + «меньше») при SESOI не меньше 0,2
  и при τ пилота 3, и при τ из верхней границы (дисперсия точек сред пилота 3 — верхняя граница 97,5 % по χ², минус s²).
  Модель «новая среда», m = len(scales_d5.TEST_ENVS) = 24 среды теста (решение автора 29.11.2026).
- Правило выбора меры (PREREG §4) — по Р1 OLMo варианта 'star'.
- Ожидания — 0,95 × P(ожидаемая сторона) при оценке пилота 3 (μ, τ); при τ из верхней границы — рядом.
- Вес — log₂(мощность ожидаемой стороны при SESOI / уровень), по меньшей из двух τ.
- Замок — сверка с scales_d5.DECISIVE и scales_d5.RULES_ACTIVE.
  python3 prereg_numbers_d5.py --pilot3 PILOT.json [--write [ПУТЬ]]   — на раннере: --write "$OUT/expect_d5.json"
  python3 prereg_numbers_d5.py                     — до пилота 3: доли слоя по входам test7 и архив (пилот 2)"""
import json
import math
import os
import sys

import numpy as np
from scipy.stats import chi2, norm, t as student_t

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import scales_d5 as S  # noqa: E402

P2 = os.path.join(ROOT, 'gha_out/distill05_pilot2/pilot.json')        # архив: пилот 2 (совет 80), уже виденные данные
SESOI = {'Р1': 0.20, 'Р2': 0.10}       # наименьший интересный эффект (PREREG §6): Δ* = s100 − s10 и C* = s100(OLMo) − ср. s100 шести
POWER_MIN = 0.2
N_PILOT_MIN = 10          # правило автора «не меньше чем на 10»: мера головы определена во всех 10 средах пилота 3, иначе — описательно
SHORT = {'Falcon3-1B-Instruct': 'Falcon 1B', 'OLMo-2-0425-1B-Instruct': 'OLMo 1B', 'Qwen2.5-0.5B-Instruct': 'Qwen 0,5B',
         'Qwen2.5-1.5B-Instruct': 'Qwen 1,5B', 'SmolLM2-1.7B-Instruct': 'SmolLM 1,7B', 'SmolLM2-360M-Instruct': 'SmolLM 360M',
         'TinyLlama-1.1B-Chat-v1.0': 'TinyLlama 1,1B'}
KEYS = [f'Р1:{h}' for h in S.HEADS] + ['Р2']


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
    for nm, n, c2, st, sh in rows:
        print(f'- {nm}: задач {n}; перенос в разряд сотен {r(c2, 3)}; слой без переноса {st} ({r(sh, 3)})')
    print(f'- итог: перенос в разряд сотен от {r(min(x[2] for x in rows), 3)} до {r(max(x[2] for x in rows), 3)}; слой — от '
          f'{min(x[3] for x in rows)} до {max(x[3] for x in rows)} задач ({r(min(x[4] for x in rows), 3)}–{r(max(x[4] for x in rows), 3)})')


def table(p, var, title):
    print(f'### {title}: точки сред, вариант {var} (Δ = доля сотен − доля десятков; Р2 — контраст)')
    print('| среда | задач | ' + ' | '.join(SHORT[h] for h in S.HEADS) + ' | Р2 |')
    print('|---|---|' + '---|' * (len(S.HEADS) + 1))
    for k, e in p['envs'].items():
        if var not in e:
            continue
        v = e[var]
        cells = [r(v['delta'][h], 3, True) if h in v['delta'] and math.isfinite(v['delta'][h]) else '—' for h in S.HEADS]
        c = r(v['contrast'], 3, True) if math.isfinite(v['contrast']) else '—'
        print(f"| {e['env']} ({k.split(':')[0]}) | {v['n']} | " + ' | '.join(cells) + f' | {c} |')


def rules_of(p, var, m):
    """Правила варианта меры var по пилоту p: активность при SESOI, ожидания при оценке пилота, вес при SESOI по меньшей τ."""
    rules, act = {}, {}
    for key in KEYS:
        e = (p['power'].get(var) or {}).get(key)
        pts = points(p, var, key)
        if not e or len(pts) < 2:
            rules[key], act[key] = dict(defined=False, n_envs=len(pts)), False
            continue
        th, level = tau_hi_of(pts, e['s']), S.level_of(key)
        d = SESOI['Р2' if key == 'Р2' else 'Р1']
        sign = -1.0 if e['mu'] < 0 else 1.0                         # ожидаемая сторона — по знаку оценки пилота
        side = 'less' if sign < 0 else 'more'
        pick = (lambda mo, le: le) if side == 'less' else (lambda mo, le: mo)
        ms, ls = power_at(sign * d, e['tau'], e['s'], m, level, S.SEED + 8)     # при SESOI
        ms_hi, ls_hi = power_at(sign * d, th, e['s'], m, level, S.SEED + 8)
        me, le = power_at(e['mu'], e['tau'], e['s'], m, level, S.SEED + 9)       # при оценке пилота (ожидания)
        me_hi, le_hi = power_at(e['mu'], th, e['s'], m, level, S.SEED + 9)
        dec, dec_hi = ms + ls, ms_hi + ls_hi
        n_ok = len(pts) >= N_PILOT_MIN                              # проверка агента, находка 2: m = 24 — только у головы, определённой везде
        act[key] = n_ok and dec >= POWER_MIN and dec_hi >= POWER_MIN
        p_side, p_side_hi = pick(ms, ls), pick(ms_hi, ls_hi)
        rules[key] = dict(defined=True, mu=e['mu'], tau=e['tau'], tau_hi=th, s=e['s'], n_envs=len(pts), level=level, sesoi=sign * d,
                          decisive_sesoi=dec, decisive_sesoi_tau_hi=dec_hi, side_sesoi=p_side, side_sesoi_tau_hi=p_side_hi, active=act[key],
                          expect_outcome='меньше' if side == 'less' else 'больше', expect=round(0.95 * pick(me, le), 4),
                          expect_tau_hi=round(0.95 * pick(me_hi, le_hi), 4),
                          n_ok=n_ok,
                          # вес — меньший из двух τ; по прежней Δ — 0 бит на обе стороны: направление её смещения не определено (ERRORS № 246)
                          bits=0.0 if var == 'old' else round(math.log2(max(min(p_side, p_side_hi), 1e-12) / level), 2),
                          bits_tau_pilot=0.0 if var == 'old' else round(math.log2(max(p_side, 1e-12) / level), 2))
    return rules, act


def print_rules(rules, var, title):
    print(f'## {title} — вариант {var} (SESOI: Р1 {r(SESOI["Р1"], 2)}, Р2 {r(SESOI["Р2"], 2)}; m = {len(S.TEST_ENVS)})')
    for key, x in rules.items():
        if not x['defined']:
            print(f'- {name(key)}: не определено (сред с ≥ {S.MIN_OTHER} «прочих» в пилоте: {x["n_envs"]}) → описательно')
            continue
        why = '' if x['n_ok'] else f" (определена в {x['n_envs']} средах из {N_PILOT_MIN})"
        print(f"- {name(key)}: μ {r(x['mu'], 4, True)}, τ {r(x['tau'], 4)} (верхняя {r(x['tau_hi'], 4)}), s {r(x['s'], 4)}, сред {x['n_envs']}, "
              f"уровень {r(x['level'], 6)}; решающая при SESOI {r(x['decisive_sesoi'], 4)}, при τ из верхней границы "
              f"{r(x['decisive_sesoi_tau_hi'], 4)} → {'решающее' if x['active'] else 'описательно'}{why}; ожидание «{x['expect_outcome']}» "
              f"{r(x['expect'], 4)} (при τ из верхней границы {r(x['expect_tau_hi'], 4)}); вес {r(x['bits'], 2)} бит "
              f"(при τ пилота {r(x['bits_tau_pilot'], 2)})")


def archive(p2, p3):
    """Сверка с архивом той же ветви (правило «Пилот и мощность»): точки пилота 2 на слое против среднего пилота 3."""
    print('## Сверка пилота 3 с архивом (пилот 2, слой; точки сред «тысяч» new5 и «длины» L_X999)')
    for key in KEYS:
        a = [(v['env'], v['star']['contrast'] if key == 'Р2' else v['star']['delta'].get(key[3:], float('nan')))
             for v in p2['envs'].values() if 'star' in v]
        a = [(n, x) for n, x in a if x is not None and math.isfinite(x)]
        e3 = (p3['power'].get('star') or {}).get(key) if p3 else None
        s3 = f"пилот 3: μ {r(e3['mu'], 3, True)}, τ {r(e3['tau'], 3)}" if e3 else 'пилот 3: не определено'
        t = [x for n, x in a if n.startswith('T_X')]
        far = bool(e3 and t and not (min(t) - SESOI['Р1'] <= e3['mu'] <= max(t) + SESOI['Р1']))
        print(f"- {name(key)}: архив " + ', '.join(f'{n} {r(x, 3, True)}' for n, x in a) + f'; {s3}' + ('; РАСХОЖДЕНИЕ С АРХИВОМ' if far else ''))
    # что было бы по пилоту 2 (разброс 5 сред двух семей) при SESOI и m = 24 — проверка агента, находка 9
    r2, _ = rules_of(p2, 'star', len(S.TEST_ENVS))
    o = r2[f'Р1:{S.OLMO}']
    if o.get('defined'):
        print(f"- что было бы по пилоту 2: Р1 OLMo по Δ* при SESOI — решающая {r(o['decisive_sesoi'], 4)}, при τ из верхней границы "
              f"{r(o['decisive_sesoi_tau_hi'], 4)}")


def main(a):
    m = len(S.TEST_ENVS)
    print(f'## Сред теста: {m}')
    stratum_inputs()
    p2 = json.load(open(P2, encoding='utf-8'))
    if '--pilot3' not in a:
        archive(p2, None)
        print('## Пилот 3 ещё не прогнан: правила, ожидания и замок — после него')
        return 0
    path = a[a.index('--pilot3') + 1]
    p3 = json.load(open(path, encoding='utf-8'))
    for var in ('star', 'old'):
        table(p3, var, 'Пилот 3')
    archive(p2, p3)
    res = {var: rules_of(p3, var, m) for var in ('star', 'old')}
    for var in ('star', 'old'):
        print_rules(res[var][0], var, 'Мощность и правило активности (пилот 3)')
    star_olmo = res['star'][1].get(f'Р1:{S.OLMO}', False)
    chosen = 'star' if star_olmo else 'old'
    print(f"## Правило выбора меры (PREREG §4): Р1 OLMo по Δ* решающее при обеих τ — {star_olmo} → решающий вариант '{chosen}'")
    rules, act = res[chosen]
    ok = S.DECISIVE == chosen and S.RULES_ACTIVE is not None and all(bool(S.RULES_ACTIVE.get(k)) == v for k, v in act.items())
    print('## Замок: scales_d5.DECISIVE и RULES_ACTIVE совпадают с правилами —', ok)
    if not ok:
        print('- для регистрации: DECISIVE =', repr(chosen), '; RULES_ACTIVE =', json.dumps(act, ensure_ascii=False))
    fw = sum(2 * rules[k]['level'] for k in act if act[k])
    print(f'- решающих правил: {sum(act.values())}; ложный решающий вердикт в серии — не больше {r(fw, 4)} (Бонферрони, обе стороны)')
    if '--write' in a:
        i = a.index('--write')
        dst = a[i + 1] if i + 1 < len(a) and not a[i + 1].startswith('--') else os.path.join(HERE, 'expect_d5.json')
        json.dump(dict(rule='активность и вес — при SESOI (правило «Пилот и мощность», 29.11.2026); ожидания — 0,95 × P(стороны) при оценке '
                            'пилота 3; правило активности — DISTILL-02 §5 п. 1; выбор меры — PREREG §4',
                       sesoi=SESOI, power_min=POWER_MIN, level=S.LEVEL, level_six=S.LEVEL / 6, pilot=os.path.relpath(path, ROOT),
                       archive=os.path.relpath(P2, ROOT), m=m, decisive=chosen,
                       variants={var: dict(rules=res[var][0], active=res[var][1]) for var in res}, rules=rules, active=act, fwer=fw),
                  open(dst, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('записано', os.path.relpath(dst, ROOT))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
