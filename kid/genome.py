"""Удвоения генома на малыше — большая волна по слову автора 14.12.2026: «Найди что удвоение генома делало с живыми организмами.
Преогромно сэмитируй». Биология — docs/2026-12-14_genome_duplication_biology.md; устройство и ожидания — docs/2026-12-14_kid_genome.md.
Нейрон = ген, удвоение = копия нейрона, обучение = отбор. Механизмы:
- dup_subset — малое (сегментное) удвоение: копии части нейронов. Функция сохраняется: входы копируются, выходы делятся α / 1 − α
  поэлементно, как в kid/dup.py (при idx = все нейроны — те же числа, что dup.double, бит в бит: kid/test_genome.py).
- merge_pairs — фракционирование (потеря копии): выходы копии прибавляются к оригиналу, сама копия и её входы пропадают.
- knock — вырождающие мутации (модель DDC, Force и др. 1999): входные связи нейронов выключаются навсегда.
Пары (оригинал, копия) — список индексов; после удаления нейронов индексы сдвигаются (remap)."""
import numpy as np
import kid2
from dup import IN_K, B_K, U_K


def _smap(p, idx, A):
    """Карта малого удвоения: нейроны idx получают копии с номерами H..H+k−1. A — доли α для выходов (строки idx), None — копия без деления."""
    q = {}
    for k in IN_K: q[k] = np.concatenate([p[k], p[k][:, idx]], 1)
    for k in B_K: q[k] = np.concatenate([p[k], p[k][idx]])
    for k in U_K + ("Wo",):
        w = np.concatenate([p[k], p[k][:, idx]], 1) if k in U_K else p[k]  # приёмники-копии (у Wo приёмник — ответ)
        rows = w[idx]
        if A is None: top, new = w, rows
        else: w1 = (A[k] * rows).astype(np.float32); top = w.copy(); top[idx] = w1; new = rows - w1
        q[k] = np.concatenate([top, new], 0)
    q["bo"] = p["bo"].copy()
    return {k: q[k].astype(np.float32) for k in p}


def dup_subset(net, rng, idx, split="rand"):
    """Копирует нейроны idx (на месте: веса, моменты Adam, EWC). Возвращает новые пары (оригинал, копия)."""
    H, C = net.p["Wo"].shape; idx = np.asarray(idx, int); k = len(idx)
    f = (lambda s: np.full(s, .5, np.float32)) if split == "half" else (lambda s: rng.random(s, dtype=np.float32))
    A = {kk: f((k, H + k)) for kk in U_K}; A["Wo"] = f((k, C))  # порядок розыгрыша — как dup.alphas
    net.p = _smap(net.p, idx, A); net.m = _smap(net.m, idx, None); net.v = _smap(net.v, idx, None)
    if net.fisher is not None: net.fisher = _smap(net.fisher, idx, None); net.anchor = _smap(net.anchor, idx, A)
    kid2.H = H + k
    return [(int(j), H + t) for t, j in enumerate(idx)]


def conn(p):
    """Связность нейрона — норма его выходов (строка Wo и строки Uz, Ur, Un): «ген-узел», баланс доз."""
    return np.linalg.norm(np.concatenate([p["Wo"]] + [p[k] for k in U_K], 1), axis=1)


def _drop(p, dead, add=None):
    """Удаляет нейроны dead; add — пары (a, b): строки выходов b прибавляются к a до удаления (для весов и якоря), None — без сложения."""
    q = {k: v.copy() for k, v in p.items()}
    if add:
        for a, b in add:
            for k in U_K + ("Wo",): q[k][a] += q[k][b]
    keep = np.setdiff1d(np.arange(p["Wo"].shape[0]), dead)
    for k in IN_K: q[k] = q[k][:, keep]
    for k in B_K: q[k] = q[k][keep]
    for k in U_K: q[k] = q[k][keep][:, keep]
    q["Wo"] = q["Wo"][keep]
    return {k: np.ascontiguousarray(q[k]).astype(np.float32) for k in p}


def remap(pairs, dead):
    """Новые номера пар после удаления нейронов dead (пары с удалённым нейроном выбрасываются)."""
    dead = np.sort(np.asarray(dead, int)); ds = set(dead.tolist())
    sh = lambda i: int(i - np.searchsorted(dead, i))
    return [(sh(a), sh(b)) for a, b in pairs if a not in ds and b not in ds]


def merge_pairs(net, pairs, merge):
    """Фракционирование: каждая пара (a, b) из merge сливается в a (выходы b прибавлены к a; входы b пропадают). Возвращает оставшиеся пары."""
    flat = [x for ab in merge for x in ab]; assert len(flat) == len(set(flat)), "пары не пересекаются"
    dead = [b for _, b in merge]
    net.p = _drop(net.p, dead, merge); net.m = _drop(net.m, dead); net.v = _drop(net.v, dead)
    if net.fisher is not None: net.fisher = _drop(net.fisher, dead); net.anchor = _drop(net.anchor, dead, merge)
    kid2.H = net.p["Wo"].shape[0]
    ms = set(map(tuple, merge))
    return remap([ab for ab in pairs if tuple(ab) not in ms], dead)


def collapse_pairs(p, pairs, keep="A"):
    """Сжатие на одну копию каждой пары: keep="A" — остаются входы оригинала, "B" — входы копии; выходы пары слиты.
    Для полного удвоения с парами (j, j+H) совпадает с dup.collapse (проверка — kid/test_genome.py)."""
    q = {k: v.copy() for k, v in p.items()}
    if keep == "B":
        for a, b in pairs:
            for k in IN_K + U_K: q[k][:, a] = q[k][:, b]
            for k in B_K: q[k][a] = q[k][b]
    return _drop(q, [b for _, b in pairs], pairs)


def expr_div(hT, pairs):
    """Расхождение «экспрессии» пары: среднее |h_a − h_b| / среднее (|h_a| + |h_b|)/2 по примерам зонда; массив по парам."""
    a = np.array([x for x, _ in pairs]); b = np.array([y for _, y in pairs])
    return np.abs(hT[:, a] - hT[:, b]).mean(0) / (.5 * (np.abs(hT[:, a]).mean(0) + np.abs(hT[:, b]).mean(0)) + 1e-12)


def canc_pairs(p, pairs):
    """«Плоский канал» по парам: (|o_a| + |o_b|) / |o_a + o_b|, o — выходы; среднее и наибольшее."""
    o = np.concatenate([p["Wo"]] + [p[k] for k in U_K], 1)
    r = np.array([(np.linalg.norm(o[a]) + np.linalg.norm(o[b])) / (np.linalg.norm(o[a] + o[b]) + 1e-12) for a, b in pairs])
    return float(r.mean()), float(r.max())


def masks_new(p):
    return {k: np.ones(p[k].shape, bool) for k in IN_K + U_K}


def knock(p, masks, rng, mu):
    """Вырождающие мутации за день: каждая входная связь нейрона (Wz, Wr, Wn, Uz, Ur, Un) выключается навсегда с вероятностью mu."""
    for k in masks: masks[k] &= rng.random(masks[k].shape) >= mu
    apply(p, masks)


def apply(p, masks):
    for k, m in masks.items(): p[k] *= m


def knocked(masks):
    return float(1 - sum(m.sum() for m in masks.values()) / sum(m.size for m in masks.values()))
