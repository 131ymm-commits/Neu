"""Парный t-интервал и квантиль t без scipy (ERRORS № 402: при 10 сидах «точка ± 1,96·ст. откл. бутстрепа» уже 95 %).
tq(p, df) — квантиль распределения Стьюдента: биссекция по функции распределения, плотность интегрируется по Симпсону.
paired_t(d) — [среднее, нижняя, верхняя] 95-процентного интервала среднего парных разностей (ddof 1, t₀,₉₇₅ с df = n − 1)."""
import math
import numpy as np


def _cdf(x, df):  # P(T ≤ x) при x ≥ 0
    c = math.exp(math.lgamma((df + 1) / 2) - math.lgamma(df / 2)) / math.sqrt(df * math.pi)
    g = np.linspace(0, x, 4001); f = c * (1 + g * g / df) ** (-(df + 1) / 2)
    h = x / 4000; s = f[0] + f[-1] + 4 * f[1:-1:2].sum() + 2 * f[2:-1:2].sum()
    return .5 + s * h / 3


def tq(p, df):
    assert .5 < p < 1 and df >= 1
    lo, hi = 0., 1.
    while _cdf(hi, df) < p: hi *= 2
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if _cdf(mid, df) < p else (lo, mid)
    return (lo + hi) / 2


def paired_t(d, p=.975):
    d = np.asarray(d, float); n = len(d); m = float(d.mean())
    if n < 2: return [round(m, 4), float("nan"), float("nan")]
    h = tq(p, n - 1) * float(d.std(ddof=1)) / math.sqrt(n)
    return [round(m, 4), round(m - h, 4), round(m + h, 4)]


if __name__ == "__main__":  # сверка с табличными значениями t₀,₉₇₅
    for df, v in ((1, 12.706), (4, 2.776), (9, 2.262), (19, 2.093), (39, 2.023), (99, 1.984)):
        assert abs(tq(.975, df) - v) < 2e-3, (df, tq(.975, df), v)
    assert paired_t([1, 1, 1]) == [1.0, 1.0, 1.0]
    print("tstat: квантили t совпали с таблицей (df 1, 4, 9, 19, 39, 99)")
