"""MATMUL-2: правда новых задач малыша (KID_TASKS=matmul) — вторым способом и на положительных контролях. python3 kid/test_matmul_tasks.py"""
import os, sys
os.environ["KID_TASKS"] = "matmul"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import kid2

assert kid2.F == 29 and kid2.IN == 49 and len({n for n, _ in kid2.FAM}) == 29
NEW = kid2.FAM[24:]
def dot2(a, b):  # второй способ: по строкам цифр
    L = max(len(str(a)), len(str(b))); return sum(int(x) * int(y) for x, y in zip(str(a).zfill(L), str(b).zfill(L))) % 10
def mat2(a, b):  # второй способ: numpy по строке из 4 последних цифр
    A = np.array([int(c) for c in str(a % 10000).zfill(4)]).reshape(2, 2); Bm = np.array([int(c) for c in str(b % 10000).zfill(4)]).reshape(2, 2)
    return (A @ Bm) % 10
# ручной пример: [[1,2],[3,4]]·[[5,6],[7,8]] = [[19,22],[43,50]] -> mod 10 [[9,2],[3,0]]; строка на столбец 1234·5678: 5+12+21+32 = 70 -> 0
assert [f(1234, 5678) for _, f in NEW] == [0, 9, 2, 3, 0]
assert [f(0, 0) for _, f in NEW] == [0] * 5 and [f(7, 7) for _, f in NEW] == [9, 0, 0, 0, 9]  # одна цифра: A = [[0,0],[0,7]]
r = np.random.default_rng(1); n = 0
for _ in range(20000):
    L = int(r.integers(1, 14)); a, b = int(r.integers(0, 10 ** L)), int(r.integers(0, 10 ** L)); M = mat2(a, b)
    assert NEW[0][1](a, b) == dot2(a, b), (a, b)
    assert [f(a, b) for _, f in NEW[1:]] == [int(M[0, 0]), int(M[0, 1]), int(M[1, 0]), int(M[1, 1])], (a, b); n += 1
# положительные контроли второго способа: заглушка с известной ошибкой расходится, точная копия — нет
wrong = lambda a, b: int(mat2(a, b).T[0, 1])  # перепутаны индексы
bad = sum(wrong(a, b) != NEW[2][1](a, b) for a, b in ((int(x), int(y)) for x, y in r.integers(0, 10 ** 6, (2000, 2))))
assert bad > 500, bad
same = sum(int(mat2(a, b)[0, 1]) != NEW[2][1](a, b) for a, b in ((int(x), int(y)) for x, y in r.integers(0, 10 ** 6, (2000, 2))))
assert same == 0
# batch строит пример той же функцией: правда в Y совпадает со вторым способом
X, Y = kid2.batch(r, [24, 25, 26, 27, 28] * 40, nd=4)
T = X.shape[0]; a = sum(X[t, :, :10].argmax(1).astype(np.int64) * 10 ** t for t in range(T)); b = sum(X[t, :, 10:20].argmax(1).astype(np.int64) * 10 ** t for t in range(T))
f = X[0, :, 20:].argmax(1)
for aa, bb, ff, yy in zip(a, b, f, Y):
    want = dot2(int(aa), int(bb)) if ff == 24 else int(mat2(int(aa), int(bb)).reshape(4)[ff - 25])
    assert yy == want
print(f"MATMUL-2: правда 5 новых задач сверена вторым способом на {n} парах длиной 1–13; контроль с ошибкой расходится в {bad} из 2000, копия — в 0")
