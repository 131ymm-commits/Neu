"""SOCIAL-2 — лестница уровней. Слова автора 14.12.2026: «Тут важно угодать с переходом уровня. Когда выгоднее проводить индивидуальные
азменения, а когда выходить на уровень социума. И опять же какого социума? многоклеточности или роевому интеректу. Нужно пробовать смотреть.» —
«Или  полноценному социуму». Устройство и ожидания — docs/2026-12-14_kid_social.md, раздел SOCIAL-2.

Мир и задачи — как в kid/social.py (8 задач, где нужны оба числа; A видит a, B — b; цифры от старшей; шаг «дослушать»).
Ступени при равном бюджете параметров (`ARMS`; бюджет — S ≈ 10 000, M ≈ 39 080 как у пары первой волны, L ≈ 156 000):
- solo  — один мозг видит обе цифры (индивидуальные изменения: мозг растёт);
- talk  — социум: два разных мозга, язык из 10 символов, речь — REINFORCE, каждый отвечает сам (как kid/social.py);
- clone — колония клонов: один мозг на двоих (бит «кто я»), язык из 10 символов; здесь H подобран под тот же бюджет, что у пары;
- cells — многоклеточность: две клетки, сигнал — m = 10 чисел (tanh), градиент идёт через сигнал в партнёра, ответ один на организм
          (среднее логитов клеток), общий геном (одни веса) — `cells`, свои веса — `cellsd`;
- swarm — рой: 8 маленьких разных мозгов по кольцу (чётные видят a, нечётные — b), каждый шаг 1 бит обоим соседям (REINFORCE, награда —
          успех соседей), каждый отвечает сам, ответ роя — голосование большинством.
Меры — точность ответа организма или группы (пара — среднее двух; рой — голосование) на длинах 1–7 и на 10 цифрах; параметры и умножения на пример.
python3 kid/levels.py <ветвь> <бюджет S|M|L> <сид0> <сид1> <out> [шагов]"""
import json, os, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import social as so  # мир, задачи, Kid (GRU), данные, мерные наборы
from social import Kid, D, NT, C, onehot, sig

M_SIG = 10; N_SWARM = 8; BUDGET = {"S": 10000, "M": 39080, "L": 156000}
ARMS = {"solo": "solo", "talk": "talk", "clone": "clone", "cells": "cells", "cellsd": "cellsd", "swarm": "swarm"}


# --- подбор H под бюджет ---------------------------------------------------------------------------------------------------------------
def pin_cell(): return D + NT + M_SIG + 1                    # своя цифра, задача, сигнал партнёра, «кто я»
def pin_swarm(): return D + NT + 2 * 3 + 1                    # своя цифра, задача, бит левого и правого соседа (0, 1, «тишина»), «кто я»
def n_cell(H): return so.nparams(pin_cell(), H, 0) + H * M_SIG + M_SIG
def n_swarm(H): return so.nparams(pin_swarm(), H, 2)


def params_of(arm, H):
    return {"solo": so.nparams(2 * D + NT, H, 0), "talk": 2 * so.nparams(so.pin(10), H, 10), "clone": so.nparams(so.pin(10), H, 10),
            "cells": n_cell(H), "cellsd": 2 * n_cell(H), "swarm": N_SWARM * n_swarm(H)}[arm]


def H_for(arm, budget):
    """Наименьший H, при котором параметров не меньше бюджета (как solo_H в kid/social.py)."""
    b = BUDGET[budget]; h = 2
    while params_of(arm, h) < b: h += 1
    return h


# --- шаг GRU назад с градиентом по входу ------------------------------------------------------------------------------------------------
def step_back(p, cache, dh, g):
    """Те же формулы, что Kid.backward (kid/social.py); копит градиенты весов в g, возвращает dL/dx и dL/dh_prev."""
    x, h, z, r, n = cache
    dn = dh * (1 - z); dz = dh * (h - n); dhp = dh * z
    dan = dn * (1 - n * n); g["Wn"] += x.T @ dan; g["Un"] += (r * h).T @ dan; g["bn"] += dan.sum(0)
    drh = dan @ p["Un"].T; dr = drh * h; dhp = dhp + drh * r
    daz = dz * z * (1 - z); g["Wz"] += x.T @ daz; g["Uz"] += h.T @ daz; g["bz"] += daz.sum(0); dhp = dhp + daz @ p["Uz"].T
    dar = dr * r * (1 - r); g["Wr"] += x.T @ dar; g["Ur"] += h.T @ dar; g["br"] += dar.sum(0); dhp = dhp + dar @ p["Ur"].T
    return dan @ p["Wn"].T + daz @ p["Wz"].T + dar @ p["Wr"].T, dhp


def clip(g, c=5.):
    nrm = np.sqrt(sum((v ** 2).sum() for v in g.values())); return {k: v * c / nrm for k, v in g.items()} if nrm > c else g


# --- многоклеточность ---------------------------------------------------------------------------------------------------------------
class Cell(Kid):
    """GRU клетки + выход сигнала Wc (H × m), bc."""
    def __init__(s, rng, H):
        super().__init__(rng, pin_cell(), H, 0)
        s.p.update(Wc=rng.normal(0, H ** -.5, (H, M_SIG)).astype(np.float32), bc=np.zeros(M_SIG, np.float32))
        s.m = {k: np.zeros_like(v) for k, v in s.p.items()}; s.v = {k: np.zeros_like(v) for k, v in s.p.items()}


def cells_forward(cA, cB, a, b, ti, dead=None):
    """Шаги 0..T (T — «дослушать»): клетка читает свою цифру, задачу, сигнал партнёра шага t − 1 (на шаге 0 — нули), «кто я»; потом шлёт сигнал.
    dead — «A» или «B» (только на проверке): клетка погибла — её сигнал нули, ответ организма — по живой клетке."""
    T, n = a.shape; task = onehot(ti, NT); st = {}; z = np.zeros((n, M_SIG), np.float32)
    for w, c in (("A", cA), ("B", cB)): st[w] = dict(hs=[np.zeros((n, c.H), np.float32)], c=[], sg=[])
    heard = {"A": np.zeros((n, M_SIG), np.float32), "B": np.zeros((n, M_SIG), np.float32)}
    for t in range(T + 1):
        for w, c, own in (("A", cA, a), ("B", cB, b)):
            x = np.concatenate([onehot(own[t], D) if t < T else np.zeros((n, D), np.float32), task, heard[w], np.full((n, 1), float(w == "B"), np.float32)], 1)
            h, cache = c.cell(x, st[w]["hs"][-1]); st[w]["hs"].append(h); st[w]["c"].append(cache)
        if t < T:
            for w, c in (("A", cA), ("B", cB)): st[w]["sg"].append(np.tanh(st[w]["hs"][-1] @ c.p["Wc"] + c.p["bc"]))
            heard = {"A": z if dead == "B" else st["B"]["sg"][-1], "B": z if dead == "A" else st["A"]["sg"][-1]}
    alive = [(w, c) for w, c in (("A", cA), ("B", cB)) if w != dead]
    logit = sum(st[w]["hs"][-1] @ c.p["Wo"] + c.p["bo"] for w, c in alive) / len(alive)
    return st, Kid.soft(logit)


def cells_backward(cA, cB, st, dlogit):
    """Обратный проход через обе клетки и сигнал между ними. dlogit — dL/d(логиты организма)."""
    g = {w: {k: np.zeros_like(v) for k, v in c.p.items()} for w, c in (("A", cA), ("B", cB))}; cell = {"A": cA, "B": cB}; other = {"A": "B", "B": "A"}
    T1 = len(st["A"]["c"]); dh = {}
    for w in "AB":
        c = cell[w]; hl = st[w]["hs"][-1]; g[w]["Wo"] += hl.T @ (dlogit / 2); g[w]["bo"] += (dlogit / 2).sum(0); dh[w] = (dlogit / 2) @ c.p["Wo"].T
    sl = slice(D + NT, D + NT + M_SIG)
    for t in range(T1 - 1, -1, -1):
        dx = {}
        for w in "AB": dx[w], dh[w] = step_back(cell[w].p, st[w]["c"][t], dh[w], g[w])
        if t >= 1:  # сигнал партнёра, услышанный на шаге t, отправлен после шага t − 1 из состояния hs[t]
            for w in "AB":
                o = other[w]; c = cell[o]; sgo = st[o]["sg"][t - 1]; dpre = dx[w][:, sl] * (1 - sgo * sgo)
                g[o]["Wc"] += st[o]["hs"][t].T @ dpre; g[o]["bc"] += dpre.sum(0); dh[o] = dh[o] + dpre @ c.p["Wc"].T
    return g


# --- рой ------------------------------------------------------------------------------------------------------------------------------
def swarm_forward(ants, a, b, ti, rng, greedy=False, dead=None):
    """Кольцо из N муравьёв: чётные видят a, нечётные — b. На шаге t слышат биты соседей шага t − 1 (на шаге 0 — «тишина»), говорят 1 бит.
    dead — номер погибшего муравья (только на проверке): вместо его бита соседи слышат «тишину»; из голосования его исключают в evaluate."""
    T, n = a.shape; N = len(ants); task = onehot(ti, NT)
    st = [dict(hs=[np.zeros((n, k.H), np.float32)], c=[], Q=[], s=[]) for k in ants]; bits = [np.full(n, 2) for _ in range(N)]
    for t in range(T + 1):
        for i, k in enumerate(ants):
            own = a if i % 2 == 0 else b
            x = np.concatenate([onehot(own[t], D) if t < T else np.zeros((n, D), np.float32), task, onehot(bits[(i - 1) % N], 3), onehot(bits[(i + 1) % N], 3),
                                np.full((n, 1), float(i % 2), np.float32)], 1)
            h, cache = k.cell(x, st[i]["hs"][-1]); st[i]["hs"].append(h); st[i]["c"].append(cache)
        if t < T:
            for i, k in enumerate(ants):
                Q = k.speak(st[i]["hs"][-1]); st[i]["Q"].append(Q)
                s = Q.argmax(1) if greedy else (rng.random((n, 1)) > Q.cumsum(1)).sum(1).clip(0, 1); st[i]["s"].append(s)
            bits = [np.full(n, 2) if i == dead else st[i]["s"][-1] for i in range(N)]
    P = [k.answer(st[i]["hs"][-1]) for i, k in enumerate(ants)]
    return st, P


def vote(P):
    """Голосование большинством по argmax; ничья — по сумме вероятностей среди лидеров."""
    n = P[0].shape[0]; cnt = np.zeros((n, C)); tot = sum(P)
    for p in P: cnt[np.arange(n), p.argmax(1)] += 1
    return np.argmax(cnt + 1e-3 * tot / len(P), 1)


# --- обучение -------------------------------------------------------------------------------------------------------------------------
def make(arm, H, seed):
    r = lambda j: np.random.default_rng([seed, j])
    if arm == "solo": return {"S": Kid(r(4), 2 * D + NT, H)}
    if arm == "talk": return {"A": Kid(r(2), so.pin(10), H, 10), "B": Kid(r(3), so.pin(10), H, 10)}
    if arm == "clone": k = Kid(r(2), so.pin(10), H, 10); return {"A": k, "B": k}
    if arm == "cells": c = Cell(r(2), H); return {"A": c, "B": c}
    if arm == "cellsd": return {"A": Cell(r(2), H), "B": Cell(r(3), H)}
    if arm == "swarm": return {"ants": [Kid(r(10 + i), pin_swarm(), H, 2) for i in range(N_SWARM)]}


def train_step(arm, nets, base, rng, rs):
    if arm in ("solo", "talk", "clone"):  # как kid/social.py (данные берёт сам из rng): talk при бюджете M — та же пара, что talk10 первой волны
        return so.train_step({"solo": so.ARMS["solo"], "talk": so.ARMS["talk10"], "clone": so.ARMS["clone10"]}[arm], nets, base, rng, rs)
    a, b, ti, y = so.data(rng, so.B); n = len(y); ey = onehot(y, C)
    if arm in ("cells", "cellsd"):
        cA, cB = nets["A"], nets["B"]; st, P = cells_forward(cA, cB, a, b, ti); g = cells_backward(cA, cB, st, (P - ey) / n)
        if cA is cB: cA.adam(clip({k: g["A"][k] + g["B"][k] for k in g["A"]}))
        else: cA.adam(clip(g["A"])); cB.adam(clip(g["B"]))
        return float((P.argmax(1) == y).mean())
    ants = nets["ants"]; st, P = swarm_forward(ants, a, b, ti, rs); N = len(ants)
    lp = [np.log(P[i][np.arange(n), y] + 1e-12) for i in range(N)]
    for i, k in enumerate(ants):
        rew = (lp[(i - 1) % N] + lp[(i + 1) % N]) / 2; adv = rew - base[i][ti]  # награда за бит — успех соседей
        for j in np.unique(ti): base[i][j] = so.EMA * base[i][j] + (1 - so.EMA) * rew[ti == j].mean()
        dQ = []
        for Q, s in zip(st[i]["Q"], st[i]["s"]):
            Hq = -(Q * np.log(Q + 1e-12)).sum(1, keepdims=True); dQ.append((adv[:, None] * (Q - onehot(s, 2)) + so.BETA * Q * (np.log(Q + 1e-12) + Hq)) / n)
        dQ.append(None); k.adam(k.backward(st[i]["c"], st[i]["hs"], (P[i] - ey) / n, dQ))
    return float((vote(P) == y).mean())


def evaluate(arm, nets, T_, final=False):
    """По задаче: точность ответа (пара talk/clone — среднее двух малышей; клетки — организм; рой — голосование; solo — один) на длинах 1–7 и 10 цифрах.
    У роя ещё средняя точность одного муравья (`ant`) — «рой против особи». final — ещё «потеря одного члена» (`in_loss`, `ood_loss`; в последней
    точке): пара — один малыш погиб, второй отвечает без собеседника (как перерезанный канал, среднее по тому, кто погиб); клетки — одна погибла
    (среднее по двум); рой — погиб один из 8 (его бит — «тишина», голоса нет; среднее по восьми); у solo члена, которого можно потерять, нет."""
    res = {"in": [], "ood": []}
    if arm == "swarm": res.update(in_ant=[], ood_ant=[])
    loss = final and arm != "solo"
    if loss: res.update(in_loss=[], ood_loss=[])
    for ins, oo in T_:
        for part, sets in (("in", ins), ("ood", [oo])):
            ok = okm = okl = n = 0
            for a, b, ti, y in sets:
                n += len(y)
                if arm == "solo": ok += int((so.solo_episode(nets["S"], a, b, ti)["P"].argmax(1) == y).sum())
                elif arm in ("talk", "clone"):
                    for mode in ("talk", "cut") if loss else ("talk",):
                        o = so.pair_episode(nets["A"], nets["B"], a, b, ti, mode, np.random.default_rng(7), greedy=True)
                        v = sum(int((o[w]["P"].argmax(1) == y).sum()) for w in "AB") / 2
                        if mode == "talk": ok += v
                        else: okl += v
                elif arm in ("cells", "cellsd"):
                    ok += int((cells_forward(nets["A"], nets["B"], a, b, ti)[1].argmax(1) == y).sum())
                    if loss: okl += sum(int((cells_forward(nets["A"], nets["B"], a, b, ti, dead=w)[1].argmax(1) == y).sum()) for w in "AB") / 2
                else:
                    _, P = swarm_forward(nets["ants"], a, b, ti, np.random.default_rng(7), greedy=True)
                    ok += int((vote(P) == y).sum()); okm += float(np.mean([(p.argmax(1) == y).sum() for p in P]))
                    if loss:
                        for j in range(N_SWARM):
                            _, P = swarm_forward(nets["ants"], a, b, ti, np.random.default_rng(7), greedy=True, dead=j)
                            okl += int((vote([p for i, p in enumerate(P) if i != j]) == y).sum()) / N_SWARM
            res[part].append(ok / n)
            if arm == "swarm": res[part + "_ant"].append(okm / n)
            if loss: res[part + "_loss"].append(okl / n)
    return res


def mults(arm, H):
    """Умножений на один шаг входа (вычисления): GRU — 3·(IN·H + H·H) на мозг; головы — на последнем шаге и речи каждый шаг; грубая мера."""
    g = lambda IN: 3 * (IN * H + H * H)
    return {"solo": g(2 * D + NT) + H * C, "talk": 2 * (g(so.pin(10)) + 10 * H) + 2 * H * C, "clone": 2 * (g(so.pin(10)) + 10 * H) + 2 * H * C,
            "cells": 2 * (g(pin_cell()) + M_SIG * H) + 2 * H * C, "cellsd": 2 * (g(pin_cell()) + M_SIG * H) + 2 * H * C,
            "swarm": N_SWARM * (g(pin_swarm()) + 2 * H + H * C)}[arm]


def run(arm, budget, seed, steps, out, every=10000):
    H = H_for(arm, budget); nets = make(arm, H, seed); T_ = so.tests(); rng = np.random.default_rng([seed, 1]); rs = np.random.default_rng([seed, 5])
    base = [np.zeros(NT) for _ in range(N_SWARM)] if arm == "swarm" else {w: np.zeros(NT) for w in "AB"}; curve = []; acc = []; t0 = time.time()
    for step in range(1, steps + 1):
        acc.append(train_step(arm, nets, base, rng, rs))
        if step % every == 0 or step == steps:
            ev = evaluate(arm, nets, T_, final=step == steps); curve.append({"step": step, "train_acc": float(np.mean(acc[-every:])), "sec": round(time.time() - t0, 1), **ev})
            print(arm, budget, seed, step, f"in {np.mean(ev['in']):.3f} ood {np.mean(ev['ood']):.3f}" + (f" ant {np.mean(ev['in_ant']):.3f}" if "in_ant" in ev else "") +
                  (f" loss {np.mean(ev['in_loss']):.3f}" if "in_loss" in ev else ""), flush=True)
    info = {"arm": arm, "budget": budget, "seed": seed, "steps": steps, "H": H, "params": params_of(arm, H), "mults_per_step": mults(arm, H), "tasks": so.NAMES, "curve": curve}
    json.dump(info, open(os.path.join(out, f"{arm}_{budget}_s{seed}.json"), "w"), ensure_ascii=False)
    return info


if __name__ == "__main__":
    arm, budget, s0, s1, out = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]; steps = int(sys.argv[6]) if len(sys.argv) > 6 else 300000
    assert arm in ARMS and budget in BUDGET
    os.makedirs(out, exist_ok=True); par = int(os.environ.get("LAB_PAR", 1)); seeds = list(range(s0, s1 + 1)); every = int(os.environ.get("SOC_EVERY", 10000))
    if par > 1:
        from multiprocessing import Pool
        with Pool(par) as pool: pool.starmap(run, [(arm, budget, s, steps, out, every) for s in seeds])
    else:
        for s in seeds: run(arm, budget, s, steps, out, every)
