"""GRU-ячейка для малыша (апгрейд из поиска 12.12.2026: Delétang и др. 2022 [сн.]; Cho и др. 2014 [п.п.]). Тот же интерфейс, что RNN в kid2."""
import numpy as np
import kid2
sig = lambda x: 1 / (1 + np.exp(-x))


class GRU(kid2.RNN):
    K = ("Wz", "Uz", "bz", "Wr", "Ur", "br", "Wn", "Un", "bn", "Wo", "bo")
    def __init__(s, rng):
        IN, H, C = kid2.IN, kid2.H, kid2.C; g = lambda a, b: rng.normal(0, a ** -.5, (a, b)).astype(np.float32)
        s.p = {"Wz": g(IN, H), "Uz": g(H, H), "bz": np.zeros(H, np.float32), "Wr": g(IN, H), "Ur": g(H, H), "br": np.zeros(H, np.float32),
               "Wn": g(IN, H), "Un": g(H, H), "bn": np.zeros(H, np.float32), "Wo": g(H, C), "bo": np.zeros(C, np.float32)}
        s.m = {k: np.zeros_like(v) for k, v in s.p.items()}; s.v = {k: np.zeros_like(v) for k, v in s.p.items()}; s.t = 0; s.fisher = s.anchor = None
    def fwd(s, X):
        p = s.p; h = np.zeros((X.shape[1], kid2.H), np.float32); cache = []
        for t in range(X.shape[0]):
            x = X[t]; z = sig(x @ p["Wz"] + h @ p["Uz"] + p["bz"]); r = sig(x @ p["Wr"] + h @ p["Ur"] + p["br"])
            n = np.tanh(x @ p["Wn"] + (r * h) @ p["Un"] + p["bn"]); hn = (1 - z) * n + z * h
            cache.append((x, h, z, r, n)); h = hn
        zz = h @ p["Wo"] + p["bo"]; zz -= zz.max(1, keepdims=True); P = np.exp(zz); P /= P.sum(1, keepdims=True)
        return (cache, h), P
    def grads(s, X, Y, w):
        (cache, hT), P = s.fwd(X); p = s.p; n_ = len(Y); d = P.copy(); d[np.arange(n_), Y] -= 1; d *= (w / n_)[:, None]
        g = {k: np.zeros_like(v) for k, v in p.items()}; g["Wo"] = hT.T @ d; g["bo"] = d.sum(0); dh = d @ p["Wo"].T
        aux = getattr(s, "aux", None); T_ = len(cache)  # (Yt[T−1, n], λ): ответ после каждой цифры, кроме последней — как шаги доказательства в Lean
        for t in range(T_ - 1, -1, -1):
            x, h, z, r, n = cache[t]
            if aux is not None and t < T_ - 1:
                hh = cache[t + 1][1]; zz = hh @ p["Wo"] + p["bo"]; zz -= zz.max(1, keepdims=True); Q = np.exp(zz); Q /= Q.sum(1, keepdims=True)
                Q[np.arange(n_), aux[0][t]] -= 1; Q *= (aux[1] * w / (n_ * (T_ - 1)))[:, None]
                g["Wo"] += hh.T @ Q; g["bo"] += Q.sum(0); dh = dh + Q @ p["Wo"].T
            dn = dh * (1 - z); dz = dh * (h - n); dhp = dh * z
            dan = dn * (1 - n * n); g["Wn"] += x.T @ dan; g["Un"] += (r * h).T @ dan; g["bn"] += dan.sum(0)
            drh = dan @ p["Un"].T; dr = drh * h; dhp += drh * r
            daz = dz * z * (1 - z); g["Wz"] += x.T @ daz; g["Uz"] += h.T @ daz; g["bz"] += daz.sum(0); dhp += daz @ p["Uz"].T
            dar = dr * r * (1 - r); g["Wr"] += x.T @ dar; g["Ur"] += h.T @ dar; g["br"] += dar.sum(0); dhp += dar @ p["Ur"].T
            dh = dhp
        nrm = np.sqrt(sum((v ** 2).sum() for v in g.values()))
        if nrm > 5: g = {k: v * 5 / nrm for k, v in g.items()}
        return g, P
