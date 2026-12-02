#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""OCSHUF-01: проверки на заглушках с известным знаком (до пилота; ворота CLAUDE.md, пп. 2 и 5; правки совета 84, п. 2).
  1. перестановки — без неподвижных точек, различные, закреплены зерном; потоки точки и повторов разные;
  2. набор столбцов C исключает и i, и j (утечка ag[j][i] — совет 84, п. 1);
  3. положительный контроль: мир «свои навыки» — D₇ > 0,02;
  4. отрицательный контроль: мир «стадо» — D₇ = 0;
  5. мутант «i не исключена у чужой головы» пойман: в мире «свои навыки» D₇ мутанта меньше на 0,02 (замер в сессии на зёрнах
     7, 8, 9: разница +0,32, +0,19, +0,21; мир «оракулы» для этого не годится — всегда верные головы выбираются на каждой задаче
     и ИОИ у всех оценщиков равен нулю);
  6. мутант «цель y взята от j» пойман: у всегда верной головы оценки — нули (один класс), у мутанта — нет;
  7. M4: центр интервала — точка, а не среднее повторов; полуширина — z · ст. откл.;
  8. исходы: «больше», «меньше», «не решено»; описательная ветка «разницы нет в пределах SESOI»;
  9. продолжение с места: повторный запуск с тем же файлом повторов даёт тот же итог и не считает повторы заново;
  10. база «одна лучшая голова» (ERRORS № 163) берёт голову с лучшей точностью на ID; оракул не ниже её T;
  11. (арбитр, п. 6) оценка MEAN-SHUF₇ — среднее ag[j][C], два мутанта пойманы;
  12. (проверка изменённого кода, пп. 3, 4, 8, 9; пилот 3) условие повышения — «больше» у D₇ и у D₇′ = MEAN-SHUF₇ − LR-AGREE₇,
      D₇′ = D₇ − D_mean тождественно, у D_mean порога нет;
      ONE_BEST_IDACC выбирает лучшую на ID голову (T как у неё); чтение ΔT — только при «больше»; доля ΔC — по тождеству
      D₇ = ΔC − 2ΔT; оборванная строка файла повторов пропускается; повторы от других данных не подхватываются.
  python3 test_ocshuf.py        печатает ✓/✗ и «провалов: N»."""
import os
import sys
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ocshuf as O  # noqa: E402

FAILS = []


def check(name, ok, info=''):
    print(('✓ ' if ok else '✗ ') + name + (f' — {info}' if info else ''))
    if not ok:
        FAILS.append(name)


def world(kind, n_id=500, n_ood=500, n_heads=6, seed=7):
    """Заглушка answers.json. 'pos': навыки голов разные, P(верно) = σ(навык − трудность), вне диапазона трудность выше; неверные
    ответы — из 12 отвлекающих чисел с головной склонностью. 'herd': один общий ответ на задачу. 'oracle': половина голов верна
    всегда, остальные — как в 'pos'."""
    g = np.random.default_rng(seed)
    n = n_id + n_ood
    diff = np.r_[g.normal(-1.0, 1.0, n_id), g.normal(0.8, 1.0, n_ood)]
    truth = g.integers(1000, 9999, n)
    problems = [dict(range='ID' if j < n_id else 'OOD', sum=int(truth[j])) for j in range(n)]
    skills = np.linspace(-0.5, 1.5, n_heads)
    pref = g.dirichlet(np.ones(12) * 0.5, n_heads)
    common_ok = g.random(n) < 1 / (1 + np.exp(diff))
    common_wrong = truth + 1 + g.integers(0, 12, n)
    heads = []
    for h in range(n_heads):
        rows = []
        for j in range(n):
            if kind == 'herd':
                ok = bool(common_ok[j])
                a = int(truth[j]) if ok else int(common_wrong[j])
            elif kind == 'oracle' and h % 2 == 0:
                ok, a = True, int(truth[j])
            else:
                ok = bool(g.random() < 1 / (1 + np.exp(-(skills[h] - diff[j]))))
                a = int(truth[j]) if ok else int(truth[j] + 1 + g.choice(12, p=pref[h]))
            rows.append(dict(answer=a, correct=ok, logp=-1.0))
        heads.append(dict(model=f'stub-{h % 3}', revision=f'r{h}', rows=rows))
    return dict(problems=problems, heads=heads)


def point(d, R=6):
    return O.run(d, d['heads'], B=0, R=R, workers=1)['point']


def main():
    P = O.point_perms(6, 6)
    check('перестановки без неподвижных точек и различные', all(all(p[i] != i for i in range(6)) for p in P) and len({tuple(p) for p in P}) == 6)
    check('перестановки точки закреплены зерном', P == O.point_perms(6, 6))
    check('потоки точки и повтора 0 разные; повторы 0 и 1 разные', P != O.rep_perms(6, 6, 0) and O.rep_perms(6, 6, 0) != O.rep_perms(6, 6, 1))
    allh = list(range(6))
    check('набор столбцов C исключает i и j', all(i not in O.cols_of(allh, i, j) and j not in O.cols_of(allh, i, j) and
                                                  len(O.cols_of(allh, i, j)) == 4 for i in allh for j in allh if i != j))
    p = point(world('pos'))
    check('положительный контроль (мир «свои навыки»): D₇ > 0,02', p['D7'] > 0.02, f"D₇ {p['D7']:+.4f}, ΔT {p['dT']:+.4f}, ΔC {p['dC']:+.4f}")
    h = point(world('herd'))
    check('отрицательный контроль (мир «стадо»): |D₇| < 1e-9', abs(h['D7']) < 1e-9, f"D₇ {h['D7']:+.2e}")
    d_pos = world('pos')
    good = point(d_pos)['D7']
    real_cols = O.cols_of
    real_pair = O.pair_scores

    def leaky_pair(ag, corr, heads_idx, fit, perm):               # мутант: у чужой головы j столбец i не исключён
        own, shuf, mshuf = [], [], []
        n = ag.shape[2]
        for k, i in enumerate(heads_idx):
            j = heads_idx[perm[k]]
            C = real_cols(heads_idx, i, j)
            Cj = [o for o in heads_idx if o != j]
            y = corr[i][fit]
            own.append(O._lr(ag[i][C].T.astype(float), y, fit, n))
            shuf.append(O._lr(ag[j][Cj].T.astype(float), y, fit, n))
            mshuf.append(ag[j][C].astype(float).mean(0))
        return np.array(own), np.array(shuf), np.array(mshuf)
    O.pair_scores = leaky_pair
    try:
        bad = point(d_pos)['D7']
    finally:
        O.pair_scores = real_pair
    check('мутант «i не исключена» пойман (мир «свои навыки»: D₇ мутанта меньше на 0,02)', good - bad > 0.02, f"D₇ {good:+.4f}, у мутанта {bad:+.4f}")
    d_or = world('oracle')
    ans, corr, rid, logp = O.Z.arrays(d_or, d_or['heads'])
    ag = O.Z.agree_matrix(ans)
    fit = np.nonzero(rid)[0]
    perm = O.point_perms(6, 1)[0]
    own, shuf, _ = O.pair_scores(ag, corr, allh, fit, perm)
    check('у всегда верной головы оценки LR — нули (цель — своя)', np.allclose(own[0], 0) and np.allclose(shuf[0], 0))

    def y_from_j(ag_, corr_, heads_idx, fit_, perm_):                # мутант: цель взята от j
        o_, s_ = [], []
        n = ag_.shape[2]
        for k, i in enumerate(heads_idx):
            j = heads_idx[perm_[k]]
            C = real_cols(heads_idx, i, j)
            y = corr_[j][fit_]
            o_.append(O._lr(ag_[i][C].T.astype(float), y, fit_, n))
            s_.append(O._lr(ag_[j][C].T.astype(float), y, fit_, n))
        return np.array(o_), np.array(s_)
    mo, ms = y_from_j(ag, corr, allh, fit, perm)
    partner = perm[0]
    check('мутант «цель y от j» пойман (у всегда верной головы оценки не нули)', partner % 2 == 0 or not np.allclose(ms[0], 0),
          f'партнёр головы 0 — {partner}')
    b = np.r_[np.full(500, 1.0), np.full(500, 3.0)]
    ci, sd = O.m4_ci(b, 0.5, 0.0025)
    check('M4: центр — в точке, полуширина — z · ст. откл.', abs((ci[0] + ci[1]) / 2 - 0.5) < 1e-12 and abs((ci[1] - ci[0]) / 2 - 2.807 * sd) < 1e-3,
          f'интервал {[round(x, 4) for x in ci]}, ст. откл. {sd:.4f}')
    check('исходы: «больше», «меньше», «не решено»', O.verdict_d(0.01, 0.2) == 'больше' and O.verdict_d(-0.2, -0.01) == 'меньше'
          and O.verdict_d(-0.01, 0.01) == 'не решено')
    check('ветка «разницы нет в пределах SESOI» (описательно)', O.equivalence(-0.05, 0.07) and not O.equivalence(-0.05, 0.09))
    with tempfile.TemporaryDirectory() as td:
        rf = os.path.join(td, 'reps.jsonl')
        d_small = world('pos', n_id=150, n_ood=150, seed=11)
        r1 = O.run(d_small, d_small['heads'], B=12, R=3, workers=1, reps_file=rf)
        n1 = sum(1 for _ in open(rf, encoding='utf-8'))
        r2 = O.run(d_small, d_small['heads'], B=12, R=3, workers=1, reps_file=rf)
        n2 = sum(1 for _ in open(rf, encoding='utf-8'))
        check('продолжение с места: тот же итог, повторы не считаются заново', r1['D7'] == r2['D7'] and n1 == n2 == 12, f'строк {n1} → {n2}')
    dp = world('pos')
    rr = O.run(dp, dp['heads'], B=0, R=2, workers=1)
    a_, c_, rid_, l_ = O.Z.arrays(dp, dp['heads'])
    acc_id = [c_[k][rid_].mean() for k in range(len(dp['heads']))]
    check('база «одна лучшая голова»: выбрана голова с лучшей точностью на ID; оракул не ниже её T',
          rr['evaluators']['ONE_BEST']['head'] == int(np.argmax(acc_id)) and rr['oracle_T'] >= rr['evaluators']['ONE_BEST']['T'],
          f"голова {rr['evaluators']['ONE_BEST']['head']}, T {rr['evaluators']['ONE_BEST']['T']:.4f}, оракул {rr['oracle_T']:.4f}")
    # MEAN-SHUF₇ (арбитр, п. 6): оценка головы i — простое среднее строки ag[j][C]; мутанты «своя строка i» и «строка j со столбцом i»
    a_p, c_p, rid_p, _ = O.Z.arrays(d_pos, d_pos['heads'])
    ag_p = O.Z.agree_matrix(a_p)
    allp = list(range(len(d_pos['heads'])))
    perm_p = O.point_perms(len(allp), 1)[0]
    _, _, ms_p = O.pair_scores(ag_p, c_p, allp, np.nonzero(rid_p)[0], perm_p)

    def mean_ok(ms):
        return all(np.allclose(ms[k], ag_p[allp[perm_p[k]]][O.cols_of(allp, i, allp[perm_p[k]])].astype(float).mean(0)) for k, i in enumerate(allp))
    mut_own = np.array([ag_p[i][O.cols_of(allp, i, allp[perm_p[k]])].astype(float).mean(0) for k, i in enumerate(allp)])
    mut_col_i = np.array([ag_p[allp[perm_p[k]]][[o for o in allp if o != allp[perm_p[k]]]].astype(float).mean(0) for k, i in enumerate(allp)])
    check('MEAN-SHUF₇ = среднее ag[j][C]; мутанты «своя строка i» и «строка j со столбцом i» пойманы',
          mean_ok(ms_p) and not mean_ok(mut_own) and not mean_ok(mut_col_i))
    # 11. правки проверки изменённого кода
    r_pos = O.run(world('pos', n_id=200, n_ood=200, seed=13), world('pos', n_id=200, n_ood=200, seed=13)['heads'], B=12, R=3, workers=1)
    r_herd = O.run(world('herd', n_id=200, n_ood=200, seed=13), world('herd', n_id=200, n_ood=200, seed=13)['heads'], B=12, R=3, workers=1)
    ev_ = r_pos['evaluators']
    check('условие повышения — «больше» у D₇ и у D₇′; D₇′ = MEAN-SHUF₇ − LR-AGREE₇ = D₇ − D_mean; у D_mean порога нет',
          r_pos['promote_ok'] == (r_pos['D7']['verdict'] == 'больше' and r_pos['D7p']['verdict'] == 'больше')
          and abs(r_pos['point']['D7p'] - (ev_['mshuf7_mean']['ioi'] - ev_['own7_mean']['ioi'])) < 1e-12
          and abs(r_pos['point']['D7p'] - (r_pos['point']['D7'] - r_pos['point']['D_mean'])) < 1e-12
          and abs(r_pos['point']['D_mean'] - (ev_['shuf7_mean']['ioi'] - ev_['mshuf7_mean']['ioi'])) < 1e-12
          and 'promote_ok' not in r_pos['D_mean'] and not r_herd['promote_ok'],
          f"D₇ {r_pos['D7']['verdict']}, D₇′ {r_pos['point']['D7p']:+.4f} → {r_pos['D7p']['verdict']}; повышение {r_pos['promote_ok']}")
    check('чтение ΔT — только при «больше»', (r_pos['D7']['verdict'] == 'больше') == (r_pos['reading_dT'] is not None)
          and r_herd['D7']['verdict'] != 'больше' and r_herd['reading_dT'] is None,
          f"«свои навыки»: {r_pos['D7']['verdict']} → {r_pos['reading_dT']}; «стадо»: {r_herd['D7']['verdict']} → {r_herd['reading_dT']}")
    a3, c3, rid3, _ = O.Z.arrays(dp, dp['heads'])
    best = int(np.argmax([c3[k][rid3].mean() for k in range(len(dp['heads']))]))
    check('ONE_BEST_IDACC: всегда лучшая на ID голова (T как у неё вне диапазона)',
          abs(rr['evaluators']['ONE_BEST_IDACC']['T'] - c3[best][~rid3].mean()) < 1e-12,
          f"T {rr['evaluators']['ONE_BEST_IDACC']['T']:.4f}, у головы {best} — {c3[best][~rid3].mean():.4f}")
    ev = r_pos['evaluators']
    selfdec = r_pos['p3']['selfdec_both']
    ident = abs(r_pos['point']['D7'] - (r_pos['point']['dC'] - 2 * r_pos['point']['dT'])) < 1e-9
    check('доля ΔC (П3): определена при самообмане > 0 у обоих на каждой перестановке, тогда D₇ = ΔC − 2ΔT',
          (not selfdec or (ident and r_pos['p3']['share_dC'] is not None)) and (selfdec or r_pos['p3']['share_dC'] is None)
          and (ev['own7_mean']['C'] > ev['own7_mean']['T']) >= selfdec,
          f"самообман > 0 у обоих: {selfdec}; доля ΔC {r_pos['p3']['share_dC']}")
    with tempfile.TemporaryDirectory() as td:
        rf = os.path.join(td, 'reps.jsonl')
        dA = world('pos', n_id=150, n_ood=150, seed=11)
        rA = O.run(dA, dA['heads'], B=12, R=3, workers=1, reps_file=rf)
        lines = open(rf, encoding='utf-8').read().splitlines()
        open(rf, 'w', encoding='utf-8').write('\n'.join(lines[:-1]) + '\n' + lines[-1][:len(lines[-1]) // 2])
        rA2 = O.run(dA, dA['heads'], B=12, R=3, workers=1, reps_file=rf)
        check('оборванная строка файла повторов пропускается, итог тот же', rA2['D7'] == rA['D7'] and rA2['reps_bad_lines'] == 1,
              f"битых строк {rA2['reps_bad_lines']}")
        dB = world('pos', n_id=150, n_ood=150, seed=12)
        rB = O.run(dB, dB['heads'], B=12, R=3, workers=1, reps_file=rf)
        rB0 = O.run(dB, dB['heads'], B=12, R=3, workers=1)
        check('повторы от других данных не подхватываются', rB['D7'] == rB0['D7'] and rB['data'] != rA['data'],
              f"ст. откл. D₇: с чужим файлом {rB['D7']['sd']:.4f}, заново {rB0['D7']['sd']:.4f}")
    print(f'провалов: {len(FAILS)} {FAILS}')
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
