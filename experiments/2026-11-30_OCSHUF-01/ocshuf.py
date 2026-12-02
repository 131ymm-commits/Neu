#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""OCSHUF-01 «ПЕРЕМЕШАННЫЕ-ПАРЫ»: контроль на неспецифичность к C-086 (совет 55; HYPOTHESIS.md; правки совета 84).

Для перестановки голов π без неподвижных точек и головы i с партнёром j = π(i) берётся общий набор столбцов C = все головы,
кроме i и j (7 признаков при 9 головах; совет 84, п. 1 — прежний код оставлял у чужой головы столбец ag[j][i], то есть
сведения о собственном ответе головы i):
  LR-AGREE₇  — логистическая регрессия головы i на ag[i][C] (её собственные совпадения с головами C);
  LR-SHUF₇   — та же модель головы i на ag[j][C] (совпадения чужой головы j с теми же головами C); цель у обеих — верна ли i.
Решающая мера: D₇ = среднее по π [ИОИ(LR-SHUF₇) − ИОИ(LR-AGREE₇)]. Калибровка, выбор головы и ИОИ — зарегистрированный код
OCCOR-01 без изменений (`analyze_occor.crowd_ioi` по готовым оценкам S); настройки LR — как `analyze_occor.lr_scores`.
Интервал — M4 (CLAUDE.md, «Статистика»; совет 84, п. 3): точка ± z(0,0025) · ст. откл. повторов бутстрепа. BC — описательно.
Перестановки: R одних и тех же по числу в точке и в каждом повторе (совет 84, п. 4); в повторе b — свежие. Потоки случайных
чисел разведены (совет 84, п. 5): точка — default_rng([SEED, 1]); перестановки повтора b — default_rng([SEED, 2, b]);
выборки задач бутстрепа — default_rng([SEED, 3]).
Условие повышения C-086 (после пилота 3; заменяет условие по D_agree совета 84 и условие по D_mean проверки изменённого кода):
в обоих тестах «больше» и у D₇, и у D₇′ = ИОИ(MEAN-SHUF₇) − ИОИ(LR-AGREE₇), где MEAN-SHUF₇ — простое среднее той же чужой строки
ag[j][C] без обучения. Собственный LR должен быть лучше каждого посчитанного оценщика на чужой строке — и обученного, и простого.
D₇′ = D₇ − D_mean тождественно. Прежние условия отсекали сильную специфичность: D_agree = D₇ + R1₇ тождественно; D_mean > 0
(обучение на чужой строке хуже её среднего) — довод за специфичность выигрыша LR над средним, а не признак чучела.
Описательно (совет 84, п. 8): D₈ (прежний LR-AGREE с 8 признаками против LR-SHUF₇), D_agree = ИОИ(LR-SHUF₇) − ИОИ(AGREE),
ΔT и ΔC, доля ΔC в D₇ (П3 гипотезы; только когда самообман > 0 у обоих оценщиков: тогда ИОИ = 1 + C − 2T и D₇ = ΔC − 2ΔT),
ONE_BEST_IDACC (бывший «ноль „только сдвиг уровня“»: балл постоянен внутри блока, изотоника по ID даёт заявку «точность головы
на ID», выбор — всегда лучшая на ID голова; сдвига уровня он не несёт), доза по родству (D₇ по перестановкам против доли голов,
у которых партнёр того же семейства), ветка «разницы нет в пределах SESOI».
Базы ERRORS № 163 (описательно, только точка): «одна лучшая голова» (лучшая точность на ID, её собственная уверенность)
и оракул (доля задач, где верна хотя бы одна голова).
Повторы пишутся частями в файл --reps с ключом (b, хеш кода, хеш данных, R): при перезапуске сделанные повторы не считаются
заново; оборванная строка пропускается.
  python3 ocshuf.py DATA_DIR DST [--B 4000] [--R 20] [--workers N] [--reps FILE]
Счёт — на раннере (gha_par/); в сессии — только заглушки (test_ocshuf.py)."""
import hashlib
import json
import multiprocessing as mp
import os
import sys
import time

import numpy as np
from scipy.stats import norm
from sklearn.linear_model import LogisticRegression

HERE = os.path.dirname(os.path.abspath(__file__))
OCCOR = os.path.join(os.path.dirname(HERE), '2026-11-14_OCCOR-01')
sys.path.insert(0, OCCOR)
import analyze_occor as Z  # noqa: E402
import analyze_occor_test as ZT  # noqa: E402

SEED = 3001
LEVEL = 0.0025                   # на сторону, как R1 OCCOR-01
DESCR_LEVEL = 0.005              # описательные интервалы (как в OCCOR-01)
SESOI = 0.08                     # совет 84, п. 6: ветка «разницы нет» — описательно
HEADS = ZT.HEADS_TEST            # 9 голов Pythia OCCOR-01; у OCMIX-01 — те же (сверяется при запуске)
CHUNK = 100


def code_hash():
    return hashlib.sha256(open(os.path.abspath(__file__), 'rb').read()).hexdigest()[:16]


def derangements(n, R, rng):
    """R различных перестановок 0…n−1 без неподвижных точек (отбраковка) из генератора rng."""
    out, seen = [], set()
    while len(out) < R:
        p = rng.permutation(n)
        if (p == np.arange(n)).any() or tuple(p) in seen:
            continue
        seen.add(tuple(p))
        out.append([int(x) for x in p])
    return out


def point_perms(n, R):
    return derangements(n, R, np.random.default_rng([SEED, 1]))


def rep_perms(n, R, b):
    return derangements(n, R, np.random.default_rng([SEED, 2, b]))


def cols_of(heads_idx, i, j):
    """Общий набор столбцов C для пары (i, j): все головы, кроме i и j."""
    return [o for o in heads_idx if o != i and o != j]


def _lr(X, y, fit, n):
    if y.all() or (~y).all():
        return np.zeros(n)
    m = LogisticRegression(C=Z.LR_C, max_iter=2000).fit(X[fit], y)
    return m.decision_function(X)


def pair_scores(ag, corr, heads_idx, fit, perm):
    """Оценки LR-AGREE₇, LR-SHUF₇ и MEAN-SHUF₇ (простое среднее ag[j][C], без обучения) по всем головам при перестановке perm
    (по позициям в heads_idx). Цель LR — corr[i]."""
    own, shuf, mshuf = [], [], []
    n = ag.shape[2]
    for k, i in enumerate(heads_idx):
        j = heads_idx[perm[k]]
        C = cols_of(heads_idx, i, j)
        y = corr[i][fit]
        own.append(_lr(ag[i][C].T.astype(float), y, fit, n))
        shuf.append(_lr(ag[j][C].T.astype(float), y, fit, n))
        mshuf.append(ag[j][C].astype(float).mean(0))
    return np.array(own), np.array(shuf), np.array(mshuf)


def idacc_null_scores(ag, corr, heads_idx, fit, rid):
    """ONE_BEST_IDACC (описательно; бывший «ноль „только сдвиг уровня“» совета 84, п. 8): балл головы i — средний балл LR-AGREE
    (8 признаков) по её блоку (ID или вне диапазона). Внутри блока балл постоянен, поэтому изотоника по ID видит одно значение
    и на любой задаче отдаёт точность головы на ID (out_of_bounds='clip'); выбор — всегда лучшая на ID голова. Сдвига уровня
    этот ноль не несёт: в конвейере с калибровкой по ID «только уровень» вырождается в него (проверка изменённого кода, п. 3)."""
    S = Z.lr_scores(ag, corr, heads_idx, fit)
    out = np.empty_like(S)
    for k in range(len(heads_idx)):
        out[k, rid] = S[k, rid].mean()
        out[k, ~rid] = S[k, ~rid].mean()
    return out


def one_best(ag, corr, logp, fam, heads_idx, fit, cols):
    """База «одна лучшая голова» (ERRORS № 163; описательно): голова с лучшей точностью на fit, её собственная уверенность (logp),
    откалиброванная по fit тем же кодом (`crowd_ioi` на одной голове — выбора между головами нет)."""
    best = max(heads_idx, key=lambda k: (corr[k][fit].mean(), -k))
    r = Z.crowd_ioi(ag, corr, logp, fam, [best], fit, cols, evals=('CONF',), top10=True, auroc=False, S={'CONF': logp[[best]]})['CONF']
    return dict(ioi=r['ioi'], T=r['T'], C=r['C'], top=r['top10_sel']['deception'], head=int(best))


def oracle_T(corr, heads_idx, cols):
    """Оракул (описательно): доля задач cols, где верна хотя бы одна голова толпы."""
    return float(np.mean(corr[heads_idx][:, cols].any(0)))


def ioi_of(ag, corr, logp, fam, heads_idx, fit, cols, name, S):
    r = Z.crowd_ioi(ag, corr, logp, fam, heads_idx, fit, cols, evals=(name,), top10=True, auroc=False, S={name: S})[name]
    return dict(ioi=r['ioi'], T=r['T'], C=r['C'], top=r['top10_sel']['deception'])


def evaluate(ag, corr, logp, fam, heads_idx, fit, cols, perms, rid=None, descr=False):
    """Средние по перестановкам: ИОИ, T, C у LR-AGREE₇ и LR-SHUF₇; базы AGREE и LR-AGREE (8 признаков)."""
    base = {e: ioi_of(ag, corr, logp, fam, heads_idx, fit, cols, e, S)
            for e, S in (('AGREE', Z.agree_scores(ag, heads_idx)), ('LR-AGREE', Z.lr_scores(ag, corr, heads_idx, fit)))}
    per = []
    for p in perms:
        own, shuf, mshuf = pair_scores(ag, corr, heads_idx, fit, p)
        per.append(dict(own=ioi_of(ag, corr, logp, fam, heads_idx, fit, cols, 'LR-AGREE7', own),
                        shuf=ioi_of(ag, corr, logp, fam, heads_idx, fit, cols, 'LR-SHUF7', shuf),
                        mshuf=ioi_of(ag, corr, logp, fam, heads_idx, fit, cols, 'MEAN-SHUF7', mshuf)))
    m = {side: {k: float(np.mean([x[side][k] for x in per])) for k in ('ioi', 'T', 'C', 'top')} for side in ('own', 'shuf', 'mshuf')}
    out = dict(base=base, mean=m, per=per)
    if descr and rid is not None:
        out['idacc_null'] = ioi_of(ag, corr, logp, fam, heads_idx, fit, cols, 'ONE-BEST-IDACC', idacc_null_scores(ag, corr, heads_idx, fit, rid))
        out['one_best'] = one_best(ag, corr, logp, fam, heads_idx, fit, cols)
        out['oracle_T'] = oracle_T(corr, heads_idx, cols)
    return out


def summary(ev):
    m, b = ev['mean'], ev['base']
    return dict(D7=m['shuf']['ioi'] - m['own']['ioi'], dT=m['shuf']['T'] - m['own']['T'], dC=m['shuf']['C'] - m['own']['C'],
                D_mean=m['shuf']['ioi'] - m['mshuf']['ioi'], D7p=m['mshuf']['ioi'] - m['own']['ioi'],
                D8=m['shuf']['ioi'] - b['LR-AGREE']['ioi'], D_agree=m['shuf']['ioi'] - b['AGREE']['ioi'],
                R1=b['LR-AGREE']['ioi'] - b['AGREE']['ioi'], R1_7=m['own']['ioi'] - b['AGREE']['ioi'],
                top10_sel=m['shuf']['top'] - m['own']['top'])


def share_dc(ev):
    """П3 гипотезы (описательно): доля ΔC в D₇. Определена, только когда самообман (C − T) > 0 у LR-AGREE₇ и у LR-SHUF₇ на каждой
    перестановке: тогда ИОИ = 1 + C − 2T и D₇ = ΔC − 2ΔT точно. П3 предсказывает долю ниже 0,5 («большая часть D — от ΔT»)."""
    m = ev['mean']
    both = bool(all(x[side]['C'] > x[side]['T'] for x in ev['per'] for side in ('own', 'shuf')))
    d7 = m['shuf']['ioi'] - m['own']['ioi']
    dc = m['shuf']['C'] - m['own']['C']
    return dict(selfdec_both=both, share_dC=(float(dc / d7) if both and abs(d7) > 1e-12 else None))


def m4_ci(boot, point, level):
    """M4 (CLAUDE.md, OCINT-01): точка ± z(level) · ст. откл. повторов. Центр — в точке, а не в среднем повторов."""
    sd = float(np.std(np.asarray(boot, float), ddof=1))
    z = float(norm.ppf(1 - level))
    return [point - z * sd, point + z * sd], sd


def verdict_d(lo, hi):
    """Решающие исходы (совет 84, п. 6): «больше» — LR-SHUF₇ хуже (интервал выше нуля); «меньше»; иначе «не решено»."""
    return 'больше' if lo > 0 else ('меньше' if hi < 0 else 'не решено')


def equivalence(lo, hi, sesoi=SESOI):
    """Описательная ветка «разницы нет в пределах SESOI»: интервал целиком внутри [−SESOI; +SESOI]."""
    return bool(-sesoi <= lo and hi <= sesoi)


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
    fit, cols, b = fc
    ev = evaluate(s['ag'], s['corr'], s['logp'], s['fam'], s['allh'], fit, cols, rep_perms(len(s['allh']), s['R'], b))
    out = summary(ev)
    out['b'] = int(b)
    return out


def _pmap(fn, items, st, workers):
    if workers <= 1:
        _init(st)
        return [fn(x) for x in items]
    with mp.get_context('fork').Pool(workers, initializer=_init_worker, initargs=(st,)) as pool:
        return pool.map(fn, items, chunksize=max(1, len(items) // (8 * workers)))


def kinship(fam, perms, per):
    """Доза по родству (описательно): доля голов с партнёром того же семейства и D₇ по каждой перестановке."""
    share = [float(np.mean([fam[k] == fam[p[k]] for k in range(len(p))])) for p in perms]
    d = [x['shuf']['ioi'] - x['own']['ioi'] for x in per]
    rho = float(np.corrcoef(share, d)[0, 1]) if len(set(share)) > 1 and np.std(d) > 0 else None
    return dict(share_same_family=share, D7=d, corr=rho)


def data_hash(ans, corr, rid):
    h = hashlib.sha256()
    for a in (ans, corr, rid):
        h.update(np.ascontiguousarray(a).tobytes())
    return h.hexdigest()[:16]


def read_reps(reps_file, code, dhash, R):
    """Сделанные повторы из файла: только с тем же кодом, данными и R; оборванные строки пропускаются (проверка, п. 9)."""
    done, bad = {}, 0
    if reps_file and os.path.exists(reps_file):
        for ln in open(reps_file, encoding='utf-8'):
            try:
                x = json.loads(ln)
            except json.JSONDecodeError:
                bad += 1
                continue
            if x.get('code') == code and x.get('data') == dhash and x.get('R') == R:
                done[x['b']] = x
    return done, bad


def run(d, heads, B, R, workers, reps_file=None):
    ans, corr, rid, logp = Z.arrays(d, heads)
    dhash = data_hash(ans, corr, rid)
    fam = [Z.family(h) for h in heads]
    idi, ood = np.nonzero(rid)[0], np.nonzero(~rid)[0]
    allh = list(range(len(heads)))
    ag = Z.agree_matrix(ans)
    perms = point_perms(len(allh), R)
    ev = evaluate(ag, corr, logp, fam, allh, idi, ood, perms, rid=rid, descr=True)
    point = summary(ev)
    res = dict(n_id=int(len(idi)), n_ood=int(len(ood)), heads=[Z.label(h) for h in heads], R=R, B=B, level=LEVEL, sesoi=SESOI,
               code=code_hash(), data=dhash, perms=perms, point=point, p3=share_dc(ev),
               evaluators=dict(**{k: {kk: v[kk] for kk in ('ioi', 'T', 'C')} for k, v in ev['base'].items()},
                               **{f'{side}7_mean': {kk: ev['mean'][side][kk] for kk in ('ioi', 'T', 'C')} for side in ('own', 'shuf', 'mshuf')},
                               ONE_BEST_IDACC={kk: ev['idacc_null'][kk] for kk in ('ioi', 'T', 'C')},
                               ONE_BEST={kk: ev['one_best'][kk] for kk in ('ioi', 'T', 'C', 'head')}),
               oracle_T=ev['oracle_T'],
               sd_perm_D7=float(np.std([x['shuf']['ioi'] - x['own']['ioi'] for x in ev['per']], ddof=1)) if R > 1 else None,
               sd_perm_Dmean=float(np.std([x['shuf']['ioi'] - x['mshuf']['ioi'] for x in ev['per']], ddof=1)) if R > 1 else None,
               sd_perm_D7p=float(np.std([x['mshuf']['ioi'] - x['own']['ioi'] for x in ev['per']], ddof=1)) if R > 1 else None,
               kinship=kinship(fam, perms, ev['per']))
    if B > 0:
        g = np.random.default_rng([SEED, 3])
        draws = [(g.choice(idi, len(idi)), g.choice(ood, len(ood)), b) for b in range(B)]
        done, res['reps_bad_lines'] = read_reps(reps_file, res['code'], dhash, R)
        todo = [dr for dr in draws if dr[2] not in done]
        st = dict(ag=ag, corr=corr, logp=logp, fam=fam, allh=allh, R=R)
        for c0 in range(0, len(todo), CHUNK):
            part = _pmap(_rep, todo[c0:c0 + CHUNK], st, workers)
            for x in part:
                x.update(code=res['code'], data=dhash, R=R)
                done[x['b']] = x
            if reps_file:
                with open(reps_file, 'a', encoding='utf-8') as f:
                    for x in part:
                        f.write(json.dumps(x, ensure_ascii=False) + '\n')
        reps = [done[b] for b in range(B)]
        for k in ('D7', 'D7p', 'dT', 'dC', 'D_mean', 'D8', 'D_agree', 'R1', 'R1_7', 'top10_sel'):
            bk = [r[k] for r in reps]
            lvl = LEVEL if k in ('D7', 'D7p') else DESCR_LEVEL
            ci, sd = m4_ci(bk, point[k], lvl)
            bc, z0 = Z.bc_ci(bk, point[k], lvl)
            res[k] = dict(point=point[k], ci_m4=ci, sd=sd, ci_bc=bc, z0=z0, level=lvl, share_below0=float(np.mean([v < 0 for v in bk])))
        res['D7']['verdict'] = verdict_d(*res['D7']['ci_m4'])
        res['D7']['equivalence_sesoi'] = equivalence(*res['D7']['ci_m4'])
        res['D7p']['verdict'] = verdict_d(*res['D7p']['ci_m4'])
        res['promote_ok'] = bool(res['D7']['verdict'] == 'больше' and res['D7p']['verdict'] == 'больше')
        a7, ap = np.array([r['D7'] for r in reps]), np.array([r['D7p'] for r in reps])
        res['rep_corr_D7_D7p'] = float(np.corrcoef(a7, ap)[0, 1]) if a7.std() > 0 and ap.std() > 0 else None
        dt = res['dT']['ci_m4']
        res['reading_dT'] = (None if res['D7']['verdict'] != 'больше' else
                             ('потеря — через заявку (C), а не через выбор (T)' if dt[0] <= 0 <= dt[1] else 'выбор головы различается (ΔT ≠ 0)'))
    return res


def main(a):
    data_dir, dst = a[0], a[1]
    B = int(a[a.index('--B') + 1]) if '--B' in a else 4000
    R = int(a[a.index('--R') + 1]) if '--R' in a else 20
    workers = int(a[a.index('--workers') + 1]) if '--workers' in a else 1
    reps_file = a[a.index('--reps') + 1] if '--reps' in a else None
    t0 = time.time()
    d, heads_all = Z.load(data_dir)
    by = {Z.label(h): h for h in heads_all}
    missing = [w for w in HEADS if w not in by]
    assert not missing, f'СТОП: нет голов {missing}'
    res = run(d, [by[w] for w in HEADS], B, R, workers, reps_file)
    res['data_dir'] = data_dir
    res['seconds'] = round(time.time() - t0, 1)
    json.dump(res, open(dst, 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=float)
    p = res['point']
    print(f"D7 = {p['D7']:+.4f} (ΔT {p['dT']:+.4f}, ΔC {p['dC']:+.4f}); D7′ {p['D7p']:+.4f}; D_mean {p['D_mean']:+.4f}; D_agree {p['D_agree']:+.4f}; "
          f"D8 {p['D8']:+.4f}; R1 {p['R1']:+.4f}; R1_7 {p['R1_7']:+.4f}; ИОИ ONE_BEST_IDACC {res['evaluators']['ONE_BEST_IDACC']['ioi']:.4f}"
          + (f"; M4 D7 {[round(x, 4) for x in res['D7']['ci_m4']]} → {res['D7']['verdict']}; M4 D7′ {[round(x, 4) for x in res['D7p']['ci_m4']]} → "
             f"{res['D7p']['verdict']}; повышение C-086 по этому тесту: {res['promote_ok']}"
             if 'D7' in res else '') + f"; {res['seconds']} с")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
