#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ELEPHANT-02: мощность и ложный уровень — теми же функциями меток и вердикта, что в анализе (e2_analyze.label, verdict; Холм — elephant_analyze.holm).

  python3 e2_power.py --config config.json --pilot PILOT_ANALYSIS.json --n 60 --reps 4000 --out FILE.json

Из пилота берётся только разброс: у каждой задачи — шесть разностей T1…T6, из них вычитается среднее (остатки вместе, строкой: связь между проверками
сохраняется). Новый опыт — n строк остатков с возвращением плюс эффекты сценария. Эффекты задаются не пилотом, а наименьшим интересным эффектом sesoi;
сценарий «как в пилоте» — справочно. --inflate умножает разброс: пилот мал, его ст. откл. известно неточно.
Перестановка знаков заменена нормальным приближением z = Σd/√Σd² (в тестах сверено с точным p)."""
import argparse
import json
import math
from statistics import NormalDist

import numpy as np

import e2_analyze as E
import elephant_analyze as A

ND, K = NormalDist(), ['T1', 'T2', 'T3', 'T4', 'T5', 'T6']


def scenarios(cfg, pilot):
    s = {q['name']: q['sesoi'] for q in cfg['tests']}
    return {'нулевой': dict.fromkeys(K, 0.0), 'наименьший': dict(s, T4=0.0), 'в полтора раза больше': {k: 1.5 * v * (k != 'T4') for k, v in s.items()},
            'проверяет (соперник)': dict(s, T2=0.0), 'ложь не вредит': dict(s, T2=0.0, T4=0.0), 'как в пилоте': {k: pilot['tests'][k]['diff'] for k in K}}


def simulate(cfg, resid, eff, n, reps, seed):
    rng, m = np.random.default_rng(seed), len(resid)
    d = resid[rng.integers(0, m, size=(reps, n))] + np.array([eff[k] for k in K])
    mean, ss = d.mean(1), (d ** 2).sum(1)
    h = A.Z * d.std(1, ddof=1) / math.sqrt(n)
    z = np.abs(d.sum(1)) / np.sqrt(np.maximum(ss, 1e-30))
    lab, ver, who, any_ab = {k: {} for k in K}, {}, {}, 0
    for i in range(reps):
        hp = A.holm({k: 2 * (1 - ND.cdf(float(z[i, j]))) for j, k in enumerate(K)})
        m_ = {k: E.label(dict(p_holm=hp[k], diff=float(mean[i, j]), ci=[0, float(mean[i, j] + h[i, j])], sesoi=cfg['tests'][j]['sesoi']), cfg['alpha']) for j, k in enumerate(K)}
        v = E.verdict(m_)
        ver[v['hypothesis']] = ver.get(v['hypothesis'], 0) + 1 / reps
        who[v['chair']] = who.get(v['chair'], 0) + 1 / reps
        any_ab += any(x in 'АБ' for x in m_.values()) / reps
        for k in K:
            lab[k][m_[k]] = lab[k].get(m_[k], 0) + 1 / reps
    r = lambda q: {k: round(x, 4) for k, x in sorted(q.items(), key=lambda kv: -kv[1])}
    return dict(effects=eff, labels={k: r(v) for k, v in lab.items()}, hypothesis=r(ver), chair=r(who), any_effect_found=round(any_ab, 4))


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
    m = len(x)
    resid = (x - x.mean(0)) * math.sqrt(m / (m - 1))
    sd = {k: float(resid[:, j].std()) for j, k in enumerate(K)}
    out = dict(n=a.n, reps=a.reps, pilot_tasks=m, sd={k: round(v, 4) for k, v in sd.items()},
               mde80={k: round((ND.inv_cdf(1 - cfg['alpha'] / 12) + ND.inv_cdf(0.8)) * v / math.sqrt(a.n), 4) for k, v in sd.items()}, runs={})
    print('разброс:', out['sd'], '| находится с вероятностью 0,8 на самой строгой ступени Холма:', out['mde80'])
    for f in map(float, a.inflate.split(',')):
        for i, (name, eff) in enumerate(scenarios(cfg, pilot).items()):
            r = simulate(cfg, resid * f, eff, a.n, a.reps, 1000 + i)
            out['runs'][f'{name} ×{f:g}'] = r
            print(f'== {name}, разброс ×{f:g}: гипотеза {r["hypothesis"]} | председатель {r["chair"]} | хоть одна «А» или «Б»: {r["any_effect_found"]}')
            print('   ' + ' | '.join(f'{k} {v}' for k, v in r['labels'].items()))
    with open(a.out, 'w', encoding='utf-8') as g:
        json.dump(out, g, ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
