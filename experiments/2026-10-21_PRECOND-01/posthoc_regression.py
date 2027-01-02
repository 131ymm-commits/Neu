"""Пост-хок 02.01.2027 к строкам 16 и 82 REPORT_final.md: чего ждать от победителя открытия.

Регрет 64 клеток на 9 задачах открытия — reviewer/rounds/2027-01-02_MATH_1/precond_truth/Y.npy
(собрал математик из голосов и правды открытия); здесь он сверен со средними open_an.json.
Модель — только главные действия восьми вставок, эффекты из open_an.json.
Запуск: python3 -B experiments/2026-10-21_PRECOND-01/posthoc_regression.py
"""
import json
import pathlib

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent
D = ROOT / 'reviewer/rounds/2027-01-02_MATH_1/precond_truth'
Y = np.load(D / 'Y.npy')                                        # задачи × клетки, регрет
cells = json.loads((D / 'meta.json').read_text(encoding='utf-8'))['cells']
op = json.loads((HERE / 'open_an.json').read_text(encoding='utf-8'))
win = json.loads((HERE / 'val_an.json').read_text(encoding='utf-8'))
fx = {k: v['effect_raw'] for k, v in op['main_effects'].items()}
half = np.array([fx[k] for k in fx]) / 2


def model(cell_factors):
    return op['mean_regret']['all64'] + sum((1 if k in cell_factors else -1) * v / 2 for k, v in fx.items())


assert abs(Y.mean() - op['mean_regret']['all64']) < 6e-4        # та же правда, что у отчёта
m = Y.mean(0)
best = int(m.argmin())
arms = op['winners']['arms']
assert cells[best] == op['winners']['obs_cell']
seen_anchor, seen_best = op['mean_regret']['anchor'], m[best]
mod_anchor, mod_best = model(arms['ANCHOR']), model(arms['OBS'])

# план опыта: знаки вставок в клетках — из самого плана (precond_prompts через analyze_precond)
import sys                                                      # noqa: E402
sys.path[:0] = [str(HERE), str(ROOT / 'experiments/2026-10-07_SELECT-01')]
import analyze_precond as A                                     # noqa: E402

pred = Y.mean() + A.X @ np.array([fx[k] / 2 for k in A.PP.F])
i_anchor = [i for i in range(64) if abs(pred[i] - mod_anchor) < 1e-3]
worse = int((pred > mod_anchor + 1e-9).sum())

# мир, где правда — модель, а шум клетки — остаток: как часто победитель хуже опоры
res = Y - Y.mean(1, keepdims=True) - (pred - pred.mean())
sd = np.sqrt((res ** 2).sum() / (Y.size - len(Y) - 8))
rng = np.random.default_rng(20270102)
R = 200000
z = pred + sd / np.sqrt(len(Y)) * rng.standard_normal((R, 64))
lost = float((pred[z.argmin(1)] > mod_anchor).mean())
out = {'открытие': {'опора': round(seen_anchor, 3), 'C12': round(float(seen_best), 3),
                    'выигрыш': round(float(seen_anchor - seen_best), 3)},
       'модель': {'опора': round(mod_anchor, 3), 'C12': round(mod_best, 3), 'выигрыш': round(mod_anchor - mod_best, 3)},
       'проверка': {'выигрыш': win['gain_val']['OBS']},
       'клеток хуже опоры по модели': worse, 'опора среди 64 клеток': bool(i_anchor),
       'шум клетки на задачу': round(float(sd), 3), 'победитель хуже опоры, доля миров': round(lost, 3), 'миров': R}
print(json.dumps(out, ensure_ascii=False, indent=1))
