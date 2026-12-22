"""Диагностика задачи 32 школы Ноя «цифра a в разряде (b mod 7)» (поиск апгрейдов 16.12.2026, № 48; docs/upgrades/2026-12-16.md).
Разведка, без вердикта: малыша не учит, только читает состояния. Запуск — на раннере (gha_par), не в сессии.

python3 kid/probe32.py <out.json> <имя=состояние> [<имя=состояние> …]
python3 kid/probe32.py --selftest — проверка кода без состояния
Окружение — как у учебного дня (KID_* и NOAH_SUBJ=1): набор задач берётся из kid/noah.py.

Вопрос: почему задача 32 не учится — нет памяти (регистра последних 7 цифр a) или нет выбора нужной цифры в конце?
Пока b не дочитано, b mod 7 неизвестно, поэтому сеть, читающая от старшей цифры, должна помнить 7 последних цифр a (≈ 23 бита)
при любом порядке чтения. Ответ берётся линейно из h_T (gru.py: P = softmax(h_T·Wo + bo)), поэтому выбор цифры должен
случиться в последнем шаге GRU.

Что меряется (свои наборы, зерно 3232; не make_tests учителя и не наборы сводки 16122026):
1. Разбивка задачи 32: точность по (длина L, k = b mod 7) на длинах 4–7 и 10, рядом — доля самого частого ответа той же клетки
   (при k ≥ L верный ответ — 0).
2. Линейный пробник (ридж-классификатор на one-hot, признаки стандартизованы по обучающей части; λ = 1 на признак):
   цифра a в разряде k (от младшей), k = 0…6, по состоянию h_T (после последнего шага) и h_{T−1} (до шага, читающего разряд 0);
   ещё b mod 7 по h_T и (b // 10) mod 7 по h_{T−1}. Длина 7 (все разряды есть) и 10. Код задачи на входе — 32.
   4000 примеров — обучение пробника, 2000 — проверка; доля самого частого класса той же проверки — рядом.
3. Контроль пробника — та же процедура на необученной сети той же формы (H и IN — как у состояния; зерно 7):
   что читается из случайных признаков без обучения.
Каждое состояние — сырые веса (их получает телефон) и тень EMA, если она есть в состоянии.
"""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import noah
K = noah.K
T32 = 32
LAM = 1.0


def encode(a, b, nd, fam):
    """Вход как kid2.batch: шаг t — цифра разряда t (от младшей) у a и b, плюс код задачи; ориентацию (msb) делает net.fwd."""
    n = len(a); X = np.zeros((nd, n, K.IN), np.float32)
    for t in range(nd):
        X[t, np.arange(n), (a // 10 ** t) % 10] = 1; X[t, np.arange(n), 10 + (b // 10 ** t) % 10] = 1
    X[:, np.arange(n), 20 + fam] = 1
    return X


def draw(rng, n, nd):
    lo = 10 ** (nd - 1); return rng.integers(lo, 10 ** nd, n, dtype=np.int64), rng.integers(lo, 10 ** nd, n, dtype=np.int64)


def states(net, X):
    """h_T и h_{T−1} — через кэш GRU.fwd (после ориентации: последний шаг читает разряд 0)."""
    (cache, hT), P = net.fwd(X)
    return hT.astype(np.float64), cache[-1][1].astype(np.float64), P


def ridge_probe(Htr, ytr, Hte, yte, C):
    mu, sd = Htr.mean(0), Htr.std(0) + 1e-6; A = (Htr - mu) / sd; B = (Hte - mu) / sd
    Y = np.eye(C)[ytr]; W = np.linalg.solve(A.T @ A + LAM * len(A) * np.eye(A.shape[1]) / A.shape[1], A.T @ Y)
    acc = float(((B @ W).argmax(1) == yte).mean()); major = float(np.bincount(yte, minlength=C).max() / len(yte))
    return {"acc": round(acc, 4), "major": round(major, 4)}


def breakdown(net, rng):
    out = {}
    for nd in (4, 5, 6, 7, 10):
        a, b = draw(rng, 1400, nd); X = encode(a, b, nd, T32); _, _, P = states(net, X)
        Y = np.array([K.FAM[T32][1](int(x), int(y)) for x, y in zip(a, b)]); k = b % 7; pred = P.argmax(1)
        out[str(nd)] = {str(kk): {"n": int((k == kk).sum()), "acc": round(float((pred[k == kk] == Y[k == kk]).mean()), 4),
                                  "major": round(float(np.bincount(Y[k == kk], minlength=K.C).max() / max(1, (k == kk).sum())), 4)}
                        for kk in range(7)}
        out[str(nd)]["all"] = {"acc": round(float((pred == Y).mean()), 4)}
    return out


def probes(net, rng):
    out = {}
    for nd in (7, 10):
        a, b = draw(rng, 6000, nd); hT, hT1, _ = states(net, encode(a, b, nd, T32)); tr, te = slice(0, 4000), slice(4000, 6000)
        r = {}
        for k in range(7):
            y = ((a // 10 ** k) % 10).astype(int)
            r[f"a{k}_hT"] = ridge_probe(hT[tr], y[tr], hT[te], y[te], 10)
            if k >= 1: r[f"a{k}_hT1"] = ridge_probe(hT1[tr], y[tr], hT1[te], y[te], 10)
        y = (b % 7).astype(int); r["bmod7_hT"] = ridge_probe(hT[tr], y[tr], hT[te], y[te], 7)
        y = ((b // 10) % 7).astype(int); r["b10mod7_hT1"] = ridge_probe(hT1[tr], y[tr], hT1[te], y[te], 7)
        out[str(nd)] = r
    return out


def analyse(net):
    return {"breakdown": breakdown(net, np.random.default_rng(3232)), "probe": probes(net, np.random.default_rng(3233))}


def selftest():
    """Проверка кода без состояния: вход как у kid2.batch; пробник читает разряды из явного регистра (положительный контроль)
    и не читает их из шума (отрицательный); разбивка считает верно на «сети-оракуле» и на «сети, всегда отвечающей 0»."""
    ok = []; rng = np.random.default_rng(5)
    X, Y = K.batch(rng, [T32] * 300, nd=7)
    a = sum(X[t, :, :10].argmax(1).astype(np.int64) * 10 ** t for t in range(7)); b = sum(X[t, :, 10:20].argmax(1).astype(np.int64) * 10 ** t for t in range(7))
    ok.append(("вход = kid2.batch", bool(np.array_equal(encode(a, b, 7, T32), X))))
    ok.append(("правда = kid2.FAM[32]", bool(np.array_equal(Y, [int(x) // 10 ** (int(y) % 7) % 10 for x, y in zip(a, b)]))))
    a, b = draw(rng, 6000, 7); D = np.concatenate([np.eye(10)[(a // 10 ** k) % 10] for k in range(7)], 1)
    D = D + rng.normal(0, .1, D.shape); N = rng.normal(0, 1, D.shape); y = ((a // 10 ** 6) % 10).astype(int)  # при шуме 0,3 ридж даёт 0,93–0,94 (16.12): линейный пробник занижает зашумлённый регистр
    ok.append(("пробник читает явный регистр (разряд 6) ≥ 0,95", ridge_probe(D[:4000], y[:4000], D[4000:], y[4000:], 10)["acc"] >= .95))
    ok.append(("пробник не читает шум ≤ 0,15", ridge_probe(N[:4000], y[:4000], N[4000:], y[4000:], 10)["acc"] <= .15))
    class Fake:
        def __init__(s, oracle): s.oracle = oracle
        def fwd(s, X):
            T = X.shape[0]; a = sum(X[t, :, :10].argmax(1).astype(np.int64) * 10 ** t for t in range(T)); b = sum(X[t, :, 10:20].argmax(1).astype(np.int64) * 10 ** t for t in range(T))
            y = (a // 10 ** (b % 7)) % 10 if s.oracle else np.zeros(len(a), np.int64); P = np.eye(K.C)[y]
            h = np.zeros((len(a), 4)); return ([(None, h, None, None, None)], h), P
    bo = breakdown(Fake(True), np.random.default_rng(1)); bz = breakdown(Fake(False), np.random.default_rng(1))
    ok.append(("разбивка: оракул — 1,0 во всех клетках", all(bo[nd][str(k)]["acc"] == 1.0 for nd in bo for k in range(7))))
    ok.append(("разбивка: «всегда 0» на длине 4 при k ≥ 4 — 1,0, при k < 4 — около 0,1", all(bz["4"][str(k)]["acc"] == 1.0 for k in (4, 5, 6)) and all(bz["4"][str(k)]["acc"] < .2 for k in range(4))))
    net = K.orient(K._net()(np.random.default_rng(9))); a, b = draw(rng, 6000, 7); hT, hT1, _ = states(net, encode(a, b, 7, T32))
    y0, y1 = ((a % 10)).astype(int), ((a // 10) % 10).astype(int); tr, te = slice(0, 4000), slice(4000, 6000)
    ok.append(("необученная GRU: h_T читает разряд 0 ≥ 0,9", ridge_probe(hT[tr], y0[tr], hT[te], y0[te], 10)["acc"] >= .9))
    ok.append(("необученная GRU: h_{T−1} читает разряд 1 ≥ 0,9", ridge_probe(hT1[tr], y1[tr], hT1[te], y1[te], 10)["acc"] >= .9))
    ok.append(("h_{T−1} не видит разряд 0 (msb: он ещё не прочитан) ≤ 0,2", ridge_probe(hT1[tr], y0[tr], hT1[te], y0[te], 10)["acc"] <= .2))
    class Reg:  # «сеть» с явным регистром: h_T — разряды 0–6 a и b mod 7; h_{T−1} — разряды 1–7 a и (b // 10) mod 7
        def fwd(s, X):
            T = X.shape[0]; a = sum(X[t, :, :10].argmax(1).astype(np.int64) * 10 ** t for t in range(T)); b = sum(X[t, :, 10:20].argmax(1).astype(np.int64) * 10 ** t for t in range(T))
            oh = lambda v, m: np.eye(m)[v]
            hT = np.concatenate([oh((a // 10 ** k) % 10, 10) for k in range(7)] + [oh(b % 7, 7)], 1)
            h1 = np.concatenate([oh((a // 10 ** k) % 10, 10) for k in range(1, 8)] + [oh((b // 10) % 7, 7)], 1)
            return ([(None, h1, None, None, None)], hT), np.eye(K.C)[np.zeros(len(a), np.int64)]
    pr = probes(Reg(), np.random.default_rng(2))["7"]
    ok.append(("пробник на явном регистре: разряды 0–6 по h_T ≥ 0,95 при угадывании ≤ 0,2", all(pr[f"a{k}_hT"]["acc"] >= .95 and pr[f"a{k}_hT"]["major"] <= .2 for k in range(7))))
    ok.append(("пробник на явном регистре: разряды 1–6 по h_{T−1} ≥ 0,95", all(pr[f"a{k}_hT1"]["acc"] >= .95 for k in range(1, 7))))
    ok.append(("пробник на явном регистре: b mod 7 и (b // 10) mod 7 ≥ 0,95", pr["bmod7_hT"]["acc"] >= .95 and pr["b10mod7_hT1"]["acc"] >= .95))
    r2 = np.random.default_rng(4); Htr = r2.normal(0, 1, (300, 6)) + 2; Hte = r2.normal(0, 1, (200, 6)) - 1
    ytr = (Htr[:, 0] > 2).astype(int) + 2 * (Htr[:, 1] > 2); yte = r2.integers(0, 4, 200); yte[:150] = 3
    m, sdv = Htr.mean(0), Htr.std(0) + 1e-6; A = (Htr - m) / sdv; B = (Hte - m) / sdv
    W = np.linalg.solve(A.T @ A + LAM * 300 / 6 * np.eye(6), A.T @ np.eye(4)[ytr])
    ref = {"acc": round(float(((B @ W).argmax(1) == yte).mean()), 4), "major": round(150 / 200 + float((yte[150:] == 3).mean()) * 50 / 200, 4)}
    ok.append(("ridge_probe = эталон (обучение и стандартизация — только по обучающей части, угадывание — по проверке)", ridge_probe(Htr, ytr, Hte, yte, 4) == ref))
    for nm, v in ok: print(("✓ " if v else "✗ ") + nm)
    print("ИТОГ: всё прошло" if all(v for _, v in ok) else "ИТОГ: ЕСТЬ ПРОВАЛЫ"); return all(v for _, v in ok)


def main(argv):
    if argv[:1] == ["--selftest"]: sys.exit(0 if selftest() else 1)
    out = argv[0]; res = {"task": K.FAM[T32][0], "lam": LAM, "states": {}}
    assert K.FAM[T32][0] == "цифра a в разряде (b mod 7)", K.FAM[T32][0]
    for spec in argv[1:]:
        name, path = spec.split("=", 1)
        nets, meta = K.load(path); kid = nets["kid"]; H = kid.p["Wo"].shape[0]
        r = {"path": path, "day": meta.get("day"), "H": int(H), "raw": analyse(kid)}
        if getattr(kid, "ema", None) is not None:
            sh = K.orient(K._net()(np.random.default_rng(0))); sh.p = kid.ema; r["ema"] = analyse(sh)
        ctl = K.orient(K._net()(np.random.default_rng(7))); assert ctl.p["Wo"].shape[0] == H and ctl.p["Wz"].shape[0] == K.IN
        r["untrained"] = {"probe": probes(ctl, np.random.default_rng(3233))}
        res["states"][name] = r
        p7 = r["raw"]["probe"]["7"]; c7 = r["untrained"]["probe"]["7"]
        print(f"{name} (день {r['day']}, H {H}): пробник h_T, длина 7, разряды 0–6: " + " ".join(f"{p7[f'a{k}_hT']['acc']:.2f}" for k in range(7))
              + f"; контроль: " + " ".join(f"{c7[f'a{k}_hT']['acc']:.2f}" for k in range(7)) + f"; b mod 7: {p7['bmod7_hT']['acc']:.2f}")
        bd = r["raw"]["breakdown"]
        for nd in ("4", "7", "10"):
            print(f"  задача 32, длина {nd}, по b mod 7 = 0…6: " + " ".join(f"{bd[nd][str(k)]['acc']:.2f}/{bd[nd][str(k)]['major']:.2f}" for k in range(7)))
    json.dump(res, open(out, "w"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main(sys.argv[1:])
