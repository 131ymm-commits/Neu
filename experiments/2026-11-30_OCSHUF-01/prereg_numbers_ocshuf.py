#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""OCSHUF-01: числа PREREG по пилоту на исправленном коде — на раннере (gha_par/ocshuf_pilot3.sh; правки совета 84 и проверки
изменённого кода).

Разброс статистики на пилоте = разброс повторов бутстрепа (в них и задачи, и свежие перестановки): SE_pilot = ст. откл. повторов.
Вклад перестановок — sd_perm² / R, где sd_perm — ст. откл. статистики по R перестановкам точки. Вклад задач — остаток:
  SE_task² = SE_pilot² − sd_perm² / R;  на тесте: SE_test² = SE_task² · n_пилота / n_теста + sd_perm² / R.
Так считаются SE у D₇ и у D_mean.
Мощность «больше» при эффекте δ: Φ(δ / SE_test − z), z = Φ⁻¹(1 − 0,0025) (интервал M4 симметричен).
SESOI = 0,08 — выигрыш LR-AGREE над AGREE в OCMIX-01 (R1 −0,081; архив). Ожидания E1 и E2 — по одному правилу:
0,95 · P(«больше») при эффекте пилота (PREREG §6; прежнее правило E2 «при SESOI» отменено, вердикт — PREREG §9).
Условие повышения C-086 (проверка изменённого кода, п. 2): верхняя граница M4 у D_mean ≤ +0,08. Пишутся:
  P(условие) при точке D_mean пилота;
  совместная P(«больше» и условие) в одном тесте — двумерное нормальное с корреляцией повторов пилота, при δ = SESOI и при δ пилота;
  произведение по двум тестам — при независимости тестов (зависимость не оценивалась: головы и код общие).
Ветка «разницы нет в пределах SESOI» достижима при |D₇| ≤ SESOI − z · SE_test.
Вес — log₂(мощность при SESOI / 0,0025); П1 и П2 — одна группа опор (совет 84, п. 9).
Время задания теста: секунды пилота / B · 4000 · n_теста / n_пилота при том же числе процессов (пилот считается с --workers по
числу ядер раннера, как тест). Выбор R (записан до перезамера, совет 84, п. 4): R = 20, если оценка ≤ 300 мин, иначе R = 10.
  python3 prereg_numbers_ocshuf.py PILOT_JSON TEST_OCCOR TEST_OCMIX DST_JSON --cores N"""
import json
import math
import sys

import numpy as np
from scipy.stats import multivariate_normal, norm

import ocshuf as O

SESOI = O.SESOI
LEVEL = O.LEVEL
T_MAX_MIN = 300


def n_tasks(out_dir):
    d, heads_all = O.Z.load(out_dir)
    by = {O.Z.label(h): h for h in heads_all}
    rid = np.array([p['range'] == 'ID' for p in d['problems']])
    return dict(n_id=int(rid.sum()), n_ood=int((~rid).sum()), missing=[w for w in O.HEADS if w not in by])


def se_test(se_pilot, sd_perm, R, n_pilot, n_test):
    se_task2 = max(se_pilot ** 2 - sd_perm ** 2 / R, 0.0)
    return math.sqrt(se_task2 * n_pilot / n_test + sd_perm ** 2 / R)


def p_joint(delta, se7, mu_m, sem, rho, z):
    """P(D̂₇ − z·se7 > 0 и D̂_mean + z·sem ≤ PROMOTE_MAX) при двумерном нормальном (средние delta, mu_m; корреляция rho)."""
    a, b = z * se7, O.PROMOTE_MAX - z * sem
    p_b = float(norm.cdf((b - mu_m) / sem))
    cov = [[se7 ** 2, rho * se7 * sem], [rho * se7 * sem, sem ** 2]]
    p_ab = float(multivariate_normal(mean=[delta, mu_m], cov=cov).cdf([a, b]))
    return max(p_b - p_ab, 0.0)


def main(a):
    pj, t_occor, t_ocmix, dst = a[:4]
    cores = int(a[a.index('--cores') + 1]) if '--cores' in a else None
    z = float(norm.ppf(1 - LEVEL))
    p = json.load(open(pj, encoding='utf-8'))
    R, B = p['R'], p['B']
    n_pilot = p['n_id'] + p['n_ood']
    d7, dm = p['point']['D7'], p['point']['D_mean']
    rho = p['rep_corr_D7_Dmean']
    sec_per_rep = p['seconds'] / max(B, 1)
    out = dict(sesoi=SESOI, level=LEVEL, z=z, R=R, B_pilot=B, n_pilot=n_pilot, cores_pilot=cores, pilot_point=p['point'],
               pilot_seconds=p['seconds'], se_pilot_D7=p['D7']['sd'], sd_perm_D7=p['sd_perm_D7'], se_pilot_Dmean=p['D_mean']['sd'],
               sd_perm_Dmean=p['sd_perm_Dmean'], rep_corr_D7_Dmean=rho, pilot_p3=p['p3'],
               pilot_D7_m4=p['D7']['ci_m4'], pilot_D7_bc=p['D7']['ci_bc'], pilot_D7_z0=p['D7']['z0'],
               pilot_D7_share_reps_below0=p['D7']['share_below0'], rules={})
    print(f"пилот: n {n_pilot}; R {R}; B {B}; процессов {cores}; D₇ {d7:+.4f} (M4 {[round(x, 4) for x in p['D7']['ci_m4']]} → "
          f"{p['D7']['verdict']}; BC {[round(x, 4) for x in p['D7']['ci_bc']]}, z0 {p['D7']['z0']:+.2f}, доля повторов ниже 0 "
          f"{p['D7']['share_below0']:.3f}); ΔT {p['point']['dT']:+.4f}, ΔC {p['point']['dC']:+.4f}; доля ΔC (П3) {p['p3']['share_dC']} "
          f"(самообман > 0 у обоих: {p['p3']['selfdec_both']}); D_mean {dm:+.4f} (верх M4 {p['D_mean']['ci_m4'][1]:+.4f}); "
          f"D_agree {p['point']['D_agree']:+.4f}; D₈ {p['point']['D8']:+.4f}; R1₇ {p['point']['R1_7']:+.4f}; "
          f"SE повторов D₇ {p['D7']['sd']:.4f}, D_mean {p['D_mean']['sd']:.4f}; ст. откл. по перестановкам D₇ {p['sd_perm_D7']:.4f}, "
          f"D_mean {p['sd_perm_Dmean']:.4f}; корреляция повторов D₇ и D_mean {rho:+.3f}; время {p['seconds']} с")
    both = {}
    for key, tdir in (('П1 OCCOR-01', t_occor), ('П2 OCMIX-01', t_ocmix)):
        nt = n_tasks(tdir)
        n_test = nt['n_id'] + nt['n_ood']
        se7 = se_test(p['D7']['sd'], p['sd_perm_D7'], R, n_pilot, n_test)
        sem = se_test(p['D_mean']['sd'], p['sd_perm_Dmean'], R, n_pilot, n_test)
        pw = lambda dlt: float(norm.cdf(dlt / se7 - z))
        p_sesoi, p_pilot = pw(SESOI), pw(d7)
        expect = round(0.95 * p_pilot, 4)
        p_cond = float(norm.cdf((O.PROMOTE_MAX - z * sem - dm) / sem))
        j_sesoi, j_pilot = p_joint(SESOI, se7, dm, sem, rho, z), p_joint(d7, se7, dm, sem, rho, z)
        t_min = sec_per_rep * 4000 * n_test / n_pilot / 60
        e = dict(n_test=n_test, missing=nt['missing'], se_test=se7, se_test_Dmean=sem, power_sesoi=p_sesoi, power_pilot=p_pilot,
                 expect=expect, expect_rule='0,95 · P(«больше») при эффекте пилота', mde_80=(z + float(norm.ppf(0.8))) * se7,
                 equivalence_max_abs_D7=SESOI - z * se7, bits=round(math.log2(max(p_sesoi, 1e-12) / LEVEL), 2),
                 p_condition_at_pilot=p_cond, p_joint_sesoi=j_sesoi, p_joint_pilot=j_pilot, est_minutes_B4000=round(t_min, 1))
        out['rules'][key] = e
        both[key] = (j_sesoi, j_pilot)
        print(f"{key}: n {n_test} (нет голов: {nt['missing'] or '—'}); SE D₇ {se7:.4f}, SE D_mean {sem:.4f}; мощность «больше» при SESOI "
              f"{SESOI} — {p_sesoi:.4f}, при эффекте пилота — {p_pilot:.4f}; MDE(0,8) {e['mde_80']:.4f}; ожидание {expect:.4f}; "
              f"«разницы нет» достижима при |D₇| ≤ {e['equivalence_max_abs_D7']:.4f}; вес {e['bits']:.2f} бит; P(условие D_mean) при пилоте "
              f"{p_cond:.4f}; P(«больше» и условие): при SESOI {j_sesoi:.4f}, при эффекте пилота {j_pilot:.4f}; время B = 4000 ≈ {t_min:.0f} мин")
    out['p_promote_both_tests'] = dict(sesoi=both['П1 OCCOR-01'][0] * both['П2 OCMIX-01'][0], pilot=both['П1 OCCOR-01'][1] * both['П2 OCMIX-01'][1],
                                       note='произведение по двум тестам — при независимости тестов; зависимость не оценивалась')
    print(f"повышение C-086 (оба теста «больше» и условие, при независимости тестов): при SESOI {out['p_promote_both_tests']['sesoi']:.4f}, "
          f"при эффекте пилота {out['p_promote_both_tests']['pilot']:.4f}")
    worst = max(e['est_minutes_B4000'] for e in out['rules'].values())
    out['R_choice'] = 20 if worst <= T_MAX_MIN else 10
    out['margin_340'] = round(340 / worst, 1) if worst > 0 else None
    print(f"выбор R по времени (≤ {T_MAX_MIN} мин на задание): R = {out['R_choice']} (оценка {worst:.0f} мин при R = {R}; запас до 340 мин — "
          f"в {out['margin_340']} раза)")
    print(f"ложное решающее в серии: не больше 2 · 2 · {LEVEL} = {4 * LEVEL:.4f}; П1 и П2 — одна группа опор")
    json.dump(out, open(dst, 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=float)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
