"""FMM-01: случайное блуждание по flip graph над Z2 на Python — для проверки алгебры переходов в fmm/test_fmm.py, не для поиска.
Это не тот же алгоритм, что fmm/flip.c (правка шапки по находке 11 раунда 1 проверяющего): здесь выбор flip — случайное
слагаемое, позиция и партнёр (не равномерно по парам), нет шага KM с просмотром соседей и нет плюс-переходов, а сведение —
только частного вида (ниже); общего сведения KM Def. 2 (зависимость в группе из трёх и больше) здесь нет.
Слагаемое — (a, b, c), битовые маски. Переходы (проверка алгебры — fmm/test_fmm.py: тензор после каждого шага тот же):
- flip по общему a: (a, b_i, c_i), (a, b_j, c_j) → (a, b_i + b_j, c_i), (a, b_j, c_j + c_i); по общему b и c — так же, роли переставлены;
- слагаемое с нулевым множителем выпадает (ранг −1);
- сведение: два слагаемых с двумя общими множителями сливаются в одно (a, b, c_i + c_j) (ранг −1, при нуле — −2)."""
import random


def _reduce(T):
    """Сводит пары с двумя общими множителями и убирает нулевые слагаемые, пока есть что сводить."""
    changed = True
    while changed:
        changed = False
        T[:] = [t for t in T if t[0] and t[1] and t[2]]
        seen = {}
        for idx, (a, b, c) in enumerate(T):
            for key, rest in (((0, a, b), 2), ((1, a, c), 1), ((2, b, c), 0)):
                if key in seen:
                    j = seen[key]; x = list(T[j]); x[rest] ^= (a, b, c)[rest]; T[j] = tuple(x); T.pop(idx); changed = True; break
                seen[key] = idx
            if changed: break
    return T


def flip(T, i, j, s):
    """Flip пары (i, j) с общим множителем в позиции s (0 — a, 1 — b, 2 — c)."""
    o1, o2 = [q for q in (0, 1, 2) if q != s]
    x, y = list(T[i]), list(T[j]); assert x[s] == y[s]
    x[o1] ^= y[o1]; y[o2] ^= x[o2]  # (b_i + b_j, c_i) и (b_j, c_j + c_i) при s = 0
    T[i], T[j] = tuple(x), tuple(y)


def walk(T, steps, rng, limit=None, log_every=0):
    """Блуждание: случайное слагаемое и позиция; партнёр с тем же множителем; flip; сведение. Возвращает лучшую схему и журнал рангов."""
    T = _reduce(list(T)); best = list(T); hist = []
    for t in range(steps):
        i = rng.randrange(len(T)); s = rng.randrange(3); v = T[i][s]
        js = [j for j in range(len(T)) if j != i and T[j][s] == v]
        if not js: continue
        j = rng.choice(js)
        if rng.random() < .5: i, j = j, i
        flip(T, i, j, s); _reduce(T)
        if len(T) < len(best): best = list(T)
        if log_every and t % log_every == 0: hist.append((t, len(T)))
        if limit and len(best) <= limit: break
    return best, hist
