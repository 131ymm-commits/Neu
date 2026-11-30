#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DISTILL-05: строки калибровки (tools/self_calibration.py) — только из expect_d5.json, копии вывода разбора пилота 3 на раннере
(повтор 1 критика 29.11, Ж4: строки E1–E6 прежде набирались вручную).
  python3 calib_rows_d5.py --write   — заменить строки DISTILL-05 строками из expect_d5.json
  python3 calib_rows_d5.py           — сверка: код 0, если строки в self_calibration.py совпадают с expect_d5.json"""
import ast
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
CAL = os.path.join(ROOT, 'tools', 'self_calibration.py')
sys.path.insert(0, HERE)
import scales_d5 as S  # noqa: E402

SHORT = {'Falcon3-1B-Instruct': 'Falcon 1B', 'OLMo-2-0425-1B-Instruct': 'OLMo 1B', 'Qwen2.5-0.5B-Instruct': 'Qwen 0,5B',
         'Qwen2.5-1.5B-Instruct': 'Qwen 1,5B', 'SmolLM2-1.7B-Instruct': 'SmolLM 1,7B', 'SmolLM2-360M-Instruct': 'SmolLM 360M',
         'TinyLlama-1.1B-Chat-v1.0': 'TinyLlama 1,1B'}


def f(x, n=4):
    return f'{x:.{n}f}'.replace('.', ',').replace('-', '−')


def rows():
    X = json.load(open(os.path.join(HERE, 'expect_d5.json'), encoding='utf-8'))
    order = [f'Р1:{S.OLMO}', 'Р2'] + [f'Р1:{h}' for h in S.HEADS if h != S.OLMO]
    out = []
    for key in order:
        x = X['rules'].get(key, {})
        if not x.get('defined') or not X['active'].get(key):
            continue
        what = ('Р2: контраст C1* (доля масштаба 1 у OLMo − средняя доля голов контраста)' if key == 'Р2'
                else f'Р1 {SHORT[key[3:]]}: Δ1* = s1 − s10' + (' (главное правило)' if key == f'Р1:{S.OLMO}' else ' (контроль)'))
        text = (f"E{len(out) + 1} {what} «{x['expect_outcome']}» на свежих средах test7 (ожидаемо {x['m_eff']} из 24), слой без переноса "
                f"(уровень {f(x['level'], 6)} на сторону)")
        note = (f"0,95 × P(«{x['expect_outcome']}») при оценке пилота 3: μ = {f(x['mu'])}, τ = {f(x['tau'])}, сред теста {x['m_eff']} "
                f"(при τ из верхней границы {f(x['tau_hi'])} — {f(x['expect_tau_hi'])}); expect_d5.json (копия вывода разбора пилота 3)"
                + ("; почти то же событие, что E1: обе меры — по долям единиц OLMo" if key == 'Р2' else '') + "; ждёт результата")
        out.append(('DISTILL-05', text, 'PREREG-DISTILL-05 §6', 'вероятность', x['expect'], None, note))
    return out


def current():
    return [ast.literal_eval(line.strip().rstrip(',')) for line in open(CAL, encoding='utf-8') if line.startswith("    ('DISTILL-05',")]


def main(a):
    want = rows()
    if '--write' in a:
        lines = open(CAL, encoding='utf-8').read().split('\n')
        idx = [i for i, line in enumerate(lines) if line.startswith("    ('DISTILL-05',")]
        assert idx and idx == list(range(idx[0], idx[0] + len(idx))), 'строки DISTILL-05 должны идти подряд'
        lines[idx[0]:idx[-1] + 1] = ['    ' + repr(r) + ',' for r in want]
        open(CAL, 'w', encoding='utf-8').write('\n'.join(lines))
        print('записано строк калибровки:', len(want))
        return 0
    ok = current() == want
    print('строки калибровки DISTILL-05 совпадают с expect_d5.json —', ok)
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
