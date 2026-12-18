"""ВЕСА-1: симметрии весов GRU малыша (kid/gru.py) — перестановка скрытых нейронов со сменой знака.

Нейрон j новой сети — нейрон perm[j] старой со знаком s[j]: h~_j = s_j · h_{perm[j]}, то есть h~ = h Q, где Q[perm[j], j] = s_j
(Q ортогональна; |Q| — та же перестановка без знаков). При h_0 = 0 функция сети не меняется, если
  Wz~ = Wz|Q|, Uz~ = Qᵀ Uz |Q|, bz~ = bz|Q| (и так же r): ворота умножают h поэлементно, их знак менять нельзя;
  Wn~ = Wn Q, Un~ = Qᵀ Un Q, bn~ = bn Q: tanh нечётна, r~ * h~ = (r * h) Q;
  Wo~ = Qᵀ Wo, bo~ = bo.
Каждый параметр меняется как p~ = A p B, где A, B — знаковые перестановки (или единица). Градиент и первый момент Adam (m),
якорь EWC и тень весов меняются так же; второй момент (v) и важность Фишера (F) — с |A|, |B| (знак уходит в квадрат).
Шаг kid2.RNN.step (Adam поэлементно, EWC λ·F·(p − якорь), обрезка градиента по общей норме) переходит в себя: обучение
переставленной сети на тех же примерах даёт переставленную траекторию (до порядка сложения во float). Проверка — kid/test_wsym.py.
Литература (кто раньше): симметрия знаков и перестановок скрытых нейронов — Chen, Lu, Hecht-Nielsen 1993 (по памяти);
полна ли эта группа для GRU, не проверялось.
"""
import numpy as np

GATE = ("z", "r")  # ворота: знак не переносится


def qmat(perm, sign):
    """Q[perm[j], j] = sign[j]."""
    H = len(perm); Q = np.zeros((H, H), np.float64); Q[np.asarray(perm), np.arange(H)] = np.asarray(sign, np.float64)
    return Q


def _sides(k, H):
    """(левая, правая) для параметра k: 'q' — Q, 'a' — |Q|, 'qt' — Qᵀ, None — единица; по формулам из шапки."""
    g = k[-1]
    if k.startswith("W") and k != "Wo": return (None, "a" if g in GATE else "q")
    if k.startswith("U"): return ("qt", "a" if g in GATE else "q")
    if k.startswith("b") and k != "bo": return (None, "a" if g in GATE else "q")
    if k == "Wo": return ("qt", None)
    if k == "bo": return (None, None)
    raise KeyError(k)


def _apply(a, left, right, Q, absval):
    Qs = {"q": Q, "a": np.abs(Q), "qt": Q.T}
    if absval: Qs = {kk: np.abs(v) for kk, v in Qs.items()}
    x = np.asarray(a, np.float64)
    if left is not None: x = Qs[left] @ x
    if right is not None: x = x @ Qs[right]
    return x.astype(a.dtype)


def transform(d, perm, sign, kind="p"):
    """Словарь параметров (или m, A, ema — kind 'p'; v, F — kind 'v') → переставленный со сменой знака. Исходный не трогает."""
    H = len(perm); Q = qmat(perm, sign); out = {}
    for k, a in d.items():
        l, r = _sides(k, H); out[k] = _apply(a, l, r, Q, kind == "v")
    return out


def inverse(perm, sign):
    """Обратное преобразование: Q⁻¹ = Qᵀ, то есть нейрон perm[j] старой сети ← нейрон j новой со знаком s[j]."""
    perm = np.asarray(perm); inv = np.empty_like(perm); inv[perm] = np.arange(len(perm)); return inv, np.asarray(sign)[inv]


def transform_net(n, perm, sign):
    """Сеть kid/gru.py целиком: p, m, v, якорь и Фишер EWC, тень весов. Меняет n на месте, возвращает n."""
    n.p = transform(n.p, perm, sign); n.m = transform(n.m, perm, sign); n.v = transform(n.v, perm, sign, "v")
    if getattr(n, "fisher", None) is not None:
        n.fisher = transform(n.fisher, perm, sign, "v"); n.anchor = transform(n.anchor, perm, sign)
    if getattr(n, "ema", None) is not None: n.ema = transform(n.ema, perm, sign)
    return n


BLOCKS = ((0, 10), (10, 20))  # цифра a, цифра b (kid2.batch); третий блок — код урока, строки 20..IN−1 — добавляет blocks()


def blocks(IN):
    """Всегда горящие one-hot блоки входа малыша (kid2.batch): в каждом шаге — одна цифра a, одна цифра b и код урока."""
    return BLOCKS + ((20, IN),)


def gauge_fix(p, IN=None):
    """Калибровка (литература ВЕСА-1, С1, канон κ шаг 1; вывод агента-исследователя, проверен kid/test_wsym.py):
    функция на входах малыша не меняется при W_g[B, i] += c, b_g[i] −= c (g ∈ z, r, n; B — блок) и при W_o[i, :] += u_i, b_o += k.
    Здесь: среднее строк каждого блока — в смещение ворот, у W_o — среднее по классам в каждой строке и у b_o — в ноль.
    Итог единственный на орбите калибровок; знаковые перестановки с ним перестановочны. Возвращает новый словарь."""
    q = {k: np.asarray(v, np.float64).copy() for k, v in p.items()}; IN = IN or q["Wz"].shape[0]
    for g in ("z", "r", "n"):
        for lo, hi in blocks(IN):
            c = q["W" + g][lo:hi].mean(0); q["W" + g][lo:hi] -= c; q["b" + g] += c
    q["Wo"] -= q["Wo"].mean(1, keepdims=True); q["bo"] -= q["bo"].mean()
    return {k: q[k].astype(np.asarray(p[k]).dtype) for k in q}


def gauge_part(p, IN=None):
    """Калибровочная часть весов: p − gauge_fix(p) по каждому ключу (движение, которое функцию не меняет)."""
    f = gauge_fix(p, IN); return {k: np.asarray(p[k], np.float64) - f[k] for k in p}


def group_log10(H):
    """log10 порядка группы знаковых перестановок H нейронов: 2^H · H!."""
    from math import lgamma, log
    return (H * log(2) + lgamma(H + 1)) / log(10)
