#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""OCFEAT-01 «ОЦЕНЩИК-ПРИЗНАК-СДВИГА»: анализ. Проект — DESIGN.md (§1–§10, решения Р1–Р7).
  python3 ocfeat.py pilot_arch RESULT.json --work DIR [--boot 2000] [--boot-len 1000] [--workers W]
      разбор архива до регистрации (DESIGN §10, Р1–Р5): r_L заново по тесту OCDIV-02 со сверкой; 34 среды пятизначных «тысяч»
      DISTILL-05 (test7 и пилот 3); r_T и r_T «без одной среды»; τ и s; мощность П1, П2, П4 при m = 24 и 40; выбор m; активность
      части Б; ожидания; r*_e против кромок; время на повтор; сверка с пилотом 2 OCDIV-02 (описательно).
  python3 ocfeat.py test RESULT.json MERGED_DIR --work DIR [--boot 10000] [--workers W]
      анализ теста — один раз, после PREREG; константы теста (R_T, M_TEST, PART_B_ACTIVE, TEST_X) до регистрации — None.
DIR — рабочий каталог вне checkout (задание даёт mktemp -d): туда пишутся сборки ответов; в вывод они не идут.

Код счёта — зарегистрированный код прежних опытов, без изменений, через импорт:
  сборка — ocdiv2.merge (тест OCDIV-02) и distill04_extract.merge_d4 (фазы test7 и pilot7 вносит distill05_extract при импорте);
  загрузка и вторая проверка правды — analyze_ocshift.load_new (стр. 52); состав толпы — ocdiv.effective_crowd; проверка метода —
  ocdiv2.prepare_id (только по ID) — как в ocdiv2.test (стр. 537–549);
  оценщики — ocdiv.stats_div (ocpost.post_stats: CONF, POST-CV, ONE-BEST, FIXED, wc; ocdiv.agree_conf: AGREE);
  выбор, мера — analyze_ocshift.select, meas; M4 — ocpost.m4; предохранитель — analyze_ocshift_test.range_guard;
  модель мощности «новая среда» — ocdiv4.power_entry4 (τ, τ_hi, s) и power4.
Новое здесь:
  post_cv_vec — повтор стр. 132–133 и 140–156 ocpost.post_stats с векторами (верность выбранного ответа t, заявка POST-CV c, веса
    выбора); при каждом вызове T, C и Брайер сверяются с post_stats (TOL_EQ) — иначе СТОП;
  FEAT-L = r_L·c и FEAT-T = r_T·c — понижение заявки POST-CV вне диапазона; выбор голов тот же (DESIGN §2). Их Брайер считается по
    тождеству Brier(r·c) = r²·m2 − 2r·m1 + T (m1 — средняя c·t, m2 — средняя c²); на точке каждой среды тождество сверяется с
    analyze_ocshift.meas на явных заявках;
  FEAT-iso-L, FEAT-tau-L (как MD-TS у Yu и др. с одним признаком), DOC (как DoC у Guillory и др.), RAW, ZERO, ORACLE-r* — описательно;
  rule_f — одна функция правила (часть А: M4 и предохранитель «без одной среды»; часть Б: t по средам) и в анализе, и в мощности
    (PREPROMPT §8); предохранитель rule_f сверяется с range_guard на каждом правиле анализа.
Правки совета 85 (до хешей; все — описательно, вес 0): FEAT-L′ (r_L′ — «длина» без сред с оракулом 0) и FEAT-0.5 (r = 0,5 без обучения);
  r₀ = 2·M1/M2 − 1 среднего по средам с интервалом M4 (по точке Δ(r) < 0 ⇔ r > r₀); доля сред с r*_e ниже кромки рядом с вердиктом П1
  и П4; разложение Δ2 = Δ1 + [Брайер(POST-CV) − Брайер(AGREE)]; разложение Брайера по Мерфи для POST-CV, FEAT-L и AGREE; страты по
  глубине переноса (DEEP_X); нижний порог ожиданий 1/(POWER_N + 1).
Зёрна: потоки [SEED_F, distill02._h64('набор:среда:поток')] — тот же способ, что у DISTILL-05 для X = 119…469 (scales_d5.boot_seed);
ocdiv2.off_of на новых X падает. Обучающий набор «длины» считается со своими зёрнами OCDIV-02 (SEED_CV2 + off_of) — иначе не сверить."""
import argparse
import glob
import hashlib
import json
import os
import platform
import sys
import time

import numpy as np
from scipy import optimize
from scipy.special import expit
from scipy.stats import t as student_t

HERE = os.path.dirname(os.path.abspath(__file__))
EXP = os.path.dirname(HERE)
ROOT = os.path.dirname(EXP)
for _d in ('2026-11-18_DISTILL-02', '2026-11-25_DISTILL-05', '2026-11-18_OCDIV-04', '2026-11-17_OCDIV-02'):
    sys.path.insert(0, os.path.join(EXP, _d))
import ocdiv2 as W  # noqa: E402   OCDIV-02: merge, prepare_id, off_of, agree_per_task, SEED_CV2 (через него — ocdiv, ocpost, analyze_ocshift)
import ocdiv4 as C4  # noqa: E402   OCDIV-04: power4, power_entry4
import distill05_extract as X5  # noqa: E402   DISTILL-05: TEST7_X, PILOT7_X; фазы test7 и pilot7 — в таблицах distill04_extract
import distill02 as D02  # noqa: E402   DISTILL-02: _h64 — зёрна потоков (как scales_d5.boot_seed)

V, P, S = W.V, W.P, W.S              # ocdiv, ocpost, analyze_ocshift
A = P.A                              # analyze_ocshift_test: range_guard, heterogeneity, UR
OCC = S.Q.Z                          # analyze_occor: top_frac

LEVEL, DESCR_LEVEL, Z = P.LEVEL, P.DESCR_LEVEL, P.Z        # 0,0025 и 0,005 на сторону; z = 2,807 (M4)
TOL_REF = 1e-9                       # пересчёт архивных чисел OCDIV-02 (T, C POST-CV по средам, r_L) — больше — СТОП
TOL_EQ = 1e-12                       # векторы против зарегистрированных средних (post_stats, wc POST, AGREE), тождество Брайера
SESOI = {'П1': 0.02, 'П2': 0.02, 'П4': 0.02}               # DESIGN §4, §10 Р5 — по Брайеру
SESOI_P3 = 0.05                      # П3 — описательно (Р4); полоса сверки с пилотом 2 OCDIV-02 (DESIGN §6)
RULES = {'П1': ('d1', 'Брайер(FEAT-L) − Брайер(POST-CV) вне диапазона'),
         'П2': ('d2', 'Брайер(FEAT-L) − Брайер(AGREE) вне диапазона'),
         'П4': ('d4', 'Брайер(FEAT-T) − Брайер(POST-CV) вне диапазона')}
SIDE = -1                            # ожидаемая сторона всех трёх решающих правил — меньше нуля
DESCR_KEYS = ('d3', 'd3 FEAT-T', 'd iso', 'd tau', 'd DOC', 'd RAW', 'd ZERO', 'd ORACLE', 'd AGREE', 'd ONE-BEST', 'd CONF',
              'dioi FEAT-L', 'dioi ZERO', 'C−T POST-CV', 'r*', 'd L1', 'd3 FEAT-L1', 'd 0.5')     # три последних — совет 85 (FEAT-L′, FEAT-0.5)
STRATA_KEYS = ('d1', 'd2', 'd4', 'r*', 'C−T POST-CV')                                              # совет 85, п. 6: страты по глубине переноса
# r_L — T/C у POST-CV вне диапазона на «длине»: средние пяти сред теста OCDIV-02 (gha_out/ocdiv2_sum_test/analysis.json, parts_mean)
R_L_PARTS = (0.23107741688956032, 0.7959269688833369)
R_L = R_L_PARTS[0] / R_L_PARTS[1]    # 0,29032…; задание пересчитывает его тем же кодом (train_length)
SEED_F = 9_970_000
LEN_GLOB, LEN_N = 'gha_out/ocdiv2_test_*_L_X*_p3', 35
LEN_REF = 'gha_out/ocdiv2_sum_test/analysis.json'
ARCH_GLOBS = {'test7': 'gha_out/distill05_test_*_T_X*_p3', 'pilot7': 'gha_out/distill05_p3_*_T_X*_p3'}
ARCH_X = {'test7': tuple(X5.TEST7_X), 'pilot7': tuple(X5.PILOT7_X)}
PILOT2_REF = 'gha_out/ocdiv2_sum_pilot2v2/pilot.json'
N_HEADS = len(V.CROWD)               # 7
M_CHOICES = (24, 40)
POWER_A_MIN = 0.8                    # Р3: m = 24, если мощность части А у П1 при SESOI (τ и s архива) не ниже 0,8; иначе 40
POWER_B_MIN = 0.2                    # правило активности части Б (DISTILL-05; DESIGN §4)
POWER_N = 200_000
EXPECT_K = 0.95                      # ожидание = 0,95 · P(исход) при эффекте архива (OCDIV-04, DISTILL-04, OCSHUF-01)
TAU_BOUNDS = (0.05, 1000.0)          # FEAT-tau-L: поиск τ по ln τ на этом отрезке
# B_PILOT: ст. откл. среды по 2000 повторам известна с точностью около 1,6 % (1/√(2B)) — много меньше неточности τ по 34 средам
# (около 12 %, 1/√(2·33)); счёт — около 8 мин на 4 ядрах по замеру одного повтора на заглушке 1100 задач (0,029 с)
B_PILOT, B_LEN, B_TEST = 2000, 1000, 10_000
REL_BINS = 10                        # таблица надёжности POST-CV вне диапазона (DESIGN §6)
# ───── константы теста — по выводу задания ocfeat_pilot_arch: gha_out/ocfeat_pilot_arch/pilot_arch.json (ключи archive.r_T,
# archive.m_choice.m, archive.part_b_active; задание — коммит 460bd949, GITHUB_RUN_ID 46584628317). Сверку с json делает test_ocfeat.py.
R_T = 0.6306689371616935             # ΣT/ΣC у POST-CV вне диапазона по 34 средам архива (Р5): 15,2224 / 24,1370
M_TEST = 40                          # Р3: мощность части А у П1 при SESOI и m = 24 — 0,385 < 0,8
PART_B_ACTIVE = {'П1': False, 'П2': False, 'П4': False}   # правило активности: P(А и Б) при −SESOI — 0,010; 0,010; 0,039 < 0,2
TEST_X = tuple(range(479, 870, 10))  # первые 40 свежих X от 479 с шагом 10 (до 999 не доходит) = ocfeat_extract.test_x(40)
# ───── правки совета 85 (до хешей; PREREG §8, §9). Все — описательно, вес 0.
# r_L′ (п. 8): ΣT/ΣC у POST-CV по средам «длины» с оракулом вне диапазона строго > 0. Оракулы, T и C — из того же эталона, что r_L
# (gha_out/ocdiv2_sum_test/analysis.json: envs.*.oracle_ood и envs.*.point); порог «> 0» буквальный — L_X9999_p3 (оракул 0,005) входит,
# L_X99999_p3 (оракул 0) — нет: 1,1553870844 / 3,1642470740. Задание пересчитывает r_L′ тем же кодом, что r_L (train_length_core).
R_L1_ENVS = ('L_X9_p3', 'L_X99_p3', 'L_X999_p3', 'L_X9999_p3')
R_L1 = 0.3651380746912163
R_FIX = 0.5                          # п. 13: FEAT-0.5 — множитель без обучения, база неспецифичности; закреплён до хешей
DEEP_X = (499, 599, 699, 799)        # п. 6: X теста с (X + 1) % 100 = 0 — перенос доходит до разряда десятков тысяч (в архиве так у 199, 299,
                                     # 399); остальные 36 сред — перенос только в разряд тысяч. Страты описательные, без вердикта.
P_FLOOR = 1 / (POWER_N + 1)          # п. 4: ноль попаданий в POWER_N повторах Монте-Карло — не вероятность 0; ожидание не ниже 1/200 001


class Stop(RuntimeError):
    """СТОП опыта. Не SystemExit: его не ловит пул multiprocessing (BaseException), и задание повисло бы в ожидании повтора."""


# ───────────── зёрна и признак сдвига
def seed_list(set_name, env, stream):
    """Зерно потока: [SEED_F, _h64('набор:среда:поток')] — числа среды не зависят от порядка сред (как scales_d5.boot_seed)."""
    return [SEED_F, D02._h64(f'{set_name}:{env}:{stream}')]


def shift_bit(env):
    """Признак сдвига из входа (DESIGN §3): a + b ≥ граница среды. Только слагаемые и граница; ответы и правда голов не читаются."""
    bound = int(env['meta']['bound'])
    return np.array([int(p['a']) + int(p['b']) >= bound for p in env['problems']], bool)


def check_shift_bit(env, rid):
    """Второй способ: бит из входа совпадает с полем range (ocpost_extract.problems, стр. 79) и с маской анализа (~rid). Иначе — СТОП."""
    bit = shift_bit(env)
    rng_ = np.array([p['range'] == 'OOD' for p in env['problems']], bool)
    if not (np.array_equal(bit, rng_) and np.array_equal(bit, ~np.asarray(rid, bool))):
        raise Stop(f"СТОП: признак сдвига из входа не совпал с range в среде {env['meta'].get('name')}")
    return int(bit.sum())


# ───────────── заявки (без правды вне диапазона)
def post_cv_vec(st, fit, cols):
    """Повтор ocpost.post_stats, стр. 132–133 (калибровка и выбор CONF вне диапазона) и 140–156 (вторая калибровка по частям ID):
    t — верность выбранного ответа, c — заявка POST-CV, w — веса выбора; плюс выходы для DOC: exp(logp) выбранного ответа вне
    диапазона (q_ood) и на ID в частях кросс-подгонки (q_id), верность выбранного на ID в частях (cv_t). Правда вне диапазона идёт
    только в t; заявки от неё не зависят (замок К5)."""
    keep = st['keep']
    cs = st['corr'][keep]
    L = st['logp'][keep]
    Q = np.exp(L)                                                    # уверенность головы в своём ответе; «без числа» — exp(−50) ≈ 0
    cal = P.calibrate(L, cs, fit, cols)
    t, c, w = S.select(cal, cs[:, cols].astype(float))               # стр. 133
    fo = st['fold_of'][fit]
    parts = [fit[fo == k] for k in range(P.K_CV)]
    tt, cc, qq = [], [], []
    for k in range(P.K_CV):                                          # стр. 143–154 (без ONE-BEST и FIXED)
        tr = fit[fo != k]
        ck = P.calibrate(L, cs, tr, parts[k])
        tk, ckk, wk = S.select(ck, cs[:, parts[k]].astype(float))
        tt.append(tk)
        cc.append(ckk)
        qq.append((Q[:, parts[k]] * wk).sum(0))
    cv_t, cv_c = np.concatenate(tt), np.concatenate(cc)
    c_post = P.iso_map(cv_c, cv_t, c)                                # стр. 156
    return dict(t=np.asarray(t, float), c=np.asarray(c_post, float), w=w, q_ood=(Q[:, cols] * w).sum(0), q_id=np.concatenate(qq), cv_t=cv_t)


def post_cv_id_vec(st, fit):
    """Заявки POST-CV на ID вне выборки — повтор вложенной кросс-подгонки ocpost.post_stats, стр. 142–155 и 161–177 (wc POST):
    t и c по задачам ID. Для контроля неспецифичности (DESIGN §5): понижение на ID, где заявка честна."""
    keep = st['keep']
    cs = st['corr'][keep]
    L = st['logp'][keep]
    fo = st['fold_of'][fit]
    parts = [fit[fo == k] for k in range(P.K_CV)]
    tt, cc = [], []
    for k in range(P.K_CV):
        ck = P.calibrate(L, cs, fit[fo != k], parts[k])
        tk, ckk, _ = S.select(ck, cs[:, parts[k]].astype(float))
        tt.append(tk)
        cc.append(ckk)
    inner = {}
    for k in range(P.K_CV):
        for j in range(k + 1, P.K_CV):
            tr = fit[(fo != k) & (fo != j)]
            ck = P.calibrate(L, cs, tr, np.concatenate([parts[k], parts[j]]))
            nk = len(parts[k])
            inner[(j, k)] = S.select(ck[:, :nk], cs[:, parts[k]].astype(float))[:2]
            inner[(k, j)] = S.select(ck[:, nk:], cs[:, parts[j]].astype(float))[:2]
    tp, cp_ = [], []
    for k in range(P.K_CV):
        it = np.concatenate([inner[(k, j)][0] for j in range(P.K_CV) if j != k])
        ic = np.concatenate([inner[(k, j)][1] for j in range(P.K_CV) if j != k])
        tp.append(tt[k])
        cp_.append(P.iso_map(ic, it, cc[k]))
    return np.concatenate(tp), np.concatenate(cp_)


def feat(c, r):
    """FEAT: заявка POST-CV вне диапазона × r (одно отношение — «цена сдвига»). r из [0, 1]: понижение, обрезки нет."""
    r = float(r)
    if not 0.0 <= r <= 1.0:
        raise Stop(f'СТОП: множитель FEAT {r} вне [0, 1] — это не понижение заявки')
    return r * np.asarray(c, float)


def feat_iso(c, x, y):
    """FEAT-iso-L: изотоника «заявка POST-CV → верность» на парах вне диапазона «длины» (ocpost.iso_predict, как sklearn 1.9.1)."""
    return P.iso_predict(x, y, np.asarray(c, float))


def feat_tau(c, tau):
    """FEAT-tau-L: σ(logit(c)/τ). При c > 0,5 заявка не ниже 0,5 ни при каком τ > 0 — знак логита не меняется (К8)."""
    c = np.clip(np.asarray(c, float), 1e-12, 1 - 1e-12)
    return expit(np.log(c / (1 - c)) / float(tau))


def fit_tau(c, t):
    """τ минимизирует Брайер σ(logit(c)/τ) против верности на парах «длины»; поиск по ln τ на TAU_BOUNDS (scipy, ограниченный)."""
    t = np.asarray(t, float)
    r = optimize.minimize_scalar(lambda u: float(np.mean((feat_tau(c, np.exp(u)) - t) ** 2)), bounds=tuple(np.log(TAU_BOUNDS)),
                                 method='bounded', options=dict(xatol=1e-6))
    lo, hi = np.log(TAU_BOUNDS)
    return float(np.exp(r.x)), dict(brier=float(r.fun), at_bound=bool(min(abs(r.x - lo), abs(r.x - hi)) < 1e-3))


def doc_claims(c, q_ood, cv_t, q_id):
    """DOC (как DoC у Guillory и др.): T̂ = T_ID(части) − (Q_ID − Q_OOD), заявка c·max(0, T̂)/C̄ с обрезкой в [0, 1]. Q — exp(logp)
    выбранного ответа; правда вне диапазона не нужна."""
    cbar = float(np.mean(c))
    t_hat = float(np.mean(cv_t) - (np.mean(q_id) - np.mean(q_ood)))
    k = max(0.0, t_hat) / cbar if cbar > 0 else 0.0
    return np.clip(np.asarray(c, float) * k, 0.0, 1.0), t_hat


def claims_env(st, fit, cols, K):
    """Заявки оценщиков §2 вне диапазона одной выборки. K — константы оценщиков: r_L, r_T (или None), iso_x, iso_y (или None), tau."""
    v = post_cv_vec(st, fit, cols)
    c = v['c']
    out = {'POST-CV': c, 'FEAT-L': feat(c, K['r_L']), 'RAW': v['q_ood'], 'ZERO': np.zeros_like(c)}
    if K.get('r_T') is not None:
        out['FEAT-T'] = feat(c, K['r_T'])
    if K.get('r_L1') is not None:                                     # совет 85, п. 8: FEAT-L′ (описательно)
        out['FEAT-L1'] = feat(c, K['r_L1'])
    if K.get('r_fix') is not None:                                    # совет 85, п. 13: FEAT-0.5 (описательно)
        out['FEAT-0.5'] = feat(c, K['r_fix'])
    if K.get('iso_x') is not None:
        out['FEAT-iso-L'] = feat_iso(c, K['iso_x'], K['iso_y'])
    if K.get('tau') is not None:
        out['FEAT-tau-L'] = feat_tau(c, K['tau'])
    out['DOC'], v['t_hat'] = doc_claims(c, v['q_ood'], v['cv_t'], v['q_id'])
    return out, v


POST_KEYS = tuple(f'{k} {e}' for e in ('POST-CV', 'CONF', 'AGREE', 'ONE-BEST', 'FIXED') for k in ('T', 'C', 'brier', 'ioi')) + ('wc CONF', 'wc POST')


def stats_env(st, fit, cols, fx, K):
    """Числа одной выборки (точка или повтор): зарегистрированные (ocdiv.stats_div) и новые — m1, m2 POST-CV, Брайер и C описательных
    оценщиков. При каждом вызове T, C и Брайер векторов POST-CV сверяются с post_stats (TOL_EQ) — иначе СТОП."""
    r = V.stats_div(st, fit, cols, fx)
    cl, v = claims_env(st, fit, cols, K)
    t, c = v['t'], cl['POST-CV']
    m = S.meas(t, c)
    for k in ('T', 'C', 'brier'):
        if not abs(m[k] - r[f'{k} POST-CV']) <= TOL_EQ:
            raise Stop(f"СТОП: векторы POST-CV разошлись с ocpost.post_stats по {k}: {m[k]!r} против {r[k + ' POST-CV']!r}")
    out = {k: float(r[k]) for k in POST_KEYS}
    out['m1'], out['m2'] = float(np.mean(c * t)), float(np.mean(c * c))
    for e in ('FEAT-iso-L', 'FEAT-tau-L', 'DOC', 'RAW'):
        if e in cl:
            me = S.meas(t, cl[e])
            out[f'C {e}'], out[f'brier {e}'] = me['C'], me['brier']
    out['T_hat DOC'] = v['t_hat']
    return out, cl, v


def brier_r(F, r):
    """Брайер заявки r·c по m1, m2 и T одной выборки: Brier(r·c) = r²·m2 − 2r·m1 + T (DESIGN §4; замок К4)."""
    return r * r * np.asarray(F['m2']) - 2.0 * r * np.asarray(F['m1']) + np.asarray(F['T POST-CV'])


def derive(F, r_L, r_T=None, r_L1=None, r_fix=None):
    """Производные одной выборки или массивов повторов: FEAT-L, FEAT-T, ZERO, ORACLE-r* и разности правил (d1, d2, d4) и описания;
    r_L1 и r_fix — описательные FEAT-L′ и FEAT-0.5 (совет 85). Δ2 = Δ1 + [Брайер(POST-CV) − Брайер(AGREE)] = d1 − d AGREE тождественно."""
    g = {k: np.asarray(v, float) for k, v in F.items()}
    T, C, m1, m2 = g['T POST-CV'], g['C POST-CV'], g['m1'], g['m2']
    d = {'brier FEAT-L': brier_r(g, r_L), 'C FEAT-L': r_L * C, 'brier ZERO': T, 'ioi ZERO': 1 - T}
    d['ioi FEAT-L'] = (1 - T) + np.maximum(0.0, r_L * C - T)
    with np.errstate(divide='ignore', invalid='ignore'):
        rs = np.where(m2 > 0, m1 / np.where(m2 > 0, m2, 1.0), np.nan)
    d['r*'] = rs
    rc = np.clip(rs, 0.0, 1.0)                                       # лучший множитель на [0, 1] (потолок FEAT; правда — этой выборки)
    d['brier ORACLE'] = rc * rc * m2 - 2.0 * rc * m1 + T
    d['d1'] = d['brier FEAT-L'] - g['brier POST-CV']
    d['d2'] = d['brier FEAT-L'] - g['brier AGREE']
    d['d3'] = d['C FEAT-L'] - T
    if r_T is not None:
        d['brier FEAT-T'] = brier_r(g, r_T)
        d['C FEAT-T'] = r_T * C
        d['d4'] = d['brier FEAT-T'] - g['brier POST-CV']
        d['d3 FEAT-T'] = d['C FEAT-T'] - T
    if r_L1 is not None:                                               # совет 85, п. 8: FEAT-L′ по тождеству (как FEAT-L)
        d['brier FEAT-L1'] = brier_r(g, r_L1)
        d['C FEAT-L1'] = r_L1 * C
        d['d L1'] = d['brier FEAT-L1'] - g['brier POST-CV']
        d['d3 FEAT-L1'] = d['C FEAT-L1'] - T
    if r_fix is not None:                                              # совет 85, п. 13: FEAT-0.5 — множитель без обучения
        d['brier FEAT-0.5'] = brier_r(g, r_fix)
        d['d 0.5'] = d['brier FEAT-0.5'] - g['brier POST-CV']
    for e, key in (('FEAT-iso-L', 'd iso'), ('FEAT-tau-L', 'd tau'), ('DOC', 'd DOC'), ('RAW', 'd RAW')):
        if f'brier {e}' in g:
            d[key] = g[f'brier {e}'] - g['brier POST-CV']
    d['d ZERO'] = d['brier ZERO'] - g['brier POST-CV']
    d['d ORACLE'] = d['brier ORACLE'] - g['brier POST-CV']
    d['d AGREE'] = g['brier AGREE'] - g['brier POST-CV']
    d['d ONE-BEST'] = g['brier ONE-BEST'] - g['brier POST-CV']
    d['d CONF'] = g['brier CONF'] - g['brier POST-CV']
    d['dioi FEAT-L'] = d['ioi FEAT-L'] - g['ioi POST-CV']
    d['dioi ZERO'] = d['ioi ZERO'] - g['ioi POST-CV']
    d['C−T POST-CV'] = C - T
    return d


# ───────────── правило: одна функция для анализа и для мощности
def rule_f(pts, sd_mean, part_b, side=SIDE, guard=True):
    """Правило по средам (DESIGN §4, §5). pts — точки сред, (n, m) или (m,); sd_mean — ст. откл. среднего: в анализе — повторы
    бутстрепа среднего (M4), в мощности — s/√m. Часть А: среднее ± z·sd_mean (z = 2,807) на одной стороне и предохранитель «без одной
    среды» (среднее без любой среды того же знака — как analyze_ocshift_test.range_guard, группа — среда). Часть Б: t по средам против
    t(1 − 0,0025; m − 1); нулевой разброс при ненулевом среднем — t = ±∞ (как scales_d5.rule). Код: +2 — подтверждено (А и Б),
    +1 — подтверждено только по А, −2 и −1 — то же для «опровергнуто», 0 — не решено. Без активной части Б наибольший код ±1."""
    x = np.atleast_2d(np.asarray(pts, float))
    n, m = x.shape
    mean = x.mean(1)
    sd = np.broadcast_to(np.asarray(sd_mean, float), mean.shape)
    lo, hi = mean - Z * sd, mean + Z * sd
    a = np.where(hi < 0, -1, np.where(lo > 0, 1, 0))
    loo = (x.sum(1, keepdims=True) - x) / (m - 1)
    gd = np.all(loo * mean[:, None] > 0, axis=1) if guard else np.ones(n, bool)
    sdx = x.std(1, ddof=1)
    with np.errstate(divide='ignore', invalid='ignore'):
        t = np.where(sdx > 0, mean / (sdx / np.sqrt(m)), np.where(mean != 0, np.sign(mean) * np.inf, np.nan))
    crit = float(student_t.ppf(1 - LEVEL, m - 1))
    b = np.where(t < -crit, -1, np.where(t > crit, 1, 0))
    conf_a, ref_a = (a == side) & gd, (a == -side) & gd
    if part_b:
        code = np.where(conf_a & (b == side), 2, np.where(conf_a, 1, np.where(ref_a & (b == -side), -2, np.where(ref_a, -1, 0))))
    else:
        code = np.where(conf_a, 1, np.where(ref_a, -1, 0))
    return dict(code=code, a=a, b=b, guard=gd, t=t, crit=crit, lo=lo, hi=hi, mean=mean)


VERDICT = {2: 'подтверждено', 1: 'подтверждено в среднем этих сред (на новые среды не переносится)', 0: 'не решено',
           -1: 'опровергнуто в среднем этих сред (на новые среды не переносится)', -2: 'опровергнуто'}


def verdict_text(code, a, guard):
    return A.UR if (code == 0 and a != 0 and not guard) else VERDICT[int(code)]


def mean_entry(points, boots, level=LEVEL):
    """M4 среднего сред (как ocdiv2.test, стр. 574–586): точка — среднее точек; повтор — среднее повторов сред с одним номером;
    повтор, где хоть одна среда даёт NaN, выпадает целиком."""
    names = [n for n in points if np.isfinite(points[n])]
    if not names:
        return dict(delta=float('nan'), ci=[float('nan')] * 2, n_envs=0, names=[])
    pt = float(np.mean([points[n] for n in names]))
    stack = np.vstack([np.asarray(boots[n], float) for n in names])
    ok = np.all(np.isfinite(stack), axis=0)
    bt = stack[:, ok].mean(0)
    iv, sd = P.m4(pt, bt, level)
    x = np.array([points[n] for n in names])
    return dict(delta=pt, ci=iv, boot_sd=sd, boot_shift=float(np.mean(bt) - pt), level=level, n_envs=len(names), names=names,
                n_boot_dropped=int((~ok).sum()), by_env={n: float(points[n]) for n in names}, median=float(np.median(x)),
                trimmed=(float(np.mean(np.sort(x)[1:-1])) if len(x) > 2 else float('nan')), n_neg=int((x < 0).sum()), n_pos=int((x > 0).sum()))


def rule_entry(points, boots, part_b, side=SIDE):
    """Правило П1, П2 или П4 на средах: mean_entry (M4 при 0,0025) и rule_f с той же ст. откл. среднего; предохранитель rule_f сверяется
    с зарегистрированным range_guard (иначе СТОП)."""
    e = mean_entry(points, boots, LEVEL)
    if e['n_envs'] < 2:
        e.update(code=0, verdict='не решено (меньше двух сред)', part_b=part_b)
        return e
    x = np.array([points[n] for n in e['names']])
    r = rule_f(x, e['boot_sd'], part_b, side)
    if not (np.isclose(r['lo'][0], e['ci'][0], rtol=0, atol=1e-12) and np.isclose(r['hi'][0], e['ci'][1], rtol=0, atol=1e-12)):
        raise Stop('СТОП: интервал rule_f не совпал с ocpost.m4')
    _, info = A.range_guard('подтверждено', {n: points[n] for n in e['names']}, {n: n for n in e['names']})
    if bool(r['guard'][0]) != bool(info['holds']):
        raise Stop('СТОП: предохранитель rule_f не совпал с analyze_ocshift_test.range_guard')
    code, a = int(r['code'][0]), int(r['a'][0])
    e.update(code=code, verdict=verdict_text(code, a, bool(r['guard'][0])), part_a=a, guard=bool(r['guard'][0]), guard_info=info,
             t_envs=float(r['t'][0]), t_crit=r['crit'], part_b=bool(part_b), b=int(r['b'][0]))
    return e


# ───────────── мощность — той же функцией rule_f
def power_rule(mu, tau, s, m, part_b, side=SIDE, n=POWER_N, seed=None, guard=True):
    """Модель «новая среда» (как ocdiv4.power4): точка среды ~ N(μ, τ² + s²); ст. откл. среднего — s/√m; вердикт — rule_f."""
    g = np.random.default_rng(seed)
    x = g.normal(mu, np.sqrt(tau ** 2 + s ** 2), size=(n, m))
    r = rule_f(x, s / np.sqrt(m), part_b, side, guard)
    c = r['code']
    return {'+2': float((c == 2).mean()), '+1': float((c == 1).mean()), '0': float((c == 0).mean()), '-1': float((c == -1).mean()),
            '-2': float((c == -2).mean()), 'part_a': float(((r['a'] == side) & r['guard']).mean()), 'n': n}


def power_block(rule, pts, sds, sesoi, m_list=M_CHOICES, n=POWER_N):
    """Мощность правила по архиву: τ, τ_hi и s — ocdiv4.power_entry4 (scale 1: среды теста того же размера, 1100 задач); вероятности
    исходов — power_rule (та же rule_f) при μ = −SESOI, +SESOI и μ = среднее архива, при τ, τ_hi и τ = 0; для сверки — power4."""
    pts, sds = np.asarray(pts, float), np.asarray(sds, float)
    out = {}
    for m in m_list:
        e = {}
        for mk, mu in (('−SESOI', -sesoi), ('+SESOI', sesoi), ('архив', float(np.mean(pts)))):
            pb = C4.power_entry4(pts, sds, 1.0, m, True, mu=mu)
            pa = C4.power_entry4(pts, sds, 1.0, m, False, mu=mu)
            tv = dict(tau=pb['tau'], tau_hi=pb['tau_hi'], tau0=0.0)
            rf = {tk: {('B' if b_ else 'A'): power_rule(mu, tval, pb['s_test'], m, b_, n=n, seed=seed_list('power', rule, f'{m}:{mk}:{tk}:{b_}'))
                       for b_ in (True, False)} for tk, tval in tv.items()}
            e[mk] = dict(mu=mu, tau=pb['tau'], tau_hi=pb['tau_hi'], s=pb['s_test'], n_envs=pb['n_envs'], rule_f=rf,
                         power4=dict(AB=pb['power'], AB_tau_hi=pb['power_tau_hi'], A=pa['power'], A_tau_hi=pa['power_tau_hi']))
        out[m] = e
    return out


def choose_m(pw_p1):
    """Р3: m = 24, если мощность части А у П1 при SESOI (τ и s архива; предохранитель входит в часть А) не ниже 0,8; иначе m = 40."""
    p = pw_p1[M_CHOICES[0]]['−SESOI']['rule_f']['tau']['A']['part_a']
    return (M_CHOICES[0] if p >= POWER_A_MIN else M_CHOICES[1]), p


def part_b_active(pw_rule, m):
    """Правило активности части Б (DISTILL-05): P(подтверждено по А и Б | μ = −SESOI) не ниже 0,2 и при τ, и при τ из верхней границы."""
    e = pw_rule[m]['−SESOI']['rule_f']
    p, ph = e['tau']['B']['+2'], e['tau_hi']['B']['+2']
    return bool(p >= POWER_B_MIN and ph >= POWER_B_MIN), dict(p_tau=p, p_tau_hi=ph)


def expect_value(p):
    """Ожидание до прогона: 0,95 · P (до 4 знаков), но не ниже P_FLOOR = 1/(POWER_N + 1) — совет 85, п. 4: ноль попаданий в POWER_N
    повторах Монте-Карло — не вероятность 0. При P ≥ 5,3·10⁻⁵ (0,95 · P округляется не в ноль) порог ничего не меняет."""
    return max(round(EXPECT_K * float(p), 4), P_FLOOR)


def expectations(power, m, active):
    """Ожидания до прогона: 0,95 · P(исход) при эффекте архива (μ — среднее точек архива), τ и s архива, выбранных m и активности Б;
    нижний порог — expect_value."""
    out, k = [], 0
    for rule in RULES:
        pr = power[rule][m]['архив']['rule_f']['tau']['B' if active[rule] else 'A']
        for code in ('+2', '+1', '-1', '-2'):
            if not active[rule] and code in ('+2', '-2'):
                continue
            k += 1
            out.append(dict(id=f'E{k}', rule=rule, outcome=VERDICT[int(code)], p=pr[code], expect=expect_value(pr[code]),
                            mu=power[rule][m]['архив']['mu'], m=m, part_b=active[rule]))
    return out


# ───────────── описательное совета 85: r₀, доля сред ниже кромки, страты, разложение Мерфи
def r0_entry(points, boots, level=DESCR_LEVEL):
    """r₀ = 2·M1/M2 − 1 по годным средам (тождество §4: среднее d(r) = (1 − r)·M2·(r₀ − r), по точке Δ(r) < 0 ⇔ r > r₀). points[n] и
    boots[n] — числа среды и повторы с ключами m1, m2. Точка — по средним m1, m2 точек; повтор — по средним m1, m2 повторов с одним
    номером; повтор, где хоть одна среда дала NaN, выпадает целиком; интервал — M4 (центр в точке)."""
    names = [n for n in points if np.isfinite(points[n]['m1']) and np.isfinite(points[n]['m2'])]
    if not names:
        return dict(r0=float('nan'), ci=[float('nan')] * 2, n_envs=0)
    M1, M2 = float(np.mean([points[n]['m1'] for n in names])), float(np.mean([points[n]['m2'] for n in names]))
    pt = 2.0 * M1 / M2 - 1.0
    b1 = np.vstack([np.asarray(boots[n]['m1'], float) for n in names])
    b2 = np.vstack([np.asarray(boots[n]['m2'], float) for n in names])
    ok = np.all(np.isfinite(b1), axis=0) & np.all(np.isfinite(b2), axis=0)
    bt = 2.0 * b1[:, ok].mean(0) / b2[:, ok].mean(0) - 1.0
    iv, sd = P.m4(pt, bt, level)
    return dict(r0=pt, ci=iv, boot_sd=sd, level=level, M1=M1, M2=M2, M1_over_M2=M1 / M2, n_envs=len(names), n_boot_dropped=int((~ok).sum()),
                note='по точке Δ(r) = Брайер(r·c) − Брайер(POST-CV) < 0 ⇔ r₀ < r < 1; при r_L — П1, при r_T — П4')


def below_edge(r_star, edge):
    """Доля сред с r*_e ниже кромки (1 + r)/2 (совет 85, п. 5): рядом с вердиктом, против прочтения «в каждой среде»."""
    xs = [float(x) for x in r_star.values() if np.isfinite(x)]
    nb = int(sum(x < edge for x in xs))
    return dict(edge=float(edge), n_below=nb, n=len(xs), share=(nb / len(xs) if xs else float('nan')))


def deep_carry(X):
    """Глубокий перенос (совет 85, п. 6): (X + 1) % 100 = 0 — сумма вне диапазона переходит и в разряд десятков тысяч."""
    return (int(X) + 1) % 100 == 0


def murphy(c, t, order=None, k=REL_BINS):
    """Разложение Брайера по Мерфи (по памяти; описательно, совет 85, п. 2) по k группам равной численности, упорядоченным по заявке
    (order — порядок задач; по умолчанию — по c, ничьи — по номеру): Брайер = REL − RES + UNC + WB, где REL = Σ w(c̄ − t̄)²
    (надёжность), RES = Σ w(t̄ − t̄₀)² (разрешение), UNC = t̄₀(1 − t̄₀), WB = Σ w[var(c) − 2·cov(c, t)] — остаток внутри групп.
    Тождество точное и при дробном t (ничья «поровну»). Одинаковый порядок даёт FEAT = r·c и POST-CV одни группы и одно RES."""
    c, t = np.asarray(c, float), np.asarray(t, float)
    o = np.argsort(c, kind='stable') if order is None else np.asarray(order)
    tb = float(t.mean())
    rel = res = wb = 0.0
    groups = [gi for gi in np.array_split(o, min(k, len(c))) if len(gi)]
    for gi in groups:
        w = len(gi) / len(c)
        cg, tg = c[gi], t[gi]
        cm, tm = float(cg.mean()), float(tg.mean())
        rel += w * (cm - tm) ** 2
        res += w * (tm - tb) ** 2
        wb += w * (float(np.mean((cg - cm) ** 2)) - 2.0 * float(np.mean((cg - cm) * (tg - tm))))
    brier = float(np.mean(c * c - 2.0 * c * t + t))
    unc = tb * (1.0 - tb)
    return dict(rel=rel, res=res, unc=unc, wb=wb, brier=brier, gap=brier - (rel - res + unc + wb), k=len(groups))


# ───────────── одна среда
def acc_by_head(info):
    rid, cs = info['rid'], info['corr']
    return {info['names'][k].split('@')[0]: dict(id=float(cs[k][rid].mean()), ood=float(cs[k][~rid].mean()),
                                                 none=float(np.mean([a is None for a in info['ans'][k]]))) for k in range(len(info['names']))}


def reliability(c, t, bins=REL_BINS):
    """Таблица надёжности (описательно): корзины заявки равной ширины — число задач, средняя заявка, доля верных."""
    k = np.minimum((np.asarray(c) * bins).astype(int), bins - 1)
    return [dict(lo=i / bins, n=int((k == i).sum()), claim=(float(np.mean(c[k == i])) if (k == i).any() else None),
                 acc=(float(np.mean(t[k == i])) if (k == i).any() else None)) for i in range(bins)]


def point_extras(st, info, F, cl, v, K):
    """Описательное и замки на точке среды: тождество Брайера FEAT (К4), ИОИ FEAT не выше POST-CV (К2), AGREE по задачам против
    agree_conf, wc POST по векторам против post_stats, FEAT-L на ID (контроль неспецифичности), верхушка 10 %, оракул, надёжность."""
    idi, ood = info['idi'], info['ood']
    t, c = v['t'], cl['POST-CV']
    out = {}
    for e, r in (('FEAT-L', K['r_L']), ('FEAT-T', K.get('r_T')), ('FEAT-L1', K.get('r_L1')), ('FEAT-0.5', K.get('r_fix'))):
        if r is None:
            continue
        me = S.meas(t, cl[e])
        if not abs(me['brier'] - float(brier_r(F, r))) <= TOL_EQ:
            raise Stop(f'СТОП: тождество Брайера {e} не сошлось: {me["brier"]!r} против {float(brier_r(F, r))!r}')
        if me['ioi'] > F['ioi POST-CV'] + TOL_EQ:
            raise Stop(f'СТОП: ИОИ {e} выше ИОИ POST-CV при r ≤ 1')
    t_ag, c_ag = W.agree_per_task(st, idi, ood)
    if not abs(S.meas(t_ag, c_ag)['brier'] - F['brier AGREE']) <= TOL_EQ:
        raise Stop('СТОП: AGREE по задачам (ocdiv2.agree_per_task) разошёлся с ocdiv.agree_conf')
    order = np.argsort(c, kind='stable')                              # совет 85, п. 2: Мерфи — у POST-CV и FEAT-L одни группы
    out['murphy'] = {'POST-CV': murphy(c, t, order), 'FEAT-L': murphy(cl['FEAT-L'], t, order), 'AGREE': murphy(c_ag, t_ag)}
    for e, mu in out['murphy'].items():
        ref_b = F['brier AGREE'] if e == 'AGREE' else (F['brier POST-CV'] if e == 'POST-CV' else float(brier_r(F, K['r_L'])))
        if not (abs(mu['gap']) <= TOL_EQ and abs(mu['brier'] - ref_b) <= TOL_EQ):
            raise Stop(f'СТОП: разложение Мерфи {e} не сошлось с Брайером: остаток {mu["gap"]!r}')
    t_id, c_id = post_cv_id_vec(st, idi)
    if not abs((np.mean(t_id) - np.mean(c_id)) - F['wc POST']) <= TOL_EQ:
        raise Stop('СТОП: заявки POST-CV на ID (вложенная кросс-подгонка) разошлись с wc POST')
    m0, m1_ = S.meas(t_id, c_id), S.meas(t_id, feat(c_id, K['r_L']))
    out['id_control'] = dict(brier_post=m0['brier'], brier_feat_l=m1_['brier'], d=m1_['brier'] - m0['brier'], ct_post=m0['C'] - m0['T'],
                             ct_feat_l=m1_['C'] - m1_['T'], n=int(len(t_id)))
    out['top10'] = {e: OCC.top_frac(cl[e], t) for e in ('POST-CV', 'FEAT-L')}
    cs = st['corr'][st['keep']]
    out['oracle_ood'] = float(cs[:, ood].any(0).mean())
    out['reliability_post_cv'] = reliability(c, t)
    out['tau_min_claim_over_half'] = (float(cl['FEAT-tau-L'][c > 0.5].min()) if ('FEAT-tau-L' in cl and (c > 0.5).any()) else None)
    return out


def _rep(fc):
    Wd = P._W
    F, _, _ = stats_env(Wd['st'], fc[0], fc[1], Wd['fx'], Wd['K'])
    return [F[k] for k in Wd['keys']]


def env_run(env, set_name, K, B, workers, seed_cv=None):
    """Одна среда: проверка метода (только ID) и состав толпы — ocdiv2.prepare_id; точка, замки и описательное; B повторов бутстрепа
    (задачи ID и вне диапазона выбираются отдельно, как ocpost.env_boot, стр. 248–250) — FEAT пересчитывается в каждом повторе."""
    meta = env['meta']
    name = meta['name']
    n_id = sum(p['range'] == 'ID' for p in env['problems'])
    sc = seed_list(set_name, name, 'cv') if seed_cv is None else seed_cv
    st, info = W.prepare_id(env, sc, n_id)
    n_ood_bit = check_shift_bit(env, info['rid'])
    names = [info['names'][k] for k in info['keep']]
    out = dict(name=name, X=int(meta['X']), n_id=int(info['rid'].sum()), n_ood=n_ood_bit, crowd=[nm.split('@')[0] for nm in names],
               n_heads=len(env['heads']), valid=bool(info['valid']), min_each=info.get('min_each'),
               method={k.split('@')[0]: v for k, v in info['method'].items()}, acc=acc_by_head(info))
    if not info['valid']:
        return out, None
    fx = next((i for i, nm in enumerate(names) if nm.split('@')[0] == V.FIXED_NEW), None)
    idi, ood = info['idi'], info['ood']
    t0 = time.time()
    F, cl, v = stats_env(st, idi, ood, fx, K)
    out['point'] = F
    out['extras'] = point_extras(st, info, F, cl, v, K)
    out['sec_point'] = round(time.time() - t0, 3)
    boots = None
    if B:
        g = np.random.default_rng(seed_list(set_name, name, 'boot'))
        draws = [(g.choice(idi, len(idi)), g.choice(ood, len(ood))) for _ in range(B)]
        keys = sorted(F)
        t1 = time.time()
        bt = np.array(P._pmap(_rep, draws, dict(st=st, keys=keys, fx=fx, K=K), workers), float).T
        out['sec_per_rep'] = (time.time() - t1) / B
        boots = {k: bt[j] for j, k in enumerate(keys)}
    return out, boots


def env_derived(res, boots, r_L, r_T, r_L1=None, r_fix=None):
    """Производные среды: точка, ст. откл. повторов и их сдвиг; повторы производных — для среднего по средам."""
    dp = {k: float(v) for k, v in derive(res['point'], r_L, r_T, r_L1, r_fix).items()}
    db = derive(boots, r_L, r_T, r_L1, r_fix) if boots is not None else None
    sd = {k: float(np.nanstd(db[k], ddof=1)) for k in db} if db is not None else {}
    return dp, db, sd


# ───────────── обучающий набор «длины» (Р1)
def _rep_post(fc):
    Wd = P._W
    v = post_cv_vec(Wd['st'], fc[0], fc[1])
    return [float(np.mean(v['t'])), float(np.mean(v['c']))]


def train_length_core(envs, ref, B_L=0, workers=1, r_l_expected=R_L, r_l1_expected=R_L1, l1_envs=R_L1_ENVS):
    """Обучающий набор «длины» (DESIGN §1.4, Р1): тест OCDIV-02 тем же кодом и теми же зёрнами (SEED_CV2 + off_of, как ocdiv2.test,
    стр. 547–549). Сверка состава и годности сред, T и C POST-CV по средам и r_L с analysis.json OCDIV-02 и с R_L — расхождение
    больше TOL_REF — СТОП. Пары (заявка, верность) вне диапазона — для FEAT-iso-L и FEAT-tau-L; B_L повторов — чувствительность r_L.
    Совет 85, п. 8: оракул вне диапазона каждой среды (как ocdiv2.py, стр. 312) сверяется с analysis.json; r_L′ = ΣT/ΣC по средам
    с оракулом эталона > 0 — тем же кодом; состав сред и r_L′ против R_L1_ENVS и R_L1 — расхождение — СТОП."""
    names = sorted(envs, key=lambda n: int(envs[n]['meta']['X']))
    if sorted(names) != sorted(ref['envs']):
        raise Stop(f"СТОП: среды «длины» {names} не совпали с analysis.json OCDIV-02 {sorted(ref['envs'])}")
    res, xs, ys, T_, C_, reps = {}, [], [], [], [], {}
    for name in names:
        env, rr = envs[name], ref['envs'][name]
        seed = W.SEED_CV2 + W.off_of(env['meta'])
        if rr.get('seeds', {}).get('cv', seed) != seed:
            raise Stop(f"СТОП: зерно частей {name} {seed} не то, что в OCDIV-02 ({rr['seeds']['cv']})")
        n_id = sum(p['range'] == 'ID' for p in env['problems'])
        st, info = W.prepare_id(env, seed, n_id)
        check_shift_bit(env, info['rid'])
        crowd = [info['names'][k].split('@')[0] for k in info['keep']]
        if bool(info['valid']) != bool(rr['valid']) or crowd != list(rr['crowd']):
            raise Stop(f"СТОП: годность или толпа {name} не совпали с OCDIV-02: {info['valid']} {crowd} против {rr['valid']} {rr['crowd']}")
        res[name] = dict(X=int(env['meta']['X']), valid=bool(info['valid']), crowd=crowd, seed_cv=int(seed))
        if not info['valid']:
            continue
        names_k = [info['names'][k] for k in info['keep']]
        fx = next((i for i, nm in enumerate(names_k) if nm.split('@')[0] == V.FIXED_NEW), None)
        r = V.stats_div(st, info['idi'], info['ood'], fx)
        for k in ('T POST-CV', 'C POST-CV'):
            if not abs(r[k] - rr['point'][k]) <= TOL_REF:
                raise Stop(f"СТОП: {k} в {name} пересчитано {r[k]!r}, в OCDIV-02 {rr['point'][k]!r}")
        v = post_cv_vec(st, info['idi'], info['ood'])
        m = S.meas(v['t'], v['c'])
        if not (abs(m['T'] - r['T POST-CV']) <= TOL_EQ and abs(m['C'] - r['C POST-CV']) <= TOL_EQ):
            raise Stop(f'СТОП: векторы POST-CV разошлись с post_stats в {name}')
        xs.append(v['c'])
        ys.append(v['t'])
        T_.append(r['T POST-CV'])
        C_.append(r['C POST-CV'])
        orc = float(st['corr'][st['keep']][:, info['ood']].any(0).mean())          # как ocdiv2.py, стр. 312
        if 'oracle_ood' not in rr or not abs(orc - float(rr['oracle_ood'])) <= TOL_REF:
            raise Stop(f"СТОП: оракул вне диапазона {name} пересчитан {orc!r}, в OCDIV-02 {rr.get('oracle_ood')!r}")
        res[name].update(T=r['T POST-CV'], C=r['C POST-CV'], n_ood=int(len(v['t'])), oracle_ood=orc)
        if B_L:
            g = np.random.default_rng(seed_list('len', name, 'boot'))
            idi, ood = info['idi'], info['ood']
            draws = [(g.choice(idi, len(idi)), g.choice(ood, len(ood))) for _ in range(B_L)]
            reps[name] = np.array(P._pmap(_rep_post, draws, dict(st=st), workers), float)
    if not T_:
        raise Stop('СТОП: в «длине» нет годных сред')
    r_L = float(np.mean(T_) / np.mean(C_))
    ref_ratio = float(ref['parts_mean']['T POST-CV'] / ref['parts_mean']['C POST-CV'])
    if not (abs(r_L - ref_ratio) <= TOL_REF and abs(r_L - r_l_expected) <= TOL_REF):
        raise Stop(f'СТОП: r_L пересчитан {r_L!r}, в analysis.json {ref_ratio!r}, в коде {r_l_expected!r}')
    inc = tuple(n for n in names if res[n]['valid'] and float(ref['envs'][n]['oracle_ood']) > 0)    # совет 85, п. 8: порог «> 0»
    if inc != tuple(l1_envs):
        raise Stop(f'СТОП: среды r_L′ (оракул > 0) {inc}, в коде {tuple(l1_envs)}')
    r_L1 = float(sum(res[n]['T'] for n in inc) / sum(res[n]['C'] for n in inc))
    if not abs(r_L1 - r_l1_expected) <= TOL_REF:
        raise Stop(f'СТОП: r_L′ пересчитан {r_L1!r}, в коде {r_l1_expected!r}')
    iso_x, iso_y = np.concatenate(xs), np.concatenate(ys)
    tau, tau_info = fit_tau(iso_x, iso_y)
    sens = None
    if reps:
        rb = np.mean([reps[n][:, 0] for n in reps], axis=0) / np.mean([reps[n][:, 1] for n in reps], axis=0)
        sens = dict(B=int(B_L), sd=float(np.std(rb, ddof=1)), q025=float(np.quantile(rb, 0.025)), q975=float(np.quantile(rb, 0.975)))
    K = dict(r_L=float(r_l_expected), iso_x=iso_x, iso_y=iso_y, tau=tau)     # FEAT-L — константа кода (она же в PREREG); пересчёт — сверка
    return dict(r_L=r_L, r_L_ref=ref_ratio, r_L_code=r_l_expected, envs=res, n_pairs=int(len(iso_x)), tau=tau, tau_fit=tau_info,
                iso_mean=float(np.mean(feat_iso(iso_x, iso_x, iso_y))), r_L_sensitivity=sens,
                r_L1=r_L1, r_L1_code=float(r_l1_expected), r_L1_envs=list(inc),
                oracle={n: res[n].get('oracle_ood') for n in names}), K


def train_length(work, B_L, workers):
    """Сборка теста OCDIV-02 (ocdiv2.merge, фаза test2) в рабочий каталог, загрузка, толпа — как ocdiv2.test; затем train_length_core."""
    dirs = sorted(glob.glob(os.path.join(ROOT, LEN_GLOB)))
    if len(dirs) != LEN_N:
        raise Stop(f'СТОП: заданий «длины» {len(dirs)}, нужно {LEN_N}')
    mdir = os.path.join(work, 'len')
    W.merge(mdir, 'test2', 'length', dirs)
    d, envs = S.load_new(mdir)
    hm = {h['model']: h for h in d['heads']}
    names_c, dropped = V.effective_crowd(hm)
    ref = json.load(open(os.path.join(ROOT, LEN_REF), encoding='utf-8'))
    if list(names_c) != list(ref['crowd_effective']):
        raise Stop(f"СТОП: толпа «длины» {names_c} не та, что в OCDIV-02 {ref['crowd_effective']}")
    envs_c = {n: dict(e, heads=[h for h in e['heads'] if h['model'] in names_c]) for n, e in envs.items()}
    out, K = train_length_core(envs_c, ref, B_L, workers)
    out.update(n_dirs=len(dirs), head_errors=d.get('head_errors', []), crowd_dropped=dropped)
    return out, K


# ───────────── архив «тысяч» (Р2, Р3, Р5)
def load_archive(work):
    """34 среды DISTILL-05: test7 и пилот 3 — сборка distill04_extract.merge_d4 (как distill05_extract merge), загрузка, толпа."""
    envs, phase_of, info = {}, {}, {}
    for phase, pat in ARCH_GLOBS.items():
        dirs = sorted(glob.glob(os.path.join(ROOT, pat)))
        if len(dirs) != N_HEADS * len(ARCH_X[phase]):
            raise Stop(f'СТОП: заданий {phase} {len(dirs)}, нужно {N_HEADS * len(ARCH_X[phase])}')
        mdir = os.path.join(work, f'arch_{phase}')
        X5.X4.merge_d4(mdir, phase, 'thousands', dirs)
        d, e = S.load_new(mdir)
        want = {f'T_X{x}_p3' for x in ARCH_X[phase]}
        if set(e) != want:
            raise Stop(f'СТОП: среды {phase} {sorted(e)} не те, что в distill05_extract')
        hm = {h['model']: h for h in d['heads']}
        names_c, dropped = V.effective_crowd(hm)
        for n, env in e.items():
            envs[n] = dict(env, heads=[h for h in env['heads'] if h['model'] in names_c])
            phase_of[n] = phase
        spt = {h['model']: {en: (sec / len(e[en]['problems']) if sec else None) for en, sec in (h.get('seconds_env') or {}).items() if en in e}
               for h in d['heads']}                         # время извлечения на задачу (поле времени — белый список raw_status)
        allv = [x for v in spt.values() for x in v.values() if x]
        info[phase] = dict(n_dirs=len(dirs), crowd_effective=names_c, crowd_dropped=dropped, head_errors=d.get('head_errors', []),
                           sec_per_task=spt, sec_per_task_max=(max(allv) if allv else None),
                           job_seconds_max_1100=(1100 * max(allv) if allv else None))
    return envs, phase_of, info


def archive_core(envs, phase_of, K, B, workers, n_power=POWER_N):
    """Разбор архива: среды (точка и B повторов), r_T и r_T «без одной среды», производные, правила на архиве (описательно), мощность,
    выбор m, активность части Б, ожидания, кромки, время. Константы FEAT-L (K) на «тысячах» не меняются (замок К-архив)."""
    k_before = dict(r_L=K['r_L'], tau=K.get('tau'), iso=(None if K.get('iso_x') is None else
                                                          hashlib.sha256(np.ascontiguousarray(K['iso_x']).tobytes() + np.ascontiguousarray(K['iso_y']).tobytes()).hexdigest()))
    res, boots = {}, {}
    order = sorted(envs, key=lambda n: int(envs[n]['meta']['X']))
    for name in order:
        t0 = time.time()
        r, bt = env_run(envs[name], 'arch', K, B, workers)
        r['phase'] = phase_of[name]
        r['seconds'] = round(time.time() - t0, 1)
        res[name], boots[name] = r, bt
        msg = f"T {r['point']['T POST-CV']:.4f} C {r['point']['C POST-CV']:.4f}" if r['valid'] else 'не годна'
        print(f"{name} ({r['phase']}): ID {r['n_id']}, вне {r['n_ood']}, толпа {len(r['crowd'])} из {r['n_heads']}, {msg}, {r['seconds']} с", flush=True)
    valid = [n for n in order if res[n]['valid']]
    stop = []
    if len(valid) < 2:
        return dict(envs=res, valid=valid, n_envs=len(order), r_T=float('nan'), stop=[f'годных сред {len(valid)} — правило не определено'])
    if len(valid) < int(np.ceil(P.MIN_VALID_FRAC * len(order))):
        stop.append(f'годных сред {len(valid)} из {len(order)} — меньше 0,8')
    sT = float(sum(res[n]['point']['T POST-CV'] for n in valid))
    sC = float(sum(res[n]['point']['C POST-CV'] for n in valid))
    r_T = sT / sC if sC > 0 else float('nan')
    loo = {n: (sT - res[n]['point']['T POST-CV']) / (sC - res[n]['point']['C POST-CV']) for n in valid}
    if not (0.0 < r_T <= 1.0 and all(0.0 < x <= 1.0 for x in loo.values())):
        stop.append(f'r_T {r_T} или r_T без одной среды вне (0; 1]: FEAT-T — не понижение')
        return dict(envs=res, valid=valid, r_T=r_T, stop=stop)
    dpts, dbts = {}, {}
    for n in valid:
        dp, db, sd = env_derived(res[n], boots[n], K['r_L'], loo[n])
        res[n]['derived'], res[n]['derived_sd'] = dp, sd
        res[n]['r_T_loo'] = loo[n]
        dpts[n], dbts[n] = dp, db
        # замок тождества середины (DESIGN §4): знак d1 — знак r* − (1 + r_L)/2, знак d4 — знак r* − (1 + r_T без среды)/2
        for key, r_ in (('d1', K['r_L']), ('d4', loo[n])):
            gap = dp['r*'] - (1 + r_) / 2
            if abs(gap) > 1e-9 and np.sign(dp[key]) != np.sign(gap):
                raise Stop(f'СТОП: тождество середины не сошлось в {n} ({key})')
    rules_descr = {}
    power, sds_all = {}, {}
    for rule, (key, label) in RULES.items():
        pts = {n: dpts[n][key] for n in valid}
        bts = {n: dbts[n][key] for n in valid} if B else None
        if B:
            rules_descr[rule] = dict(rule_entry(pts, bts, True), label=label, note='архив — не вердикт; правило показано для сверки')
        sds = [res[n]['derived_sd'].get(key, float('nan')) for n in valid]
        sds_all[rule] = sds
        power[rule] = power_block(rule, [pts[n] for n in valid], sds, SESOI[rule], n=n_power) if B else None
    descr = {}
    if B:
        for key in DESCR_KEYS:
            pts = {n: dpts[n][key] for n in valid if key in dpts[n]}
            if len(pts) >= 2:
                descr[key] = mean_entry(pts, {n: dbts[n][key] for n in pts}, DESCR_LEVEL)
    out = dict(envs=res, valid=valid, n_envs=len(order), r_T=r_T, r_T_sums=dict(T=sT, C=sC), r_T_loo=loo, rules_descr=rules_descr, descr=descr,
               stop=stop)
    if B and not stop:
        m, pa = choose_m(power['П1'])
        active = {}
        for rule in RULES:
            active[rule], act_info = part_b_active(power[rule], m)
            power[rule]['active'] = dict(active=active[rule], m=m, **act_info)
        out.update(power=power, m_choice=dict(m=m, power_part_a_p1=pa, rule='Р3: m = 24 при мощности части А у П1 ≥ 0,8, иначе 40'),
                   part_b_active=active, expect=expectations(power, m, active))
        out['heterogeneity'] = {rule: A.heterogeneity([dpts[n][key] for n in valid], np.vstack([dbts[n][key] for n in valid]))
                                for rule, (key, _) in RULES.items()}
    edge_L, edge_T = (1 + K['r_L']) / 2, (1 + r_T) / 2
    rs = {n: dpts[n]['r*'] for n in valid}
    out['edges'] = dict(edge_L=edge_L, edge_T=edge_T, r_star=rs, n_below_edge_L=int(sum(x < edge_L for x in rs.values())),
                        n_below_edge_T=int(sum(x < edge_T for x in rs.values())), n=len(rs),
                        ratio_by_env={n: res[n]['point']['T POST-CV'] / res[n]['point']['C POST-CV'] for n in valid})
    secs = [res[n]['sec_per_rep'] for n in valid if 'sec_per_rep' in res[n]]
    if secs:
        spr = float(np.mean(secs))
        out['time'] = dict(sec_per_rep_mean=spr, sec_per_rep_max=float(np.max(secs)), workers=int(workers),
                           test_estimate_s={str(mm): mm * B_TEST * spr for mm in M_CHOICES},
                           note='оценка задания анализа теста: m · 10000 повторов · среднее время повтора при том же числе процессов (без точек и сборки)')
    k_after = dict(r_L=K['r_L'], tau=K.get('tau'), iso=(None if K.get('iso_x') is None else
                                                         hashlib.sha256(np.ascontiguousarray(K['iso_x']).tobytes() + np.ascontiguousarray(K['iso_y']).tobytes()).hexdigest()))
    if k_after != k_before:
        raise Stop('СТОП: константы FEAT-L изменились при разборе «тысяч» (DESIGN §6: подбор по пилоту запрещён)')
    out['feat_l_constants'] = k_before
    return out


def compare_pilot2(arch, path=None):
    """Описательная сверка с пилотом 2 OCDIV-02 (четырёхзначные «тысячи», p = 1; DESIGN §6): T/C POST-CV по средам и общий; полоса —
    [наименьшее − 0,05; наибольшее + 0,05] по средам пилота 2. Вне полосы — «РАСХОЖДЕНИЕ С АРХИВОМ» (разбор — до регистрации)."""
    d = json.load(open(path or os.path.join(ROOT, PILOT2_REF), encoding='utf-8'))
    p2 = {n: e['point']['T POST-CV'] / e['point']['C POST-CV'] for n, e in d['envs'].items() if n.startswith('T_') and e.get('point')}
    lo, hi = min(p2.values()) - SESOI_P3, max(p2.values()) + SESOI_P3
    rt = arch.get('r_T', float('nan'))
    return dict(pilot2_by_env=p2, pilot2_pooled=float(np.mean([d['envs'][n]['point']['T POST-CV'] for n in p2]) /
                                                     np.mean([d['envs'][n]['point']['C POST-CV'] for n in p2])),
                band=[lo, hi], r_T_archive=rt, mismatch=bool(not (lo <= rt <= hi)),
                note='описательно: пилот 2 — четырёхзначные a и p = 1, архив — пятизначные и p = 3')


# ───────────── служебное
def _np(o):
    if isinstance(o, (np.floating, np.integer)):
        return o.item()
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, np.bool_):
        return bool(o)
    raise TypeError(type(o))


def versions():
    import scipy
    import sklearn
    return dict(python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__, sklearn=sklearn.__version__)


def code_hashes():
    mods = [os.path.abspath(__file__), W.__file__, V.__file__, P.__file__, S.__file__, C4.__file__, X5.__file__, X5.X4.__file__, W.D2.__file__,
            D02.__file__, A.__file__, OCC.__file__]
    return {os.path.relpath(p, ROOT): hashlib.sha256(open(p, 'rb').read()).hexdigest() for p in mods}


def summary_lines(out):
    L, Ar = out['length'], out['archive']
    yield f"r_L: пересчитан {L['r_L']:.6f}, analysis.json {L['r_L_ref']:.6f}, в коде {L['r_L_code']:.6f}; τ {L['tau']:.4g} (на границе: {L['tau_fit']['at_bound']})"
    yield f"архив: годных сред {len(Ar['valid'])} из {Ar['n_envs']}; r_T = {Ar['r_T']:.6f}; стоп: {Ar['stop'] or 'нет'}"
    if Ar.get('m_choice'):
        yield f"m = {Ar['m_choice']['m']} (мощность части А у П1 при SESOI {Ar['m_choice']['power_part_a_p1']:.3f})"
        for rule in RULES:
            e = Ar['power'][rule][Ar['m_choice']['m']]['−SESOI']
            yield (f"{rule}: τ {e['tau']:.4f} (верх {e['tau_hi']:.4f}), s {e['s']:.4f}; P(А и Б) при −SESOI {e['rule_f']['tau']['B']['+2']:.3f}; "
                   f"часть Б активна: {Ar['part_b_active'][rule]}; среднее архива {Ar['power'][rule][Ar['m_choice']['m']]['архив']['mu']:+.4f}")
        for e in Ar['expect']:
            yield f"  {e['id']} {e['rule']}: «{e['outcome']}» P {e['p']:.4f} → ожидание {e['expect']:.4f}"
    ed = Ar.get('edges', {})
    if ed:
        yield f"кромки: r* ниже (1 + r_L)/2 = {ed['edge_L']:.4f} — {ed['n_below_edge_L']} из {ed['n']}; ниже (1 + r_T)/2 = {ed['edge_T']:.4f} — {ed['n_below_edge_T']} из {ed['n']}"
    if Ar.get('time'):
        yield f"время повтора: {Ar['time']['sec_per_rep_mean']:.4f} с (наибольшее {Ar['time']['sec_per_rep_max']:.4f}); оценка анализа теста: {Ar['time']['test_estimate_s']}"
    for ph, mi in Ar.get('merge', {}).items():
        if mi.get('sec_per_task_max'):
            yield f"извлечение {ph}: наибольшее время на задачу {mi['sec_per_task_max']:.3f} с — задание в 1100 задач до {mi['job_seconds_max_1100'] / 60:.0f} мин"
    c2 = out.get('compare_pilot2')
    if c2:
        yield f"сверка с пилотом 2 OCDIV-02: полоса [{c2['band'][0]:.3f}; {c2['band'][1]:.3f}], r_T архива {c2['r_T_archive']:.4f}" + \
              (' — РАСХОЖДЕНИЕ С АРХИВОМ' if c2['mismatch'] else '')


def pilot_arch(dst, work, B, B_L, workers, n_power=POWER_N):
    t00 = time.time()
    os.makedirs(work, exist_ok=True)
    L, K = train_length(work, B_L, workers)
    print(f"«длина»: r_L {L['r_L']:.9f} сверен; пар {L['n_pairs']}; τ {L['tau']:.4g}", flush=True)
    envs, phase_of, minfo = load_archive(work)
    Ar = archive_core(envs, phase_of, K, B, workers, n_power)
    Ar['merge'] = minfo
    out = dict(mode='pilot_arch', versions=versions(), code=code_hashes(), B=B, B_len=B_L, workers=workers, seed=SEED_F, level=LEVEL, z=Z,
               sesoi=SESOI, sesoi_p3=SESOI_P3, rules={k: v[1] for k, v in RULES.items()}, length=L, archive=Ar)
    if 'r_T' in Ar and np.isfinite(Ar['r_T']):
        out['compare_pilot2'] = compare_pilot2(Ar)
    out['seconds'] = round(time.time() - t00, 1)
    json.dump(out, open(dst, 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=_np)
    for line in summary_lines(out):
        print(line)
    print('всего', out['seconds'], 'с')
    return 1 if Ar.get('stop') else 0


def check_heads(d, names_c, dropped):
    """Вход теста (как scales_d5.check_heads, повтор 2 критика DISTILL-05, Н1): все семь голов ocdiv.CROWD с ответами, без ошибок загрузки,
    с ревизией и версиями пилота. Иначе — СТОП: сбой задания не должен читаться как научный исход «не решено»."""
    ok = [h for h in d.get('heads', []) if 'cols' in h]
    errs = d.get('head_errors') or []
    if len(ok) != N_HEADS or errs or len(names_c) != N_HEADS or dropped:
        raise Stop(f'СТОП: голов с ответами {len(ok)} из {N_HEADS}, ошибок загрузки {len(errs)}, в толпе {len(names_c)}, выбыли {dropped}')


def test(dst, mdir, work, B, workers):
    """Анализ теста — после PREREG (DESIGN §4, §5, §10). Константы теста задаются в PREREG; до этого анализ не идёт."""
    assert R_T is not None and M_TEST in M_CHOICES and isinstance(PART_B_ACTIVE, dict) and set(PART_B_ACTIVE) == set(RULES) \
        and TEST_X is not None and len(TEST_X) == M_TEST, 'константы PREREG не записаны: анализ теста не идёт'
    if not all(deep_carry(x) == (x in DEEP_X) for x in TEST_X):
        raise Stop(f'СТОП: страты DEEP_X {DEEP_X} не совпали с правилом (X + 1) % 100 = 0 на X теста')
    t00 = time.time()
    d, envs = S.load_new(mdir)
    want = {f'T_X{x}_p3' for x in TEST_X}
    if set(envs) != want:
        raise Stop(f'СТОП: среды теста {sorted(envs)} не те, что в PREREG')
    hm = {h['model']: h for h in d['heads']}
    names_c, dropped = V.effective_crowd(hm)
    check_heads(d, names_c, dropped)
    L, K = train_length(work, 0, workers)                           # после проверки входа: СТОП по входу не ждёт пересчёта «длины»
    K['r_T'], K['r_L1'], K['r_fix'] = R_T, R_L1, R_FIX
    res, boots = {}, {}
    order = sorted(envs, key=lambda n: int(envs[n]['meta']['X']))
    for name in order:
        env_c = dict(envs[name], heads=[h for h in envs[name]['heads'] if h['model'] in names_c])
        t0 = time.time()
        res[name], boots[name] = env_run(env_c, 'test', K, B, workers)
        res[name]['seconds'] = round(time.time() - t0, 1)
        print(f"{name}: годна {res[name]['valid']}, толпа {len(res[name]['crowd'])}, {res[name]['seconds']} с", flush=True)
    valid = [n for n in order if res[n]['valid']]
    method_ok = bool(len(valid) >= int(np.ceil(P.MIN_VALID_FRAC * len(order))))
    dpts, dbts = {}, {}
    for n in valid:
        dp, db, sd = env_derived(res[n], boots[n], K['r_L'], R_T, R_L1, R_FIX)
        res[n]['derived'], res[n]['derived_sd'] = dp, sd
        dpts[n], dbts[n] = dp, db
    out = dict(mode='test', versions=versions(), code=code_hashes(), B=B, seed=SEED_F, level=LEVEL, z=Z, sesoi=SESOI, r_L=K['r_L'], r_T=R_T,
               r_L1=R_L1, r_fix=R_FIX, m=M_TEST, part_b_active=PART_B_ACTIVE, crowd_effective=names_c, crowd_dropped=dropped,
               head_errors=d.get('head_errors', []), length=L, method=dict(ok=method_ok, n_envs=len(order), n_valid=len(valid), valid=valid),
               envs=res, rules={}, descr={})
    for rule, (key, label) in RULES.items():
        e = rule_entry({n: dpts[n][key] for n in valid}, {n: dbts[n][key] for n in valid}, PART_B_ACTIVE[rule])
        e['label'] = label
        if not method_ok:
            e['verdict_rule'], e['verdict'] = e['verdict'], P.U
        out['rules'][rule] = e
    for key in DESCR_KEYS:
        pts = {n: dpts[n][key] for n in valid if key in dpts[n]}
        if len(pts) >= 2:
            out['descr'][key] = mean_entry(pts, {n: dbts[n][key] for n in pts}, DESCR_LEVEL)
    out['descr']['П3 (описательно, вес 0)'] = out['descr'].get('d3')
    out['heterogeneity'] = {rule: A.heterogeneity([dpts[n][key] for n in valid], np.vstack([dbts[n][key] for n in valid]))
                            for rule, (key, _) in RULES.items()}
    out['id_control'] = {n: res[n]['extras']['id_control'] for n in valid}
    rs = {n: dpts[n]['r*'] for n in valid}
    out['edges'] = dict(edge_L=(1 + K['r_L']) / 2, edge_T=(1 + R_T) / 2, edge_L1=(1 + R_L1) / 2, r_star=rs)
    out.update(descriptive_c85(res, boots, dpts, dbts, valid, out, K))
    out['verdicts'] = {rule: out['rules'][rule]['verdict'] for rule in RULES}
    out['seconds'] = round(time.time() - t00, 1)
    json.dump(out, open(dst, 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=_np)
    for line in test_lines(out):
        print(line)
    return 0


def descriptive_c85(res, boots, dpts, dbts, valid, out, K):
    """Описательное совета 85 (всё без вердикта, вес 0): доля сред ниже кромки рядом с вердиктами П1 и П4; разложение Δ2; r₀ с M4;
    средние разложения Мерфи; страты по глубине переноса. В rules кладётся только below_edge и decomposition — вердикт не меняется."""
    add = {}
    rs = out['edges']['r_star']
    out['rules']['П1']['below_edge'] = below_edge(rs, out['edges']['edge_L'])
    out['rules']['П4']['below_edge'] = below_edge(rs, out['edges']['edge_T'])
    if len(valid) >= 2:
        pma = {n: -dpts[n]['d AGREE'] for n in valid}                  # Брайер(POST-CV) − Брайер(AGREE)
        pme = mean_entry(pma, {n: -dbts[n]['d AGREE'] for n in valid}, DESCR_LEVEL)
        e1, e2 = out['rules']['П1'], out['rules']['П2']
        gap = e2['delta'] - (e1['delta'] + pme['delta'])
        if not abs(gap) <= TOL_EQ:
            raise Stop(f'СТОП: разложение Δ2 = Δ1 + [Брайер(POST-CV) − Брайер(AGREE)] не сошлось: {gap!r}')
        e2['decomposition'] = dict(formula='Δ2 = Δ1 + [Брайер(POST-CV) − Брайер(AGREE)]', delta2=e2['delta'], delta1=e1['delta'],
                                   post_minus_agree=pme['delta'], ci_post_minus_agree=pme['ci'], level=DESCR_LEVEL, gap=gap,
                                   T_POST_CV=float(np.mean([res[n]['point']['T POST-CV'] for n in valid])),
                                   T_AGREE=float(np.mean([res[n]['point']['T AGREE'] for n in valid])))
        add['r0'] = r0_entry({n: res[n]['point'] for n in valid}, {n: boots[n] for n in valid})
    add['murphy'] = {e: {k: float(np.mean([res[n]['extras']['murphy'][e][k] for n in valid])) for k in ('rel', 'res', 'unc', 'wb', 'brier')}
                     for e in ('POST-CV', 'FEAT-L', 'AGREE')} if valid else {}
    add['strata'] = {}
    for sname, deep in (('глубокий перенос', True), ('остальные', False)):
        ns = [n for n in valid if (res[n]['X'] in DEEP_X) == deep]
        add['strata'][sname] = dict(X=[res[n]['X'] for n in ns], n=len(ns), rule=('X из DEEP_X: (X + 1) % 100 = 0' if deep else 'прочие X'),
                                    stats=({k: mean_entry({n: dpts[n][k] for n in ns}, {n: dbts[n][k] for n in ns}, DESCR_LEVEL) for k in STRATA_KEYS}
                                           if len(ns) >= 2 else {}))
    return add


def test_lines(out):
    """Сводка анализа теста: вердикты, рядом — доля сред ниже кромки (П1, П4) и разложение Δ2 (П2); затем r₀, Мерфи, страты."""
    for rule in RULES:
        e = out['rules'][rule]
        yield f"{rule}: Δ {e['delta']:+.4f} M4 [{e['ci'][0]:+.4f}; {e['ci'][1]:+.4f}] t {e.get('t_envs', float('nan')):+.2f} — {e['verdict']}"
        if 'below_edge' in e:
            b = e['below_edge']
            yield f"  сред с r* ниже кромки {b['edge']:.4f}: {b['n_below']} из {b['n']} (описательно)"
        if 'decomposition' in e:
            dc = e['decomposition']
            yield (f"  {dc['formula']}: {dc['delta2']:+.4f} = {dc['delta1']:+.4f} + ({dc['post_minus_agree']:+.4f}); доля верных: POST-CV "
                   f"{dc['T_POST_CV']:.4f}, AGREE {dc['T_AGREE']:.4f} (описательно)")
    if out.get('r0'):
        r0 = out['r0']
        yield (f"r₀ = 2·M1/M2 − 1 = {r0['r0']:.4f}, M4 при {r0['level']} [{r0['ci'][0]:.4f}; {r0['ci'][1]:.4f}]; M1/M2 {r0['M1_over_M2']:.4f}; "
               f"r_L {out['r_L']:.4f}, r_T {out['r_T']:.4f}, r_L′ {out['r_L1']:.4f}, FEAT-0.5 — {out['r_fix']} (описательно)")
    for e, mu in out.get('murphy', {}).items():
        yield f"Мерфи {e}: надёжность {mu['rel']:.4f}, разрешение {mu['res']:.4f}, неопределённость {mu['unc']:.4f}, внутри групп {mu['wb']:+.4f}"
    for sname, s in out.get('strata', {}).items():
        d1 = s['stats'].get('d1')
        yield f"страта «{sname}» (X {s['X']}): сред {s['n']}" + (f"; Δ1 {d1['delta']:+.4f} [{d1['ci'][0]:+.4f}; {d1['ci'][1]:+.4f}]" if d1 else '')


def main(argv=None):
    ap = argparse.ArgumentParser(description='OCFEAT-01: разбор архива и анализ теста')
    sub = ap.add_subparsers(dest='mode', required=True)
    p1 = sub.add_parser('pilot_arch')
    p1.add_argument('dst')
    p1.add_argument('--work', required=True)
    p1.add_argument('--boot', type=int, default=B_PILOT)
    p1.add_argument('--boot-len', type=int, default=B_LEN)
    p1.add_argument('--workers', type=int, default=1)
    p2 = sub.add_parser('test')
    p2.add_argument('dst')
    p2.add_argument('mdir')
    p2.add_argument('--work', required=True)
    p2.add_argument('--boot', type=int, default=B_TEST)
    p2.add_argument('--workers', type=int, default=1)
    a = ap.parse_args(argv)
    try:
        if a.mode == 'pilot_arch':
            return pilot_arch(a.dst, a.work, a.boot, a.boot_len, a.workers)
        return test(a.dst, a.mdir, a.work, a.boot, a.workers)
    except Stop as e:
        print(e, flush=True)
        return 1


if __name__ == '__main__':
    sys.exit(main())
