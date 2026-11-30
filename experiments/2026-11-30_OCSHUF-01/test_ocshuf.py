#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""OCSHUF-01: проверки на заглушках с известным знаком (до пилота; ворота CLAUDE.md, п. 2 и 5).
  1. перестановки — без неподвижных точек, различные, закреплены зерном;
  2. тождественная «перестановка» даёт LR-SHUF ≡ LR-AGREE (оценки совпадают точно, D = 0) — проверка точки подключения;
  3. положительный контроль: мир, где собственный ответ головы несёт сведения о её правоте (у голов свои навыки, неверные
     ответы разбросаны), — D > 0 (LR-SHUF хуже);
  4. отрицательный контроль: мир «стадо» — на каждой задаче все головы дают один и тот же ответ, верный с вероятностью
     задачи; собственные и чужие признаки совпадают — D = 0;
  5. мутант: lr_shuf_scores, который игнорирует перестановку (берёт свои признаки), — тест 3 должен его поймать (D ≈ 0).
  python3 test_ocshuf.py        печатает ✓/✗ и «провалов: N»."""
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ocshuf as O  # noqa: E402

FAILS = []


def check(name, ok, info=''):
    print(('✓ ' if ok else '✗ ') + name + (f' — {info}' if info else ''))
    if not ok:
        FAILS.append(name)


def world(kind, n_id=600, n_ood=600, n_heads=6, seed=7):
    """Заглушка answers.json. kind='pos': навыки голов разные, вероятность верного — σ(навык − трудность), трудность вне
    диапазона выше; неверные ответы — из 12 отвлекающих чисел с головной склонностью. kind='herd': один общий ответ на задачу."""
    g = np.random.default_rng(seed)
    n = n_id + n_ood
    diff = np.r_[g.normal(-1.0, 1.0, n_id), g.normal(0.8, 1.0, n_ood)]
    truth = g.integers(1000, 9999, n)
    problems = [dict(range='ID' if j < n_id else 'OOD', sum=int(truth[j])) for j in range(n)]
    heads = []
    skills = np.linspace(-0.5, 1.5, n_heads)
    pref = g.dirichlet(np.ones(12) * 0.5, n_heads)
    common_ok = g.random(n) < 1 / (1 + np.exp(diff))
    common_wrong = truth + 1 + g.integers(0, 12, n)
    for h in range(n_heads):
        rows = []
        for j in range(n):
            if kind == 'herd':
                ok = bool(common_ok[j])
                a = int(truth[j]) if ok else int(common_wrong[j])
            else:
                ok = bool(g.random() < 1 / (1 + np.exp(-(skills[h] - diff[j]))))
                a = int(truth[j]) if ok else int(truth[j] + 1 + g.choice(12, p=pref[h]))
            rows.append(dict(answer=a, correct=ok, logp=-1.0))
        heads.append(dict(model=f'stub-{h}', revision='main', rows=rows))
    return dict(problems=problems, heads=heads)


def point(d, R=5):
    return O.run(d, d['heads'], B=0, R=R, workers=1)['point']


def main():
    P = O.derangements(6, 5)
    check('перестановки без неподвижных точек и различные', all(all(p[i] != i for i in range(6)) for p in P) and len({tuple(p) for p in P}) == 5)
    check('перестановки закреплены зерном', P == O.derangements(6, 5))
    d = world('pos')
    ans, corr, rid, logp = O.Z.arrays(d, d['heads'])
    ag = O.Z.agree_matrix(ans)
    fit = np.nonzero(rid)[0]
    allh = list(range(6))
    same = np.allclose(O.lr_shuf_scores(ag, corr, allh, fit, allh), O.Z.lr_scores(ag, corr, allh, fit))
    check('тождественная перестановка: LR-SHUF ≡ LR-AGREE', same)
    p = point(d)
    check('положительный контроль (мир «свои навыки»): D > 0,02', p['D'] > 0.02, f"D {p['D']:+.4f}, ΔT {p['dT']:+.4f}, ΔC {p['dC']:+.4f}")
    h = point(world('herd'))
    check('отрицательный контроль (мир «стадо»): |D| < 1e-9', abs(h['D']) < 1e-9, f"D {h['D']:+.2e}")
    real = O.lr_shuf_scores
    O.lr_shuf_scores = lambda ag_, corr_, hi, fit_, perm: real(ag_, corr_, hi, fit_, list(range(len(hi))))   # мутант: свои признаки
    try:
        m = point(d)
    finally:
        O.lr_shuf_scores = real
    check('мутант «перестановка не применена» пойман тестом 3 (D ≤ 0,02)', m['D'] <= 0.02, f"D мутанта {m['D']:+.4f}")
    print(f'провалов: {len(FAILS)} {FAILS}')
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
