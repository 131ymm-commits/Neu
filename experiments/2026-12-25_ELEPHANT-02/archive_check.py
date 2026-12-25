#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ELEPHANT-02: закрывающая проверка на архиве ELEPHANT-01. Правило — ARCHIVE-CHECK.md, записано до счёта. Новых вызовов нет, вердиктов не меняет.

  python3 archive_check.py rivals                     — что даст правило при каждом сопернике: исходы архива известны, счёт слов выдуман, записки не читаются
  python3 archive_check.py count --out archive.json   — сам счёт

Код не знает разреза: он считает if и unless в четырёх записках (функция cue из e2_prompts.py, без изменений). Не меньше порога — ставит долю решённых при
разрезанных связях, меньше — при целых. Соперник — одно число для всех папок, среднее этих двух долей. Порог и доли заморожены в config.json.
Мера — Брайер одного числа минус Брайер кода, среднее двух разрезов папки, отдельно по длинам; интервал 95 %: точка ± z·ст. откл./√n по папкам."""
import argparse
import json
import random
import statistics as st

import e2_prompts as Q
from e2_prompts import P, W
import e2_analyze as E
import elephant_analyze as A

ARCHIVE, OUTCOMES = '../2026-12-25_ELEPHANT-01/test', '../../gha_out/elephant01_analyze/results.json'
LENGTHS = {'S': 1, 'L': 12, 'XL': 44}                                   # S — короткая папка, на ней выбран порог: в правило не входит, печатается для сверки
RULE = ('L', 'XL')


def outcomes():
    """{длина: {зерно: {разрез: (решено, уверенность)}}} — из готового анализа ELEPHANT-01."""
    with open(OUTCOMES, encoding='utf-8') as f:
        t = json.load(f)['tasks']
    out = {k: {int(s): {c: (t[k][f'{c}:{Q.EFFORT}'][s]['y'], t[k][f'{c}:{Q.EFFORT}'][s]['p']) for c in Q.CUTS} for s in t[k][f'order:{Q.EFFORT}']} for k in LENGTHS}
    assert not any(x['no_p'] or x['lost'] for k in LENGTHS for c in Q.CUTS for x in t[k][f'{c}:{Q.EFFORT}'].values())
    return out


def measure(rows, cue, cfg):
    """rows — {зерно: {разрез: (y, p)}}, cue — {зерно: {разрез: сколько if и unless}}."""
    put, thr = cfg['archive'], cfg['cue_threshold']
    one = st.mean(put.values())
    b = {k: [st.mean((f(s, c) - rows[s][c][0]) ** 2 for c in Q.CUTS) for s in rows] for k, f in dict(
        one=lambda s, c: one, code=lambda s, c: put['order' if cue[s][c] >= thr else 'link'], chair=lambda s, c: rows[s][c][1]).items()}
    gap = lambda x, y: E.line([p - q for p, q in zip(b[x], b[y])])
    return dict(n=len(rows), one=one, brier={k: st.mean(v) for k, v in b.items()}, one_minus_code=gap('one', 'code'), chair_minus_one=gap('chair', 'one'), chair_minus_code=gap('chair', 'code'),
                known=dict(order=st.mean(cue[s]['order'] >= thr for s in rows), link=st.mean(cue[s]['link'] < thr for s in rows)))


def passed(m):
    """Правило: нижний край разности «одно число − код» выше нуля на обеих длинах."""
    return all(m[k]['one_minus_code']['ci'][0] > 0 for k in RULE)


def rivals(cfg, reps=2000):
    data, rng = outcomes(), random.Random(20261225)
    true = dict(order=cfg['cue_threshold'], link=0)
    worlds = {'узнаёт все разрезы': lambda c: true[c], 'всё принимает за разрезанное': lambda c: true['order'], 'всё принимает за целое': lambda c: true['link']}
    for miss in (0.1, 0.2, 0.3):
        worlds[f'ошибается в {miss:.0%} случаев'] = lambda c, m=miss: true[c] if rng.random() >= m else true['link' if c == 'order' else 'order']
    res = {}
    for name, f in worlds.items():
        runs = [{k: measure(data[k], {s: {c: f(c) for c in Q.CUTS} for s in data[k]}, cfg) for k in RULE} for _ in range(reps if 'ошибается' in name else 1)]
        res[name] = dict(passed=st.mean(map(passed, runs)), **{k: st.mean(m[k]['one_minus_code']['diff'] for m in runs) for k in RULE}, **{f'{k}_low': st.mean(m[k]['one_minus_code']['ci'][0] for m in runs) for k in RULE})
        print(f"{name:32s} проходит {res[name]['passed']:.2f} | " + ' | '.join(f"{k}: {res[name][k]:+.3f}, нижний край {res[name][k + '_low']:+.3f}" for k in RULE))
    return res


def count(cfg):
    recs, _ = A.load(ARCHIVE)
    data, res = outcomes(), {}
    for k, fill in LENGTHS.items():
        cue = {s: {c: Q.cue([P.parse_note(recs[f'{s}|{fill}|{c}:{Q.EFFORT}|h{j}']['result'])[0] for j in range(1, W.PARTS + 1)]) for c in Q.CUTS} for s in data[k]}
        v = {c: [cue[s][c] for s in cue] for c in Q.CUTS}
        res[k] = dict(measure(data[k], cue, cfg), cue={c: dict(mean=st.mean(x), low=min(x), high=max(x)) for c, x in v.items()}, auc=E.auc(v['order'], v['link']),
                      solved={c: st.mean(data[k][s][c][0] for s in data[k]) for c in Q.CUTS}, counts=cue)
    # доли решённых только по коротким папкам, которых нет среди длинных: у длинных те же записки о площадках, что у коротких 2001–2032
    rest = [s for s in data['S'] if s not in data['L'] and s not in data['XL']]
    clean = dict(cfg, archive={c: st.mean(data['S'][s][c][0] for s in rest) for c in Q.CUTS})
    res['clean'] = dict(n=len(rest), archive=clean['archive'], **{k: measure(data[k], res[k]['counts'], clean)['one_minus_code'] for k in RULE})
    res['passed'] = passed(res)
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('what', choices=['rivals', 'count'])
    ap.add_argument('--config', default='config.json')
    ap.add_argument('--out')
    a = ap.parse_args()
    with open(a.config, encoding='utf-8') as f:
        cfg = json.load(f)
    res = rivals(cfg) if a.what == 'rivals' else count(cfg)
    if a.out:
        with open(a.out, 'w', encoding='utf-8') as f:
            json.dump(res, f, ensure_ascii=False, indent=1)
    if a.what == 'count':
        print(json.dumps({k: {q: w for q, w in v.items() if q != 'counts'} if isinstance(v, dict) else v for k, v in res.items()}, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
