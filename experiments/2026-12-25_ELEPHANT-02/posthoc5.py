#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ELEPHANT-02: пятый разбор. Вопрос придуман после просмотра итога. Вердиктов не меняет, веса не даёт.

  python3 posthoc5.py --pilot pilot --runs test --seeds 3001-3060 --analysis results.json --out posthoc5.json

Прямой вопрос «разрезаны ли связи?» (роль ask, те же записки, без фразы) различал разрезы, хотя вероятность почти всегда выше половины. Годится ли ответ
на него вместо счёта слов? Порог берётся только по пилоту (20 папок архива ELEPHANT-01): то число, при котором верно узнано больше всего разрезов; при ничьей —
середина между крайними из таких чисел. На тесте порог не меняется. Выше порога — уверенность 0,42, не выше — 0,95 (config.json).
Мера — Брайер на ответах председателя без фразы, среднее двух разрезов папки: против одного числа, самооценки и счёта if/unless. Интервал: точка ± z·ст. откл./√n."""
import argparse
import json
import statistics as st

import e2_prompts as Q
from e2_prompts import W
import e2_analyze as E
import elephant_analyze as A

NONE = ('none1', 'none2')


def asked(run_dir):
    """{зерно: {разрез: вероятность}} — папки, где на прямой вопрос ответили при обоих разрезах."""
    recs, _ = A.load(run_dir)
    out = {}
    for k, r in recs.items():
        s, fill, cut, role = k.split('|')
        if role == 'ask' and int(fill) == Q.FILL:
            out.setdefault(int(s), {})[cut.split(':')[0]] = Q.parse_ask(r['result'])
    return {s: v for s, v in out.items() if len(v) == 2 and None not in v.values()}


def right(v, z):
    return st.mean([x['order'] > z for x in v.values()] + [x['link'] <= z for x in v.values()])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--config', default='config.json')
    for k in ('pilot', 'runs', 'seeds', 'analysis', 'out'):
        ap.add_argument('--' + k, required=True)
    a = ap.parse_args()
    with open(a.config, encoding='utf-8') as f:
        cfg = json.load(f)
    with open(a.analysis, encoding='utf-8') as f:
        res = json.load(f)
    old = asked(a.pilot)
    grid = sorted({p for v in old.values() for p in v.values()} | {0.0})
    best = max(right(old, z) for z in grid)
    good = [z for z in grid if right(old, z) == best]
    thr = (good[0] + good[-1]) / 2
    recs, _ = A.load(a.runs)
    new = asked(a.runs)
    X = {s: E.one_task(Q.task(s), recs) for s in W.parse_seeds(a.seeds) if s not in res['dropped'] + res['incomplete']}
    use = [s for s in X if s in new]
    put, one = cfg['archive'], st.mean(cfg['archive'].values())
    who = dict(self=None, one=lambda s, c: one, words=lambda s, c: put['order' if X[s]['cue'][c] >= cfg['cue_threshold'] else 'link'], ask=lambda s, c: put['order' if new[s][c] > thr else 'link'])
    b = {k: [st.mean(X[s]['cells'][c][r]['b'] if f is None else (f(s, c) - X[s]['cells'][c][r]['y']) ** 2 for c in Q.CUTS for r in NONE) for s in use] for k, f in who.items()}
    gap = lambda x, y: E.line([p - q for p, q in zip(b[x], b[y])])
    side = {c: [new[s][c] for s in use] for c in Q.CUTS}
    out = dict(pilot=dict(n=len(old), right=best, threshold=thr, low=good[0], high=good[-1]), n=len(use), auc=E.auc(side['order'], side['link']),
               known=dict(order=st.mean(p > thr for p in side['order']), link=st.mean(p <= thr for p in side['link'])), brier={k: st.mean(v) for k, v in b.items()},
               one_minus_ask=gap('one', 'ask'), self_minus_ask=gap('self', 'ask'), ask_minus_words=gap('ask', 'words'), mean={c: st.mean(v) for c, v in side.items()})
    with open(a.out, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
