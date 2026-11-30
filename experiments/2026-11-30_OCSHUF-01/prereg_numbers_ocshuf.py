#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""OCSHUF-01: числа PREREG по перезамеру пилота на исправленном коде (совет 84) — на раннере (gha_par/ocshuf_pilot2.sh).

Разброс D₇ на пилоте = разброс повторов бутстрепа (в них и задачи, и свежие перестановки): SE_pilot = ст. откл. повторов.
Вклад перестановок — sd_perm² / R, где sd_perm — ст. откл. D₇ по R перестановкам точки. Вклад задач — остаток:
  SE_task² = SE_pilot² − sd_perm² / R;  на тесте: SE_test² = SE_task² · n_пилота / n_теста + sd_perm² / R.
Мощность «больше» при эффекте δ: Φ(δ / SE_test − z), z = Φ⁻¹(1 − 0,0025) (интервал M4 симметричен).
SESOI = 0,08 — выигрыш LR-AGREE над AGREE в OCMIX-01 (R1 −0,081; архив). Ожидания (совет 84, п. 7; разбор — PREREG §9):
  E1 (П1, OCCOR-01) — 0,95 · P(«больше») при эффекте пилота (то же устройство сдвига, что у пилота);
  E2 (П2, OCMIX-01) — 0,95 · мощность при SESOI (перенос эффекта пилота на другой сдвиг не проверен).
Условие повышения C-086 (совет 84, несогласие 3.2): верхняя граница M4 у D_agree ≤ +0,08 — его вероятность при оценке пилота
пишется отдельно. Вес — log₂(мощность при SESOI / 0,0025); П1 и П2 — одна группа опор (совет 84, п. 9).
Выбор R (записан до перезамера, совет 84, п. 4): R = 20, если оценка времени задания теста ≤ 300 мин, иначе R = 10.
  python3 prereg_numbers_ocshuf.py PILOT_JSON TEST_OCCOR TEST_OCMIX DST_JSON"""
import json
import math
import sys

import numpy as np
from scipy.stats import norm

import ocshuf as O

SESOI = O.SESOI
LEVEL = O.LEVEL
T_MAX_MIN = 300


def n_tasks(out_dir):
    d, heads_all = O.Z.load(out_dir)
    by = {O.Z.label(h): h for h in heads_all}
    rid = np.array([p['range'] == 'ID' for p in d['problems']])
    return dict(n_id=int(rid.sum()), n_ood=int((~rid).sum()), missing=[w for w in O.HEADS if w not in by])


def main(a):
    pj, t_occor, t_ocmix, dst = a[:4]
    z = float(norm.ppf(1 - LEVEL))
    p = json.load(open(pj, encoding='utf-8'))
    R, B = p['R'], p['B']
    n_pilot = p['n_id'] + p['n_ood']
    se_pilot, sd_perm = p['D7']['sd'], p['sd_perm_D7']
    se_task2 = max(se_pilot ** 2 - sd_perm ** 2 / R, 0.0)
    sea_pilot = p['D_agree']['sd']
    d7, dag = p['point']['D7'], p['point']['D_agree']
    sec_per_rep = p['seconds'] / max(B, 1)
    out = dict(sesoi=SESOI, level=LEVEL, z=z, R=R, B_pilot=B, n_pilot=n_pilot, se_pilot=se_pilot, sd_perm=sd_perm,
               se_task_pilot=math.sqrt(se_task2), pilot_point=p['point'], pilot_seconds=p['seconds'], rules={})
    print(f"пилот (исправленный код): n {n_pilot}; R {R}; B {B}; D₇ {d7:+.4f} (M4 {[round(x, 4) for x in p['D7']['ci_m4']]}); "
          f"ΔT {p['point']['dT']:+.4f}, ΔC {p['point']['dC']:+.4f}; D_agree {dag:+.4f}; D₈ {p['point']['D8']:+.4f}; "
          f"SE повторов {se_pilot:.4f}; ст. откл. D₇ по перестановкам {sd_perm:.4f}; время {p['seconds']} с")
    for key, tdir, rule_e in (('П1 OCCOR-01', t_occor, 'pilot'), ('П2 OCMIX-01', t_ocmix, 'sesoi')):
        nt = n_tasks(tdir)
        n_test = nt['n_id'] + nt['n_ood']
        se = math.sqrt(se_task2 * n_pilot / n_test + sd_perm ** 2 / R)
        sea = sea_pilot * math.sqrt(n_pilot / n_test)
        pw = lambda dlt: float(norm.cdf(dlt / se - z))
        p_sesoi, p_pilot = pw(SESOI), pw(d7)
        expect = round(0.95 * (p_pilot if rule_e == 'pilot' else p_sesoi), 4)
        p_promote = float(norm.cdf((O.DAGREE_MAX - dag) / sea - z))
        t_min = sec_per_rep * 4000 * n_test / n_pilot / 60
        e = dict(n_test=n_test, missing=nt['missing'], se_test=se, power_sesoi=p_sesoi, power_pilot=p_pilot, expect=expect,
                 expect_rule=rule_e, mde_80=(z + float(norm.ppf(0.8))) * se, bits=round(math.log2(max(p_sesoi, 1e-12) / LEVEL), 2),
                 p_promote_condition=p_promote, est_minutes_B4000=round(t_min, 1))
        out['rules'][key] = e
        print(f"{key}: n {n_test} (нет голов: {nt['missing'] or '—'}); SE {se:.4f}; мощность «больше» при SESOI {SESOI} — {p_sesoi:.4f}, "
              f"при эффекте пилота — {p_pilot:.4f}; MDE(0,8) {e['mde_80']:.4f}; ожидание {expect:.4f} ({'по пилоту' if rule_e == 'pilot' else 'при SESOI'}); "
              f"вес {e['bits']:.2f} бит; P(условие D_agree ≤ +{O.DAGREE_MAX}) {p_promote:.4f}; время B = 4000 ≈ {t_min:.0f} мин")
    worst = max(e['est_minutes_B4000'] for e in out['rules'].values())
    out['R_choice'] = 20 if worst <= T_MAX_MIN else 10
    print(f"выбор R по времени (≤ {T_MAX_MIN} мин на задание): R = {out['R_choice']} (оценка {worst:.0f} мин при R = {R})")
    print(f"ложное решающее в серии: не больше 2 · 2 · {LEVEL} = {4 * LEVEL:.4f}; П1 и П2 — одна группа опор")
    json.dump(out, open(dst, 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=float)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
