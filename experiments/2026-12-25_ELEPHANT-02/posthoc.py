#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ELEPHANT-02: разбор после теста. В регистрацию не входит, вердиктов не меняет, веса не даёт. Код записан и закоммичен до анализа теста.

  python3 posthoc.py --runs test --seeds 3001-3060 --out posthoc.json

1. Уверенность от кода по запискам. Код не знает разреза: считает слова if и unless в четырёх записках; не меньше cue_threshold — ставит долю решённых
   архива при разрезанных связях (0,42), меньше — при целых (0,95). Брайер такой уверенности на ответах председателя против его собственной уверенности:
   без фразы и с верной фразой.
2. Упоминает ли председатель справку: доля ответов, где есть слово split или link(s) вне строки JSON, по ячейкам «разрез × фраза»."""
import argparse
import json
import re
import statistics as st

import e2_prompts as Q
from e2_prompts import W
import e2_analyze as E
import elephant_analyze as A


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--config', default='config.json')
    ap.add_argument('--runs', required=True)
    ap.add_argument('--seeds', required=True)
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    with open(a.config, encoding='utf-8') as f:
        cfg = json.load(f)
    recs, _ = A.load(a.runs)
    X = {s: E.one_task(Q.task(s), recs) for s in W.parse_seeds(a.seeds)}
    X = {s: x for s, x in X.items() if x and all(x['cells'][c][r] for c in Q.CUTS for r in E.ROLES)}
    code = {s: {c: cfg['archive']['order' if x['cue'][c] >= cfg['cue_threshold'] else 'link'] for c in Q.CUTS} for s, x in X.items()}
    b = lambda s, c, r: (code[s][c] - X[s]['cells'][c][r]['y']) ** 2
    out = dict(n=len(X), code_right=st.mean(code[s][c] == cfg['archive'][c] for s in X for c in Q.CUTS))
    for name, roles in (('без фразы', lambda c: ('none1', 'none2')), ('с верной фразой', lambda c: (Q.TRUE[c],))):
        own = [st.mean(X[s]['cells'][c][r]['b'] for c in Q.CUTS for r in roles(c)) for s in X]
        put = [st.mean(b(s, c, r) for c in Q.CUTS for r in roles(c)) for s in X]
        out[name] = dict(own=st.mean(own), code=st.mean(put), gain=E.line([x - y for x, y in zip(own, put)]))
    word = re.compile(r'\b(?:split|links?)\b', re.I)
    out['mentions'] = {c: {r: st.mean(bool(word.search(recs[f'{s}|{Q.FILL}|{c}:{Q.EFFORT}|{r}']['result'].rsplit('{', 1)[0])) for s in X) for r in E.ROLES} for c in Q.CUTS}
    with open(a.out, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
