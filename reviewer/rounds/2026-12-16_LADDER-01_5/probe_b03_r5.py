"""Проверяющий, LADDER-01 р5: p_upper у B03 (нет перехода к дополнению в _betainc) против исходного при малых t и n = 10, 60.
Контраст — нормированный шум со средним t·s/√n (t задан точно)."""
import math, os, sys, types
import numpy as np
src = open(sys.argv[1], encoding="utf-8").read()
old, new = "if x > (a + 1) / (a + b + 2): return 1 - _betainc(b, a, 1 - x)", "if x > 2: return 1 - _betainc(b, a, 1 - x)"
assert src.count(old) == 1
def load(code, name):
    m = types.ModuleType(name); m.__file__ = name; sys.path.insert(0, os.path.dirname(os.path.abspath(sys.argv[1]))); exec(compile(code, name, "exec"), m.__dict__); return m
O, M = load(src, "orig"), load(src.replace(old, new), "mut")
for n in (10, 60):
    z = np.random.default_rng(n).normal(0, 1, n); z = (z - z.mean()) / z.std(ddof=1)
    for t in (1e-4, 1e-3, 1e-2, .05, .1, .3, 1., 2.):
        x = t / math.sqrt(n) + z
        print(f"n {n}, t {t:g}: исходный p {O.p_upper(x, n):.6f}; B03 p {M.p_upper(x, n):.6f}")
