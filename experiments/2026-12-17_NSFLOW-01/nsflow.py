"""NSFLOW-01 (разведка, без PREREG): «жидкость нейронов» — огрубление облака нейронов малыша и проверка поля переноса.
Слова автора 17.12.2026: «Попробуй здесь новье Стокса. Увидь с высоты поменяй масштаб» и «Запустит как только сможеш».
Нейрон — частица: вектор его весов (столбцы W*, U* и смещения b* общего блока, строка Wo). Номер нейрона сохраняется от дня к дню,
поэтому скорость нейрона — сдвиг его вектора за учебный день.
Огрубление: плоскость двух главных осей (PCA по дням обучения), сетка G×G. Поле переноса v(клетка) — средний сдвиг нейронов клетки
по переходам дней обучения (дни 1–8); D — остаточный разброс сдвигов.
Проверка на переходах тестовых дней (9 → последний): предсказание сдвига каждого нейрона в плоскости
  поле — v(клетки, где нейрон сейчас); «стоит» — 0; «как вчера» — его собственный вчерашний сдвиг.
Мера — 1 − MSE(поле)/MSE(база), по каждой G; и то же для плотности (L1 гистограмм после сдвига частиц).
Закон, если он есть, должен держаться при огрублении (малые G) и расплываться при мельчении."""
import json, os, sys
import numpy as np

KEYS = ("Wz", "Uz", "bz", "Wr", "Ur", "br", "Wn", "Un", "bn", "Wo", "bo")  # как kid/wdiary.py


def neurons(z, who, IN, H):
    cols = []
    for k in ("Wz", "Wr", "Wn"): cols.append(z[f"{who}.{k}"][:IN, :H])
    for k in ("Uz", "Ur", "Un"): cols.append(z[f"{who}.{k}"][:H, :H])
    for k in ("bz", "br", "bn"): cols.append(z[f"{who}.{k}"][:H][None, :])
    wo = z[f"{who}.Wo"][:H]; cols.append(wo.reshape(H, -1).T)
    return np.concatenate(cols, 0).T.astype(np.float64)  # H × признаки


def load(paths, who):
    Z = [np.load(os.path.join(p, "state.npz")) for p in paths]
    IN = min(int(z[f"{who}.Wz"].shape[0]) for z in Z); H = min(int(z[f"{who}.Uz"].shape[0]) for z in Z)
    return np.stack([neurons(z, who, IN, H) for z in Z]), IN, H  # дни × H × признаки


def flow(X, ntrain, Gs=(2, 3, 4, 6, 8, 12, 16)):
    T, H, _ = X.shape; tr = X[:ntrain]
    mu = tr.reshape(-1, X.shape[2]).mean(0)
    _, _, Vt = np.linalg.svd(tr.reshape(-1, X.shape[2]) - mu, full_matrices=False)
    P = (X - mu) @ Vt[:2].T  # дни × H × 2
    lo, hi = P[:ntrain].min((0, 1)), P[:ntrain].max((0, 1)); span = np.where(hi > lo, hi - lo, 1.0)
    out = {"days": T, "train_days": ntrain, "H": H, "by_G": {}}
    dP = P[1:] - P[:-1]
    for G in Gs:
        cell = lambda q: tuple(np.clip(((q - lo) / span * G).astype(int), 0, G - 1).T)
        S = np.zeros((G, G, 2)); N = np.zeros((G, G))
        for t in range(ntrain - 1):
            ci = cell(P[t]); np.add.at(S, ci, dP[t]); np.add.at(N, ci, 1)
        v = np.where(N[..., None] > 0, S / np.maximum(N, 1)[..., None], 0.0)
        res = [dP[t] - v[cell(P[t])] for t in range(ntrain - 1)]; D = float(np.mean(np.concatenate(res) ** 2) / 2)
        e = {"field": [], "still": [], "yday": []}; dens = {"field": [], "still": [], "yday": []}
        def hist(q): h = np.zeros((G, G)); np.add.at(h, cell(q), 1); return h / len(q)
        for t in range(ntrain - 1, T - 1):  # переход t → t+1, t ≥ последний день обучения
            pred = {"field": v[cell(P[t])], "still": np.zeros_like(dP[t]), "yday": dP[t - 1]}
            ht = hist(P[t + 1])
            for k, d in pred.items():
                e[k].append(float(np.mean((dP[t] - d) ** 2))); dens[k].append(float(np.abs(hist(P[t] + d) - ht).sum()))
        sk = lambda a, b: float(1 - np.sum(a) / np.sum(b)) if np.sum(b) > 0 else None
        out["by_G"][str(G)] = {"D": D, "cells_used": int((N > 0).sum()),
                               "skill_vs_still": sk(e["field"], e["still"]), "skill_vs_yday": sk(e["field"], e["yday"]),
                               "dens_skill_vs_still": sk(dens["field"], dens["still"]), "dens_skill_vs_yday": sk(dens["field"], dens["yday"]),
                               "mse": {k: e[k] for k in e}, "dens_L1": {k: dens[k] for k in dens}}
    return out


def selftest():
    rng = np.random.default_rng(0); T, H, F = 12, 200, 30
    # заглушка с законом: вихрь — поворот на 0,3 рад за день + шум; облако не сжимается, сдвиг зависит от места
    A = rng.normal(size=(2, F)); x = rng.normal(size=(H, 2)) * 3; X = []; c, s_ = np.cos(.3), np.sin(.3); R_ = np.array([[c, s_], [-s_, c]])
    for t in range(T): X.append(x @ A + rng.normal(size=(H, F)) * .01); x = x @ R_ + rng.normal(size=(H, 2)) * .05
    r = flow(np.stack(X), 8); ok1 = r["by_G"]["8"]["skill_vs_still"] > .5
    # заглушка без закона: случайное блуждание — поле не должно обыгрывать «стоит» заметно
    x = rng.normal(size=(H, 2)) * 3; X = []
    for t in range(T): X.append(x @ A); x = x + rng.normal(size=(H, 2)) * .3
    r2 = flow(np.stack(X), 8); ok2 = r2["by_G"]["8"]["skill_vs_still"] < .1
    print("закон:", round(r["by_G"]["8"]["skill_vs_still"], 3), "блуждание:", round(r2["by_G"]["8"]["skill_vs_still"], 3))
    print("ИТОГ: всё прошло" if ok1 and ok2 else "ИТОГ: ОШИБКА")


if __name__ == "__main__":
    if sys.argv[1] == "--selftest": selftest(); sys.exit()
    out_path, ntrain, paths = sys.argv[1], int(sys.argv[2]), sys.argv[3:]
    R = {"paths": paths}
    for who in ("kid", "twin"):
        X, IN, H = load(paths, who); R[who] = flow(X, ntrain); R[who]["IN"] = IN
        for G, g in R[who]["by_G"].items():
            print(who, "G", G, "клеток", g["cells_used"], "D", round(g["D"], 6), "поле против «стоит»", g["skill_vs_still"], "против «как вчера»", g["skill_vs_yday"],
                  "плотность:", g["dens_skill_vs_still"], g["dens_skill_vs_yday"])
    json.dump(R, open(out_path, "w"), ensure_ascii=False, indent=1)
