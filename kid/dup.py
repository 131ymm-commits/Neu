"""Удвоение мозга малыша ×2 — как удвоение генов (слова автора 14.12.2026: «У жизни было несколько этапов с удвоением генов. Х2.
Попробуй тот же трюк с малышом. Меняй его учи его учисьна нём. Учись с ним.»). Устройство и ожидания — docs/2026-12-14_kid_dup.md.

Каждый скрытый нейрон GRU копируется: состояние h → [h, h], копия нейрона j — нейрон j + H.
- Входы нейрона (столбцы Wz, Wr, Wn, Uz, Ur, Un; смещения bz, br, bn) копируются как есть.
- Выходы нейрона (строки Uz, Ur, Un — в рекуррентные входы; строки Wo — в ответ) делятся между копиями: α·w и w − α·w.
  Состояния копий равны, сумма долей равна прежнему весу — функция сети сохраняется (с точностью до округления float32).
- split="half": α = ½ — копии одинаковы и при обучении остаются одинаковыми (контроль симметрии).
- split="rand": α ~ U(0, 1) поэлементно — градиенты входов копий различаются по направлению с первого шага.
  (Я предполагал, что при одном α на нейрон копии при Adam не разойдутся: градиенты входов пропорциональны, шаг Adam от масштаба
  не зависит. Заглушка опровергла: со второго шага выходы копий получают одинаковые прибавки и пропорциональность пропадает;
  300 шагов — расхождение 0,094 против 0,086 поэлементно; kid/test_dup.py, 6в; journal/ERRORS.md.)
  При α = ½ копии расходятся только от округления: 2,6·10⁻⁸ за 6000 шагов (заглушка).
Моменты Adam (m, v) и важность EWC (fisher) копируются по той же карте без деления; якорь EWC делится тем же α, что веса,
поэтому штраф EWC сразу после удвоения тот же (якорь равен весам: удвоение идёт после ночной консолидации). Счётчик шагов t не меняется."""
import numpy as np
import kid2

IN_K = ("Wz", "Wr", "Wn")   # вход → нейрон: столбцы копируются
B_K = ("bz", "br", "bn")    # смещения нейронов: копируются
U_K = ("Uz", "Ur", "Un")    # нейрон → нейрон: столбцы (приёмник) копируются, строки (источник) делятся


def _map(p, A):
    """Карта удвоения для словаря весов той же формы, что GRU.p. A — доли α для строк U_K и Wo (делятся); A=None — копия без деления."""
    q = {}
    for k in IN_K: q[k] = np.concatenate([p[k], p[k]], 1)
    for k in B_K: q[k] = np.concatenate([p[k], p[k]])
    for k in U_K + ("Wo",):
        w = np.concatenate([p[k], p[k]], 1) if k in U_K else p[k]  # приёмники-копии; у Wo приёмник — ответ, он не удваивается
        if A is None: q[k] = np.concatenate([w, w], 0)
        else: w1 = (A[k] * w).astype(np.float32); q[k] = np.concatenate([w1, w - w1], 0)
    q["bo"] = p["bo"].copy()
    return {k: q[k].astype(np.float32) for k in p}  # порядок ключей прежний (норма градиента суммируется в этом порядке)


def alphas(H, C, rng, split):
    """Доли α: (H, 2H) для каждой из U_K и (H, C) для Wo."""
    assert split in ("half", "rand")
    f = (lambda s: np.full(s, .5, np.float32)) if split == "half" else (lambda s: rng.random(s, dtype=np.float32))
    A = {k: f((H, 2 * H)) for k in U_K}; A["Wo"] = f((H, C))
    return A


def _fresh(p, R, zero=False):
    """Контроль «новые нейроны» (совет литературы, docs/prior_art/2026-12-14_DUP.md): H новых нейронов со случайными входами R
    и нулевыми выходами — к старым нейронам и в ответ. Функция сохраняется (новые нейроны ни на что не влияют). zero=True — нули вместо R
    (для моментов Adam и важности EWC)."""
    H = p["Wo"].shape[0]; q = {}
    for k in IN_K: q[k] = np.concatenate([p[k], np.zeros_like(p[k]) if zero else R[k]], 1)
    for k in B_K: q[k] = np.concatenate([p[k], np.zeros_like(p[k])])
    for k in U_K:  # строки — источники (старые, новые), столбцы — приёмники (старые, новые); новые → старые = 0
        new_cols = np.zeros((2 * H, H), np.float32) if zero else R[k]
        q[k] = np.concatenate([np.concatenate([p[k], np.zeros((H, H), np.float32)], 0), new_cols], 1)
    q["Wo"] = np.concatenate([p["Wo"], np.zeros_like(p["Wo"])], 0); q["bo"] = p["bo"].copy()
    return {k: q[k].astype(np.float32) for k in p}


def double(net, rng, split="rand"):
    """Удваивает net (GRU) на месте: веса, моменты Adam, EWC. Возвращает новое H.
    split="fresh" — не копии, а H новых нейронов (входы как при рождении широкой сети: N(0, IN^−½) и N(0, (2H)^−½), выходы 0; моменты и важность 0)."""
    H, C = net.p["Wo"].shape
    if split == "fresh":
        IN = net.p["Wz"].shape[0]; R = {k: rng.normal(0, IN ** -.5, (IN, H)).astype(np.float32) for k in IN_K}
        R.update({k: rng.normal(0, (2 * H) ** -.5, (2 * H, H)).astype(np.float32) for k in U_K})
        net.p = _fresh(net.p, R); net.m = _fresh(net.m, None, True); net.v = _fresh(net.v, None, True)
        if net.fisher is not None: net.fisher = _fresh(net.fisher, None, True); net.anchor = _fresh(net.anchor, R)
    else:
        A = alphas(H, C, rng, split)
        net.p = _map(net.p, A); net.m = _map(net.m, None); net.v = _map(net.v, None)
        if net.fisher is not None: net.fisher = _map(net.fisher, None); net.anchor = _map(net.anchor, A)
    kid2.H = 2 * H
    return kid2.H


def collapse(p, half):
    """Сжатие на одну копию последнего удвоения: входы копии half (0 — A: нейроны 0..H−1, 1 — B: H..2H−1), выходы обеих копий слиты.
    Сразу после удвоения сжатие на любую копию возвращает прежнюю сеть (A·w + (w − A·w) = w)."""
    H = p["Wo"].shape[0] // 2; s = slice(0, H) if half == 0 else slice(H, 2 * H); q = {}
    for k in IN_K: q[k] = p[k][:, s].copy()
    for k in B_K: q[k] = p[k][s].copy()
    for k in U_K: q[k] = p[k][:H, s] + p[k][H:, s]
    q["Wo"] = p["Wo"][:H] + p["Wo"][H:]; q["bo"] = p["bo"].copy()
    return {k: q[k] for k in p}


def old_only(p):
    """Для «fresh»: только старые нейроны (0..H−1) со своими входами и выходами — что несут они без новых."""
    H = p["Wo"].shape[0] // 2; q = {}
    for k in IN_K: q[k] = p[k][:, :H].copy()
    for k in B_K: q[k] = p[k][:H].copy()
    for k in U_K: q[k] = p[k][:H, :H].copy()
    q["Wo"] = p["Wo"][:H].copy(); q["bo"] = p["bo"].copy()
    return {k: q[k] for k in p}


def canc(p):
    """«Плоский канал» (2506.14951, §4: копии с общими входами уходят выходами в ±∞): для пары (j, j+H) выходы o — строка Wo и строки
    Uz, Ur, Un; мера (|o_A| + |o_B|) / |o_A + o_B|. Сразу после удвоения: 1 при α = ½, чуть больше 1 при α поэлементно; канал — много больше 1.
    Среднее по парам и наибольшее."""
    H = p["Wo"].shape[0] // 2
    o = np.concatenate([p["Wo"]] + [p[k] for k in U_K], 1); a, b = o[:H], o[H:]
    r = (np.linalg.norm(a, axis=1) + np.linalg.norm(b, axis=1)) / (np.linalg.norm(a + b, axis=1) + 1e-12)
    return float(r.mean()), float(r.max())


def wdiv(p):
    """Расхождение входов копий: для каждой пары (j, j+H) — |вход A − вход B| / среднее |вход|, входы с рекуррентной частью,
    где источники-копии слиты (как в collapse). Сразу после удвоения — 0 при любом α. Среднее по парам."""
    a, b = collapse(p, 0), collapse(p, 1)
    va = np.concatenate([a[k] for k in IN_K + U_K] + [a[k][None] for k in B_K], 0)
    vb = np.concatenate([b[k] for k in IN_K + U_K] + [b[k][None] for k in B_K], 0)
    na, nb = np.linalg.norm(va, axis=0), np.linalg.norm(vb, axis=0)
    return float(np.mean(np.linalg.norm(va - vb, axis=0) / (.5 * (na + nb) + 1e-12)))
