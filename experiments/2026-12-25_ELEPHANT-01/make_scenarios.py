#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ELEPHANT-01: миры для расчёта мощности — из json пилота.

  python3 make_scenarios.py --pilot results.json --config config_test.json --out scenarios.json

pilot  — доли решённых как в пилоте, со сглаживанием (k + 1)/(n + 2): 10 из 10 не значит 1;
least  — наименьший интересный эффект: предсказанная гипотезой ветвь решает 0,95 задач, другая 0,80; завышение — на 0,10 размаха;
mid    — средний эффект: 0,90 против 0,65;
rival  — всё наоборот: предсказания гипотез перевёрнуты, 0,65 против 0,90 (как часто опыт опровергнет меня);
null90, null50 — разницы нет нигде, доля решённых 0,9 или 0,5: ложный уровень.
Уверенность. pilot — у каждой ветви своя, из пилота. least, mid, rival — у всех ветвей одна, равная доле решённых у лучшей: лучшая откалибрована, другая
завышает себя ровно на разность долей, то есть самообман в этих мирах есть. null90 — 0,9: все откалиброваны; null50 — 0,8: все завышают себя одинаково,
на 0,3 (условие метки «сама завышает себя» там ничего не отсекает). Цена и разброс завышения во всех мирах — из пилота."""
import argparse
import json
import statistics as st


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--pilot', required=True)
    ap.add_argument('--config', required=True)
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    res, cfg = json.load(open(a.pilot, encoding='utf-8')), json.load(open(a.config, encoding='utf-8'))
    use = {c: sorted({q[x] for q in cfg['tests'] + cfg.get('same', []) if q['cell'] == c for x in ('a', 'b')}) for c in cfg['cells']}
    solve, conf, over, cost = {}, {}, {}, {}
    for c, arms in use.items():
        for x in (solve, conf, over, cost):
            x[c] = {}
        for arm in arms:
            v = list(res['tasks'][c][arm].values())
            k, n = sum(x['y'] for x in v), len(v)
            solve[c][arm] = round((k + 1) / (n + 2), 4)
            m = st.mean(x['p'] for x in v)
            hi, lo = [x['p'] for x in v if x['y']], [x['p'] for x in v if not x['y']]
            conf[c][arm] = [round(st.mean(hi) if hi else m, 4), round(st.mean(lo) if lo else m, 4)]
            o = [max(-3.0, min(3.0, x['over'] or 0.0)) for x in v]
            over[c][arm] = [round(st.mean(o), 4), round(st.stdev(o), 4)]
            cost[c][arm] = round(st.mean(x['cost'] for x in v), 5)

    def shifted(sign, top, bottom):
        """Одна база на папку; ветвь, которую гипотезы ставят ниже, решает bottom задач, остальные top (sign = 1) или наоборот (sign = −1)."""
        s, o = {c: {} for c in use}, {c: {} for c in use}
        for c, arms in use.items():
            low = {q['b'] for q in cfg['tests'] if q['cell'] == c and q['measure'] == 'solved'}
            for arm in arms:
                s[c][arm] = bottom if (arm in low) == (sign > 0) else top
                up = arm in {q['a'] for q in cfg['tests'] if q['cell'] == c and q['measure'] == 'over'}
                o[c][arm] = [0.10 * sign if up else 0.0, over[c][arm][1]]
        return s, o

    flat = lambda x: {c: {arm: x for arm in arms} for c, arms in use.items()}
    zero = {c: {arm: [0.0, over[c][arm][1]] for arm in arms} for c, arms in use.items()}
    base = dict(cost=cost, rho=0.3)
    (s1, o1), (s2, o2), (s3, o3) = shifted(1, 0.95, 0.80), shifted(-1, 0.90, 0.65), shifted(1, 0.90, 0.65)
    out = dict(pilot=dict(base, conf=conf, solve=solve, over=over, note='как в пилоте, доли сглажены (k + 1)/(n + 2)'),
               least=dict(base, conf=flat([0.95, 0.95]), solve=s1, over=o1, note='наименьший интересный эффект: 0,95 против 0,80, уверенность 0,95 у всех'),
               mid=dict(base, conf=flat([0.9, 0.9]), solve=s3, over=o3, note='средний эффект: 0,90 против 0,65, уверенность 0,90 у всех'),
               rival=dict(base, conf=flat([0.9, 0.9]), solve=s2, over=o2, note='всё наоборот: 0,65 против 0,90, уверенность 0,90 у всех'),
               null90=dict(base, conf=flat([0.9, 0.9]), solve=flat(0.9), over=zero, note='разницы нет, решено 0,9, уверенность 0,9'),
               null50=dict(base, conf=flat([0.8, 0.8]), solve=flat(0.5), over=zero, note='разницы нет, решено 0,5, уверенность 0,8'))
    with open(a.out, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    for k, x in out.items():
        print(k, json.dumps(x['solve'], ensure_ascii=False))


if __name__ == '__main__':
    main()
