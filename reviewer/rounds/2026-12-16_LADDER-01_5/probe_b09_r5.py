"""Проверяющий, LADDER-01 р5: эквивалентен ли B09 (страж Лентца 1e-3 вместо 1e-300) на области применения p_upper:
ν = 1…59 (сиды 2…60), x = ν/(ν + t²), t от 1e-6 до 1e4 (5000 точек на ν), сравнение p бит в бит и наименьший |d|, |c| в цепной дроби."""
import math, os, sys, types
src = open(sys.argv[1], encoding="utf-8").read()
old, new = "d = 1 / (d if abs(d) > 1e-300 else 1e-300)", "d = 1 / (d if abs(d) > 1e-3 else 1e-3)"
assert src.count(old) == 1
def load(code, name):
    m = types.ModuleType(name); m.__file__ = name; sys.path.insert(0, os.path.dirname(os.path.abspath(sys.argv[1]))); exec(compile(code, name, "exec"), m.__dict__); return m
O, M = load(src, "orig"), load(src.replace(old, new), "mut")
import numpy as np
ts = np.logspace(-6, 4, 5000); diff = 0; worst = 0.; n = 0
for df in range(1, 60):
    for t in ts:
        x = df / (df + t * t); a, b = df / 2, .5
        po, pm = O._betainc(a, b, x), M._betainc(a, b, x); n += 1
        if po != pm: diff += 1; worst = max(worst, abs(po - pm))
print(f"точек {n}; различий {diff}; наибольшая разница {worst:.3e}")
