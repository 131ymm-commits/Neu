#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""КВ-6, «единство квантов изменения»: расчётная проверка формул на игрушечной модели.

Слова автора (07.12.2026): «…а может вот эти разные кванты изменений по сути есть что то единое. Попробуй опять же
симетрии попробуй превратить их друг в друга. Или найти нечто что их объединяет.»

Запуск: python3 docs/2026-12-07_quanta_unity_checks.py <out.json> [--stub] [--nets K]
Расчёт проверяет формулы заметки docs/2026-12-07_quanta_unity.md на малых сетях, а не мир: это не опыт с вердиктом.
Числа заметки с пометкой [расч-У] берутся из json этого скрипта, посчитанного на раннере GitHub Actions.

Виды проверок:
  тождество — точное равенство, обязано выполняться с записанным допуском;
  мутант    — вход, на котором соответствующее тождество обязано НЕ выполняться (иначе проверка ничего не меряет);
  формула   — приближённая формула со статистическим допуском;
  ожидание  — моё ожидание, записанное до расчёта (docs/2026-12-07_quanta_unity.md, §2); исход печатается,
              на код возврата не влияет.
Код возврата 1 — если не прошло хотя бы одно тождество, мутант или формула хотя бы на одной сети.

Модель (numpy, счёт в float64, веса — числа, представимые в float32):
  r0 = сумма по позициям a_p * E[x_p]        (вложения токенов, остаточный поток размерности D)
  r1 = r0 + Wout * relu(Win * r0 + bin)       (один блок с H нейронами ReLU)
  логиты = U * r1 + c, выход — softmax по C классам.
Точные симметрии: обратимые матрицы на остаточном потоке (в проверках — вращения), перестановки нейронов,
положительный масштаб нейрона ReLU, сдвиг всех порогов выхода c на одно число, сдвиг всех строк U на один вектор.

Правки после отладки на заглушке (до первого счёта на раннере; заглушка — малая сеть в сессии, её числа в заметку
не идут): П1в считается по нескольким вращениям и сравнивает с единицей, а не с двойкой (порог «вдвое» зависел от
размерности потока), добавлен контроль знаковой перестановкой; П7в — сравнение среднего с формулой в стандартных
ошибках вместо одного допуска 10 % и мутант; П8 — шаг задаётся в единицах 1/√F, а число заданий подбирается под z
(прежняя постановка уводила шаг за пределы второго порядка); исправлена опечатка в отношении средних (лишний множитель P).

Правки после первого счёта на раннере (gha_out/quant_unity/, код возврата 1; вывод сохранён; journal/ERRORS.md № 362).
Заглушка была недоучена (60 шагов, потери около 0,9), а сети раннера выучены (потери 0,014–0,034): выходы насыщены,
градиент выученного документа близок к нулю. Четыре проверки не прошли из-за постановки, а не из-за формул:
  П5д — «1 % пути замены токена» для выученной сети не малый шаг, а там, где выход насыщен, отношение было 0/0;
        теперь шаг подбирается так, чтобы логиты менялись не больше чем на 1e-3, и входы с прогнозом KL ниже 1e-13
        (порог округления) не сравниваются; их число печатается;
  П6в, П6в′ — эффект шага по выученному документу равен нулю до округления, относительное расхождение делилось на ноль;
        теперь сравниваются документы с эффектом больше 1e-9 ната, их должно быть не меньше половины;
  П10а — у выученного документа сумма (p − y) по классам равна нулю только с точностью округления, а сам градиент
        мал; теперь тождество проверяется на документах с новой меткой (градиент не мал), а для выученных
        отдельной проверкой П10а′: нарушение не больше остатка нормировки.
Заглушка теперь учится столько же шагов, сколько полная сеть. На доученной заглушке (потери 0,004–0,007, выходы
насыщены сильнее, чем у сетей раннера) всплыли ещё четыре слабых места постановки, они исправлены до второго счёта:
  П1г сравнивала «самый сильный вес» вместо образа подложенного веса (если подложенный вес не самый сильный,
        тождество считалось нарушенным); теперь сравнивается эффект образа и весь набор эффектов;
  П5г делила на квадратичную форму, равную нулю до округления; теперь сравниваются сами сдвиги логитов;
  П7в и П8а задавали шаг длиной или в единицах 1/√F и на насыщенной сети выходили из области второго порядка;
        теперь формулы проверяются на шаге, при котором логиты меняются не больше чем на 1e-3 (П8а) и на шуме
        длины 1e-4 (П7в); прежние величины остались в выводе как описательные;
  П6б и П6в сравнивали эффекты с чисто относительным допуском 1e-7; KL считается с абсолютной ошибкой округления
        (порядка 1e-15 ната), и у документа с эффектом 1e-9 ната такой допуск ловил бы округление (в первом счёте
        у третьей сети относительное расхождение доходило до 1,4 на документах с эффектом около нуля);
        теперь допуск — 1e-7 от эффекта плюс 1e-12 ната, а «зависит от масштаба» (П6в′) — по доле документов.

Правка после второго счёта (gha_out/quant_unity2/, код возврата 1, AMD EPYC 7763; вывод сохранён): не прошла одна
проверка, П2в, на двух сетях из трёх. Она требовала точного нуля, а стороны считались на пакетах разного состава:
выход для входов без токена брался из счёта на подмножестве входов и сравнивался с выходом из счёта на полном
пакете. На этом процессоре одна и та же строка в пакетах разного состава расходится в последних битах
(до 3,6e-14); в первом счёте (AMD EPYC 9V74) расхождения не было. Теперь обе стороны считаются на полном пакете;
расхождение «та же строка в меньшем пакете» печатается отдельно как описательное. Добавлено: счёт собственных значений F по порогам,
доля следа в старших направлениях, уровни «шаг длины 0,01 вдоль градиента документа».
"""
import json
import math
import sys
import time

import numpy as np

SALT = 20261207
KINDS = ("тождество", "мутант", "формула", "ожидание")


def sizes(stub):
    if stub:
        return dict(V=12, T=4, D=6, H=8, C=4, n_train=96, n_eval=48, steps=400, n_seeds=200, n_docs=24, n_rank1=40,
                    mc=300, n_rot=5)
    return dict(V=32, T=6, D=12, H=24, C=8, n_train=512, n_eval=256, steps=400, n_seeds=400, n_docs=128, n_rank1=400,
                mc=2000, n_rot=20)


NAMES = ("E", "Win", "bin", "Wout", "U", "c")


def shapes(S):
    return {"E": (S["V"], S["D"]), "Win": (S["H"], S["D"]), "bin": (S["H"],), "Wout": (S["D"], S["H"]),
            "U": (S["C"], S["D"]), "c": (S["C"],)}


def a_pos(S):
    return 1.0 / (1.0 + 0.35 * np.arange(S["T"]))  # закреплённые веса позиций, не параметры


def flat(p):
    return np.concatenate([p[k].ravel() for k in NAMES])


def unflat(v, S):
    out, i = {}, 0
    for k in NAMES:
        shp = shapes(S)[k]
        n = int(np.prod(shp))
        out[k] = v[i:i + n].reshape(shp).copy()
        i += n
    return out


def offsets(S):
    off, i = {}, 0
    for k in NAMES:
        n = int(np.prod(shapes(S)[k]))
        off[k] = (i, i + n)
        i += n
    return off, i


def hidden(p, X, S):
    r0 = (a_pos(S)[None, :, None] * p["E"][X]).sum(1)
    z = r0 @ p["Win"].T + p["bin"]
    a = np.maximum(z, 0.0)
    r1 = r0 + a @ p["Wout"].T
    return r0, z, a, r1


def logits(p, X, S, steer=None, steer_r0=None, norm=False):
    """steer — добавка к входу нейронов; steer_r0 — добавка к остаточному потоку до блока;
    norm — нормировка потока по длине перед чтением (для контроля: с ней сдвиг порога добавку не заменяет)."""
    r0 = (a_pos(S)[None, :, None] * p["E"][X]).sum(1)
    if steer_r0 is not None:
        r0 = r0 + steer_r0[None, :]
    if norm:
        r0 = r0 * math.sqrt(S["D"]) / np.linalg.norm(r0, axis=1, keepdims=True)
    z = r0 @ p["Win"].T + p["bin"]
    if steer is not None:
        z = z + steer[None, :]
    a = np.maximum(z, 0.0)
    r1 = r0 + a @ p["Wout"].T
    return r1 @ p["U"].T + p["c"]


def logsoftmax(L):
    m = L.max(1, keepdims=True)
    return L - m - np.log(np.exp(L - m).sum(1, keepdims=True))


def kl_rows(L0, L1):
    """KL(p0 || p1) по строкам, в натах; нечисловой выход -> бесконечность."""
    with np.errstate(all="ignore"):
        if not np.all(np.isfinite(L1)):
            bad = ~np.all(np.isfinite(L1), axis=1)
            out = np.full(L0.shape[0], np.inf)
            if np.all(bad):
                return out
            good = ~bad
            out[good] = kl_rows(L0[good], L1[good])
            return out
        a, b = logsoftmax(L0), logsoftmax(L1)
        return (np.exp(a) * (a - b)).sum(1)


def effect(L_ref, p, X, S):
    """Эффект изменения: средняя по входам KL между выходом до и после, наты."""
    with np.errstate(all="ignore"):
        return float(np.mean(kl_rows(L_ref, logits(p, X, S))))


def jacobian(p, X, S):
    """d логит_c / d параметр: массив N x C x P (обратный проход по каждому выходу)."""
    off, P = offsets(S)
    N = X.shape[0]
    r0, z, a, r1 = hidden(p, X, S)
    act = (z > 0).astype(float)
    J = np.zeros((N, S["C"], P))
    ap = a_pos(S)
    for c in range(S["C"]):
        g_r1 = np.broadcast_to(p["U"][c], (N, S["D"]))
        dU = np.zeros((N, S["C"], S["D"]))
        dU[:, c, :] = r1
        dc = np.zeros((N, S["C"]))
        dc[:, c] = 1.0
        dWout = g_r1[:, :, None] * a[:, None, :]
        g_z = (g_r1 @ p["Wout"]) * act
        dWin = g_z[:, :, None] * r0[:, None, :]
        g_r0 = g_r1 + g_z @ p["Win"]
        dE = np.zeros((N, S["V"], S["D"]))
        for t in range(S["T"]):
            np.add.at(dE, (np.arange(N), X[:, t]), ap[t] * g_r0)
        for k, arr in (("E", dE), ("Win", dWin), ("bin", g_z), ("Wout", dWout), ("U", dU), ("c", dc)):
            J[:, c, off[k][0]:off[k][1]] = arr.reshape(N, -1)
    return J


def jac_r0(p, X, S):
    """d логит_c / d r0 (остаточный поток до блока): массив N x C x D."""
    r0, z, a, r1 = hidden(p, X, S)
    act = (z > 0).astype(float)
    out = np.zeros((X.shape[0], S["C"], S["D"]))
    for c in range(S["C"]):
        g_z = (p["U"][c] @ p["Wout"])[None, :] * act
        out[:, c, :] = p["U"][c][None, :] + g_z @ p["Win"]
    return out


def fisher(p, X, S):
    J = jacobian(p, X, S)
    pr = np.exp(logsoftmax(logits(p, X, S)))
    F = np.zeros((J.shape[2], J.shape[2]))
    for n in range(J.shape[0]):
        M = np.diag(pr[n]) - np.outer(pr[n], pr[n])
        F += J[n].T @ M @ J[n]
    return F / J.shape[0]


def ce_grad(p, X, Y, S):
    """Градиент средней кросс-энтропии по параметрам (плоский вектор)."""
    J = jacobian(p, X, S)
    pr = np.exp(logsoftmax(logits(p, X, S)))
    pr[np.arange(len(Y)), Y] -= 1.0
    return np.einsum("nc,ncp->p", pr, J) / len(Y)


def to_f32(p):
    return {k: v.astype(np.float32).astype(np.float64) for k, v in p.items()}


def train(S, rng):
    sh = shapes(S)
    p = {"E": rng.normal(0, 0.5, sh["E"]), "Win": rng.normal(0, 1 / math.sqrt(S["D"]), sh["Win"]),
         "bin": rng.normal(0, 0.1, sh["bin"]), "Wout": rng.normal(0, 1 / math.sqrt(S["H"]), sh["Wout"]),
         "U": rng.normal(0, 1 / math.sqrt(S["D"]), sh["U"]), "c": np.zeros(sh["c"])}
    X = rng.integers(0, S["V"], (S["n_train"], S["T"]))
    Y = (X[:, 0] + 2 * X[:, 1] + (X[:, 2] % 3)) % S["C"]
    v = flat(p)
    m1, m2 = np.zeros_like(v), np.zeros_like(v)
    losses = []
    for step in range(1, S["steps"] + 1):
        pp = unflat(v, S)
        g = ce_grad(pp, X, Y, S)
        m1 = 0.9 * m1 + 0.1 * g
        m2 = 0.999 * m2 + 0.001 * g * g
        v = v - 0.01 * (m1 / (1 - 0.9 ** step)) / (np.sqrt(m2 / (1 - 0.999 ** step)) + 1e-8)
        if step in (1, S["steps"]):
            ls = logsoftmax(logits(pp, X, S))
            losses.append(float(-ls[np.arange(len(Y)), Y].mean()))
    return to_f32(unflat(v, S)), X, Y, losses


# --- преобразования калибровки (все — точные симметрии функции)

def g_rot(p, R):
    """Смена базиса остаточного потока: r -> R r (R обратима; в проверках — вращение или знаковая перестановка)."""
    Ri = np.linalg.inv(R)
    return {"E": p["E"] @ R.T, "Win": p["Win"] @ Ri, "bin": p["bin"].copy(), "Wout": R @ p["Wout"],
            "U": p["U"] @ Ri, "c": p["c"].copy()}


def g_scale(p, lam):
    """Масштаб нейронов ReLU: входящие веса и порог нейрона i умножаются на lam_i, исходящие делятся."""
    return {"E": p["E"].copy(), "Win": p["Win"] * lam[:, None], "bin": p["bin"] * lam, "Wout": p["Wout"] / lam[None, :],
            "U": p["U"].copy(), "c": p["c"].copy()}


def g_perm(p, perm):
    return {"E": p["E"].copy(), "Win": p["Win"][perm], "bin": p["bin"][perm], "Wout": p["Wout"][:, perm],
            "U": p["U"].copy(), "c": p["c"].copy()}


def flip_bit(w, b):
    """Переворот бита b (0 — младший бит мантиссы, 31 — знак) в записи float32."""
    u = np.array([w], dtype=np.float32).view(np.uint32)
    u ^= np.uint32(1 << b)
    return float(u.view(np.float32)[0])


def quant(x):
    x = np.asarray(x, dtype=float)
    fin = x[np.isfinite(x)]
    if len(fin) == 0:
        return {"n": int(len(x)), "finite": 0}
    q = np.quantile(fin, [0.01, 0.25, 0.5, 0.75, 0.99])
    pos = fin[fin > 0]
    return {"n": int(len(x)), "finite": int(len(fin)), "p01": float(q[0]), "p25": float(q[1]), "median": float(q[2]),
            "p75": float(q[3]), "p99": float(q[4]), "mean": float(fin.mean()), "max": float(fin.max()),
            # доля изменений, не видимых оценщику из n заданий: n * KL < 1 ната
            "share_below_1e-2": float(np.mean(x < 1e-2)), "share_below_1e-4": float(np.mean(x < 1e-4)),
            "share_below_1e-6": float(np.mean(x < 1e-6)), "share_above_1": float(np.mean(~(x <= 1.0))),
            "log10_p99_over_p01": (float(np.log10(q[4] / q[0])) if q[0] > 0 else None),
            "zeros": int(np.sum(fin == 0)), "min_positive": (float(pos.min()) if len(pos) else None)}


def run_net(S, idx, stub):
    rng = np.random.default_rng(np.random.SeedSequence([SALT, 1, idx]))
    p, Xtr, Ytr, losses = train(S, rng)
    Xev = rng.integers(0, S["V"], (S["n_eval"], S["T"]))
    L0 = logits(p, Xev, S)
    off, P = offsets(S)
    D, H, C, V, T = S["D"], S["H"], S["C"], S["V"], S["T"]
    res = {"net": idx, "params": P, "train_loss_first_last": losses}
    checks = []

    def chk(name, kind, ok, can_fail_by):
        assert kind in KINDS
        checks.append({"name": name, "kind": kind, "ok": bool(ok), "can_fail_by": can_fail_by})

    theta = flat(p)
    ap = a_pos(S)

    # ---------- П1. Вес и направление: один объект в разных базисах остаточного потока
    pb = {k: v.copy() for k, v in p.items()}
    i0, j0 = 2, 3
    pb["Wout"][i0, j0] = 6.0 * np.abs(p["Wout"]).max()  # подложенный «супер-вес»
    Lb = logits(pb, Xev, S)

    def zero_effects(q, Lref):
        out = np.zeros(q["Wout"].shape)
        for i in range(q["Wout"].shape[0]):
            for j in range(q["Wout"].shape[1]):
                qq = {k: v for k, v in q.items()}
                w = q["Wout"].copy()
                w[i, j] = 0.0
                qq["Wout"] = w
                out[i, j] = effect(Lref, qq, Xev, S)
        return out

    ze_b = zero_effects(pb, Lb)
    ze_t = zero_effects(p, L0)
    def ablate(q, j):
        qq = {k: v.copy() for k, v in q.items()}
        qq["Wout"][:, j] = 0.0
        return effect(Lb, qq, Xev, S)

    abl_own = ablate(pb, j0)
    same_fn, ratios, pred_q, tail_rot, top_len, top_in_col, abl_diff, n_super = [], [], [], [], [], [], [], []
    R0 = None
    top0 = None
    for r in range(S["n_rot"]):
        R, _ = np.linalg.qr(rng.normal(size=(D, D)))
        pr = g_rot(pb, R)
        same_fn.append(float(np.max(np.abs(logits(pr, Xev, S) - Lb))))
        ze_r = zero_effects(pr, Lb)
        ratios.append(float(ze_b[i0, j0] / ze_r.max()))
        pred_q.append(float(1.0 / np.max(R[:, i0] ** 2)))  # прогноз «эффект ~ квадрат доли веса»
        ta_, tj_ = np.unravel_index(int(ze_r.argmax()), ze_r.shape)
        top_len.append(float(abs(pr["Wout"][ta_, tj_]) / pb["Wout"][i0, j0]))  # длина удаляемой правки к длине супер-веса
        top_in_col.append(bool(tj_ == j0))
        n_super.append(int(np.sum(ze_r >= ze_b[i0, j0])))  # сколько одиночных весов дают эффект не меньше супер-веса
        abl_diff.append(abs(ablate(pr, j0) / abl_own - 1.0))
        if r == 0:
            R0, top0 = R, (int(ta_), int(tj_))
        zt = zero_effects(g_rot(p, R), L0)
        tail_rot.append(float(zt.max() / np.median(zt)))
    # обнуление одного веса повёрнутого базиса = в исходном базисе правка ранга один вдоль повёрнутой оси
    pr0 = g_rot(pb, R0)
    qa = {k: v.copy() for k, v in pr0.items()}
    qa["Wout"][top0[0], top0[1]] = 0.0
    qb = {k: v.copy() for k, v in pb.items()}
    back = np.zeros_like(pb["Wout"])
    back[:, top0[1]] = -pr0["Wout"][top0[0], top0[1]] * R0[top0[0], :]
    qb["Wout"] = pb["Wout"] + back
    back_match = float(np.max(np.abs(logits(qa, Xev, S) - logits(qb, Xev, S))))
    # обнуление супер-веса в исходном базисе = правка ранга один в повёрнутом: столбец j0 меняется на -w * R e_i0
    q1 = {k: v.copy() for k, v in pb.items()}
    q1["Wout"][i0, j0] = 0.0
    q2 = {k: v.copy() for k, v in pr0.items()}
    q2["Wout"][:, j0] -= pb["Wout"][i0, j0] * R0[:, i0]
    rank1_match = float(np.max(np.abs(logits(q1, Xev, S) - logits(q2, Xev, S))))
    edit = np.zeros_like(pr0["Wout"])
    edit[:, j0] = -pb["Wout"][i0, j0] * R0[:, i0]
    # мутант: повернуть только пишущую матрицу — не симметрия
    pm = {k: v.copy() for k, v in pb.items()}
    pm["Wout"] = R0 @ pb["Wout"]
    mut_fn = float(np.max(np.abs(logits(pm, Xev, S) - Lb)))
    # контроль: смена базиса, сохраняющая оси (знаковая перестановка), оставляет супер-вес одним весом
    prm = rng.permutation(D)
    sg = rng.choice([-1.0, 1.0], size=D)
    Rp = np.zeros((D, D))
    Rp[np.arange(D), prm] = sg
    a0 = int(np.nonzero(Rp[:, i0])[0][0])
    pp_ = g_rot(pb, Rp)
    ze_p = zero_effects(pp_, Lb)
    sp_set = float(np.max(np.abs(np.sort(ze_p.ravel()) - np.sort(ze_b.ravel())) / max(ze_b.max(), 1e-300)))
    res["P1"] = {"rotations": S["n_rot"], "same_function_max_abs_logit_diff": float(max(same_fn)),
                 "planted_weight": float(pb["Wout"][i0, j0]), "planted_zero_effect_nats": float(ze_b[i0, j0]),
                 "planted_is_top_in_own_basis": bool(ze_b.argmax() == i0 * H + j0),
                 "ratio_own_max_to_rotated_max": {"min": float(min(ratios)), "median": float(np.median(ratios)), "max": float(max(ratios))},
                 "naive_prediction_of_ratio_median_one_over_max_share_squared": float(np.median(pred_q)),
                 "rotated_top_weight": {"edit_length_over_planted": {"min": float(min(top_len)), "median": float(np.median(top_len)), "max": float(max(top_len))},
                                        "in_planted_column_share": float(np.mean(top_in_col)),
                                        "weights_with_effect_not_below_planted": {"min": int(min(n_super)), "median": float(np.median(n_super)), "max": int(max(n_super))}},
                 "zeroing_rotated_weight_equals_rank_one_edit_in_own_basis_max_abs_logit_diff": back_match,
                 "rank_of_that_edit": int(np.linalg.matrix_rank(back)), "nonzeros_of_that_edit": int(np.sum(back != 0)),
                 "neuron_ablation_effect_nats": float(abl_own), "neuron_ablation_effect_max_rel_diff_over_rotations": float(max(abl_diff)),
                 "rank_one_edit_reproduces_zeroing_max_abs_logit_diff": rank1_match,
                 "rank_of_edit": int(np.linalg.matrix_rank(edit)), "nonzeros_of_edit": int(np.sum(edit != 0)),
                 "mutant_rotate_only_writer_max_abs_logit_diff": mut_fn,
                 "signed_permutation": {"function_max_abs_logit_diff": float(np.max(np.abs(logits(pp_, Xev, S) - Lb))),
                                        "max_effect_ratio_to_own": float(ze_p.max() / ze_b.max()),
                                        "image_weight_effect_ratio_to_planted": float(ze_p[a0, j0] / ze_b[i0, j0]),
                                        "sorted_effects_max_rel_diff": sp_set,
                                        "top_weight_is_image_of_planted": bool(ze_p.argmax() == a0 * H + j0)},
                 "trained_no_plant_max_over_median": {"own_basis": float(ze_t.max() / np.median(ze_t)),
                                                      "rotated_median": float(np.median(tail_rot)),
                                                      "rotated_min": float(min(tail_rot)), "rotated_max": float(max(tail_rot))}}
    chk("П1а: вращение остаточного потока не меняет функцию (1e-9)", "тождество", max(same_fn) < 1e-9,
        "если преобразование читающих и пишущих матриц записано неверно, выход изменится")
    chk("П1б: обнуление одного веса в исходном базисе равно правке ранга один (плотный столбец) в повёрнутом (1e-9)",
        "тождество", rank1_match < 1e-9 and res["P1"]["rank_of_edit"] == 1 and res["P1"]["nonzeros_of_edit"] > 1,
        "если вес и направление — разные объекты, правка, полученная вращением, даст другой выход или другой ранг")
    chk("П1в: подложенный супер-вес — самый сильный одиночный вес в своём базисе, а после каждого из вращений "
        "ни один одиночный вес его эффекта не даёт (отношение больше 1 во всех вращениях)", "ожидание",
        res["P1"]["planted_is_top_in_own_basis"] and min(ratios) > 1.0,
        "если бы «супер-вес» был свойством функции, после вращения нашёлся бы вес с тем же эффектом")
    chk("П1г: при знаковой перестановке осей потока супер-вес остаётся одним весом с тем же эффектом, "
        "и весь набор эффектов одиночных весов тот же (1e-9)", "тождество",
        abs(res["P1"]["signed_permutation"]["image_weight_effect_ratio_to_planted"] - 1.0) < 1e-9 and sp_set < 1e-9,
        "если бы размазывание шло от любой смены базиса, а не от смешивания осей, эффект упал бы и здесь")
    chk("П1д: обнуление одного веса повёрнутого базиса равно в исходном базисе правке ранга один вдоль повёрнутой оси (1e-9)",
        "тождество", back_match < 1e-9 and res["P1"]["rank_of_that_edit"] == 1 and res["P1"]["nonzeros_of_that_edit"] > 1,
        "если одиночный вес повёрнутой записи — не направление исходной, выходы разойдутся")
    chk("П1е: удаление нейрона целиком (столбец пишущей матрицы) даёт один и тот же эффект в любом базисе потока (1e-9)",
        "тождество", max(abl_diff) < 1e-9, "если операция «удалить нейрон» зависит от калибровки, эффекты разойдутся")
    chk("П1м: поворот одной пишущей матрицы без остальных функцию меняет", "мутант", mut_fn > 1e-3,
        "если проверка П1а не видит неверного преобразования, она ничего не проверяет")

    # ---------- П2. Токен = правка ранга один матрицы вложений (поточечно)
    uniq = [n for n in range(S["n_eval"]) if len(set(Xev[n])) == T]
    worst, shown = 0.0, 0
    for n in uniq[:40]:
        pos = int(rng.integers(0, T))
        t = int(Xev[n, pos])
        t2 = int((t + 1 + rng.integers(0, V - 1)) % V)
        if t2 in Xev[n]:
            continue
        x2 = Xev[n:n + 1].copy()
        x2[0, pos] = t2
        q = {k: v.copy() for k, v in p.items()}
        q["E"][t] = p["E"][t2]  # правка ранга один: e_t (E[t2] - E[t])^T
        worst = max(worst, float(np.max(np.abs(logits(p, x2, S) - logits(q, Xev[n:n + 1], S)))))
        shown += 1
    # вход, где токен стоит дважды: правка строки равна замене обоих вхождений, а не одного
    xd = np.array([[5, 5, 1, 2, 3, 4][:T]])
    q = {k: v.copy() for k, v in p.items()}
    q["E"][5] = p["E"][7]
    one = xd.copy()
    one[0, 0] = 7
    both = xd.copy()
    both[0, 0], both[0, 1] = 7, 7
    d_one = float(np.max(np.abs(logits(p, one, S) - logits(q, xd, S))))
    d_both = float(np.max(np.abs(logits(p, both, S) - logits(q, xd, S))))
    # вход без токена: правка невидима
    free = [n for n in range(S["n_eval"]) if 5 not in Xev[n]]
    # обе стороны считаются на одном и том же полном пакете входов: у одной и той же строки, посчитанной в пакетах
    # разного состава, последние биты могут различаться (векторное ядро умножения матриц; видно на AMD EPYC 7763)
    d_free = float(np.max(np.abs(logits(q, Xev, S)[free] - L0[free]))) if free else None
    d_free_subset = float(np.max(np.abs(logits(q, Xev[free], S) - L0[free]))) if free else None
    # общий слой: замена входа h -> h + dh равна правке (W dh) h^T / |h|^2 на этом входе; на другом входе — доля (h.h')/|h|^2
    r0 = hidden(p, Xev, S)[0]
    h, h2 = r0[0], r0[1]
    dh = rng.normal(size=D) * 0.3
    dW = np.outer(p["Win"] @ dh, h) / (h @ h)
    lhs_same = (p["Win"] + dW) @ h
    rhs_same = p["Win"] @ (h + dh)
    lhs_other = (p["Win"] + dW) @ h2 - p["Win"] @ h2
    rhs_other = (p["Win"] @ dh) * (h @ h2) / (h @ h)
    res["P2"] = {"inputs_checked": shown, "token_vs_rank_one_max_abs_logit_diff": worst,
                 "double_occurrence_edit_vs_single_substitution": d_one, "double_occurrence_edit_vs_double_substitution": d_both,
                 "inputs_without_token": len(free), "edit_invisible_on_inputs_without_token_max_diff": d_free,
                 "same_rows_computed_in_smaller_batch_max_diff": d_free_subset,
                 "layer_identity_same_input_max_diff": float(np.max(np.abs(lhs_same - rhs_same))),
                 "layer_identity_other_input_max_diff": float(np.max(np.abs(lhs_other - rhs_other))),
                 "overlap_other_input": float((h @ h2) / (h @ h)), "rank_of_layer_edit": int(np.linalg.matrix_rank(dW))}
    chk("П2а: замена токена в одной позиции равна правке ранга один матрицы вложений на входах, где токен стоит один раз (1e-9)",
        "тождество", shown >= 10 and worst < 1e-9, "если тождество неверно, выходы разойдутся")
    chk("П2б: где токен стоит дважды, правка строки равна замене обоих вхождений (1e-9)", "тождество", d_both < 1e-9,
        "если правка строки вложений не равна замене всех вхождений, выходы разойдутся")
    chk("П2м: где токен стоит дважды, правка строки НЕ равна замене одного вхождения", "мутант", d_one > 1e-6,
        "если П2а проходит и там, где токен повторяется, условие «один раз» лишнее")
    chk("П2в: на входах без этого токена правка невидима (0; обе стороны — на одном полном пакете входов)", "тождество",
        d_free is not None and d_free == 0.0,
        "если правка строки вложений задевает другие входы, она не «токен»")
    chk("П2г: замена входа слоя равна правке весов ранга один на этом входе, а на другом входе действует в долю (h·h′)/|h|² (1e-9)",
        "тождество", res["P2"]["layer_identity_same_input_max_diff"] < 1e-9 and res["P2"]["layer_identity_other_input_max_diff"] < 1e-9
        and res["P2"]["rank_of_layer_edit"] == 1, "если формула правки неверна, предактивации разойдутся")

    # ---------- П3. Добавка к активациям и токен препромпта = сдвиг порогов
    sv = rng.normal(size=H) * 0.2
    q = {k: v.copy() for k, v in p.items()}
    q["bin"] = p["bin"] + sv
    d_steer = float(np.max(np.abs(logits(p, Xev, S, steer=sv) - logits(q, Xev, S))))
    v0 = rng.normal(size=D) * 0.3

    def shifted(pp, v):
        qq = {k: x.copy() for k, x in pp.items()}
        qq["bin"] = pp["bin"] + pp["Win"] @ v
        qq["c"] = pp["c"] + pp["U"] @ v
        return qq

    d_r0 = float(np.max(np.abs(logits(p, Xev, S, steer_r0=v0) - logits(shifted(p, v0), Xev, S))))
    ta, tb = 1, 9
    xa, xb = Xev.copy(), Xev.copy()
    xa[:, 0], xb[:, 0] = ta, tb
    vpre = ap[0] * (p["E"][tb] - p["E"][ta])
    d_pre = float(np.max(np.abs(logits(p, xb, S) - logits(shifted(p, vpre), xa, S))))
    # контроль: поток нормируется по длине перед чтением — добавка к потоку перестаёт быть сдвигом порога
    d_norm = float(np.max(np.abs(logits(p, Xev, S, steer_r0=v0, norm=True) - logits(shifted(p, v0), Xev, S, norm=True))))
    r0e = hidden(p, Xev, S)[0]

    def nrm(x):
        return x * math.sqrt(D) / np.linalg.norm(x, axis=1, keepdims=True)

    dz = (nrm(r0e + v0[None, :]) - nrm(r0e)) @ p["Win"].T  # сдвиг входа нейронов от добавки: зависит от входа
    res["P3"] = {"steer_at_neuron_input_vs_bias_max_abs_logit_diff": d_steer,
                 "steer_in_residual_vs_bias_shift_max_abs_logit_diff": d_r0,
                 "preprompt_token_vs_bias_shift_max_abs_logit_diff": d_pre,
                 "with_normalization_formula_max_abs_logit_diff": d_norm,
                 "with_normalization_spread_over_inputs_of_neuron_input_shift": float(np.max(dz.max(0) - dz.min(0)))}
    chk("П3а: вектор, прибавленный к входу нейронов на всех входах, равен сдвигу их порога (1e-12)", "тождество", d_steer < 1e-12,
        "если добавка стоит не там, где порог, выходы разойдутся")
    chk("П3б: вектор, прибавленный к остаточному потоку на всех входах, равен сдвигу порогов всех читателей: "
        "bin += Win·v, c += U·v (1e-9)", "тождество", d_r0 < 1e-9, "если читатели потока не аффинны, равенства нет")
    chk("П3в: замена токена препромпта (общая первая позиция) равна тому же сдвигу порогов с v = a₀·(E[t′] − E[t]) (1e-9)",
        "тождество", d_pre < 1e-9, "если токен препромпта действует не как общий сдвиг потока, равенства нет")
    chk("П3м: при нормировке потока по длине сдвиг порогов добавку не заменяет (расхождение больше 1e-3, "
        "сдвиг входа нейронов зависит от входа)", "мутант",
        d_norm > 1e-3 and res["P3"]["with_normalization_spread_over_inputs_of_neuron_input_shift"] > 1e-3,
        "если П3б проходит при любом устройстве чтения, условие «читатели аффинны» лишнее")

    # ---------- П4. Биты и орбита масштаба
    ms = (0, 2, 6, 10) if not stub else (0, 6)
    blocks = ("Win", "bin", "Wout")
    orbit = {}
    eff_by_m = {}
    for m in ms:
        pm_ = to_f32(g_scale(p, np.full(H, 2.0 ** m)))  # умножение на степень двойки в float32 точно
        Lm = logits(pm_, Xev, S)
        eff = {}
        for k in blocks:
            arr = pm_[k]
            e = np.zeros(arr.shape + (32,))
            it = np.nditer(arr, flags=["multi_index"])
            for w in it:
                for b in range(32):
                    qq = {kk: vv for kk, vv in pm_.items()}
                    a2 = arr.copy()
                    a2[it.multi_index] = flip_bit(float(w), b)
                    qq[k] = a2
                    e[it.multi_index + (b,)] = effect(Lm, qq, Xev, S)
            eff[k] = e
        eff_by_m[m] = eff
        allb = np.concatenate([eff[k].reshape(-1, 32) for k in blocks])
        loud = ~(allb <= 1.0)  # больше одного ната или нечисловой выход
        l_in = ~(np.concatenate([eff["Win"].reshape(-1, 32), eff["bin"].reshape(-1, 32)]) <= 1.0)
        l_out = ~(eff["Wout"].reshape(-1, 32) <= 1.0)
        orbit[str(m)] = {"function_bitwise_same_as_m0": bool(np.array_equal(Lm, L0)),
                         "weights": int(allb.shape[0]), "flips": int(allb.size), "loud_flips": int(loud.sum()),
                         "loud_share": float(loud.mean()), "loud_per_weight_mean": float(loud.sum(1).mean()),
                         "loud_by_bit_31_to_0": [int(loud[:, b].sum()) for b in range(31, -1, -1)],
                         "loud_sign_bit": int(loud[:, 31].sum()), "loud_exponent_bits": int(loud[:, 23:31].sum()),
                         "loud_mantissa_bits": int(loud[:, :23].sum()),
                         "loud_per_weight_incoming_mean": float(l_in.sum(1).mean()),
                         "loud_per_weight_outgoing_mean": float(l_out.sum(1).mean()),
                         "share_abs_weight_ge_2_incoming": float(np.mean(np.abs(np.concatenate([pm_["Win"].ravel(), pm_["bin"]])) >= 2.0)),
                         "quiet_share_below_1e-6": float(np.mean(allb < 1e-6))}
    cov = {}
    sm = list(range(23)) + [31]
    for m in ms[1:]:
        a = np.concatenate([eff_by_m[0][k].reshape(-1, 32) for k in blocks])
        b_ = np.concatenate([eff_by_m[m][k].reshape(-1, 32) for k in blocks])
        eq = (a == b_) | (np.isinf(a) & np.isinf(b_))
        cov[str(m)] = {"sign_and_mantissa_flips": int(eq[:, sm].size), "sign_and_mantissa_equal_bitwise": int(eq[:, sm].sum()),
                       "exponent_flips": int(eq[:, 23:31].size), "exponent_equal_bitwise": int(eq[:, 23:31].sum())}
    # мутант: масштаб 3 (не степень двойки) — побитовой ковариантности нет
    p3 = to_f32(g_scale(p, np.full(H, 3.0)))
    L3 = logits(p3, Xev, S)
    w3 = p3["Win"].copy()
    w3[0, 0] = flip_bit(float(w3[0, 0]), 20)
    q3 = {k: v for k, v in p3.items()}
    q3["Win"] = w3
    e3 = effect(L3, q3, Xev, S)
    res["P4"] = {"orbit_points_m": list(ms), "by_point": orbit, "covariance_vs_m0": cov,
                 "mutant_lambda3_function_bitwise_same": bool(np.array_equal(L3, L0)),
                 "mutant_lambda3_function_max_abs_logit_diff": float(np.max(np.abs(L3 - L0))),
                 "mutant_lambda3_one_flip_effect_equal_bitwise": bool(e3 == eff_by_m[0]["Win"][0, 0, 20])}
    chk("П4а: в точках орбиты масштаба 2^m функция совпадает с исходной бит в бит", "тождество",
        all(v["function_bitwise_same_as_m0"] for v in orbit.values()),
        "если умножение на степень двойки не точно (переполнение, денормализованные числа), выход изменится")
    chk("П4б: эффект переворота знакового бита и каждого бита мантиссы каждого веса одинаков во всех точках орбиты бит в бит",
        "тождество", all(v["sign_and_mantissa_equal_bitwise"] == v["sign_and_mantissa_flips"] for v in cov.values()),
        "если переворот мантиссы — не относительное изменение, эффекты разойдутся")
    chk("П4в: среди переворотов битов порядка есть несовпавшие с исходной точкой (перенос в поле порядка)", "ожидание",
        all(v["exponent_equal_bitwise"] < v["exponent_flips"] for v in cov.values()),
        "если бы поле порядка тоже было ковариантно, совпали бы все")
    lo = [orbit[str(m)]["loud_flips"] for m in ms]
    chk("П4г: число громких переворотов (больше 1 ната) в разных точках орбиты разное при одной и той же функции", "ожидание",
        len(set(lo)) > 1, "если «громкий бит» — свойство функции, число не изменится")
    chk("П4м: при масштабе 3 функция и эффект переворота бит в бит не совпадают", "мутант",
        not res["P4"]["mutant_lambda3_function_bitwise_same"] and not res["P4"]["mutant_lambda3_one_flip_effect_equal_bitwise"],
        "если проверки П4а и П4б проходят при любом масштабе, они не проверяют арифметику носителя")

    # ---------- П5. Общая мера: KL во втором порядке, симметрии в ядре F, одна метрика на весах и на входе
    F = fisher(p, Xev, S)
    Fd = np.diag(F).copy()
    ratios5 = []
    for _ in range(20):
        d = rng.normal(size=P)
        d *= 1e-3 / np.linalg.norm(d)
        ratios5.append(effect(L0, unflat(theta + d, S), Xev, S) / (0.5 * d @ F @ d))
    ev = np.linalg.eigvalsh(F)
    nullity = int(np.sum(ev < 1e-10 * ev.max()))
    gens = []
    for i in range(H):  # масштаб нейрона i
        g = {k: np.zeros_like(v) for k, v in p.items()}
        g["Win"][i] = p["Win"][i]
        g["bin"][i] = p["bin"][i]
        g["Wout"][:, i] = -p["Wout"][:, i]
        gens.append(flat(g))
    for a_ in range(D):  # смена базиса остаточного потока, R = I + eps X
        for b_ in range(D):
            Xg = np.zeros((D, D))
            Xg[a_, b_] = 1.0
            g = {"E": p["E"] @ Xg.T, "Win": -p["Win"] @ Xg, "bin": np.zeros_like(p["bin"]), "Wout": Xg @ p["Wout"],
                 "U": -p["U"] @ Xg, "c": np.zeros_like(p["c"])}
            gens.append(flat(g))
    g = {k: np.zeros_like(v) for k, v in p.items()}
    g["c"][:] = 1.0  # общий сдвиг порогов выхода
    gens.append(flat(g))
    for a_ in range(D):  # сдвиг всех строк U на один вектор: все логиты входа сдвигаются на одно число
        g = {k: np.zeros_like(v) for k, v in p.items()}
        g["U"][:, a_] = 1.0
        gens.append(flat(g))
    G = np.array(gens)
    rel = [float((v @ F @ v) / ((v @ v) * ev.max())) for v in G]
    _, svals, Vt = np.linalg.svd(G, full_matrices=False)
    sym_rank = int(np.sum(svals > 1e-8 * svals[0]))
    B = Vt[:sym_rank]  # ортонормированный базис направлений симметрии
    wrong = {k: np.zeros_like(v) for k, v in p.items()}
    wrong["Win"][0] = p["Win"][0]
    wrong["bin"][0] = p["bin"][0]
    wrong["Wout"][:, 0] = p["Wout"][:, 0]  # мутант: оба блока в одну сторону
    wv = flat(wrong)
    wrong_rel = float((wv @ F @ wv) / ((wv @ wv) * ev.max()))
    zb = hidden(p, Xev, S)[1]
    # одна метрика на весах и на входе: направление замены токена, посчитанное через якобиан по весам и по потоку
    pull_diff, small_ratio, full_ratio = [], [], []
    skipped = [0, 0]
    Jr = jac_r0(p, Xev, S)
    pr_ev = np.exp(logsoftmax(L0))
    for n in uniq[:60]:
        pos = int(rng.integers(0, T))
        t = int(Xev[n, pos])
        t2 = int((t + 1 + rng.integers(0, V - 1)) % V)
        dE = p["E"][t2] - p["E"][t]
        vin = ap[pos] * dE
        dw = np.zeros(P)
        dw[off["E"][0] + t * D: off["E"][0] + (t + 1) * D] = dE
        Jw = jacobian(p, Xev[n:n + 1], S)[0]
        M = np.diag(pr_ev[n]) - np.outer(pr_ev[n], pr_ev[n])
        a_w, a_in = Jw @ dw, Jr[n] @ vin
        q_w, q_in = float(a_w @ M @ a_w), float(a_in @ M @ a_in)
        pull_diff.append(float(np.max(np.abs(a_w - a_in)) / max(float(np.max(np.abs(a_in))), 1e-300)))
        eps_small = 1e-3 / max(float(np.max(np.abs(a_in))), 1e-300)  # логиты меняются не больше чем на 1e-3
        for eps_, store in ((eps_small, small_ratio), (1.0, full_ratio)):
            pred = 0.5 * eps_ ** 2 * q_in
            if pred < 1e-13:  # прогноз ниже порога округления KL: сравнивать нечего (выход насыщен)
                skipped[0 if store is small_ratio else 1] += 1
                continue
            qq = {k: x.copy() for k, x in p.items()}
            qq["E"][t] = p["E"][t] + eps_ * dE
            kl = float(kl_rows(L0[n:n + 1], logits(qq, Xev[n:n + 1], S))[0])
            store.append(kl / pred)
    res["P5"] = {"second_order_ratio_min_max": [float(min(ratios5)), float(max(ratios5))],
                 "fisher_trace": float(np.trace(F)), "fisher_top_eigenvalue": float(ev.max()),
                 "fisher_nullity_1e-10": nullity, "symmetry_generators": len(gens), "symmetry_generators_rank": sym_rank,
                 "expected_symmetry_dim_D2_plus_H_plus_1_plus_D": D * D + H + 1 + D,
                 "null_directions_beyond_listed_symmetries": nullity - sym_rank,
                 "eval_inputs_times_free_outputs": int(S["n_eval"] * (C - 1)),
                 "max_relative_quadratic_form_on_generators": float(max(rel)),
                 "mutant_wrong_sign_scale_relative_quadratic_form": wrong_rel,
                 "neurons_dead_on_batch": int(np.sum(np.all(zb <= 0, axis=0))),
                 "neurons_always_active_on_batch": int(np.sum(np.all(zb > 0, axis=0))),
                 "eigenvalue_log10_span_nonzero": float(np.log10(ev.max() / ev[ev > 1e-10 * ev.max()].min())),
                 "diag_log10_p99_over_p01": float(np.log10(np.quantile(Fd, 0.99) / max(np.quantile(Fd, 0.01), 1e-300))),
                 "eigenvalues_below_relative_threshold": {t_: int(np.sum(ev < float(t_) * ev.max())) for t_ in
                                                          ("1e-2", "1e-4", "1e-6", "1e-8", "1e-10", "1e-12", "1e-14")},
                 "participation_ratio_trace2_over_trace_of_square": float(ev.sum() ** 2 / np.sum(ev ** 2)),
                 "trace_share_top_10": float(ev[-10:].sum() / ev.sum()), "trace_share_top_50": float(ev[-50:].sum() / ev.sum()),
                 "token_direction": {"inputs": len(pull_diff), "weight_vs_input_logit_shift_max_rel_diff": float(max(pull_diff)),
                                     "small_step_inputs_compared": len(small_ratio), "small_step_inputs_skipped_saturated": skipped[0],
                                     "full_swap_inputs_skipped_saturated": skipped[1],
                                     "kl_over_second_order_small_step_min_max": ([float(min(small_ratio)), float(max(small_ratio))] if small_ratio else None),
                                     "kl_over_second_order_full_token_swap": quant(full_ratio)}}
    chk("П5а: KL малого случайного изменения равна половине квадратичной формы Фишера (отношение 0,98–1,02 на 20 направлениях)",
        "формула", 0.98 < min(ratios5) and max(ratios5) < 1.02, "если якобиан или матрица Фишера посчитаны неверно, отношение уйдёт от единицы")
    chk("П5б: все направления точных симметрий (масштаб нейронов, смена базиса потока, сдвиги выхода) "
        "лежат в ядре матрицы Фишера (относительная форма меньше 1e-12)", "тождество", max(rel) < 1e-12,
        "если мера зависит от калибровки, форма на направлении симметрии не нулевая")
    chk("П5в: нулевых направлений у матрицы Фишера не меньше, чем независимых направлений симметрии", "тождество",
        nullity >= sym_rank, "если часть симметрий не в ядре, нулевых направлений будет меньше")
    chk("П5г: сдвиг логитов вдоль направления «замена токена» один и тот же через якобиан по весам (строка вложений) "
        "и через якобиан по потоку, а значит, одна и та же и квадратичная форма (1e-9)", "тождество",
        len(pull_diff) >= 10 and max(pull_diff) < 1e-9,
        "если метрика на входе — не перенос той же метрики выхода, что и на весах, числа разойдутся")
    chk("П5д: вдоль направления замены токена малый шаг (логиты меняются не больше чем на 1e-3) даёт KL, равную "
        "второму порядку (0,98–1,02; не меньше 10 входов, где прогноз выше порога округления)", "формула",
        len(small_ratio) >= 10 and 0.98 < min(small_ratio) and max(small_ratio) < 1.02,
        "если направление токена — не касательный вектор той же метрики, отношение уйдёт от единицы")
    chk("П5м: «масштаб» с неверным знаком (оба блока в одну сторону) в ядре не лежит", "мутант", wrong_rel > 1e-6,
        "если П5б проходит на любом направлении, она ничего не проверяет")

    # ---------- П6. Таблица: уровень кванта x преобразование калибровки
    perm = rng.permutation(H)
    lam = 2.0 ** rng.integers(-3, 4, H).astype(float)
    lam[0] = 8.0  # хотя бы один нейрон с масштабом не 1
    gauges = {"perm": g_perm(p, perm), "rot": g_rot(p, R0), "scale": to_f32(g_scale(p, lam))}
    subs = []
    for n in range(min(60, S["n_eval"])):
        pos = int(rng.integers(0, T))
        subs.append((n, pos, int((Xev[n, pos] + 1 + rng.integers(0, V - 1)) % V)))
    docs = rng.choice(S["n_train"], size=min(S["n_docs"], S["n_train"]), replace=False)
    eta = 0.05

    def token_eff(q):
        out = []
        for n, pos, t2 in subs:
            x2 = Xev[n:n + 1].copy()
            x2[0, pos] = t2
            out.append(float(kl_rows(logits(q, Xev[n:n + 1], S), logits(q, x2, S))[0]))
        return np.array(out)

    def doc_eff(q, shift=0):
        Lq = logits(q, Xev, S)
        out = []
        for d in docs:
            gq = ce_grad(q, Xtr[d:d + 1], (Ytr[d:d + 1] + shift) % C, S)
            out.append(effect(Lq, unflat(flat(q) - eta * gq, S), Xev, S))
        return np.array(out)

    base_tok, base_doc = token_eff(p), doc_eff(p)
    w2F = theta ** 2 * Fd
    table = {}
    for name, q in gauges.items():
        Fq = fisher(q, Xev, S)
        evq = np.linalg.eigvalsh(Fq)
        tq = flat(q)
        de = doc_eff(q)
        te = token_eff(q)
        big = base_doc > 1e-9  # выученные документы дают эффект ноль до округления: их отношения не считаю
        # допуск «относительный 1e-7 плюс абсолютный 1e-12 ната»: KL считается с абсолютной ошибкой округления,
        # и у малых эффектов чисто относительный допуск ловил бы округление, а не зависимость от калибровки
        table[name] = {
            "function_max_abs_logit_diff": float(np.max(np.abs(logits(q, Xev, S) - L0))),
            "token_effects_max_rel_diff": float(np.max(np.abs(te - base_tok) / (base_tok + 1e-300))),
            "token_effects_max_diff_over_tolerance": float(np.max(np.abs(te - base_tok) / (1e-7 * base_tok + 1e-12))),
            "document_effects_max_diff_over_tolerance": float(np.max(np.abs(de - base_doc) / (1e-7 * np.abs(base_doc) + 1e-12))),
            "document_effects_share_changed_by_1e-3": (float(np.mean(np.abs(de[big] / base_doc[big] - 1) > 1e-3)) if big.any() else None),
            "documents_compared": int(big.sum()), "documents_below_floor_1e-9": int((~big).sum()),
            "document_effects_median_ratio": (float(np.median(de[big] / base_doc[big])) if big.any() else None),
            "document_effects_max_rel_diff": (float(np.max(np.abs(de[big] - base_doc[big]) / base_doc[big])) if big.any() else None),
            "fisher_trace_ratio": float(np.trace(Fq) / np.trace(F)),
            "fisher_spectrum_max_rel_diff_top50": float(np.max(np.abs(evq[-50:] - ev[-50:]) / ev[-50:])),
            "abs_step_sorted_diag_max_rel_diff": float(np.max(np.abs(np.sort(np.diag(Fq)) - np.sort(Fd)) / np.sort(Fd).max())),
            "rel_step_sorted_w2F_max_rel_diff": float(np.max(np.abs(np.sort(tq ** 2 * np.diag(Fq)) - np.sort(w2F)) / np.sort(w2F).max())),
        }
    res["P6"] = {"gauges": table, "tolerance": 1e-7, "absolute_tolerance_nats": 1e-12, "document_step_eta": eta, "token_substitutions": len(subs), "documents": int(len(docs))}
    tol = 1e-7
    chk("П6а: все три преобразования функцию не меняют (1e-9)", "тождество",
        all(v["function_max_abs_logit_diff"] < 1e-9 for v in table.values()),
        "если преобразование — не симметрия, остальные клетки таблицы бессмысленны")
    chk("П6б: эффект замены токена не зависит от калибровки (перестановка, вращение, масштаб; расхождение не больше "
        "1e-7 от эффекта плюс 1e-12 ната)", "тождество",
        all(v["token_effects_max_diff_over_tolerance"] <= 1.0 for v in table.values()), "если замена токена зависит от записи весов, эффекты разойдутся")
    enough = 2 * table["perm"]["documents_compared"] >= len(docs)
    chk("П6в: эффект шага градиента по документу не зависит от перестановки и вращения (расхождение не больше 1e-7 от "
        "эффекта плюс 1e-12 ната; документов с эффектом больше 1e-9 ната не меньше половины)", "тождество",
        enough and table["perm"]["document_effects_max_diff_over_tolerance"] <= 1.0
        and table["rot"]["document_effects_max_diff_over_tolerance"] <= 1.0,
        "если градиентный шаг не ковариантен к ортогональной смене базиса, эффекты разойдутся")
    chk("П6в′: тот же шаг градиента зависит от масштаба нейронов (эффект изменился больше чем на 1e-3 не меньше чем "
        "у половины документов с эффектом больше 1e-9 ната)", "мутант",
        enough and table["scale"]["document_effects_share_changed_by_1e-3"] >= 0.5,
        "если градиентный шаг ковариантен и к масштабу, клетка совпадёт")
    chk("П6г: спектр матрицы Фишера (мера изотропного шума, «сид») сохраняется при перестановке и вращении (1e-7)", "тождество",
        table["perm"]["fisher_spectrum_max_rel_diff_top50"] < tol and table["rot"]["fisher_spectrum_max_rel_diff_top50"] < tol,
        "если изотропный шум не ковариантен к ортогональной смене базиса, спектр изменится")
    chk("П6г′: тот же спектр меняется при масштабе нейронов (больше 1e-3)", "мутант",
        table["scale"]["fisher_spectrum_max_rel_diff_top50"] > 1e-3, "если изотропный шум ковариантен к масштабу, спектр не изменится")
    chk("П6д: набор эффектов абсолютного шага одного веса (диагональ F) сохраняется при перестановке (1e-7)", "тождество",
        table["perm"]["abs_step_sorted_diag_max_rel_diff"] < tol, "если перестановка нейронов меняет набор, счёт диагонали неверен")
    chk("П6д′: тот же набор меняется и при вращении, и при масштабе (больше 1e-3)", "мутант",
        table["rot"]["abs_step_sorted_diag_max_rel_diff"] > 1e-3 and table["scale"]["abs_step_sorted_diag_max_rel_diff"] > 1e-3,
        "если «один вес» не привязан к базису и масштабу носителя, наборы совпадут")
    chk("П6е: набор эффектов относительного шага одного веса (w²F_kk) сохраняется при перестановке и масштабе (1e-7)", "тождество",
        table["perm"]["rel_step_sorted_w2F_max_rel_diff"] < tol and table["scale"]["rel_step_sorted_w2F_max_rel_diff"] < tol,
        "если относительный шаг не ковариантен к масштабу, наборы разойдутся")
    chk("П6е′: тот же набор меняется при вращении (больше 1e-3)", "мутант", table["rot"]["rel_step_sorted_w2F_max_rel_diff"] > 1e-3,
        "если относительный шаг одного веса не привязан к осям, набор не изменится")

    # ---------- П7. Все уровни на одной оси (наты)
    levels = {}
    bits = []
    for k in NAMES:
        arr = p[k]
        it = np.nditer(arr, flags=["multi_index"])
        for w in it:
            for b in range(32):
                qq = {kk: vv for kk, vv in p.items()}
                a2 = arr.copy()
                a2[it.multi_index] = flip_bit(float(w), b)
                qq[k] = a2
                bits.append(effect(L0, qq, Xev, S))
    bits = np.array(bits).reshape(-1, 32)
    levels["бит (все 32 бита всех весов)"] = quant(bits.ravel())
    levels["бит: знак"] = quant(bits[:, 31])
    levels["бит: порядок (8 бит)"] = quant(bits[:, 23:31].ravel())
    levels["бит: мантисса (23 бита)"] = quant(bits[:, :23].ravel())
    s_abs = 0.01

    def single(delta_of):
        out = np.zeros(P)
        for kk in range(P):
            d = np.zeros(P)
            d[kk] = delta_of(kk)
            out[kk] = effect(L0, unflat(theta + d, S), Xev, S)
        return out

    e_abs = single(lambda kk: s_abs)
    e_rel = single(lambda kk: 0.01 * theta[kk])
    e_zero = single(lambda kk: -theta[kk])
    keep = Fd > 1e-8 * np.median(Fd)
    c_nat = math.sqrt(2e-4)  # целевой эффект 1e-4 ната
    e_nat = single(lambda kk: (c_nat / math.sqrt(Fd[kk])) if keep[kk] else 0.0)[keep]
    levels["вес: абсолютный шаг 0,01"] = quant(e_abs)
    levels["вес: относительный шаг 1 %"] = quant(e_rel)
    levels["вес: обнуление"] = quant(e_zero)
    levels["вес: шаг в единицах 1/√F (цель 1e-4 ната)"] = quant(e_nat)
    e_seed, e_seed_blk, sym_frac, e_small, e_small_blk = [], [], [], [], []
    s_small = 1e-4  # длина шума для проверки формулы: заведомо в области второго порядка
    for _ in range(S["n_seeds"]):
        d = rng.normal(size=P)
        d *= s_abs / np.linalg.norm(d)  # та же евклидова длина, что у абсолютного шага одного веса
        e_seed.append(effect(L0, unflat(theta + d, S), Xev, S))
        e_small.append(effect(L0, unflat(theta + d * (s_small / s_abs), S), Xev, S))
        sym_frac.append(float(np.sum((B @ d) ** 2) / (d @ d)))
        d2 = np.zeros(P)  # мутант: шум той же длины только в блоке U
        d2[off["U"][0]:off["U"][1]] = rng.normal(size=off["U"][1] - off["U"][0])
        d2 *= s_abs / np.linalg.norm(d2)
        e_seed_blk.append(effect(L0, unflat(theta + d2, S), Xev, S))
        e_small_blk.append(effect(L0, unflat(theta + d2 * (s_small / s_abs), S), Xev, S))
    e_seed, e_seed_blk, e_small, e_small_blk = np.array(e_seed), np.array(e_seed_blk), np.array(e_small), np.array(e_small_blk)
    levels["сид: плотный шум длины 0,01"] = quant(e_seed)
    e_r1 = []
    for _ in range(S["n_rank1"]):
        u, v = rng.normal(size=D), rng.normal(size=H)
        Mx = np.outer(u, v)
        Mx *= s_abs / np.linalg.norm(Mx)
        q = {kk: vv for kk, vv in p.items()}
        q["Wout"] = p["Wout"] + Mx
        e_r1.append(effect(L0, q, Xev, S))
    levels["направление: случайная правка ранга один длины 0,01 (Wout)"] = quant(e_r1)
    tok = []
    for n in range(S["n_eval"]):
        for pos in range(T):
            t2 = int((Xev[n, pos] + 1 + (n * 7 + pos * 3) % (V - 1)) % V)
            x2 = Xev[n:n + 1].copy()
            x2[0, pos] = t2
            tok.append(float(kl_rows(L0[n:n + 1], logits(p, x2, S))[0]))
    levels["токен: замена в одной позиции (эффект на этом входе)"] = quant(tok)
    pref = []
    for t2 in range(1, V):  # «препромпт»: первая позиция общая для всех входов
        xa, xb = Xev.copy(), Xev.copy()
        xa[:, 0] = 0
        xb[:, 0] = t2
        pref.append(float(np.mean(kl_rows(logits(p, xa, S), logits(p, xb, S)))))
    levels["токен препромпта: общая первая позиция (средний эффект по входам)"] = quant(pref)
    levels["документ из обучения: один шаг градиента, η = 0,05"] = quant(base_doc)
    levels["документ с новой меткой: один шаг градиента, η = 0,05"] = quant(doc_eff(p, shift=1))

    def doc_dir_eff(shift):
        out, small = [], 0
        for d in docs:
            gq = ce_grad(p, Xtr[d:d + 1], (Ytr[d:d + 1] + shift) % C, S)
            nq = float(np.linalg.norm(gq))
            if nq < 1e-12:
                small += 1
                continue
            out.append(effect(L0, unflat(theta - s_abs * gq / nq, S), Xev, S))
        return np.array(out), small

    e_dd0, small0 = doc_dir_eff(0)
    e_dd1, small1 = doc_dir_eff(1)
    levels["документ из обучения: шаг длины 0,01 вдоль градиента"] = quant(e_dd0)
    levels["документ с новой меткой: шаг длины 0,01 вдоль градиента"] = quant(e_dd1)
    pred_seed = float(s_abs ** 2 * np.trace(F) / (2 * P))
    se_seed = float(e_seed.std(ddof=1) / math.sqrt(len(e_seed)))
    z_seed = float((e_seed.mean() - pred_seed) / se_seed)
    se_blk = float(e_seed_blk.std(ddof=1) / math.sqrt(len(e_seed_blk)))
    z_blk = float((e_seed_blk.mean() - pred_seed) / se_blk)
    pred_small = float(s_small ** 2 * np.trace(F) / (2 * P))
    z_small = float((e_small.mean() - pred_small) / (e_small.std(ddof=1) / math.sqrt(len(e_small))))
    z_small_blk = float((e_small_blk.mean() - pred_small) / (e_small_blk.std(ddof=1) / math.sqrt(len(e_small_blk))))

    def sp(name):
        return levels[name]["log10_p99_over_p01"]

    res["P7"] = {"levels_nats": levels, "natural_step_weights_kept": int(keep.sum()), "natural_step_weights_dropped": int((~keep).sum()),
                 "abs_step": s_abs, "seed_mean": float(e_seed.mean()), "seed_mean_predicted_s2_trF_over_2P": pred_seed,
                 "seed_mean_over_prediction": float(e_seed.mean() / pred_seed), "seed_mean_z": z_seed,
                 "weight_abs_mean": float(e_abs.mean()), "seed_mean_over_weight_abs_mean": float(e_seed.mean() / e_abs.mean()),
                 "mutant_block_noise_mean_over_prediction": float(e_seed_blk.mean() / pred_seed), "mutant_block_noise_z": z_blk,
                 "small_noise_length": s_small, "small_noise_mean_over_prediction": float(e_small.mean() / pred_small), "small_noise_z": z_small,
                 "small_noise_relative_sd": float(e_small.std(ddof=1) / e_small.mean()),
                 "mutant_small_block_noise_mean_over_prediction": float(e_small_blk.mean() / pred_small), "mutant_small_block_noise_z": z_small_blk,
                 "document_direction_median_over_seed_median": {"trained": float(np.median(e_dd0) / np.median(e_seed)) if len(e_dd0) else None,
                                                                "new_label": float(np.median(e_dd1) / np.median(e_seed)) if len(e_dd1) else None},
                 "document_direction_skipped_zero_gradient": {"trained": small0, "new_label": small1},
                 "spread_log10_p99_over_p01": {"abs": sp("вес: абсолютный шаг 0,01"), "relative": sp("вес: относительный шаг 1 %"),
                                               "natural": sp("вес: шаг в единицах 1/√F (цель 1e-4 ната)"),
                                               "seed": sp("сид: плотный шум длины 0,01")}}
    s7 = res["P7"]["spread_log10_p99_over_p01"]
    chk("П7а: в единицах 1/√F_kk разброс эффекта одиночного веса (99-й процентиль к 1-му) меньше 3 раз, "
        "а у равного абсолютного шага больше 100 раз", "ожидание",
        s7["natural"] is not None and s7["abs"] is not None and s7["natural"] < math.log10(3) and s7["abs"] > 2,
        "если тяжёлый хвост — не разброс диагонали F, нормировка его не уберёт")
    chk("П7б: у плотного шума (сид) разброс эффекта меньше, чем у одиночных весов при шаге той же длины", "ожидание",
        s7["seed"] is not None and s7["abs"] is not None and s7["seed"] < s7["abs"],
        "если эффект сида не усредняется по весам, разброс будет тем же")
    chk("П7в: средний эффект плотного шума длины s = 1e-4 равен s²·tr F/(2P) — среднему эффекту абсолютного шага "
        "одного веса той же длины (расхождение меньше 4 стандартных ошибок и меньше 25 %)", "формула",
        abs(z_small) < 4 and abs(e_small.mean() / pred_small - 1) < 0.25,
        "если шум не изотропен или матрица Фишера посчитана неверно, среднее уйдёт от формулы")
    chk("П7м: шум той же длины в одном блоке (U) этой формуле не подчиняется (больше 4 стандартных ошибок)", "мутант",
        abs(z_small_blk) > 4, "если П7в проходит на неизотропном шуме, она не проверяет формулу")

    # ---------- П8. Естественный квант и оценщик: шаг c/√F_kk даёт оценщику правдоподобия z = c/2 на одно задание
    lp0 = logsoftmax(L0)
    pr0_ = np.exp(lp0)

    def z_task(kk, dlt):
        """Среднее и ст. отклонение логарифма отношения правдоподобий на одно задание (точно, по распределению выхода)."""
        d = np.zeros(P)
        d[kk] = dlt
        lp1 = logsoftmax(logits(unflat(theta + d, S), Xev, S))
        llr = lp0 - lp1
        m = float((pr0_ * llr).sum(1).mean())
        v = float((pr0_ * llr ** 2).sum(1).mean()) - m * m
        return (m / math.sqrt(v) if v > 0 else float("nan")), m, llr

    kept = np.nonzero(keep)[0]
    perm8 = rng.permutation(len(kept))
    jmax = np.abs(jacobian(p, Xev, S)).max((0, 1))  # наибольшая чувствительность логита к весу по входам и классам
    loc, loc_m, skipped8 = [], [], 0
    for i8, kk in enumerate(kept):
        dlt = 1e-3 / max(jmax[kk], 1e-300)  # логиты меняются не больше чем на 1e-3: шаг заведомо локальный
        if 0.5 * dlt ** 2 * Fd[kk] < 1e-14:  # прогноз KL ниже порога округления
            skipped8 += 1
            continue
        z1 = z_task(int(kk), dlt)[0]
        loc.append(z1 / (0.5 * dlt * math.sqrt(Fd[kk])))
        loc_m.append(z1 / (0.5 * dlt * math.sqrt(Fd[kept[perm8[i8]]])))
    loc, loc_m = np.array(loc), np.array(loc_m)
    by_c = {}
    for c8 in (1e-3, 0.1, 0.3):
        r8 = np.array([z_task(int(kk), c8 / math.sqrt(Fd[kk]))[0] / (c8 / 2) for kk in kept])
        by_c[str(c8)] = {"ratio_z_over_half_c": quant(r8), "share_within_5pct": float(np.mean(np.abs(r8 - 1) < 0.05)),
                         "min": float(np.nanmin(r8)), "max": float(np.nanmax(r8))}
    r8m = np.array([z_task(int(kk), 1e-3 / math.sqrt(Fd[kept[perm8[i]]]))[0] / (1e-3 / 2) for i, kk in enumerate(kept)])
    ktop = int(np.argmax(Fd))
    d_top = 0.1 / math.sqrt(Fd[ktop])
    z1_top, _, llr_top = z_task(ktop, d_top)
    n8 = 400
    tot = np.zeros(S["mc"])
    for r in range(S["mc"]):
        ix = rng.integers(0, S["n_eval"], n8)
        u = rng.random(n8)
        y = (np.cumsum(pr0_[ix], axis=1) < u[:, None]).sum(1).clip(0, C - 1)
        tot[r] = float(llr_top[ix, y].sum())
    z_mc = float(tot.mean() / tot.std(ddof=1))
    lev = {}
    for n_ in (100, 10 ** 4, 10 ** 6):  # сколько шагов «в одну стандартную ошибку оценщика» укладывается в сам вес
        Lk = np.abs(theta[kept]) * np.sqrt(n_ * Fd[kept]) / 2.0
        lev[str(n_)] = {"levels_per_weight": quant(Lk), "share_of_weights_below_one_level": float(np.mean(Lk < 1.0)),
                        "log2_levels_median_bits": float(np.log2(max(np.median(Lk), 1e-300)))}
    res["P8"] = {"weights": int(len(kept)), "by_c": by_c,
                 "local_step": {"weights_compared": int(len(loc)), "weights_skipped_below_rounding": skipped8,
                                "ratio_z_over_half_delta_sqrtF": quant(loc), "share_within_2pct": float(np.mean(np.abs(loc - 1) < 0.02)) if len(loc) else None,
                                "min": float(loc.min()) if len(loc) else None, "max": float(loc.max()) if len(loc) else None,
                                "mutant_shuffled_F_share_within_2pct": float(np.mean(np.abs(loc_m - 1) < 0.02)) if len(loc_m) else None},
                 "mutant_shuffled_F_share_within_5pct": float(np.mean(np.abs(r8m - 1) < 0.05)),
                 "monte_carlo": {"param": ktop, "c": 0.1, "n_tasks": n8, "mc": S["mc"], "z_exact_sqrt_n_times_z1": float(math.sqrt(n8) * z1_top),
                                 "z_monte_carlo": z_mc, "z_formula_half_c_sqrt_n": 0.05 * math.sqrt(n8)},
                 "resolved_levels_by_n_tasks": lev}
    chk("П8а: малый шаг δ веса k (логиты меняются не больше чем на 1e-3) даёт оценщику правдоподобия "
        "z = ½·δ·√F_kk стандартных отклонений на одно задание, то есть z = ½·δ·√(n·F_kk) на n заданий "
        "(сравнено не меньше половины весов — остальные ниже порога округления, их число печатается; "
        "у 99 % сравнённых и более отношение в пределах ±2 %)", "формула",
        2 * len(loc) >= len(kept) and res["P8"]["local_step"]["share_within_2pct"] >= 0.99,
        "если шаг в одну стандартную ошибку оценщика — не 2/√(n·F_kk), отношение уйдёт от единицы (ошибка вдвое видна)")
    chk("П8м: то же с F_kk чужого веса (перестановка) формуле не подчиняется (в ±2 % меньше половины весов)", "мутант",
        len(loc_m) > 0 and res["P8"]["local_step"]["mutant_shuffled_F_share_within_2pct"] < 0.5,
        "если П8а проходит с чужой F_kk, она не проверяет, что шаг задан своей чувствительностью")
    chk("П8б: второй способ — прямое моделирование оценщика из 400 заданий даёт то же z, что точный счёт (±15 %)", "формула",
        abs(z_mc / (math.sqrt(n8) * z1_top) - 1) < 0.15, "если точный счёт среднего и разброса неверен, моделирование разойдётся с ним")

    # ---------- П9. Документ = сумма правок ранга один; сид — полного ранга
    mats = ("E", "Win", "Wout", "U")
    d0 = int(docs[0])
    g1 = unflat(ce_grad(p, Xtr[d0:d0 + 1], Ytr[d0:d0 + 1], S), S)
    kb = 3
    gk = unflat(ce_grad(p, Xtr[docs[:kb]], Ytr[docs[:kb]], S), S)
    gs = unflat(rng.normal(size=P), S)

    def rk(g_):
        return {k: int(np.linalg.matrix_rank(g_[k])) for k in mats}

    absent = [t for t in range(V) if t not in Xtr[d0]]
    t_trig = 0
    clean = np.array([n for n in range(S["n_train"]) if t_trig not in Xtr[n]])
    gclean = unflat(ce_grad(p, Xtr[clean], Ytr[clean], S), S)
    res["P9"] = {"rank_one_document": rk(g1), "rank_batch_of_3": rk(gk), "rank_seed": rk(gs),
                 "min_dims": {k: int(min(shapes(S)[k])) for k in mats},
                 "one_document_gradient_rows_of_absent_tokens_max_abs": float(np.max(np.abs(g1["E"][absent]))),
                 "documents_without_token_0": int(len(clean)),
                 "gradient_of_those_documents_on_row_of_token_0_max_abs": float(np.max(np.abs(gclean["E"][t_trig]))),
                 "gradient_of_those_documents_on_other_rows_max_abs": float(np.max(np.abs(np.delete(gclean["E"], t_trig, axis=0))))}
    chk("П9а: градиент одного документа — правка ранга один в каждой матрице", "тождество",
        all(v == 1 for v in res["P9"]["rank_one_document"].values()), "если шаг по документу — не сумма «ключ → значение», ранг будет больше")
    chk("П9м: у пакета из трёх документов ранг три, у плотного шума (сид) — полный", "мутант",
        all(v == min(kb, res["P9"]["min_dims"][k]) for k, v in res["P9"]["rank_batch_of_3"].items())
        and all(v == res["P9"]["min_dims"][k] for k, v in res["P9"]["rank_seed"].items()),
        "если счёт ранга всегда даёт единицу, П9а ничего не проверяет")
    chk("П9б: градиент любых документов без данного токена по строке вложений этого токена равен нулю точно, "
        "а по остальным строкам не равен", "тождество",
        res["P9"]["gradient_of_those_documents_on_row_of_token_0_max_abs"] == 0.0
        and res["P9"]["one_document_gradient_rows_of_absent_tokens_max_abs"] == 0.0
        and res["P9"]["gradient_of_those_documents_on_other_rows_max_abs"] > 1e-9,
        "если чистые документы трогают строку отсутствующего токена, «пустого адреса» нет")

    # ---------- П10. Градиент не тратится на калибровку; шум и одиночный вес — тратятся
    def grad_shares(shift):
        sh, resid = [], []
        for d in docs[:40]:
            y = (Ytr[d:d + 1] + shift) % C
            gd = ce_grad(p, Xtr[d:d + 1], y, S)
            prd = np.exp(logsoftmax(logits(p, Xtr[d:d + 1], S)))[0]
            prd[y[0]] -= 1.0
            sh.append(float(np.sum((B @ gd) ** 2) / max(gd @ gd, 1e-300)))
            resid.append(float(abs(prd.sum()) / max(np.linalg.norm(prd), 1e-300)))  # остаток нормировки softmax
        return np.array(sh), np.array(resid)

    sh_new, res_new = grad_shares(1)
    sh_old, res_old = grad_shares(0)
    nu = (B ** 2).sum(0)  # доля квадрата длины шага одного веса, лежащая вдоль симметрий
    res["P10"] = {"documents": int(len(sh_new)),
                  "new_label_gradient_share_along_symmetries_max": float(sh_new.max()),
                  "trained_gradient_share_along_symmetries_max": float(sh_old.max()),
                  "trained_sqrt_share_max": float(np.sqrt(sh_old).max()), "trained_normalization_residual_max": float(res_old.max()),
                  "trained_sqrt_share_over_bound_max": float(np.max(np.sqrt(sh_old) / (10 * res_old + 1e-9))),
                  "seed_share_along_symmetries_mean": float(np.mean(sym_frac)), "symmetry_rank_over_params": float(sym_rank / P),
                  "single_weight_share_along_symmetries": {k: quant(nu[off[k][0]:off[k][1]]) for k in NAMES},
                  "single_weight_share_mean": float(nu.mean())}
    chk("П10а: градиент документа (новая метка, градиент не мал) ортогонален всем направлениям симметрии "
        "(доля квадрата длины меньше 1e-18)", "тождество", sh_new.max() < 1e-18,
        "если функция потерь меняется вдоль «симметрии», градиент будет иметь составляющую вдоль неё")
    chk("П10а′: у выученных документов (градиент близок к нулю) корень из той же доли не больше десяти остатков "
        "нормировки softmax плюс 1e-9", "формула", res["P10"]["trained_sqrt_share_over_bound_max"] <= 1.0,
        "если составляющая вдоль симметрий — не округление суммы (p − y), она превысит остаток нормировки")
    chk("П10б: у плотного шума доля квадрата длины вдоль симметрий в среднем равна (число направлений симметрии)/P (±10 %)",
        "формула", abs(np.mean(sym_frac) / (sym_rank / P) - 1) < 0.1, "если шум не изотропен или базис симметрий не ортонормирован, доля уйдёт")
    chk("П10м: у шума эта доля не нулевая (больше 1e-3)", "мутант", np.mean(sym_frac) > 1e-3,
        "если П10а проходит на любом векторе, она ничего не проверяет")

    res["checks"] = checks
    return res


def main():
    argv = sys.argv[1:]
    stub = "--stub" in argv
    nets = 2 if stub else 3
    if "--nets" in argv:
        i = argv.index("--nets")
        nets = int(argv[i + 1])
        argv = argv[:i] + argv[i + 2:]
    args = [a for a in argv if not a.startswith("--")]
    if not args:
        print(__doc__)
        return 1
    t0 = time.time()
    S = sizes(stub)
    out = {"script": "docs/2026-12-07_quanta_unity_checks.py", "stub": stub, "sizes": S, "nets_count": nets,
           "numpy": np.__version__, "python": sys.version.split()[0], "nets": []}
    for idx in range(nets):
        out["nets"].append(run_net(S, idx, stub))
    names = [c["name"] for c in out["nets"][0]["checks"]]
    summary = []
    for i, name in enumerate(names):
        oks = [bool(n["checks"][i]["ok"]) for n in out["nets"]]
        c0 = out["nets"][0]["checks"][i]
        summary.append({"name": name, "kind": c0["kind"], "ok_by_net": oks, "ok_all": all(oks), "can_fail_by": c0["can_fail_by"]})
    out["summary"] = summary
    out["failed_binding"] = [s["name"] for s in summary if s["kind"] != "ожидание" and not s["ok_all"]]
    out["expectations_not_met"] = [s["name"] for s in summary if s["kind"] == "ожидание" and not s["ok_all"]]
    out["counts"] = {k: {"all": sum(1 for s in summary if s["kind"] == k),
                         "passed_on_every_net": sum(1 for s in summary if s["kind"] == k and s["ok_all"])} for k in KINDS}
    out["seconds"] = round(time.time() - t0, 1)
    with open(args[0], "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    for s in summary:
        mark = "да " if s["ok_all"] else ("НЕТ" if s["kind"] != "ожидание" else "нет")
        print("%s [%s] %s  %s" % (mark, s["kind"], s["name"], "".join("+" if o else "-" for o in s["ok_by_net"])))
    print("сетей: %d; обязательных не прошло: %d; ожиданий не сбылось: %d; %.1f с"
          % (nets, len(out["failed_binding"]), len(out["expectations_not_met"]), out["seconds"]))
    return 0 if not out["failed_binding"] else 1


if __name__ == "__main__":
    sys.exit(main())
