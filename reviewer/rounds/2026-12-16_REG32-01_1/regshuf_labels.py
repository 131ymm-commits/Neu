"""REG32-01 р1, проверяющий: что остаётся «своим» в метках regshuf (заглушка, без обучения).
README §2: regshuf — «тех же голов с чужими метками, то есть того же добавочного градиента без сведений»; вердикт автора на совет 2
агента: «Головы regshuf могут выучить только частоты меток. Их градиент в сеть — добавочный шум без сведений».
Считаю по коду kid/reg32.py (head_targets, перестановка как в run): долю веса потери голов (вес головы на шаге — λ/(7·T)),
у которой метка regshuf совпадает с меткой reg, и из неё — долю, совпадающую по построению (разряд k вне прочитанной части:
k > t, метка 0 у всех примеров пачки — у них одна длина T).
"""
import os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "kid"))
import reg32

rng = np.random.default_rng(12345); rp = np.random.default_rng(54321)
w_all = w_same = w_det = 0.
byT = {}
for it in range(20000):
    T, a, b = reg32.numbers(rng, reg32.B)
    tg = reg32.head_targets(a, b, T, "a")["a"]          # [T, n, 7]
    pm = rp.permutation(reg32.B); sh = tg[:, pm]
    w = 1. / (7 * T)                                     # вес одной метки (голова k, шаг t) в доле λ на пример
    same = (sh == tg); det = np.zeros_like(same)
    for t in range(T):
        for k in range(7):
            if k > t: det[t, :, k] = True                # вне прочитанной части: 0 у всех примеров
    w_all += w * same.size; w_same += w * same.sum(); w_det += w * det.sum()
    s = byT.setdefault(T, [0., 0., 0.]); s[0] += same.size; s[1] += same.sum(); s[2] += det.sum()
print(f"доля веса голов regshuf с той же меткой, что у reg: {w_same / w_all:.4f}; из неё по построению (k > t): {w_det / w_all:.4f}")
for T in sorted(byT):
    s = byT[T]; print(f"  T = {T}: совпадает {s[1] / s[0]:.4f}, по построению {s[2] / s[0]:.4f} (формула (6 − (T − 1)/2)/7 = {(6 - (T - 1) / 2) / 7:.4f})")
# что несут детерминированные метки: «прочитано ≤ k цифр» — счётчик длины. Связан ли он с ответом задачи 32?
r = np.random.default_rng(3240); n0 = nt = 0
for T in range(1, 8):
    a, b = r.integers(0, 10 ** T, 20000), r.integers(0, 10 ** T, 20000); y = reg32.truth(a, b)
    beyond = (b % 7) >= T; n0 += int(beyond.sum()); nt += len(b)
    print(f"  T = {T}: доля примеров, где разряд (b mod 7) вне числа (ответ 0 по длине): {beyond.mean():.4f}; ответ 0 там всегда: {bool((y[beyond] == 0).all())}")
print(f"доля обучающих примеров (длины 1–7 поровну), где ответ задан длиной числа: {n0 / nt:.4f}")
