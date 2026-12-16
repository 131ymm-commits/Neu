"""SCHOOL р2: решения кода на точной границе README в счёте примеров (≥ 0,05; ≤ 0,1; −0,02; < 0,01; ≥ 0,2).
Меры сводки — доли примеров: acc47 = k/800, guess47_len = Σ_L c_L/800 (по 200 на длину), acc10 = k/300. Граница README в счёте примеров
достижима точно (например, задача 32: угадывание по длинам 250/800 = 0,3125, точность 290/800 — разность ровно 40/800 = 0,05).
Здесь функции school_read.py вызываются на таких входах; ожидание — по букве README (граница включена: «≥ 0,05», «не больше 0,1»,
«не ниже … больше чем на 0,02», застой — «меньше чем на 0,01»). Запуск из корня с окружением дня:
KID_CELL=gru KID_LEN=7 KID_ORDER=msb KID_DREAMFRESH=1 KID_EMA=0.999 KID_TASKS=matmul KID_GROW=24 NOAH_SUBJ=1 python3 <этот файл>"""
import json, os, sys
import numpy as np
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "kid"))
import school_read as SR
D = os.path.dirname(os.path.abspath(__file__))
out = {}

# 1. Г4 v2, задача 32: угадывание по длинам из четырёх долей c_L/200 (как major_len), точность 290/800
def lab(c):  # 200 ответов: самый частый (0) — c раз, остальные 200 − c поровну по 1–9 (каждый < c)
    rest = [1 + i % 9 for i in range(200 - c)]; y = np.array([0] * c + rest); assert np.bincount(y).max() == c; return y
gl = SR.major_len([lab(c) for c in (61, 63, 62, 64)])  # Σ c_L = 250 → 0,3125
ov = 290 / 800 - gl
out["g4_task32_exact_0.05"] = {"guess47_len": gl, "acc47": 290 / 800, "over_len": ov, "count_diff": 290 - 250, "README_pass": True, "code_pass": bool(ov >= SR.GATE2["cur_task_over_len"])}
# все возможные пары (k, Σc) с разностью ровно 40 из 800: сколько раз код говорит «нет»
fails = [k for k in range(40, 801) if not (k / 800 - (k - 40) / 800 >= .05)]
out["g4_exact_0.05_all_k"] = {"pairs": 761, "code_says_fail": len(fails), "examples": fails[:5]}
# 2. Г1 v2, худшая задача: потеря ровно 30/300 = 0,1
fails = [k for k in range(30, 301) if not (k / 300 - (k - 30) / 300 <= .1)]
out["g1_task_exact_0.1_all_k"] = {"pairs": 271, "code_says_fail": len(fails), "examples": fails[:5]}
# 3. Г2 v2, худшая клетка: потеря ровно 80/800 = 0,1
fails = [k for k in range(80, 801) if not (k / 800 - (k - 80) / 800 <= .1)]
out["g2_task_exact_0.1_all_k"] = {"pairs": 721, "code_says_fail": len(fails), "examples": fails[:5]}
# 4. Г1 v2, среднее 24 задач: потеря ровно 0,02 = 144/7200 примеров (среднее долей k/300 — как np.mean в groups)
rng = np.random.default_rng(1); cnt = 0; tot = 0
for _ in range(2000):
    ref = rng.integers(250, 300, 24); end = ref.copy(); drop = 144
    while drop:
        i = rng.integers(0, 24)
        if end[i] > 0: end[i] -= 1; drop -= 1
    mr, me = float(np.mean(ref / 300)), float(np.mean(end / 300)); tot += 1; cnt += not (me >= mr - .02)
out["g1_mean_exact_0.02_random"] = {"cases": tot, "code_says_fail": cnt}
# 5. смена: рост среднего 6 задач ровно 0,01 (Σ Δk = 48 из 6·800) — README: застой при росте меньше 0,01, ровно 0,01 — не застой
rng = np.random.default_rng(2); cnt = 0; tot = 0
for _ in range(2000):
    a = rng.integers(300, 700, 6); g = rng.integers(150, 250, 6); b = a.copy(); up = 48
    while up:
        i = rng.integers(0, 6)
        if b[i] < 800: b[i] += 1; up -= 1
    sa = float(np.mean(a / 800 - g / 800)); sb = float(np.mean(b / 800 - g / 800)); tot += 1; cnt += (sb - sa) < SR.SWITCH["stall_delta"]
out["switch_exact_0.01_random"] = {"cases": tot, "code_says_stall": cnt}
# 6. печать сводки: минимум 0,04999999999999999 печатается как 0,0500 (show: :.4f), а ворота — «НЕ ПРОЙДЕНЫ»
out["print_of_min"] = f"{ov:.4f}"
json.dump(out, open(os.path.join(D, "float_boundary.json"), "w"), ensure_ascii=False, indent=1)
print(json.dumps(out, ensure_ascii=False, indent=1))
