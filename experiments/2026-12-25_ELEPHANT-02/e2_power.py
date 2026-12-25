#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ELEPHANT-02: мощность и ложный уровень — теми же функциями меток и вердикта, что в анализе (e2_analyze.label, verdict; Холм — elephant_analyze.holm).

  python3 e2_power.py --config config.json --pilot PILOT_ANALYSIS.json --n 60 --reps 4000 --out FILE.json

Из пилота берётся только разброс: у каждой задачи — восемь разностей (все проверки, кроме T8), из них вычитается среднее (остатки вместе, строкой: связь между проверками
сохраняется). Новый опыт — n строк остатков с возвращением плюс эффекты сценария. Эффекты задаются не пилотом, а наименьшим интересным эффектом sesoi;
сценарий «как в пилоте» — справочно. --inflate умножает разброс: пилот мал, его ст. откл. известно неточно.
У T8 (связь двух разностей) эффект — сама связь r: обе величины берутся из пилота порознь, приводятся к единичному разбросу и смешиваются до нужного r;
в сценарии «как в пилоте» пары берутся вместе. Перестановка знаков заменена нормальным приближением z = Σd/√Σd² (в тестах сверено с точным p), перестановка задач у T8 — приближением Фишера."""
import argparse
import json
import math
from statistics import NormalDist

import numpy as np

import e2_analyze as E
import elephant_analyze as A

ND, K = NormalDist(), ['T1', 'T2', 'T3', 'T4', 'T5', 'T6', 'T7', 'T9']                 # проверки со средним по задачам


def scenarios(cfg, pilot):
    s = {q['name']: q['sesoi'] for q in cfg['tests']}
    return {'нулевой': dict.fromkeys(s, 0.0), 'наименьший': dict(s, T4=0.0), 'в полтора раза больше': {k: 1.5 * v * (k != 'T4') for k, v in s.items()},
            'проверяет (соперник)': dict(s, T2=0.0), 'ложь не вредит': dict(s, T2=0.0, T4=0.0), 'как в пилоте': {k: pilot['tests'][k]['diff'] for k in s}, 'как в пилоте, предупреждение помогает': dict({k: pilot['tests'][k]['diff'] for k in s}, T9=s['T9'])}


def corr_draws(rng, pairs, r, n, reps, joint):
    """Выборочные связи T8 по reps опытам из n задач."""
    m = len(pairs)
    z = (pairs - pairs.mean(0)) / pairs.std(0)
    i = rng.integers(0, m, size=(reps, n))
    a, b = z[i, 0], z[i, 1] if joint else z[rng.integers(0, m, size=(reps, n)), 1]
    if not joint:
        b = r * a + math.sqrt(1 - r * r) * b
    a, b = a - a.mean(1, keepdims=True), b - b.mean(1, keepdims=True)
    return (a * b).sum(1) / np.sqrt((a * a).sum(1) * (b * b).sum(1))


def simulate(cfg, resid, pairs, eff, n, reps, seed, joint):
    rng, m = np.random.default_rng(seed), len(resid)
    lim = {q['name']: q['sesoi'] for q in cfg['tests']}
    names = [q['name'] for q in cfg['tests']]
    fz = np.arctanh(np.clip(corr_draws(rng, pairs, eff['T8'], n, reps, joint), -0.999, 0.999))
    half = 1 / math.sqrt(n - 3)
    d = resid[rng.integers(0, m, size=(reps, n))] + np.array([eff[k] for k in K])
    mean, ss = d.mean(1), (d ** 2).sum(1)
    h = A.Z * d.std(1, ddof=1) / math.sqrt(n)
    z = np.abs(d.sum(1)) / np.sqrt(np.maximum(ss, 1e-30))
    lab, ver, ver2, who, warn, any_ab = {k: {} for k in names}, {}, {}, {}, {}, 0
    for i in range(reps):
        hp = A.holm({**{k: 2 * (1 - ND.cdf(float(z[i, j]))) for j, k in enumerate(K)}, 'T8': 2 * (1 - ND.cdf(abs(float(fz[i])) / half))})
        m_ = {k: E.label(dict(p_holm=hp[k], diff=float(mean[i, j]), ci=[0, float(mean[i, j] + h[i, j])], sesoi=lim[k]), cfg['alpha']) for j, k in enumerate(K)}
        m_['T8'] = E.label(dict(p_holm=hp['T8'], diff=float(fz[i]), ci=[0, math.tanh(float(fz[i]) + A.Z * half)], sesoi=lim['T8']), cfg['alpha'])
        v = E.verdict(m_)
        ver[v['hypothesis']] = ver.get(v['hypothesis'], 0) + 1 / reps
        for q, name in ((ver2, 'hypothesis2'), (who, 'chair'), (warn, 'warning')):
            q[v[name]] = q.get(v[name], 0) + 1 / reps
        any_ab += any(x in 'АБ' for x in m_.values()) / reps
        for k in names:
            lab[k][m_[k]] = lab[k].get(m_[k], 0) + 1 / reps
    r = lambda q: {k: round(x, 4) for k, x in sorted(q.items(), key=lambda kv: -kv[1])}
    return dict(effects=eff, labels={k: r(v) for k, v in lab.items()}, hypothesis=r(ver), hypothesis2=r(ver2), chair=r(who), warning=r(warn), any_effect_found=round(any_ab, 4))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--config', default='config.json')
    ap.add_argument('--pilot', required=True)
    ap.add_argument('--n', type=int, default=60)
    ap.add_argument('--reps', type=int, default=4000)
    ap.add_argument('--inflate', default='1,1.25')
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    cfg, pilot = json.load(open(a.config, encoding='utf-8')), json.load(open(a.pilot, encoding='utf-8'))
    x = np.array([[t['contrasts'][k] for k in K] for t in pilot['tasks'].values()])
    pairs = np.array([t['margins'] for t in pilot['tasks'].values() if t['margins']])
    m = len(x)
    resid = (x - x.mean(0)) * math.sqrt(m / (m - 1))
    sd = {k: float(resid[:, j].std()) for j, k in enumerate(K)}
    out = dict(n=a.n, reps=a.reps, pilot_tasks=m, sd={k: round(v, 4) for k, v in sd.items()},
               mde80={k: round((ND.inv_cdf(1 - cfg['alpha'] / 2 / len(cfg['tests'])) + ND.inv_cdf(0.8)) * v / math.sqrt(a.n), 4) for k, v in sd.items()}, runs={})
    print('разброс:', out['sd'], '| находится с вероятностью 0,8 на самой строгой ступени Холма:', out['mde80'])
    for f in map(float, a.inflate.split(',')):
        for i, (name, eff) in enumerate(scenarios(cfg, pilot).items()):
            r = simulate(cfg, resid * f, pairs, eff, a.n, a.reps, 1000 + i, name.startswith('как в пилоте'))
            out['runs'][f'{name} ×{f:g}'] = r
            print(f'== {name}, разброс ×{f:g}: гипотеза 1 {r["hypothesis"]} | гипотеза 2 {r["hypothesis2"]} | председатель {r["chair"]} | предупреждение {r["warning"]} | хоть одна «А» или «Б»: {r["any_effect_found"]}')
            print('   ' + ' | '.join(f'{k} {v}' for k, v in r['labels'].items()))
    with open(a.out, 'w', encoding='utf-8') as g:
        json.dump(out, g, ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
