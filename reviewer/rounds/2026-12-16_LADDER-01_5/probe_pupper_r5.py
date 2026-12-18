"""Проверяющий, LADDER-01 р5: дифференциальный зонд p_upper у мутантов хвоста (B01, B03, B09, B10, P05, P06, P08, P10) против исходного кода
и против точного хвоста t конечными рядами (А — С 26.7.3/26.7.4). Сетка: df 1, 2, 4, 9, 19, 59; t от 1e-6 до 1e6 по лог-шкале, обоих знаков;
постоянный контраст из 0,2 (разброс ~1e-17), масштабы контраста 1e-14…1e3 (инвариантность к масштабу).
Запуск: PYTHONDONTWRITEBYTECODE=1 python3 probe_pupper_r5.py <папка kid> <рабочая папка мутантов>"""
import importlib.util, math, os, sys
import numpy as np
KID, WORK = sys.argv[1], sys.argv[2]
def load(path, nm):
    sys.path.insert(0, os.path.dirname(path)); spec = importlib.util.spec_from_file_location(nm, path); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); sys.path.pop(0); return m
def t_sf(x, nu):
    th = math.atan(abs(x) / math.sqrt(nu)); c, s = math.cos(th), math.sin(th)
    if nu % 2:
        tot = 0.
        if nu > 1:
            tot = term = c
            for k in range(3, nu - 1, 2): term *= (k - 1) / k * c * c; tot += term
        A_ = 2 / math.pi * (th + s * tot)
    else:
        tot = term = 1.
        for k in range(2, nu - 1, 2): term *= (k - 1) / k * c * c; tot += term
        A_ = s * tot
    p = (1 - A_) / 2; return p if x >= 0 else 1 - p
O = load(os.path.join(KID, "ladder_read.py"), "orig")
def vec(tv, n):  # контраст длины n с t ровно tv: среднее tv·s/√n, ст. откл. s
    z = np.random.default_rng(n).normal(0, 1, n); z = (z - z.mean()) / z.std(ddof=1); return tv / math.sqrt(n) + z
ts = [s * 10 ** e for e in np.linspace(-6, 6, 49) for s in (1, -1)]
def worst(M):
    w_ref, w_orig = 0., 0.
    for n in (2, 3, 5, 10, 20, 60):
        for tv in ts:
            x = vec(tv, n); pm = M.p_upper(x, n); po = O.p_upper(x, n); tt = float(x.mean() / (x.std(ddof=1) / math.sqrt(n)))
            w_orig = max(w_orig, abs(pm - po)) if np.isfinite(pm) else 9.
            # относительная ошибка хвоста там, где хвост мал (точность, а не только абсолютная)
            ref = t_sf(tt, n - 1)
            if min(ref, 1 - ref) > 1e-10: w_ref = max(w_ref, abs(pm - ref) / min(ref, 1 - ref))   # ряды А — С точны там, где хвост > 1e-10
    sc = [M.p_upper(vec(1.7, 10) * s_, 10) for s_ in (1e-14, 1e-10, 1., 1e3)]
    return w_ref, w_orig, max(sc) - min(sc)
print("исходный код: отн. ошибка хвоста к рядам А — С {:.1e}; масштаб {:.1e}".format(*[worst(O)[i] for i in (0, 2)]))
for mid in ("B01", "B03", "B09", "B10", "P05", "P06", "P08", "P10"):
    p = os.path.join(WORK, mid, "ladder_read.py")
    if not os.path.exists(p): print(mid, "нет папки"); continue
    try: wr, wo, sc = worst(load(p, "m_" + mid))
    except RecursionError: print(mid, "RecursionError (бесконечная рекурсия)"); continue
    print(f"{mid}: отн. ошибка к рядам {wr:.1e}; наибольшее |Δp| к исходному {wo:.1e}; разброс p по масштабу контраста {sc:.1e}")
