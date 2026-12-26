#!/usr/bin/env python3
"""Расчётные проверки к docs/2026-12-03_quantum_of_change.md («квант изменения», 03.12.2026).

Что это: проверки формул и точные перечисления. Это игрушки и арифметика: они проверяют формулу, а не мир.
Опытом с вердиктом не является, предрегистрации нет; гипотез о статье и о больших моделях не проверяет.

Запуск на раннере GitHub Actions: gha_par/quant_checks.sh → gha_out/quant_checks/checks.json.
В сессии — только заглушка:  python3 docs/2026-12-03_quantum_of_change_checks.py /путь/out.json --stub

Разделы json:
  A  genetic_code   — стандартный генетический код: полный перебор точечных замен, симметрии таблицы;
  B  bit_flips      — во сколько раз меняет вес переворот одного бита (fp32, fp16, bfloat16, int8);
  C  sizes          — размеры носителей в битах, «адрес» точечной замены;
  D  hong           — доли из таблиц Hong et al. 2019 (arXiv 1906.01017);
  E  symmetry       — какие преобразования весов сохраняют функцию сети при разных активациях;
                      действие одной и той же изотропной мутации в разных точках орбиты симметрии;
  F  evaluator      — наименьший эффект, который различает оценщик из n заданий; завышение при выборе лучшего из K;
  G  gauge          — доля направлений точной симметрии среди параметров (оценка порядка).
"""
import itertools
import json
import math
import sys

import numpy as np

SEED = 20261203
STUB = "--stub" in sys.argv
OUT = [a for a in sys.argv[1:] if not a.startswith("--")][0]
checks = {}  # имя проверки -> True/False; задание падает, если хоть одна False


def chk(name, ok):
    checks[name] = bool(ok)


# ---------------------------------------------------------------- A. генетический код
def genetic_code():
    B = "UCAG"
    AA = "FFLLSSSSYY**CC*W" "LLLLPPPPHHQQRRRR" "IIIMTTTTNNKKSSRR" "VVVVAAAADDEEGGGG"  # таблица 1 NCBI, порядок UCAG
    codons = [a + b + c for a in B for b in B for c in B]
    code = dict(zip(codons, AA))
    transitions = {("U", "C"), ("C", "U"), ("A", "G"), ("G", "A")}
    res = {"codons": 64, "sense_codons": sum(1 for c in codons if code[c] != "*"),
           "stop_codons": sorted(c for c in codons if code[c] == "*")}
    kinds = ("synonymous", "missense", "nonsense")
    tot = dict.fromkeys(kinds, 0)
    by_pos = {p: dict.fromkeys(kinds, 0) for p in (1, 2, 3)}
    by_type = {t: dict.fromkeys(kinds, 0) for t in ("transition", "transversion")}
    stop_from = {"stop_to_stop": 0, "stop_to_sense": 0}
    for c in codons:
        for p in range(3):
            for b in B:
                if b == c[p]:
                    continue
                m = c[:p] + b + c[p + 1:]
                if code[c] == "*":
                    stop_from["stop_to_stop" if code[m] == "*" else "stop_to_sense"] += 1
                    continue
                k = "nonsense" if code[m] == "*" else ("synonymous" if code[m] == code[c] else "missense")
                tot[k] += 1
                by_pos[p + 1][k] += 1
                by_type["transition" if (c[p], b) in transitions else "transversion"][k] += 1
    n = sum(tot.values())
    res["point_substitutions_from_sense"] = n
    res["totals"] = tot
    res["fractions"] = {k: tot[k] / n for k in kinds}
    res["by_codon_position"] = by_pos
    res["synonymous_fraction_by_position"] = {p: by_pos[p]["synonymous"] / sum(by_pos[p].values()) for p in by_pos}
    res["by_type"] = by_type
    res["synonymous_fraction_by_type"] = {t: by_type[t]["synonymous"] / sum(by_type[t].values()) for t in by_type}
    res["from_stop_codons"] = stop_from
    chk("A: 61 смысловой кодон", res["sense_codons"] == 61)
    chk("A: 549 замен из смысловых кодонов", n == 549)
    # вырожденность
    counts = {}
    for c in codons:
        counts[code[c]] = counts.get(code[c], 0) + 1
    hist = {}
    for a, k in counts.items():
        if a != "*":
            hist[k] = hist.get(k, 0) + 1
    res["degeneracy_histogram_amino_acids"] = {str(k): hist[k] for k in sorted(hist)}
    H = -sum((k / 64) * math.log2(k / 64) for k in counts.values())
    res["bits_per_codon"] = 6.0
    res["entropy_of_meaning_bits_uniform_codons"] = H
    res["redundancy_bits_per_codon"] = 6.0 - H
    res["redundancy_fraction"] = (6.0 - H) / 6.0
    # «коробки»: первые две буквы; целая коробка — третья буква не меняет смысл
    boxes = [a + b for a in B for b in B]
    whole = {bx for bx in boxes if len({code[bx + c] for c in B}) == 1}
    split = set(boxes) - whole
    res["whole_boxes"] = sorted(whole)
    res["split_boxes"] = sorted(split)
    klein = {"переход (U<->C, A<->G)": dict(zip("UCAG", "CUGA")),
             "комплементарность (U<->A, C<->G)": dict(zip("UCAG", "AGUC")),
             "Румер (U<->G, C<->A)": dict(zip("UCAG", "GACU"))}
    res["klein_group_on_boxes"] = {}
    for name, perm in klein.items():
        img = {perm[bx[0]] + perm[bx[1]] for bx in whole}
        res["klein_group_on_boxes"][name] = {"whole_to_split": img == split, "whole_to_whole": img == whole,
                                             "whole_boxes_sent_to_split": len(img & split)}
    chk("A: преобразование Румера переводит 8 целых коробок в 8 разделённых",
        res["klein_group_on_boxes"]["Румер (U<->G, C<->A)"]["whole_to_split"] and len(whole) == 8)
    swap, keep = [], []
    for image in itertools.permutations(B):
        perm = dict(zip(B, image))
        img = {perm[bx[0]] + perm[bx[1]] for bx in whole}
        label = "".join(f"{x}>{perm[x]} " for x in B).strip()
        if img == split:
            swap.append(label)
        if img == whole:
            keep.append(label)
    res["all_24_base_permutations"] = {"swap_whole_and_split": swap, "preserve_whole": keep}
    # симметрия третьей буквы
    third = {"U<->C": [("U", "C")], "A<->G": [("A", "G")], "U<->A и C<->G": [("U", "A"), ("C", "G")],
             "U<->G и C<->A": [("U", "G"), ("C", "A")]}
    res["third_position_invariance_boxes_of_16"] = {
        name: sum(all(code[bx + x] == code[bx + y] for x, y in pairs) for bx in boxes) for name, pairs in third.items()}
    res["third_position_AG_breaks_in"] = sorted(bx for bx in boxes if code[bx + "A"] != code[bx + "G"])
    return res


# ---------------------------------------------------------------- B. перевороты битов
def bit_flips():
    rng = np.random.default_rng(SEED)
    n = 2000 if STUB else 200000
    w64 = rng.normal(0.0, 0.02, n)
    res = {"note": "веса ~ N(0, 0.02^2), n=%d; иллюстрация устройства носителя, а не точности модели" % n}

    def table(w, uint, nbits, bits=None):
        raw = w.view(uint)
        wmax = float(np.max(np.abs(w.astype(np.float64))))
        rows, allrel, allbig = [], [], []
        for k in (range(nbits) if bits is None else bits):
            f = (raw ^ uint(1 << k)).view(w.dtype).astype(np.float64)
            w0 = w.astype(np.float64)
            with np.errstate(all="ignore"):
                rel = np.abs(f - w0) / np.abs(w0)
            rel[~np.isfinite(f)] = np.inf
            big = (~np.isfinite(f)) | (np.abs(f) > 100 * wmax)
            rows.append({"bit": k, "median_rel_change": float(np.median(rel)) if np.isfinite(np.median(rel)) else "inf",
                         "share_rel_ge_1": float(np.mean(rel >= 1)), "share_rel_lt_1e-3": float(np.mean(rel < 1e-3)),
                         "share_beyond_100x_layer_max": float(np.mean(big)),
                         "share_bit_is_0": float(np.mean((raw >> uint(k)) & uint(1) == 0))})
            allrel.append(rel)
            allbig.append(big)
        allrel = np.concatenate(allrel)
        allbig = np.concatenate(allbig)
        summ = {"flips": int(allrel.size), "share_rel_lt_1e-3": float(np.mean(allrel < 1e-3)),
                "share_rel_1e-3_to_1": float(np.mean((allrel >= 1e-3) & (allrel < 1))),
                "share_rel_ge_1": float(np.mean(allrel >= 1)),
                "share_beyond_100x_layer_max": float(np.mean(allbig))}
        return rows, summ

    w32 = w64.astype(np.float32)
    w16 = w64.astype(np.float16)
    w16 = w16[w16 != 0]
    res["float32_by_bit"], res["float32_summary"] = table(w32, np.uint32, 32)
    res["float16_by_bit"], res["float16_summary"] = table(w16, np.uint16, 16)
    res["bfloat16_by_bit"], res["bfloat16_summary"] = table(w32, np.uint32, 32, bits=range(16, 32))
    # int8, симметричное квантование: шаг = max|w|/127
    scale = float(np.max(np.abs(w64))) / 127.0
    q = np.clip(np.round(w64 / scale), -127, 127).astype(np.int8)
    rows = []
    for k in range(8):
        f = (q.view(np.uint8) ^ np.uint8(1 << k)).view(np.int8).astype(np.int64)
        d = np.abs(f - q.astype(np.int64))
        rows.append({"bit": k, "change_in_steps": int(d[0]), "all_equal": bool(np.all(d == d[0])),
                     "change_as_share_of_layer_max": float(d[0] / 127.0)})
    res["int8_by_bit"] = rows
    res["int8_max_change_as_share_of_layer_max"] = max(r["change_as_share_of_layer_max"] for r in rows)
    s = res["float32_summary"]
    chk("B: fp32 — «громкие» перевороты (за 100 максимумов слоя) дают только биты экспоненты",
        all(r["share_beyond_100x_layer_max"] == 0 for r in res["float32_by_bit"] if r["bit"] < 23 or r["bit"] == 31))
    chk("B: доли в сводке fp32 дают единицу", abs(s["share_rel_lt_1e-3"] + s["share_rel_1e-3_to_1"] + s["share_rel_ge_1"] - 1) < 1e-12)
    return res


# ---------------------------------------------------------------- C. размеры носителей
def sizes():
    L = 3.1e9  # пар оснований, гаплоидный геном человека — по памяти
    res = {"human_genome_bp_haploid": L, "human_genome_bits": 2 * L, "human_genome_megabytes": 2 * L / 8 / 1e6}
    res["point_substitutions_haploid"] = 3 * L
    res["address_bits_point_substitution"] = math.log2(3 * L)
    models = {}
    for name, n in (("7e9 параметров", 7e9), ("8e9 параметров", 8e9)):
        models[name] = {
            "bits_fp16": n * 16, "bits_int8": n * 8, "bits_int4": n * 4, "bits_ternary": n * math.log2(3),
            "address_bits_single_bit_flip_fp16": math.log2(n * 16), "address_bits_single_bit_flip_int4": math.log2(n * 4),
            "address_bits_single_weight": math.log2(n),
            "knowledge_bits_at_2_per_param": 2 * n, "knowledge_bits_at_3.6_per_param": 3.6 * n,
            "ratio_int4_to_genome": n * 4 / (2 * L), "ratio_knowledge2_to_genome": 2 * n / (2 * L)}
    res["models"] = models
    res["bits_per_ternary_weight"] = math.log2(3)
    res["bits_per_nucleotide"] = 2.0
    res["deep_ga_seed_bits"] = 28
    res["kong2012_rate_per_site_per_generation"] = 1.20e-8
    res["new_mutations_per_haploid_genome_per_generation"] = 1.20e-8 * L
    res["new_mutations_per_diploid_genome_per_generation"] = 2 * 1.20e-8 * L
    res["drake1991_per_genome_per_replication"] = 0.0033
    res["drake_per_site_rate_for_genome_of_bp"] = {str(int(g)): 0.0033 / g for g in (5e3, 5e6, 1e8)}
    res["rakin2019_targeted_share_of_bits"] = 13 / 93e6
    res["nearly_neutral_threshold_1_over_2Ne"] = {str(int(ne)): 1 / (2 * ne) for ne in (1e4, 1e6, 1e8)}
    return res


# ---------------------------------------------------------------- D. Hong et al. 2019
def hong():
    rows = {"MNIST-B (ReLU)": (11019, 21840, 10972, True), "MNIST-B-PReLU": (21711, 21843, 21663, True),
            "MNIST-L5": (28902, 61706, 28879, True), "CIFAR10-B": (314768, 776394, 363630, False),
            "CIFAR10-AlexNet": (1185964, 2506570, 1185957, False)}
    res = {}
    for name, (eff, params, vuln, allbits) in rows.items():
        res[name] = {"effective_flips": eff, "params": params, "vulnerable_params": vuln,
                     "all_bits_examined": allbits, "share_of_all_single_bit_flips": eff / (params * 32),
                     "share_of_vulnerable_params": vuln / params, "effective_flips_per_vulnerable_param": eff / vuln}
    return res


# ---------------------------------------------------------------- E. симметрии
_erf = np.vectorize(math.erf, otypes=[float])
SELU_L, SELU_A = 1.0507009873554805, 1.6732632423543772
ACT = {
    "relu": lambda z: np.maximum(z, 0.0),
    "leaky_relu": lambda z: np.where(z > 0, z, 0.01 * z),
    "tanh": np.tanh,
    "sigmoid": lambda z: 1.0 / (1.0 + np.exp(-z)),
    "gelu": lambda z: 0.5 * z * (1.0 + _erf(z / math.sqrt(2.0))),
    "silu": lambda z: z / (1.0 + np.exp(-z)),
    "softplus": lambda z: np.logaddexp(0.0, z),
    "selu": lambda z: SELU_L * np.where(z > 0, z, SELU_A * np.expm1(np.minimum(z, 0.0))),
    "celu": lambda z: np.maximum(z, 0.0) + np.minimum(0.0, np.expm1(np.minimum(z, 0.0))),
}


def init(rng, d=8, h=16):
    return [rng.normal(0, 1 / math.sqrt(d), (h, d)), rng.normal(0, 0.3, h),
            rng.normal(0, 1 / math.sqrt(h), (h, h)), rng.normal(0, 0.3, h),
            rng.normal(0, 1 / math.sqrt(h), (1, h)), rng.normal(0, 0.3, 1)]


def fwd(p, X, act):
    W1, b1, W2, b2, W3, b3 = p
    return act(act(X @ W1.T + b1) @ W2.T + b2) @ W3.T + b3


def symmetry():
    rng = np.random.default_rng(SEED + 1)
    d, h = 8, 16
    X = rng.normal(0, 1, (200 if STUB else 2000, d))
    p0 = init(rng, d, h)
    perm = rng.permutation(h)
    lam = np.exp(rng.uniform(math.log(0.5), math.log(2.0), h))
    sgn = rng.choice([-1.0, 1.0], h)
    sgn[0] = -1.0
    W1, b1, W2, b2, W3, b3 = p0
    transforms = {
        "перестановка нейронов": [W1[perm], b1[perm], W2[:, perm], b2, W3, b3],
        "положительный масштаб": [W1 * lam[:, None], b1 * lam, W2 / lam[None, :], b2, W3, b3],
        "смена знака": [W1 * sgn[:, None], b1 * sgn, W2 * sgn[None, :], b2, W3, b3],
        "смена знака со сдвигом порога": [W1 * sgn[:, None], b1 * sgn, W2 * sgn[None, :],
                                          b2 + W2[:, sgn < 0].sum(axis=1), W3, b3],
    }
    res = {"net": {"inputs": d, "hidden": [h, h], "outputs": 1, "points": int(X.shape[0])}, "max_abs_output_change": {},
           "exact": {}}
    scale = float(np.max(np.abs(fwd(p0, X, ACT["tanh"]))))
    for a, f in ACT.items():
        y0 = fwd(p0, X, f)
        res["max_abs_output_change"][a] = {t: float(np.max(np.abs(fwd(p, X, f) - y0))) for t, p in transforms.items()}
        res["exact"][a] = {t: v < 1e-9 for t, v in res["max_abs_output_change"][a].items()}
    ex = res["exact"]
    chk("E: перестановка точна при любой активации", all(ex[a]["перестановка нейронов"] for a in ACT))
    chk("E: положительный масштаб точен только у relu и leaky_relu",
        [a for a in ACT if ex[a]["положительный масштаб"]] == ["relu", "leaky_relu"])
    chk("E: смена знака точна только у tanh", [a for a in ACT if ex[a]["смена знака"]] == ["tanh"])
    chk("E: смена знака со сдвигом порога точна только у sigmoid",
        [a for a in ACT if ex[a]["смена знака со сдвигом порога"]] == ["sigmoid"])
    # нечётная часть активации: f(z) - f(-z) = k*z (линейна), f(z) + f(-z) = 0 (нечётна), f(z) + f(-z) = 1
    z = np.linspace(-8, 8, 3201)
    ident = {}
    for a, f in ACT.items():
        k = float(f(np.array([1.0]))[0] - f(np.array([-1.0]))[0])
        ident[a] = {"k": k, "f(z)-f(-z)-k*z": float(np.max(np.abs(f(z) - f(-z) - k * z))),
                    "f(z)+f(-z)": float(np.max(np.abs(f(z) + f(-z)))),
                    "f(z)+f(-z)-1": float(np.max(np.abs(f(z) + f(-z) - 1)))}
    res["identities_max_abs_residual"] = ident
    lin = [a for a in ACT if ident[a]["f(z)-f(-z)-k*z"] < 1e-9]
    res["activations_with_linear_odd_part"] = {a: ident[a]["k"] for a in lin}
    chk("E: f(z) - f(-z) = k*z у relu, leaky_relu, gelu, silu, softplus",
        lin == ["relu", "leaky_relu", "gelu", "silu", "softplus"])
    # сеть с обучаемым линейным обходом: y = Wo f(W1 x + b1) + U x + c; смена знака нейронов с поправкой обхода на k
    U = rng.normal(0, 0.3, (1, d))
    c = rng.normal(0, 0.3, 1)
    Wo = rng.normal(0, 0.3, (1, h))
    neg = sgn < 0
    res["sign_flip_with_linear_bypass_max_abs_change"] = {}
    for a, f in ACT.items():
        k = ident[a]["k"]
        y0 = f(X @ W1.T + b1) @ Wo.T + X @ U.T + c
        U2 = U + k * (Wo[:, neg] @ W1[neg])
        c2 = c + k * (Wo[:, neg] @ b1[neg])
        y1 = f(X @ (W1 * sgn[:, None]).T + b1 * sgn) @ Wo.T + X @ U2.T + c2
        res["sign_flip_with_linear_bypass_max_abs_change"][a] = float(np.max(np.abs(y1 - y0)))
    byp = [a for a, v in res["sign_flip_with_linear_bypass_max_abs_change"].items() if v < 1e-9]
    res["sign_flip_exact_with_linear_bypass"] = byp
    chk("E: с линейным обходом смена знака точна у relu, leaky_relu, gelu, silu, softplus",
        byp == ["relu", "leaky_relu", "gelu", "silu", "softplus"])

    # --- одна и та же изотропная мутация в разных точках орбиты масштаба (relu)
    relu = ACT["relu"]
    Xs = X[: (64 if STUB else 256)]
    M = 40 if STUB else 2000
    sig_small, sig_big = 1e-3, 5e-2
    # градиенты выхода по параметрам в точке lam = 1 (ручное обратное распространение)
    Z1 = Xs @ W1.T + b1
    A1 = relu(Z1)
    Z2 = A1 @ W2.T + b2
    A2 = relu(Z2)
    D2 = (Z2 > 0) * W3  # (n, h)
    D1 = (D2 @ W2) * (Z1 > 0)
    G1 = float(np.mean(np.sum(D1 ** 2, 1) * (np.sum(Xs ** 2, 1) + 1.0)))  # по W1 и b1
    G2 = float(np.mean(np.sum(D2 ** 2, 1) * np.sum(A1 ** 2, 1)))  # по W2
    G0 = float(np.mean(np.sum(D2 ** 2, 1) + np.sum(A2 ** 2, 1) + 1.0))  # по b2, W3, b3
    lam_star = (G1 / G2) ** 0.25
    grid = [1 / 16, 1 / 8, 1 / 4, 1 / 2, 1.0, 2.0, 4.0, 8.0, 16.0]
    rngm = np.random.default_rng(SEED + 2)
    shapes = [q.shape for q in p0]
    eps = [[rngm.normal(0, 1, s) for s in shapes] for _ in range(M)]
    orbit = []
    max_equiv = 0.0
    for lm in grid:
        pl = [W1 * lm, b1 * lm, W2 / lm, b2, W3, b3]
        y0 = fwd(pl, Xs, relu)
        chk(f"E: масштаб {lm:g} не меняет функцию relu-сети", float(np.max(np.abs(y0 - fwd(p0, Xs, relu)))) < 1e-9)
        row = {"lambda": lm, "first_order_prediction_per_sigma2": G1 / lm ** 2 + G2 * lm ** 2 + G0}
        for tag, sg in (("small", sig_small), ("big", sig_big)):
            v = 0.0
            for e in eps:
                y = fwd([q + sg * de for q, de in zip(pl, e)], Xs, relu)
                v += float(np.mean((y - y0) ** 2))
                if tag == "small":
                    # та же мутация, перенесённая в точку lam = 1: ковариация перестаёт быть изотропной
                    te = [e[0] / lm, e[1] / lm, e[2] * lm, e[3], e[4], e[5]]
                    yt = fwd([q + sg * de for q, de in zip(p0, te)], Xs, relu)
                    max_equiv = max(max_equiv, float(np.max(np.abs(yt - y))))
            row[f"mc_mean_sq_change_per_sigma2_{tag}"] = v / M / sg ** 2
        row["mc_over_prediction_small"] = row["mc_mean_sq_change_per_sigma2_small"] / row["first_order_prediction_per_sigma2"]
        orbit.append(row)
    vmin = min(r["first_order_prediction_per_sigma2"] for r in orbit)
    res["relu_scale_orbit"] = {
        "sigma_small": sig_small, "sigma_big": sig_big, "mutations": M, "inputs": int(Xs.shape[0]),
        "G1_in": G1, "G2_out": G2, "G0_rest": G0, "lambda_star_formula": lam_star,
        "prediction_at_lambda_star_per_sigma2": 2 * math.sqrt(G1 * G2) + G0, "rows": orbit,
        "ratio_prediction_lambda16_to_lambda1": orbit[-1]["first_order_prediction_per_sigma2"] / orbit[4]["first_order_prediction_per_sigma2"],
        "ratio_mc_big_lambda16_to_lambda1": orbit[-1]["mc_mean_sq_change_per_sigma2_big"] / orbit[4]["mc_mean_sq_change_per_sigma2_big"],
        "min_prediction_on_grid_per_sigma2": vmin,
        "max_abs_diff_isotropic_at_orbit_point_vs_transformed_at_base": max_equiv}
    chk("E: изотропная мутация в точке орбиты = мутация с ковариацией diag(1/lam^2, lam^2, 1) в базовой точке",
        max_equiv < 1e-9)
    chk("E: Монте-Карло при малом sigma сходится с первой поправкой (в пределах 15 %)",
        all(abs(r["mc_over_prediction_small"] - 1) < (0.6 if STUB else 0.15) for r in orbit))
    # tanh: смена знака — ортогональное преобразование, изотропная мутация переходит в изотропную
    th = np.tanh
    pS = [W1 * sgn[:, None], b1 * sgn, W2 * sgn[None, :], b2, W3, b3]
    md = 0.0
    for e in eps[: (10 if STUB else 200)]:
        y = fwd([q + sig_big * de for q, de in zip(pS, e)], Xs, th)
        te = [e[0] * sgn[:, None], e[1] * sgn, e[2] * sgn[None, :], e[3], e[4], e[5]]
        yt = fwd([q + sig_big * de for q, de in zip(p0, te)], Xs, th)
        md = max(md, float(np.max(np.abs(y - yt))))
    res["tanh_sign_flip_same_mutation_max_abs_diff"] = md
    chk("E: tanh — мутация в отражённой точке = отражённая мутация в исходной", md < 1e-9)
    res["scale_of_outputs_tanh"] = scale
    return res


# ---------------------------------------------------------------- F. разрешение оценщика
def evaluator():
    z_a, z_b = 1.959963984540054, 0.8416212335729143  # квантили 0,975 и 0,8 стандартного нормального
    xs = np.linspace(-12.0, 12.0, 20001 if STUB else 400001)
    phi = np.exp(-xs ** 2 / 2) / math.sqrt(2 * math.pi)
    Phi = 0.5 * (1 + _erf(xs / math.sqrt(2)))
    dx = xs[1] - xs[0]

    def emax(K):
        y = xs * K * phi * Phi ** (K - 1)
        return float(np.sum((y[1:] + y[:-1]) / 2) * dx)

    Ks = [2, 8, 30, 256, 1024, 1048576]
    res = {"expected_max_of_K_standard_normals": {str(K): emax(K) for K in Ks}, "p": 0.7, "rows": []}
    chk("F: E[max] для K=2 равно 1/sqrt(pi)", abs(res["expected_max_of_K_standard_normals"]["2"] - 1 / math.sqrt(math.pi)) < 1e-6)
    for n in (100, 500, 1000, 5000, 14042):
        se = math.sqrt(0.7 * 0.3 / n)
        res["rows"].append({"n_items": n, "standard_error": se, "mde_two_models_unpaired_alpha05_power80": (z_a + z_b) * math.sqrt(2) * se,
                            "selection_inflation_best_of_30": se * res["expected_max_of_K_standard_normals"]["30"],
                            "selection_inflation_best_of_256": se * res["expected_max_of_K_standard_normals"]["256"],
                            "bits_upper_bound_per_evaluation": math.log2(n + 1)})
    res["bits_upper_bound_truncation_selection"] = {f"{mu} из {N}": math.log2(math.comb(N, mu)) for N, mu in ((30, 15), (256, 128), (1024, 512))}
    return res


# ---------------------------------------------------------------- G. доля направлений симметрии
def gauge():
    def lg_fact(n):
        return math.lgamma(n + 1) / math.log(2)

    res = {"mlp_policy_example": {}, "transformer_block": {}}
    d, h = 11, 64  # пример: 11 входов, два скрытых слоя по 64, один выход (архитектура статьи не известна)
    params = d * h + h + h * h + h + h + 1
    res["mlp_policy_example"] = {
        "inputs": d, "hidden": [h, h], "params": params, "relu_continuous_orbit_dims": 2 * h,
        "relu_continuous_share": 2 * h / params, "tanh_continuous_orbit_dims": 0,
        "permutations_log2": 2 * lg_fact(h), "tanh_sign_flips_log2": 2 * h,
        "tanh_discrete_group_log2": 2 * lg_fact(h) + 2 * h}
    for name, (dm, H, Lr) in {"d=768, H=12, L=12": (768, 12, 12), "d=4096, H=32, L=32": (4096, 32, 32)}.items():
        dk = dm // H
        attn_gauge = 2 * H * dk * dk  # GL(d_k) на (W_Q, W_K) и GL(d_v) на (W_V, W_O) для каждой головы
        block_params = 12 * dm * dm  # 4 d^2 внимание + 8 d^2 MLP (скрытый слой 4d), без порогов и норм
        res["transformer_block"][name] = {
            "attention_gauge_dims_per_block": attn_gauge, "block_params_approx": block_params,
            "attention_gauge_share": attn_gauge / block_params, "formula_1_over_6H": 1 / (6 * H),
            "mlp_relu_scale_dims_share_if_relu": 4 * dm / block_params,
            "mlp_neuron_permutations_log2_per_block": lg_fact(4 * dm), "head_permutations_log2_per_block": lg_fact(H),
            "residual_rotation_dims_O_d": dm * (dm - 1) // 2,
            "residual_rotation_share_of_all_blocks": dm * (dm - 1) / 2 / (block_params * Lr)}
    return res


def main():
    out = {"script": "docs/2026-12-03_quantum_of_change_checks.py", "seed": SEED, "stub": STUB,
           "numpy": np.__version__, "python": sys.version.split()[0]}
    for key, fn in (("A_genetic_code", genetic_code), ("B_bit_flips", bit_flips), ("C_sizes", sizes), ("D_hong", hong),
                    ("E_symmetry", symmetry), ("F_evaluator", evaluator), ("G_gauge", gauge)):
        out[key] = fn()
        print("раздел готов:", key, flush=True)
    out["checks"] = checks
    bad = [k for k, v in checks.items() if not v]
    out["checks_failed"] = bad
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print("проверок:", len(checks), "| не прошло:", bad)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
