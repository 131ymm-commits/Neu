"""Карта связей задач в мозге малыша — тест удаления (аналог «ПЕРЕОДЕВАНИЯ» из docs/2026-12-10_theorem_proof_maps.md, ветка pensive-albattani).
Для каждой задачи X: важность нейронов = среднее |h · dL/dh| по примерам X; выключаем top-k нейронов X (обнуляем их выход на всех шагах),
меряем падение точности на каждой задаче Y. Связь X→Y = падение(Y | удалили X) − падение(Y | удалили k случайных нейронов).
Правда — от кода (точность на отложенных примерах). Дешёвый «судья» для сравнения — сходство активаций X и Y (косинус средних):
меряем, насколько судья по поверхности согласен с правдой удаления (это и есть вопрос оценщика).
python3 kid/kidmap.py <state_dir> <out.json> [k]"""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
import kid2
from kid2 import F, FAM, RNN, batch, load


def acc_mask(net, X, Y, mask):
    hs = np.zeros((X.shape[1], kid2.H), np.float32)
    for t in range(X.shape[0]): hs = np.tanh(X[t] @ net.p["Wx"] + hs @ net.p["Wh"] + net.p["bh"]) * mask
    return float(((hs @ net.p["Wo"] + net.p["bo"]).argmax(1) == Y).mean())


def importance(net, X, Y):
    hs, P = net.fwd(X); d = P.copy(); d[np.arange(len(Y)), Y] -= 1; dh = d @ net.p["Wo"].T; imp = np.zeros(kid2.H)
    for t in range(X.shape[0] - 1, -1, -1):
        imp += np.abs(hs[t + 1] * dh).mean(0); dh = (dh * (1 - hs[t + 1] ** 2)) @ net.p["Wh"].T
    return imp, np.mean([h.mean(0) for h in hs[1:]], 0)


def main(state, outp, k=16):
    nets, meta = load(state); net = nets["kid"]; kid2.H = net.p["Wh"].shape[0]; r = np.random.default_rng(7)
    D = [[batch(r, [f] * 200, nd=d) for d in (2, 3)] for f in range(F)]
    base = [np.mean([acc_mask(net, X, Y, 1.) for X, Y in D[f]]) for f in range(F)]
    imps, acts = zip(*[importance(net, *D[f][1]) for f in range(F)])
    rnd = np.zeros(F)
    for _ in range(10):
        m = np.ones(kid2.H, np.float32); m[r.choice(kid2.H, k, replace=False)] = 0
        rnd += np.array([base[f] - np.mean([acc_mask(net, X, Y, m) for X, Y in D[f]]) for f in range(F)]) / 10
    M = np.zeros((F, F))
    for x in range(F):
        m = np.ones(kid2.H, np.float32); m[np.argsort(-imps[x])[:k]] = 0
        M[x] = [base[y] - np.mean([acc_mask(net, X, Y, m) for X, Y in D[y]]) - rnd[y] for y in range(F)]
    A = np.array(acts); A = A / (np.linalg.norm(A, axis=1, keepdims=True) + 1e-9); J = A @ A.T  # судья по поверхности
    off = ~np.eye(F, dtype=bool); sym = (M + M.T) / 2
    rho = float(np.corrcoef(np.argsort(np.argsort(J[off])), np.argsort(np.argsort(sym[off])))[0, 1])
    out = {"day": meta["day"], "k": k, "families": [f[0] for f in FAM], "base_acc": base, "random_drop": rnd.tolist(),
           "deletion_map": M.round(4).tolist(), "judge_cosine": J.round(4).tolist(), "spearman_judge_vs_deletion": round(rho, 4),
           "note": "разведка, без вердикта; связь = падение сверх случайного удаления того же числа нейронов"}
    # Положительный контроль «дубль» (урок ТЕНЗОР-01, ERRORS № 391; замечание соседней сессии 12.12.2026):
    # копируем top-8 нейронов задачи X в 8 наименее важных (входы те же, выход и связи пополам) — функция сети та же.
    # Ожидаемый знак: удаление только оригиналов роняет X слабее, чем удаление оригиналов и копий вместе.
    ctl = []
    for x in range(F):
        if base[x] < .9: continue
        P0 = {k: v.copy() for k, v in net.p.items()}; o = np.argsort(-imps[x]); src, dst = o[:8], o[-8:]
        net.p["Wx"][:, dst] = net.p["Wx"][:, src]; net.p["bh"][dst] = net.p["bh"][src]; net.p["Wh"][:, dst] = net.p["Wh"][:, src]
        for a, b in zip(src, dst):
            net.p["Wo"][b] = net.p["Wo"][a] / 2; net.p["Wo"][a] /= 2; net.p["Wh"][b] = net.p["Wh"][a] / 2; net.p["Wh"][a] /= 2
        same = np.mean([acc_mask(net, X, Y, 1.) for X, Y in D[x]])
        m1 = np.ones(kid2.H, np.float32); m1[src] = 0; m2 = m1.copy(); m2[dst] = 0
        d1 = same - np.mean([acc_mask(net, X, Y, m1) for X, Y in D[x]]); d2 = same - np.mean([acc_mask(net, X, Y, m2) for X, Y in D[x]])
        ctl.append({"task": FAM[x][0], "acc_after_dup": round(float(same), 4), "base": round(float(base[x]), 4), "drop_originals": round(float(d1), 4), "drop_both": round(float(d2), 4)})
        net.p = P0
    out["dup_control"] = ctl
    out["dup_control_pass"] = int(sum(c["drop_both"] > c["drop_originals"] for c in ctl)), len(ctl)
    json.dump(out, open(outp, "w"), ensure_ascii=False, indent=1)
    print("контроль «дубль»: удаление обоих сильнее, чем только оригиналов —", out["dup_control_pass"][0], "из", out["dup_control_pass"][1])
    print("день мозга", meta["day"], "k", k, "согласие судьи по поверхности с удалением (Спирмен):", round(rho, 3))
    top = sorted(((sym[i, j], FAM[i][0], FAM[j][0]) for i in range(F) for j in range(i + 1, F)), reverse=True)[:10]
    for v, a, b in top: print(f"  {v:+.3f}  {a}  ↔  {b}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 16)
