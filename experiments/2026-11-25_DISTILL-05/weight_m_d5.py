#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DISTILL-05, совет 83 (после теста): вес решающих правил при фактическом числе сред теста и проверка направленного слова PREREG §11
«при меньшем числе сред теста вес меньше» — на сетке m = 16 … 24.

Та же модель и тот же код, что в разборе пилота 3: prereg_numbers_d5.power_at (модель «новая среда», 200 000 наборов, зерно
S.SEED + 8), μ = SESOI со знаком оценки пилота 3, τ пилота и τ из верхней границы, s и уровень — из expect_d5.json. Вес —
log₂(меньшая из двух мощностей ожидаемой стороны / уровень), как в prereg_numbers_d5.rules_of. Сверка: при m_eff должен выйти вес
expect_d5.json, при m по архиву (Р2, m = 17) — вес строки лога distill05_p3sum3.
  python3 weight_m_d5.py OUT_DIR        пишет OUT_DIR/weight_m_d5.json; счёт — на раннере (gha_par/distill05_w19.sh)."""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import prereg_numbers_d5 as P  # noqa: E402
import scales_d5 as S  # noqa: E402

GRID = range(16, 25)


def weights(x, d, level, power_at=P.power_at):
    sg = -1.0 if x['mu'] < 0 else 1.0
    rows = {}
    for m in GRID:
        ms, ls = power_at(sg * d, x['tau'], x['s'], m, level, S.SEED + 8)
        mh, lh = power_at(sg * d, x['tau_hi'], x['s'], m, level, S.SEED + 8)
        side, side_hi = (ls, lh) if sg < 0 else (ms, mh)
        rows[m] = dict(decisive=ms + ls, decisive_hi=mh + lh, side=side, side_hi=side_hi,
                       bits=round(math.log2(max(min(side, side_hi), 1e-12) / level), 2))
    return rows


def main(a, power_at=P.power_at):
    out = a[0]
    E = json.load(open(os.path.join(HERE, 'expect_d5.json'), encoding='utf-8'))
    R = E['variants']['star1']['rules']
    res = {}
    for key, d in ((f'Р1:{S.OLMO}', E['sesoi']['Р1']), ('Р2', E['sesoi']['Р2'])):
        x, lv = R[key], S.level_of(key)
        rows = weights(x, d, lv, power_at)
        bits = [rows[m]['bits'] for m in GRID]
        mono = all(b2 >= b1 for b1, b2 in zip(bits, bits[1:]))
        same = rows[x['m_eff']]['bits'] == x['bits']
        res[key] = dict(rows=rows, monotone=mono, m_eff=x['m_eff'], bits_expect=x['bits'], bits_at_m_eff=rows[x['m_eff']]['bits'], same_as_expect=same)
        for m in GRID:
            q = rows[m]
            print(f"{key} m = {m}: решающая при SESOI {q['decisive']:.4f} и {q['decisive_hi']:.4f}; сторона {q['side']:.4f} и {q['side_hi']:.4f}; вес {q['bits']:.2f} бит")
        print(f"{key}: вес не убывает с m на сетке {GRID.start}…{GRID.stop - 1} — {mono}; при m_eff = {x['m_eff']} вес {rows[x['m_eff']]['bits']:.2f}, "
              f"в expect_d5.json {x['bits']:.2f} — {'совпало' if same else 'РАСХОЖДЕНИЕ'}")
    json.dump(res, open(os.path.join(out, 'weight_m_d5.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    return 0 if all(v['same_as_expect'] for v in res.values()) else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
