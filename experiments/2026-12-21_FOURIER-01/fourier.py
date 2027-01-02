"""FOURIER-01 (разведка, без PREREG): есть ли в последнем состоянии малыша «часы по модулю m».
Слова автора 21.12.2026: «ты должен выявлять соответствия. Метематике которой учятся и весам которые получаются.» и «Делай.»
Для каждой задачи «a mod m» (m из имени, кроме a mod 11 — ответ урезан): пробы одной задачи, длины 4–7, msb,
последнее h (n×H). Остаток r = ответ правды (Y). Мера: доля дисперсии h, объяснённая cos/sin(2πk r/m) (k=1..m//2),
и потолок — доля от средних по классам r (one-hot). Нуль — те же меры при перестановке r (99 раз), p — оценка Монте-Карло.
Соответствие: выученные модули (точность над угадыванием) держат частоты; невыученные — нет. Дни 8, 12, 17; малыш и близнец."""
import json, re, sys
import numpy as np
sys.path.insert(0, "kid")
import wdiary as W

def r2(Hc, F):
    F = np.column_stack([np.ones(len(F)), F]); B, *_ = np.linalg.lstsq(F, Hc, rcond=None)
    return 1 - ((Hc - F @ B) ** 2).sum() / (Hc ** 2).sum()

def feats(r, m, k): return np.column_stack([np.cos(2 * np.pi * k * r / m), np.sin(2 * np.pi * k * r / m)])

def onehot(r, m): return np.eye(m)[r][:, 1:]

def measure(h, r, m, rng, B=99):
    Hc = h - h.mean(0); ks = list(range(1, m // 2 + 1)); out = {}
    def all_(rr): return {**{k: r2(Hc, feats(rr, m, k)) for k in ks}, "all": r2(Hc, np.column_stack([feats(rr, m, k) for k in ks])), "onehot": r2(Hc, onehot(rr, m))}
    obs = all_(r); nul = [all_(rng.permutation(r)) for _ in range(B)]
    for key in obs:
        nv = np.array([x[key] for x in nul]); out[str(key)] = {"r2": round(float(obs[key]), 4), "null": round(float(nv.mean()), 4), "p": (int((nv >= obs[key]).sum()) + 1) / (B + 1)}
    return out

def selftest():
    rng = np.random.default_rng(0); m, n, H = 7, 1400, 30; r = rng.integers(0, m, n)
    v1, v2 = rng.normal(size=(2, H)); h = np.outer(np.cos(2 * np.pi * 2 * r / m), v1) + np.outer(np.sin(2 * np.pi * 2 * r / m), v2) + rng.normal(size=(n, H)) * 2
    a = measure(h, r, m, rng); b = measure(rng.normal(size=(n, H)), r, m, rng)
    ok = a["2"]["p"] <= .01 and a["2"]["r2"] > 3 * a["1"]["r2"] and b["all"]["p"] > .01 and b["2"]["p"] > .01
    print("частота 2:", a["2"], "k1:", a["1"], "шум:", b["all"]); print("ИТОГ: всё прошло" if ok else "ИТОГ: ОШИБКА")

if __name__ == "__main__":
    if sys.argv[1] == "--selftest": selftest(); sys.exit()
    import noah  # noqa: F401
    import kid2 as K
    out, days = sys.argv[1], sys.argv[2:]; rng = np.random.default_rng(2026122102)
    codes = [(c, int(re.fullmatch(r"a mod (\d+)", K.FAM[c][0]).group(1))) for c in range(len(K.FAM)) if re.fullmatch(r"a mod (\d+)", K.FAM[c][0]) and K.FAM[c][0] != "a mod 11"]
    R = {"tasks": [K.FAM[c][0] for c, _ in codes], "days": {}}
    for d in days:
        for who in ("kid", "twin"):
            p = W.snap(f"gha_out/school_d{d}/state")[who]["p"]; IN, H = W.dims(p); res = {}
            for c, m in codes:
                hs, ys, ok, n, gs = [], [], 0, 0, []
                for nd in range(4, 8):
                    X, Y = K.batch(rng, [c] * 400, nd=nd); P, hh = W.fwd(p, np.ascontiguousarray(X[:, :, :IN]), "msb", keep=True)
                    hs.append(hh[-1].astype(np.float64)); ys.append(Y); ok += int((P.argmax(1) == Y).sum()); n += len(Y); gs.append(np.bincount(Y).max() / len(Y))
                h, y = np.concatenate(hs), np.concatenate(ys); mz = measure(h, y, m, rng)
                res[K.FAM[c][0]] = {"m": m, "acc_over_guess": round(ok / n - float(np.mean(gs)), 4), **mz}
                print(d, who, K.FAM[c][0], "над угад.", res[K.FAM[c][0]]["acc_over_guess"], "Фурье все", mz["all"], "потолок", mz["onehot"], flush=True)
            R["days"][f"{d}_{who}"] = res
    json.dump(R, open(out, "w"), ensure_ascii=False)
