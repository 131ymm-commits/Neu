#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""OCSHUF-01: числа PREREG — разброс по перестановкам, ошибка D на тестах, мощность, ожидания и вес (на раннере, gha_par/).

Разброс D = (разброс по задачам) + (разброс по выбору перестановок):
  SE_task  — из пилота с закреплёнными перестановками (gha_out/ocshuf_pilot/pilot.json: ширина BC-интервала / (2 · z)),
             пересчёт на размер теста: · √(n_пилота / n_теста) по числу задач (ID + OOD);
  sd_perm  — ст. откл. ИОИ LR-SHUF по R_POINT перестановкам на пилоте; вклад в повтор бутстрепа — sd_perm / √RB.
  SE_test = √(SE_task² · n_пилота / n_теста + sd_perm² / RB).
Мощность «больше» при эффекте δ: Φ(δ / SE_test − z), z = Φ⁻¹(1 − 0,0025) (интервал считается симметричным; BC — приближение).
SESOI = 0,08 — величина выигрыша LR-AGREE над AGREE в OCMIX-01 (R1 −0,081; архив), а не эффект пилота.
Ожидание — 0,95 · P(«больше») при эффекте пилота; вес — log₂(мощность при SESOI / 0,0025).
  python3 prereg_numbers_ocshuf.py PILOT_OUT TEST_OCCOR TEST_OCMIX DST_JSON [--R 50] [--RB 20]"""
import json
import math
import os
import sys

import numpy as np
from scipy.stats import norm

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ocshuf as O  # noqa: E402

SESOI = 0.08
LEVEL = O.LEVEL


def n_tasks(out_dir):
    d, heads_all = O.Z.load(out_dir)
    by = {O.Z.label(h): h for h in heads_all}
    missing = [w for w in O.HEADS['occor'] if w not in by]
    rid = np.array([p['range'] == 'ID' for p in d['problems']])
    return dict(n_id=int(rid.sum()), n_ood=int((~rid).sum()), missing=missing)


def main(a):
    pilot_out, t_occor, t_ocmix, dst = a[0], a[1], a[2], a[3]
    R = int(a[a.index('--R') + 1]) if '--R' in a else 50
    RB = int(a[a.index('--RB') + 1]) if '--RB' in a else 20
    z = float(norm.ppf(1 - LEVEL))
    p5 = json.load(open('gha_out/ocshuf_pilot/pilot.json', encoding='utf-8'))
    se_task = (p5['D']['ci'][1] - p5['D']['ci'][0]) / (2 * z)
    d, heads_all = O.Z.load(pilot_out)
    by = {O.Z.label(h): h for h in heads_all}
    pt = O.run(d, [by[w] for w in O.HEADS['occor']], B=0, R=R, workers=1, RB=RB)       # точка по R перестановкам, без бутстрепа
    sd_perm = pt['sd_perm_ioi']
    n_pilot = pt['n_id'] + pt['n_ood']
    delta_pilot = pt['point']['D']
    out = dict(sesoi=SESOI, level=LEVEL, z=z, R=R, RB=RB, se_task_pilot=se_task, sd_perm=sd_perm, n_pilot=n_pilot,
               pilot_point=pt['point'], pilot_D_R5=p5['point']['D'], rules={})
    print(f"пилот: n {n_pilot}; D по {R} перестановкам {delta_pilot:+.4f} (по 5 — {p5['point']['D']:+.4f}); SE по задачам {se_task:.4f}; "
          f"ст. откл. ИОИ LR-SHUF по перестановкам {sd_perm:.4f}")
    for key, tdir in (('П1 OCCOR-01', t_occor), ('П2 OCMIX-01', t_ocmix)):
        nt = n_tasks(tdir)
        n_test = nt['n_id'] + nt['n_ood']
        se = math.sqrt(se_task ** 2 * n_pilot / n_test + sd_perm ** 2 / RB)
        pw = lambda dlt: float(norm.cdf(dlt / se - z))
        p_sesoi, p_pilot = pw(SESOI), pw(delta_pilot)
        e = dict(n_test=n_test, missing=nt['missing'], se_test=se, power_sesoi=p_sesoi, power_pilot=p_pilot,
                 mde_80=(z + float(norm.ppf(0.8))) * se, expect=round(0.95 * p_pilot, 4),
                 bits=round(math.log2(max(p_sesoi, 1e-12) / LEVEL), 2))
        out['rules'][key] = e
        print(f"{key}: n {n_test} (нет голов: {nt['missing'] or '—'}); SE {se:.4f}; мощность «больше» при SESOI {SESOI} — {p_sesoi:.4f}, "
              f"при эффекте пилота — {p_pilot:.4f}; MDE(0,8) {e['mde_80']:.4f}; ожидание {e['expect']:.4f}; вес {e['bits']:.2f} бит")
    print(f"ложное решающее в серии: не больше 2 · 2 · {LEVEL} = {4 * LEVEL:.4f}")
    json.dump(out, open(dst, 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=float)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
