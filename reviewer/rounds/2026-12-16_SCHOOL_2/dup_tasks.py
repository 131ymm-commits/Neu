"""Дубли задач по правде (SCHOOL р2, после находки арбитра 4 — код 44 = код 3): все пары кодов 0–50 сравниваются на 30 000 случайных
парах чисел длиной 1–10 (по 3000 на длину). Пара — дубль, если ответы совпали везде; «почти дубль» — совпали на ≥ 0,99.
python3 dup_tasks.py <папка kid>   (NOAH_SUBJ=4: все предметы)"""
import json, os, sys
import numpy as np
sys.path.insert(0, sys.argv[1]); os.environ.update(KID_CELL="gru", KID_LEN="7", KID_TASKS="matmul", NOAH_SUBJ="4")
import noah; K = noah.K
rng = np.random.default_rng(20261216); A, B = [], []
for L in range(1, 11):
    lo = 10 ** (L - 1) if L > 1 else 0
    A += [int(x) for x in rng.integers(lo, 10 ** L, 3000)]; B += [int(x) for x in rng.integers(lo, 10 ** L, 3000)]
ans = np.array([[f(a, b) for a, b in zip(A, B)] for _, f in K.FAM])
same, near = [], []
for i in range(len(K.FAM)):
    for j in range(i + 1, len(K.FAM)):
        m = float((ans[i] == ans[j]).mean())
        if m == 1.: same.append([i, j, K.FAM[i][0], K.FAM[j][0]])
        elif m >= .99: near.append([i, j, K.FAM[i][0], K.FAM[j][0], m])
print(json.dumps({"tasks": len(K.FAM), "same": same, "near": near}, ensure_ascii=False))
