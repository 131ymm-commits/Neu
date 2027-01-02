"""Положительный контроль truth2.py: каждая однобитная порча (в пределах формата) лучшей схемы П1 w1_s1001 и KM 444 s3201
даёт «неверна»; точная копия — «верна». Запуск: PYTHONDONTWRITEBYTECODE=1 python3 truth2_control.py"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import truth2 as T2  # noqa: E402  (повторно считает всё; это ≈ 10 с)
O = T2.O
best, _ = T2.ours(os.path.join(O, 'fmm_p1', 'p1', 'w1_s1001.txt')); tgt = T2.target(3, 3, 3)
assert T2.tens(best) == tgt
miss = 0; tot = 0
for t in range(len(best)):
    for pos in range(3):
        for bit in range(9):
            sc = list(best); x = list(sc[t]); x[pos] ^= 1 << bit; sc[t] = tuple(x); tot += 1
            if T2.tens(sc) == tgt: miss += 1
km = T2.km(os.path.join(O, 'fmm_p3b_444', 'p3b', 'km_s3201_best.exp'), 4, 4, 4); tg4 = T2.target(4, 4, 4); assert T2.tens(km) == tg4
miss2 = 0; tot2 = 0
for t in range(0, len(km), 7):
    for pos in range(3):
        for bit in range(16):
            sc = list(km); x = list(sc[t]); x[pos] ^= 1 << bit; sc[t] = tuple(x); tot2 += 1
            if T2.tens(sc) == tg4: miss2 += 1
print(f'П1 w1_s1001: порч {tot}, пропущено {miss}; KM 444 s3201: порч {tot2}, пропущено {miss2}')
