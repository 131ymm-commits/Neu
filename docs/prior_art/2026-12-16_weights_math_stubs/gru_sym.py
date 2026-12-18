"""Заглушка: симметрии весов GRU малыша (форма kid/gru.py: h0 = 0, h' = (1-z)*n + z*h, n = tanh(xWn + (r*h)Un + bn), ответ softmax(hWo + bo)).
Без обучения: случайные веса, случайные входы, секунды счёта.
1) знако-перестановки (гипероктаэдральная группа) — выход не меняется;
2) «наивная» смена знака нейрона (как у tanh-MLP: все входящие и исходящие) — меняется;
3) при h0 != 0 знако-перестановка без преобразования h0 — меняется;
4) непрерывные симметрии: размерность ядра якобиана (комплексный шаг, точные производные) log-softmax по параметрам
   а) при «общих» вещественных входах — ожидание H + 1 (сдвиг softmax);
   б) при входе из трёх one-hot блоков (как в kid2: цифра a, цифра b, код задачи) — ожидание H + 1 + 3 ворот × 3 блока × H.
"""
import numpy as np

K = ("Wz", "Uz", "bz", "Wr", "Ur", "br", "Wn", "Un", "bn", "Wo", "bo")


def init(rng, IN, H, C, s=1.0):
    g = lambda a, b: rng.normal(0, s * a ** -.5, (a, b))
    return {"Wz": g(IN, H), "Uz": g(H, H), "bz": rng.normal(0, .3, H), "Wr": g(IN, H), "Ur": g(H, H), "br": rng.normal(0, .3, H),
            "Wn": g(IN, H), "Un": g(H, H), "bn": rng.normal(0, .3, H), "Wo": g(H, C), "bo": rng.normal(0, .3, C)}


def sig(x):
    return 1 / (1 + np.exp(-x))


def fwd(p, X, h0=None, all_steps=True):
    """X[T, n, IN] -> log-softmax ответов после каждого шага, [T*n*C] (как «steps» малыша) или только последнего."""
    T, n, _ = X.shape; H = p["Uz"].shape[0]
    h = np.zeros((n, H), dtype=np.result_type(p["Uz"], X)) if h0 is None else np.broadcast_to(h0, (n, H)).astype(np.result_type(p["Uz"], X))
    outs = []
    for t in range(T):
        x = X[t]
        z = sig(x @ p["Wz"] + h @ p["Uz"] + p["bz"]); r = sig(x @ p["Wr"] + h @ p["Ur"] + p["br"])
        nn = np.tanh(x @ p["Wn"] + (r * h) @ p["Un"] + p["bn"]); h = (1 - z) * nn + z * h
        if all_steps or t == T - 1:
            zz = h @ p["Wo"] + p["bo"]; m = zz.real.max(1, keepdims=True)
            outs.append(zz - m - np.log(np.exp(zz - m).sum(1, keepdims=True)))
    return np.concatenate([o.ravel() for o in outs])


def signed_perm(p, perm, sgn):
    """Знако-перестановка: h~ = D P h. Строки/столбцы по нейронам переставляются; знак D входит
    в строки пути кандидата (Wn, bn — столбцы в нашей записи x@W) и в Un с двух сторон, в столбцы-входы ворот Uz, Ur (по h), в Wo (по h)."""
    q = {}
    P = lambda M, ax: np.take(M, perm, axis=ax)
    D = sgn[perm]  # знак после перестановки
    q["Wz"] = P(p["Wz"], 1); q["bz"] = P(p["bz"], 0); q["Uz"] = P(P(p["Uz"], 0), 1) * D[:, None]
    q["Wr"] = P(p["Wr"], 1); q["br"] = P(p["br"], 0); q["Ur"] = P(P(p["Ur"], 0), 1) * D[:, None]
    q["Wn"] = P(p["Wn"], 1) * D[None, :]; q["bn"] = P(p["bn"], 0) * D; q["Un"] = P(P(p["Un"], 0), 1) * D[:, None] * D[None, :]
    q["Wo"] = P(p["Wo"], 0) * D[:, None]; q["bo"] = p["bo"].copy()
    return q


def naive_flip(p, i):
    """Как у tanh-MLP: сменить знак всех входящих весов нейрона i во всех воротах и всех исходящих."""
    q = {k: v.copy() for k, v in p.items()}
    for k in ("Wz", "Wr", "Wn"): q[k][:, i] *= -1
    for k in ("bz", "br", "bn"): q[k][i] *= -1
    for k in ("Uz", "Ur", "Un"): q[k][:, i] *= -1; q[k][i, :] *= -1
    q["Wo"][i, :] *= -1
    return q


def flat(p):
    return np.concatenate([p[k].ravel() for k in K])


def unflat(v, p):
    out, i = {}, 0
    for k in K:
        s = p[k].size; out[k] = v[i:i + s].reshape(p[k].shape); i += s
    return out


def jac_null(p, X, tol=1e-8):
    th = flat(p).astype(complex); h = 1e-20; cols = []
    for k in range(th.size):
        e = th.copy(); e[k] += 1j * h
        cols.append(fwd(unflat(e, p), X.astype(complex)).imag / h)
    J = np.stack(cols, 1)
    s = np.linalg.svd(J, compute_uv=False)
    s = s / s[0]
    null = int((s < tol).sum()) + max(0, th.size - len(s))
    gap = (s[s >= tol].min(), s[s < tol].max() if (s < tol).any() else None)
    return th.size, J.shape[0], null, gap


def main():
    rng = np.random.default_rng(16122026)
    # 1–3: дискретные симметрии на форме малыша H = 90, вход 49 (20 цифр + 29 кодов задач), C = 10
    IN, H, C, T, n = 49, 90, 10, 7, 64
    p = init(rng, IN, H, C)
    X = np.zeros((T, n, IN))
    for t in range(T):
        X[t, np.arange(n), rng.integers(0, 10, n)] = 1; X[t, np.arange(n), 10 + rng.integers(0, 10, n)] = 1
    X[:, np.arange(n), 20 + rng.integers(0, 29, n)] = 1
    y = fwd(p, X)
    perm = rng.permutation(H); sgn = rng.choice([-1., 1.], H)
    print("1) знако-перестановка, max|Δ| =", np.abs(fwd(signed_perm(p, perm, sgn), X) - y).max())
    print("   только перестановка, max|Δ| =", np.abs(fwd(signed_perm(p, perm, np.ones(H)), X) - y).max())
    print("2) наивная смена знака нейрона 0 (как у tanh-MLP), max|Δ| =", np.abs(fwd(naive_flip(p, 0), X) - y).max())
    h0 = np.full(H, .1)
    q = signed_perm(p, np.arange(H), np.where(np.arange(H) == 0, -1., 1.))
    print("3) h0 = 0,1: смена знака нейрона 0 без поправки h0, max|Δ| =", np.abs(fwd(q, X, h0) - fwd(p, X, h0)).max(),
          "; с поправкой h0 -> D h0:", np.abs(fwd(q, X, h0 * np.where(np.arange(H) == 0, -1., 1.)) - fwd(p, X, h0)).max())
    # 4: непрерывные симметрии на малой форме
    for (IN, H, C, blocks) in ((8, 4, 3, None), (8, 4, 3, (3, 3, 2)), (10, 5, 4, (4, 4, 2)), (9, 3, 3, (5, 4))):
        p = init(np.random.default_rng(7 + H), IN, H, C)
        r = np.random.default_rng(11 + H); T, n = 5, 120
        if blocks is None:
            X = r.normal(0, 1, (T, n, IN))
            exp = H + 1
        else:
            X = np.zeros((T, n, IN)); o = 0
            for b in blocks:
                X[np.arange(T)[:, None], np.arange(n)[None, :], o + r.integers(0, b, (T, n))] = 1; o += b
            exp = H + 1 + 3 * len(blocks) * H
        D, rows, null, gap = jac_null(p, X)
        print(f"4) IN {IN}, H {H}, C {C}, блоки {blocks}: параметров {D}, строк якобиана {rows}, ядро {null} (ожидание {exp}); "
              f"наименьшее ненулевое с.з. / наибольшее нулевое: {gap[0]:.2e} / {gap[1] if gap[1] is None else f'{gap[1]:.2e}'}")


if __name__ == "__main__":
    main()


def conservation_check():
    """Один градиент (без шагов обучения): скалярное произведение градиента NLL со сдвигами-образующими.
    Ожидание: ~0 (законы сохранения градиентного потока и SGD); у направления первого шага Adam (sign g) — не 0."""
    IN, H, C, blocks = 8, 4, 3, (3, 3, 2)
    p = init(np.random.default_rng(5), IN, H, C); r = np.random.default_rng(6); T, n = 5, 200
    X = np.zeros((T, n, IN)); o = 0
    for b in blocks:
        X[np.arange(T)[:, None], np.arange(n)[None, :], o + r.integers(0, b, (T, n))] = 1; o += b
    Y = r.integers(0, C, n)
    def loss(q):
        lp = fwd(q, X.astype(complex), all_steps=False).reshape(n, C)
        return -lp[np.arange(n), Y].mean()
    th = flat(p).astype(complex); g = np.zeros(th.size)
    for k in range(th.size):
        e = th.copy(); e[k] += 1e-20j; g[k] = loss(unflat(e, p)).imag / 1e-20
    gens = []
    idx = {}; i0 = 0
    for k in K:
        idx[k] = np.arange(i0, i0 + p[k].size).reshape(p[k].shape); i0 += p[k].size
    for i in range(H):                                  # сдвиг softmax по нейрону i: Wo[i, :] += 1
        v = np.zeros(th.size); v[idx["Wo"][i, :]] = 1; gens.append(("Wo", v))
    v = np.zeros(th.size); v[idx["bo"]] = 1; gens.append(("bo", v))
    o = 0
    for b in blocks:                                    # one-hot блок: W[блок, i] += 1, b[i] -= 1 в каждых воротах
        for W, bb in (("Wz", "bz"), ("Wr", "br"), ("Wn", "bn")):
            for i in range(H):
                v = np.zeros(th.size); v[idx[W][o:o + b, i]] = 1; v[idx[bb][i]] = -1; gens.append((W, v))
        o += b
    dots = np.array([v @ g for _, v in gens]); adam = np.array([v @ np.sign(g) for _, v in gens])
    print(f"5) |<∇L, образующая>| max = {np.abs(dots).max():.1e} (образующих {len(gens)}, |∇L| = {np.linalg.norm(g):.2e}); "
          f"первый шаг Adam (sign ∇L): ненулевых {int((np.abs(adam) > 1e-9).sum())} из {len(gens)}, max = {np.abs(adam).max():.1f}")


conservation_check()
