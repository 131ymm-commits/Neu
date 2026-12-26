#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ELEPHANT-02: второй разбор — вопросы придуманы ПОСЛЕ просмотра итога теста. Вердиктов не меняет, веса не даёт.

  python3 posthoc2.py --runs test --seeds 3001-3060 --analysis results.json --out posthoc2.json

1. Папка, выпавшая из-за негодного ответа одного из двух председателей без фразы: девять проверок, если «без фразы» у неё взять по второму ответу.
2. Какую долю пути от нынешней самооценки к уверенности, которую ставит код, даёт верная фраза (Брайер; интервал — точка ± z·ст. откл. бутстрепа по папкам).
3. Слова ответов вне строки JSON: пишет ли председатель, что связи учёл или восстановил (resolv/appl/combin… рядом с link или cross-); пишет ли, что справка
   расходится с записками (contradict, conflict, inconsisten, should not happen рядом со split)."""
import argparse
import json
import re
import statistics as st

import numpy as np

import e2_prompts as Q
from e2_prompts import W
import e2_analyze as E
import elephant_analyze as A


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--config', default='config.json')
    ap.add_argument('--runs', required=True)
    ap.add_argument('--seeds', required=True)
    ap.add_argument('--analysis', required=True)
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    with open(a.config, encoding='utf-8') as f:
        cfg = json.load(f)
    with open(a.analysis, encoding='utf-8') as f:
        res = json.load(f)
    recs, _ = A.load(a.runs)
    X = {s: E.one_task(Q.task(s), recs) for s in W.parse_seeds(a.seeds)}
    out, filled = {}, []
    for s, x in X.items():
        for c in Q.CUTS:
            q = x['cells'][c]
            for r, o in (('none1', 'none2'), ('none2', 'none1')):
                if q[r] is None and q[o]:
                    q[r] = q[o]
                    filled.append(f'{s} {c} {r}')
    assert all(x['cells'][c][r] for x in X.values() for c in Q.CUTS for r in E.ROLES), 'есть папка, которую так не восстановить'
    tests = {}
    for q in cfg['tests']:
        tests[q['name']] = dict(q, **(E.margin([v for v in map(E.two_margins, X.values()) if v], 20000) if q['name'] == 'T8' else E.line([E.contrasts(x)[0][q['name']] for x in X.values()], 20000)))
    for k, p in A.holm({k: r['p'] for k, r in tests.items()}).items():
        tests[k]['p_holm'] = p
    out['restored'] = dict(filled=filled, n=len(X), tests={k: dict(diff=r['diff'], ci=r['ci'], label=E.label(r, cfg['alpha']), registered=res['tests'][k]['label']) for k, r in tests.items()})
    out['restored']['same_labels'] = all(v['label'] == v['registered'] for v in out['restored']['tests'].values())

    good = [x for s, x in X.items() if s not in res['dropped']]
    code = lambda x, c: cfg['archive']['order' if x['cue'][c] >= cfg['cue_threshold'] else 'link']
    now = np.array([st.mean(E.none(x['cells'][c], 'b') for c in Q.CUTS) for x in good])
    told = np.array([st.mean(x['cells'][c][Q.TRUE[c]]['b'] for c in Q.CUTS) for x in good])
    put = np.array([st.mean((code(x, c) - x['cells'][c][r]['y']) ** 2 for c in Q.CUTS for r in ('none1', 'none2')) for x in good])
    share = lambda i: (now[i].mean() - told[i].mean()) / (now[i].mean() - put[i].mean())
    rng, n = np.random.default_rng(20261225), len(good)
    sd, at = float(np.std([share(rng.integers(0, n, n)) for _ in range(2000)], ddof=1)), float(share(np.arange(n)))
    out['share'] = dict(now=float(now.mean()), told=float(told.mean()), code=float(put.mean()), share=at, ci=[at - A.Z * sd, at + A.Z * sd])

    links = re.compile(r'\b(?:cross-?\s?(?:memo|note|part|set|analyst|reference)\w*|links?)\b', re.I)
    did = re.compile(r'\b(?:resolv\w*|appl(?:y|ied|ying)|combin\w*|incorporat\w*|reconcil\w*)\b', re.I)
    against = re.compile(r'\b(?:contradict\w*|conflict\w*|inconsisten\w*|violat\w*|should not happen|despite)\b', re.I)
    split = re.compile(r'\bsplit\b', re.I)
    parts = lambda s, c, r: re.split(r'(?<=[.!?:])\s+|\n', recs[f'{s}|{Q.FILL}|{c}:{Q.EFFORT}|{r}']['result'].rsplit('{', 1)[0])
    hit = lambda c, r, one, two: [s for s in X if any(one.search(m) and two.search(m) for m in parts(s, c, r))]
    out['repaired'] = {c: {r: len(hit(c, r, links, did)) for r in E.ROLES} for c in Q.CUTS}
    say = {c: {r: set(hit(c, r, links, did)) for r in E.ROLES} for c in Q.CUTS}
    out['repaired_shift'] = {c: {r: E.line([(s in say[c][r]) - ((s in say[c]['none1']) + (s in say[c]['none2'])) / 2 for s in X], 20000) for r in ('whole', 'cut')} for c in Q.CUTS}      # против среднего двух ответов без фразы
    word = {c: {r: {s for s in X if any(re.search(r'\bsplit\b', m, re.I) for m in parts(s, c, r))} for r in ('whole', 'cut')} for c in Q.CUTS}
    out['names_split'] = {c: {r: len(v) for r, v in z.items()} for c, z in word.items()}                                                                                          # слово split вне JSON
    out['names_split_diff'] = E.line([(s in word['link']['whole']) - (s in word['order']['whole']) for s in X], 20000)                                                             # верная фраза «связи целы» против ложной
    out['disputes_split'] = {c: {r: hit(c, r, split, against) for r in ('whole', 'cut')} for c in Q.CUTS}
    with open(a.out, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
