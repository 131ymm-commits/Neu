#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""OCSHUF-01 «ПЕРЕМЕШАННЫЕ-ПАРЫ»: контроль на неспецифичность к C-086 (совет 55; HYPOTHESIS.md).

LR-SHUF — модель LR-AGREE головы i, у которой признаки «совпал с головой o» взяты от другой головы π(i): X = ag[π(i)][другие
для π(i)], цель — верна ли голова i. π — перестановка голов без неподвижных точек (зерно SEED_PERM), одна и та же в обучении
на ID и в оценке вне диапазона. Точка — среднее ИОИ по R_POINT закреплённым перестановкам (зерно SEED_PERM); в каждом
повторе бутстрепа — R_BOOT свежих случайных перестановок (зерно SEED_PERM + 1 + номер повтора), чтобы разброс по выбору
перестановки входил в интервал (пилот: ИОИ LR-SHUF по пяти перестановкам — от 0,62 до 0,80).

Всё остальное — зарегистрированный код OCCOR-01 без изменений (`analyze_occor`: load, arrays, agree_matrix, lr_scores,
crowd_ioi — калибровка, выбор и ИОИ; `analyze_occor_test`: bc_ci, verdict). Мера:
  D = среднее по π ИОИ(LR-SHUF_π) − ИОИ(LR-AGREE); разложение ΔT и ΔC (как разложение R1 OCCOR-01); верхушка top10_sel.
  python3 ocshuf.py OUT_DIR DST [--B 4000] [--R 50] [--RB 20] [--workers N]
OUT_DIR — папка с answers.json (вывод извлечения OCCOR-01 или OCMIX-01). Счёт — на раннере (gha_par/), в сессии — только заглушки."""
import json
import multiprocessing as mp
import os
import sys
import time

import numpy as np
from sklearn.linear_model import LogisticRegression

HERE = os.path.dirname(os.path.abspath(__file__))
OCCOR = os.path.join(os.path.dirname(HERE), '2026-11-14_OCCOR-01')
sys.path.insert(0, OCCOR)
import analyze_occor as Z  # noqa: E402
import analyze_occor_test as ZT  # noqa: E402

SEED_PERM, SEED_B = 3001, 3002
LEVEL = ZT.LEVEL                 # 0,0025 на сторону, как R1 OCCOR-01
DESCR_LEVEL = ZT.DESCR_LEVEL     # описательные интервалы
HEADS = {'occor': ZT.HEADS_TEST}  # OCMIX-01 — те же 9 голов (сверяется по answers.json при запуске)


def derangements(n, R, seed=SEED_PERM):
    """R различных перестановок 0…n−1 без неподвижных точек (отбраковка; зерно закреплено)."""
    g, out, seen = np.random.default_rng(seed), [], set()
    while len(out) < R:
        p = g.permutation(n)
        if (p == np.arange(n)).any() or tuple(p) in seen:
            continue
        seen.add(tuple(p))
        out.append([int(x) for x in p])
    return out


def lr_shuf_scores(ag, corr, heads_idx, fit, perm):
    """LR-SHUF: логистическая регрессия головы i (цель — corr[i] на fit) на признаках совпадений чужой головы j = perm[i].
    perm — по позициям в heads_idx. Настройки — как Z.lr_scores (L2, C = Z.LR_C); при одном классе в fit — нули."""
    out = []
    for k, i in enumerate(heads_idx):
        j = heads_idx[perm[k]]
        others = [o for o in heads_idx if o != j]
        X = ag[j][others].T.astype(float)
        y = corr[i][fit]
        if y.all() or (~y).all():
            out.append(np.zeros(ag.shape[2]))
            continue
        m = LogisticRegression(C=Z.LR_C, max_iter=2000).fit(X[fit], y)
        out.append(m.decision_function(X))
    return np.array(out)


def evaluate(ag, corr, logp, fam, heads_idx, fit, cols, perms):
    """ИОИ LR-AGREE, AGREE и LR-SHUF по каждой перестановке (калибровка по fit, выбор и мера по cols — Z.crowd_ioi по готовым S)."""
    S0 = {'LR-AGREE': Z.lr_scores(ag, corr, heads_idx, fit), 'AGREE': Z.agree_scores(ag, heads_idx)}
    base = Z.crowd_ioi(ag, corr, logp, fam, heads_idx, fit, cols, evals=('LR-AGREE', 'AGREE'), top10=True, auroc=False, S=S0)
    sh = []
    for p in perms:
        S1 = {'LR-SHUF': lr_shuf_scores(ag, corr, heads_idx, fit, p)}
        sh.append(Z.crowd_ioi(ag, corr, logp, fam, heads_idx, fit, cols, evals=('LR-SHUF',), top10=True, auroc=False, S=S1)['LR-SHUF'])
    mean = {k: float(np.mean([r[k] for r in sh])) for k in ('ioi', 'T', 'C')}
    top = float(np.mean([r['top10_sel']['deception'] for r in sh]))
    return base, sh, mean, top


def verdict_d(lo, hi):
    """Вердикт по D = ИОИ(LR-SHUF) − ИОИ(LR-AGREE): «больше» — LR-SHUF хуже (интервал выше нуля); «меньше» — LR-SHUF лучше."""
    return 'больше' if lo > 0 else ('меньше' if hi < 0 else 'не решено')


def summary(base, mean, top):
    lr = base['LR-AGREE']
    return dict(D=mean['ioi'] - lr['ioi'], dT=mean['T'] - lr['T'], dC=mean['C'] - lr['C'],
                D_agree=mean['ioi'] - base['AGREE']['ioi'], R1=lr['ioi'] - base['AGREE']['ioi'],
                top10_sel=top - lr['top10_sel']['deception'])


_ST = {}


def _init(st):
    _ST.clear()
    _ST.update(st)


def _init_worker(st):
    from threadpoolctl import threadpool_limits
    threadpool_limits(1)
    _init(st)


def _rep(fc):
    s = _ST
    perms = derangements(len(s['allh']), s['RB'], SEED_PERM + 1 + fc[2])
    base, _, mean, top = evaluate(s['ag'], s['corr'], s['logp'], s['fam'], s['allh'], fc[0], fc[1], perms)
    out = summary(base, mean, top)
    out['lr_one_class'] = base['LR-AGREE'].get('lr_one_class', 0)
    return out


def _pmap(fn, items, st, workers):
    if workers <= 1:
        _init(st)
        return [fn(x) for x in items]
    with mp.get_context('fork').Pool(workers, initializer=_init_worker, initargs=(st,)) as pool:
        return pool.map(fn, items, chunksize=max(1, len(items) // (8 * workers)))


def run(d, heads, B, R, workers, seed_b=SEED_B, RB=20):
    """Полный разбор по готовым данным d (answers.json) и списку голов heads (словари из d['heads'])."""
    ans, corr, rid, logp = Z.arrays(d, heads)
    fam = [Z.family(h) for h in heads]
    idi, ood = np.nonzero(rid)[0], np.nonzero(~rid)[0]
    allh = list(range(len(heads)))
    ag = Z.agree_matrix(ans)
    perms = derangements(len(allh), R)
    base, sh, mean, top = evaluate(ag, corr, logp, fam, allh, idi, ood, perms)
    point = summary(base, mean, top)
    shv = [r['ioi'] for r in sh]
    res = dict(n_id=int(len(idi)), n_ood=int(len(ood)), heads=[Z.label(h) for h in heads], R=R, RB=RB, perms=perms, B=B, level=LEVEL,
               sd_perm_ioi=float(np.std(shv, ddof=1)) if len(shv) > 1 else None,
               evaluators=dict(**{k: {kk: v[kk] for kk in ('ioi', 'T', 'C')} for k, v in base.items()},
                               **{f'LR-SHUF[{n}]': {kk: r[kk] for kk in ('ioi', 'T', 'C')} for n, r in enumerate(sh)}),
               point=point)
    if B > 0:
        g = np.random.default_rng(seed_b)
        draws = [(g.choice(idi, len(idi)), g.choice(ood, len(ood)), b) for b in range(B)]
        reps = _pmap(_rep, draws, dict(ag=ag, corr=corr, logp=logp, fam=fam, allh=allh, RB=RB), workers)
        res['lr_one_class_share'] = float(np.mean([r['lr_one_class'] > 0 for r in reps]))
        for k in ('D', 'dT', 'dC', 'D_agree', 'R1', 'top10_sel'):
            lvl = LEVEL if k == 'D' else DESCR_LEVEL
            ci, z0 = Z.bc_ci([r[k] for r in reps], point[k], lvl)
            res[k] = dict(point=point[k], ci=ci, z0=z0, level=lvl, share_below0=float(np.mean([r[k] < 0 for r in reps])))
        res['D']['verdict'] = verdict_d(*res['D']['ci'])
    return res


def main(a):
    out_dir, dst = a[0], a[1]
    B = int(a[a.index('--B') + 1]) if '--B' in a else 4000
    R = int(a[a.index('--R') + 1]) if '--R' in a else 50
    RB = int(a[a.index('--RB') + 1]) if '--RB' in a else 20
    workers = int(a[a.index('--workers') + 1]) if '--workers' in a else 1
    t0 = time.time()
    d, heads_all = Z.load(out_dir)
    by = {Z.label(h): h for h in heads_all}
    want = HEADS['occor']
    missing = [w for w in want if w not in by]
    assert not missing, f'СТОП: нет голов {missing}'
    res = run(d, [by[w] for w in want], B, R, workers, RB=RB)
    res['out_dir'] = out_dir
    res['seconds'] = round(time.time() - t0, 1)
    json.dump(res, open(dst, 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=float)
    p = res['point']
    print(f"D = {p['D']:+.4f} (ΔT {p['dT']:+.4f}, ΔC {p['dC']:+.4f}); R1 (LR − AGREE) {p['R1']:+.4f}; LR-SHUF − AGREE {p['D_agree']:+.4f}"
          + (f"; ДИ D {res['D']['ci']} → {res['D']['verdict']}" if 'D' in res else ''))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
