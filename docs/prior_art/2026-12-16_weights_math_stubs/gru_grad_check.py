"""Заглушка: формулы градиента GRU малыша (суммы внешних произведений «вход ворот × ошибка ворот»)
против производной комплексным шагом. Без обучения, случайные веса, секунды.
Форма как kid/gru.py: строки — векторы (x @ W), h0 = 0, h' = (1-z)*n + z*h, n = tanh(xWn + (r*h)Un + bn),
потери — кросс-энтропия по ответу последнего шага softmax(h_T Wo + bo)."""
import numpy as np

K = ("Wz", "Uz", "bz", "Wr", "Ur", "br", "Wn", "Un", "bn", "Wo", "bo")


def sig(a):
    return 1 / (1 + np.exp(-a))


def init(rng, IN, H, C):
    g = lambda a, b: rng.normal(0, a ** -.5, (a, b))
    return {"Wz": g(IN, H), "Uz": g(H, H), "bz": rng.normal(0, .3, H), "Wr": g(IN, H), "Ur": g(H, H), "br": rng.normal(0, .3, H),
            "Wn": g(IN, H), "Un": g(H, H), "bn": rng.normal(0, .3, H), "Wo": g(H, C), "bo": rng.normal(0, .3, C)}


def loss(p, X, Y):
    T, n, _ = X.shape; H = p["Uz"].shape[0]
    h = np.zeros((n, H), dtype=np.result_type(p["Uz"], X))
    for t in range(T):
        x = X[t]
        z = sig(x @ p["Wz"] + h @ p["Uz"] + p["bz"]); r = sig(x @ p["Wr"] + h @ p["Ur"] + p["br"])
        nn = np.tanh(x @ p["Wn"] + (r * h) @ p["Un"] + p["bn"]); h = (1 - z) * nn + z * h
    a = h @ p["Wo"] + p["bo"]; m = a.real.max(1, keepdims=True)
    lp = a - m - np.log(np.exp(a - m).sum(1, keepdims=True))
    return -lp[np.arange(n), Y].mean()


def grads_formula(p, X, Y):
    """Формулы из файла docs/prior_art/2026-12-16_weights_math.md, раздел «Формула шага»."""
    T, n, _ = X.shape; H = p["Uz"].shape[0]
    hs, zs, rs, ns = [np.zeros((n, H))], [], [], []
    for t in range(T):
        x, h = X[t], hs[-1]
        z = sig(x @ p["Wz"] + h @ p["Uz"] + p["bz"]); r = sig(x @ p["Wr"] + h @ p["Ur"] + p["br"])
        nn = np.tanh(x @ p["Wn"] + (r * h) @ p["Un"] + p["bn"])
        zs.append(z); rs.append(r); ns.append(nn); hs.append((1 - z) * nn + z * h)
    a = hs[-1] @ p["Wo"] + p["bo"]; P = np.exp(a - a.max(1, keepdims=True)); P /= P.sum(1, keepdims=True)
    d = P.copy(); d[np.arange(n), Y] -= 1; d /= n                       # ∂L/∂a, a = h_T Wo + bo
    g = {k: np.zeros_like(v) for k, v in p.items()}
    g["Wo"] = hs[-1].T @ d; g["bo"] = d.sum(0)
    e = d @ p["Wo"].T                                                      # e_T = ∂L/∂h_T
    for t in reversed(range(T)):
        x, hp, z, r, nn = X[t], hs[t], zs[t], rs[t], ns[t]
        dn = e * (1 - z) * (1 - nn ** 2)                                   # δⁿ
        dz = e * (hp - nn) * z * (1 - z)                                   # δᶻ
        dr = (dn @ p["Un"].T) * hp * r * (1 - r)                           # δʳ
        g["Wn"] += x.T @ dn; g["Un"] += (r * hp).T @ dn; g["bn"] += dn.sum(0)
        g["Wz"] += x.T @ dz; g["Uz"] += hp.T @ dz; g["bz"] += dz.sum(0)
        g["Wr"] += x.T @ dr; g["Ur"] += hp.T @ dr; g["br"] += dr.sum(0)
        e = e * z + dz @ p["Uz"].T + dr @ p["Ur"].T + (dn @ p["Un"].T) * r   # e_{t-1}
    return g


def main():
    rng = np.random.default_rng(1612)
    IN, H, C, T, n = 9, 6, 4, 5, 7
    p = init(rng, IN, H, C)
    X = np.zeros((T, n, IN))
    for t in range(T):
        X[t, np.arange(n), rng.integers(0, 5, n)] = 1; X[t, np.arange(n), 5 + rng.integers(0, 4, n)] = 1
    Y = rng.integers(0, C, n)
    gf = grads_formula(p, X, Y)
    worst = 0.
    for k in K:
        gc = np.zeros_like(p[k])
        for idx in np.ndindex(p[k].shape):
            q = {kk: vv.astype(complex) for kk, vv in p.items()}; q[k][idx] += 1e-20j
            gc[idx] = loss(q, X.astype(complex), Y).imag / 1e-20
        rel = np.abs(gf[k] - gc).max() / max(np.abs(gc).max(), 1e-30); worst = max(worst, rel)
        print(f"{k}: max|формула − компл. шаг| / max|grad| = {rel:.1e}")
    print("худшее отношение:", f"{worst:.1e}")
    # ранг градиента одного батча по Uz: не больше n·T (сумма n·T внешних произведений)
    s = np.linalg.svd(gf["Uz"], compute_uv=False)
    print("с.з. ∂L/∂Uz (H = 6, n·T = 35):", np.array2string(s, precision=3))


if __name__ == "__main__":
    main()
