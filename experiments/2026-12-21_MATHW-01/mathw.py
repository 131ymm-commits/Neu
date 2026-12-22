"""MATHW-01 (разведка, без PREREG): соответствия между математикой задач и весами малыша.
Слова автора 21.12.2026: «ты должен выявлять соответствия. Метематике которой учятся и весам которые получаются. Ищи новые соответствия.»
Для каждой задачи c — «след в весах»: важность каждого нейрона = сумма Фишера (kid/wdiary.probe_fisher, пробы только задачи c)
по его входным столбцам (W*, U*), смещениям и строке Wo. Для каждой пары задач:
  S_w — косинус следов (общие ли нейроны), S_m — математическое родство: нормированная взаимная информация ответов
  на одних и тех же случайных (a, b) (правда — функции kid2.FAM).
Соответствие 1 (Мантель): Спирмен(S_w, S_m) по парам, перестановки задач (999) — p, оценка Монте-Карло.
Соответствие 2: выучена ли задача (точность 4–7 минус угадывание) против доли «своих» нейронов (след, не делимый с другими).
Дни 8, 12, 17; малыш и близнец. Всё описательно; дни видены."""
import json, os, sys
import numpy as np
sys.path.insert(0, "kid")
import wdiary as W

def nmi(x, y):
    _, xi = np.unique(x, return_inverse=True); _, yi = np.unique(y, return_inverse=True)
    J = np.zeros((xi.max() + 1, yi.max() + 1)); np.add.at(J, (xi, yi), 1); J /= J.sum()
    px, py = J.sum(1), J.sum(0); nz = J > 0
    I = float((J[nz] * np.log(J[nz] / np.outer(px, py)[nz])).sum())
    hx = -float((px[px > 0] * np.log(px[px > 0])).sum()); hy = -float((py[py > 0] * np.log(py[py > 0])).sum())
    return I / np.sqrt(hx * hy) if hx > 0 and hy > 0 else 0.0

def rank(v): return np.argsort(np.argsort(v)).astype(float)

def spear(a, b):
    ra, rb = rank(a), rank(b); ra -= ra.mean(); rb -= rb.mean()
    d = np.sqrt((ra ** 2).sum() * (rb ** 2).sum()); return float((ra * rb).sum() / d) if d > 0 else 0.0

def mantel(Sw, Sm, rng, B=999):
    n = len(Sw); iu = np.triu_indices(n, 1); r0 = spear(Sw[iu], Sm[iu]); ge = 0
    for _ in range(B):
        pi = rng.permutation(n); ge += spear(Sw[np.ix_(pi, pi)][iu], Sm[iu]) >= r0
    return r0, (ge + 1) / (B + 1)

def neuron_trace(F, H):
    t = np.zeros(H)
    for k in ("Wz", "Wr", "Wn", "Uz", "Ur", "Un"): t += F[k].sum(0)[:H]
    for k in ("bz", "br", "bn"): t += F[k].reshape(-1)[:H]
    t += F["Wo"].reshape(H, -1).sum(1); return t

def math_sim(K, codes, rng, n=4000):
    a = rng.integers(10 ** 6, 10 ** 7, n); b = rng.integers(10 ** 6, 10 ** 7, n); ans = []
    for c in codes:
        f = K.FAM[c][1]
        try: ans.append(np.array([f(int(x), int(y)) for x, y in zip(a, b)]))
        except Exception: ans.append(None)
    M = np.eye(len(codes))
    for i in range(len(codes)):
        for j in range(i + 1, len(codes)):
            M[i, j] = M[j, i] = nmi(ans[i], ans[j]) if ans[i] is not None and ans[j] is not None else np.nan
    return M

def one(path, who, K, codes, Sm, rng, nb):
    s = W.snap(path); p = s[who]["p"]; IN, H = W.dims(p); T = []
    for c in codes:
        F = W.probe_fisher(p, K, W.fisher_batches(K, rng, [c], nb=nb)); T.append(neuron_trace(F, H))
    T = np.array(T); U = T / np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-30)
    Sw = U @ U.T; ok = ~np.isnan(Sm).any(1); idx = np.where(ok)[0]
    r, pv = mantel(Sw[np.ix_(idx, idx)], Sm[np.ix_(idx, idx)], rng)
    share = T / np.maximum(T.sum(0, keepdims=True), 1e-30); own = (share * (T / np.maximum(T.sum(1, keepdims=True), 1e-30))).sum(1)
    acc = []
    for c in codes:
        ok_ = n_ = 0; gs = []
        for d in range(4, 8):
            X, Y = K.batch(rng, [c] * 100, nd=d); P, _ = W.fwd(p, np.ascontiguousarray(X[:, :, :IN]), "msb")
            ok_ += int((P.argmax(1) == Y).sum()); n_ += len(Y); gs.append(np.bincount(Y).max() / len(Y))
        acc.append(ok_ / n_ - float(np.mean(gs)))
    return {"mantel_r": r, "mantel_p": pv, "n_tasks": int(len(idx)), "own_vs_learned": spear(own, np.array(acc)),
            "acc_over_guess": [round(x, 4) for x in acc], "own": [round(float(x), 4) for x in own],
            "Sw": np.round(Sw, 4).tolist()}

def selftest():
    rng = np.random.default_rng(0); n = 20; X = rng.normal(size=(n, 5)); Sm = X @ X.T
    r, p = mantel(Sm + rng.normal(size=(n, n)) * .1, Sm, rng, 199); r2, p2 = mantel(rng.normal(size=(n, n)), Sm, rng, 199)
    a = rng.integers(0, 10, 3000); ok = nmi(a, a) > .99 and nmi(a, rng.integers(0, 10, 3000)) < .05 and p < .02 and p2 > .02
    print("связь:", round(r, 3), p, "шум:", round(r2, 3), p2); print("ИТОГ: всё прошло" if ok else "ИТОГ: ОШИБКА")

if __name__ == "__main__":
    if sys.argv[1] == "--selftest": selftest(); sys.exit()
    import noah  # noqa: F401
    import kid2 as K
    out, nb, days = sys.argv[1], int(sys.argv[2]), sys.argv[3:]
    codes = list(range(len(K.FAM))); rng = np.random.default_rng(2026122101); Sm = math_sim(K, codes, rng)
    R = {"names": [K.FAM[c][0] for c in codes], "Sm": np.round(np.nan_to_num(Sm, nan=-1), 4).tolist(), "days": {}}
    for d in days:
        for who in ("kid", "twin"):
            r = one(f"gha_out/school_d{d}/state", who, K, codes, Sm, rng, nb); R["days"][f"{d}_{who}"] = r
            print(d, who, "Мантель r", round(r["mantel_r"], 3), "p", r["mantel_p"], "задач", r["n_tasks"], "свои нейроны ↔ выучено", round(r["own_vs_learned"], 3), flush=True)
    json.dump(R, open(out, "w"), ensure_ascii=False)
