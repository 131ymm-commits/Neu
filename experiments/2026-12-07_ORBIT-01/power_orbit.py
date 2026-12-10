#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ORBIT-01: мощность проверок — той же функцией, что выносит вердикт.

Запуск: python3 power_orbit.py <разбор пилота Б .json> <params.json> <out.json> <out.md> [--stub]
Вердикт каждой искусственной выборки считают analyze_orbit.paired_from_counts и interaction_from_moments —
те же функции, что в разборе теста.
Модель данных: исход «решено» на сиде в условии — срез скрытой нормальной величины; величины разных условий на одном
сиде связаны общей корреляцией r (гауссова копула). Сценарии r: 0 (исходы независимы: пары выгоды не дают) и r пилота
(подобран так, чтобы доля несогласных пар в контрольной паре пилота Б совпала с модельной).
Базовые доли: доли решённых у базовых условий в пилоте Б и 0,5 (наибольший разброс).
Правило числа сидов (записано до счёта): наименьшее n из списка, при котором у парной проверки мощность на
наименьшем интересном эффекте не ниже 0,9 при r = 0 для каждой базовой доли и каждого направления эффекта.
Проверка взаимодействия получает вердикт, только если её мощность на том же эффекте при r = 0 и выбранном n
не ниже 0,8; иначе идёт в описание (в params она помечается descriptive).
У каждой внутренней проверки записано, чем она может провалиться.
Связь r по контрольной паре определяется, только если при независимых исходах и наблюдённых долях в ней ожидается не
меньше 5 несогласных пар. Иначе r пилота не определяется (доли у потолка или у пола), и сценарий «как в пилоте» не
считается. В модели копулы доли берутся в пределах 0,01–0,99. Правка 07.12.2026 после пилота Б: при долях ровно 1,0 проверка М5 звала модель
без ограничения долей и падала (ERRORS № 364). Правило числа сидов считается при r = 0 и от правки не зависит.
"""
import json
import math
import statistics
import sys
import time

import numpy as np

import analyze_orbit as ao

ND = statistics.NormalDist()
SALT = 20261207
N_LIST = (200, 300, 400, 500, 600, 800, 1000)
EFFECTS = (0.0, 0.05, 0.10, 0.15, 0.20, 0.30)
checks = {}
fail_modes = {}


def chk(name, ok, can_fail):
    checks[name] = bool(ok)
    fail_modes[name] = can_fail


def p11_model(pa, pb, r):
    """P(оба решены) в модели копулы: интеграл по общей скрытой величине (трапеции на [-8, 8])."""
    if r <= 0:
        return pa * pb
    ta, tb = ND.inv_cdf(pa), ND.inv_cdf(pb)
    c = np.linspace(-8.0, 8.0, 8001)
    w = np.exp(-0.5 * c * c) / math.sqrt(2 * math.pi)
    s = math.sqrt(1.0 - r)
    fa = np.array([ND.cdf((ta - math.sqrt(r) * x) / s) for x in c])
    fb = np.array([ND.cdf((tb - math.sqrt(r) * x) / s) for x in c])
    y = w * fa * fb
    return float(np.sum((y[1:] + y[:-1]) * 0.5) * (c[1] - c[0]))


def discordance_model(pa, pb, r):
    return pa + pb - 2.0 * p11_model(pa, pb, r)


def clamp_share(p):
    """Доля в пределах 0,01–0,99: у модели копулы срез скрытой величины при доле 0 или 1 не определён."""
    return min(max(p, 0.01), 0.99)


MIN_EXPECTED_DISCORDANT = 5.0


def gate_r(share_a, share_b, disc_obs, n):
    """(r пилота, определяется ли он, ожидаемое число несогласных пар при независимых исходах).
    Не определяется, если это число меньше MIN_EXPECTED_DISCORDANT: тогда ноль несогласных пар ничего не говорит о связи."""
    expected = n * (share_a + share_b - 2.0 * share_a * share_b)   # по наблюдённым долям, без ограничения
    if expected < MIN_EXPECTED_DISCORDANT:
        return 0.0, False, expected
    return fit_r(share_a, share_b, disc_obs), True, expected


def fit_r(pa, pb, disc_obs):
    """r, при котором модельная доля несогласных пар равна наблюдённой; 0, если наблюдённая не меньше независимой."""
    pa, pb = clamp_share(pa), clamp_share(pb)
    if disc_obs >= discordance_model(pa, pb, 0.0):
        return 0.0
    lo, hi = 0.0, 0.999
    if disc_obs <= discordance_model(pa, pb, hi):
        return hi
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        if discordance_model(pa, pb, mid) > disc_obs:
            lo = mid
        else:
            hi = mid
    return round(0.5 * (lo + hi), 4)


def simulate(shares, r, n, reps, key):
    """reps выборок по n сидов; shares — доли решённых по условиям. Возвращает массив исходов (reps, n, k) из 0/1."""
    rng = np.random.default_rng(np.random.SeedSequence([SALT, 4242] + list(key)))
    thr = np.array([ND.inv_cdf(min(max(p, 1e-9), 1 - 1e-9)) for p in shares])
    out = np.empty((reps, n, len(shares)), dtype=np.int8)
    step = max(1, 2_000_000 // (n * len(shares)))
    for a in range(0, reps, step):
        b = min(reps, a + step)
        z = rng.standard_normal((b - a, n, len(shares)))
        if r > 0:
            common = rng.standard_normal((b - a, n, 1))
            z = math.sqrt(r) * common + math.sqrt(1.0 - r) * z
        out[a:b] = (z < thr[None, None, :]).astype(np.int8)
    return out


def paired_power(pa, pb, r, n, reps, alpha, margin, key):
    x = simulate([pa, pb], r, n, reps, key)
    a, b = x[:, :, 0], x[:, :, 1]
    n10 = np.sum((a == 1) & (b == 0), axis=1)
    n01 = np.sum((a == 0) & (b == 1), axis=1)
    cache = {}
    tally = {"различие": 0, "эквивалентно": 0, "различие меньше интересного": 0, "не установлено": 0}
    for u, v in zip(n10.tolist(), n01.tolist()):
        if (u, v) not in cache:
            cache[(u, v)] = ao.paired_from_counts(n, u, v, alpha, margin)["verdict"]
        tally[cache[(u, v)]] += 1
    return {"share_a_sim": round(float(a.mean()), 5), "share_b_sim": round(float(b.mean()), 5),
            "discordant_sim": round(float((n10 + n01).mean() / n), 5),
            "p_differs": round((tally["различие"] + tally["различие меньше интересного"]) / reps, 5),
            "p_equivalent": round((tally["эквивалентно"] + tally["различие меньше интересного"]) / reps, 5),
            "p_undetermined": round(tally["не установлено"] / reps, 5)}


def interaction_power(shares4, r, n, reps, alpha, margin, key):
    x = simulate(shares4, r, n, reps, key).astype(np.float64)
    w = (x[:, :, 0] - x[:, :, 1]) - (x[:, :, 2] - x[:, :, 3])
    d = w.mean(axis=1)
    s = w.std(axis=1, ddof=1)
    tally = {"различие": 0, "эквивалентно": 0, "различие меньше интересного": 0, "не установлено": 0}
    for dd, ss in zip(d.tolist(), s.tolist()):
        tally[ao.interaction_from_moments(n, dd, ss, alpha, margin)["verdict"]] += 1
    return {"p_differs": round((tally["различие"] + tally["различие меньше интересного"]) / reps, 5),
            "p_equivalent": round((tally["эквивалентно"] + tally["различие меньше интересного"]) / reps, 5),
            "p_undetermined": round(tally["не установлено"] / reps, 5)}


def main():
    t0 = time.time()
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    stub = "--stub" in sys.argv
    pilot = json.load(open(args[0], encoding="utf-8"))
    params = json.load(open(args[1], encoding="utf-8"))
    out_json, out_md = args[2], args[3]
    margin = params["margin"]
    conf = params["confirmatory"]
    alpha = params["alpha_family"] / len(conf)
    reps = 400 if stub else 20000
    n_list = (100, 400, 1000) if stub else N_LIST
    base_conds = sorted({c["b"] for c in conf if c["kind"] == "paired"})
    pilot_shares = {c: pilot["conditions"][c]["solved_share"] for c in base_conds}
    gate = pilot["checks"]["gates"][params["power_gate"]]
    r_pilot, r_identified, gate_expected = gate_r(gate["share_a"], gate["share_b"], gate["discordant_share"], gate["n"])
    bases = sorted({round(min(max(v, 0.05), 0.95), 4) for v in pilot_shares.values()} | {0.5})
    r_list = sorted({0.0, r_pilot})

    # --- внутренняя проверка: точный тест против второй реализации
    try:
        from scipy.stats import binomtest
        worst = 0.0
        for m in range(0, 61):
            for k in range(0, m + 1):
                ours = ao.mcnemar_exact(k, m - k)
                ref = 1.0 if m == 0 else binomtest(k, m, 0.5).pvalue
                worst = max(worst, abs(ours - ref))
        scipy_note = {"max_abs_diff": worst, "pairs_checked": 61 * 62 // 2}
        chk("М1: точное p Мак-Немара совпадает с scipy.stats.binomtest на всех парах чисел до 60 несогласных (1e-12)",
            worst < 1e-12, "если хвост считается не с той стороны или без удвоения, p разойдётся со второй реализацией")
    except ImportError:
        scipy_note = {"error": "scipy нет"}
        chk("М1: точное p Мак-Немара совпадает с scipy.stats.binomtest", stub,
            "без второй реализации проверка не проведена; в полном счёте это провал")

    # --- парные проверки
    paired = []
    idx = 0
    for pb in bases:
        for sign in (-1, 1):
            for eff in EFFECTS:
                pa = pb + sign * eff
                if eff == 0.0 and sign == 1:
                    continue
                if not (0.02 <= pa <= 0.98):
                    continue
                for r in r_list:
                    for n in n_list:
                        idx += 1
                        res = paired_power(pa, pb, r, n, reps, alpha, margin, (1, idx))
                        res.update({"base": pb, "effect": round(sign * eff, 4), "r": r, "n": n})
                        paired.append(res)

    def rows(**kw):
        return [x for x in paired if all(x[k] == v for k, v in kw.items())]

    # правило числа сидов
    chosen = None
    for n in n_list:
        worst = min((x["p_differs"] for x in paired if x["n"] == n and x["r"] == 0.0 and abs(abs(x["effect"]) - margin) < 1e-9),
                    default=0.0)
        if worst >= 0.9:
            chosen = n
            break
    by_n = {n: min((x["p_differs"] for x in paired if x["n"] == n and x["r"] == 0.0 and abs(abs(x["effect"]) - margin) < 1e-9),
                   default=None) for n in n_list}

    # --- взаимодействие
    inter = []
    scen = [("нет взаимодействия, эффектов нет", 0.0, 0.0), ("нет взаимодействия, оба эффекта 0,15", margin, margin),
            ("взаимодействие 0,15: эффект только у первого", margin, 0.0), ("взаимодействие 0,30: эффект только у первого", 2 * margin, 0.0),
            ("взаимодействие 0,15: эффекты 0,30 и 0,15", 2 * margin, margin)]
    for pb in bases:
        for name, e1, e2 in scen:
            if pb - e1 < 0.02 or pb - e2 < 0.02:
                continue
            for r in r_list:
                for n in n_list:
                    idx += 1
                    res = interaction_power([pb - e1, pb, pb - e2, pb], r, n, reps, alpha, margin, (2, idx))
                    res.update({"base": pb, "scenario": name, "interaction": round(-(e1 - e2), 4), "r": r, "n": n})
                    inter.append(res)
    inter_at_n = None
    if chosen is not None:
        vals = [x["p_differs"] for x in inter if x["n"] == chosen and x["r"] == 0.0 and abs(abs(x["interaction"]) - margin) < 1e-9]
        inter_at_n = min(vals) if vals else None

    # --- внутренние проверки модели и вердикта
    mc = 3.0 * math.sqrt(alpha * (1 - alpha) / reps)
    null_rows = [x for x in paired if x["effect"] == 0.0]
    chk("М2: при нулевом эффекте доля вердиктов «различие» у парной проверки не выше уровня проверки (с запасом на разброс счёта)",
        all(x["p_differs"] <= alpha + mc for x in null_rows),
        "если точный тест посчитан с ошибкой или уровень делится не на то число проверок, ложных «различий» будет больше уровня")
    edge_rows = [x for x in paired if abs(abs(x["effect"]) - margin) < 1e-9]
    chk("М3: при эффекте ровно на границе (0,15) доля вердиктов «эквивалентно» не выше уровня проверки + 0,01",
        all(x["p_equivalent"] <= alpha + 0.01 + mc for x in edge_rows),
        "если интервал вердикта уже положенного (не тот уровень, не та поправка), ложных «эквивалентно» будет больше уровня")
    chk("М4: доли решённых в искусственных выборках совпадают с заданными (0,01)",
        all(abs(x["share_b_sim"] - x["base"]) < 0.01 and abs(x["share_a_sim"] - (x["base"] + x["effect"])) < 0.01 for x in paired),
        "если срез скрытой величины стоит не там, модель считает мощность для других долей")
    if not r_identified:
        chk("М5: связь исходов по контрольной паре пилота не определяется (при независимых исходах ожидается меньше 5 "
            "несогласных пар); сценарий «как в пилоте» не считается",
            r_list == [0.0], "проверка формальная: если бы сценарий с неопределённым r всё же считался, в списке r было бы два значения")
    elif r_pilot > 0:
        d_model = discordance_model(clamp_share(gate["share_a"]), clamp_share(gate["share_b"]), r_pilot)
        chk("М5: при r пилота модельная доля несогласных пар равна наблюдённой в контрольной паре пилота (0,005)",
            abs(d_model - gate["discordant_share"]) < 0.005 or r_pilot >= 0.999,
            "если подбор r не сошёлся, сценарий «как в пилоте» считается для другой связи исходов")
    else:
        chk("М5: в контрольной паре пилота несогласных пар не меньше, чем при независимых исходах; r пилота = 0",
            True, "проверка формальная: сценарий «как в пилоте» совпал со сценарием независимых исходов")
    mono = True
    for pb in bases:
        for r in r_list:
            for eff in (-margin, margin):
                seq = [x["p_differs"] for n in n_list for x in rows(base=pb, r=r, effect=round(eff, 4), n=n)]
                if len(seq) == len(n_list) and any(b < a - 0.03 for a, b in zip(seq[:-1], seq[1:])):
                    mono = False
    chk("М6: мощность парной проверки на эффекте 0,15 не падает с ростом числа сидов (допуск 0,03 на разброс счёта)",
        mono, "если вердикт зависит от n неправильно (например, поправка интервала растёт с n), мощность перестанет расти")
    inter_null = [x for x in inter if x["interaction"] == 0.0]
    chk("М7: без взаимодействия доля вердиктов «различие» у проверки взаимодействия не выше уровня + 0,005 (нормальное приближение)",
        all(x["p_differs"] <= alpha + 0.005 + mc for x in inter_null),
        "если нормальное приближение при таких n не держит уровень, проверке взаимодействия нельзя давать вердикт")

    res = {"script": "experiments/2026-12-07_ORBIT-01/power_orbit.py", "stub": stub, "reps": reps, "salt": SALT,
           "alpha_family": params["alpha_family"], "confirmatory_tests": len(conf), "alpha_per_test": alpha, "margin": margin,
           "pilot_shares": pilot_shares, "bases": bases, "pilot_gate": {k: gate[k] for k in ("share_a", "share_b", "discordant_share", "n")},
           "r_pilot": r_pilot, "r_pilot_identified": r_identified,
           "pilot_gate_expected_discordant_if_independent": round(gate_expected, 3),
           "min_expected_discordant_to_identify_r": MIN_EXPECTED_DISCORDANT, "r_list": r_list, "n_list": list(n_list), "effects": list(EFFECTS),
           "rule_n": "наименьшее n, при котором мощность парной проверки на эффекте ±%g при r = 0 не ниже 0,9 для каждой базовой доли и направления" % margin,
           "min_power_by_n_r0": by_n, "n_chosen": chosen,
           "interaction_min_power_at_n_r0": inter_at_n,
           "interaction_gets_verdict": bool(inter_at_n is not None and inter_at_n >= 0.8),
           "paired": paired, "interaction": inter, "scipy_check": scipy_note,
           "checks": checks, "checks_can_fail_by": fail_modes, "checks_failed": [k for k, v in checks.items() if not v],
           "numpy": np.__version__, "python": sys.version.split()[0], "seconds": round(time.time() - t0, 1)}
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    md = ["# ORBIT-01: мощность проверок (той же функцией, что выносит вердикт)", "",
          "Сгенерировано `power_orbit.py`; руками не правится. Повторов на сценарий: %d. Проверок с вердиктом в семье: %d, уровень каждой %.5f, общий %.3g."
          % (reps, len(conf), alpha, params["alpha_family"]),
          "Базовые доли: %s (из пилота Б: %s). Связь исходов на одном сиде в пилоте: %s (контрольная пара: доли %.3f и %.3f, несогласных %.3f, n = %d; при независимых исходах ожидалось бы %.1f несогласных пар)."
          % (", ".join("%g" % b for b in bases), ", ".join("%s — %.3f" % (k, v) for k, v in pilot_shares.items()),
             ("r = %g" % r_pilot) if r_identified else "не определяется, сценарий «как в пилоте» не считается",
             gate["share_a"], gate["share_b"], gate["discordant_share"], gate["n"], gate_expected), "",
          "## Парная проверка: наименьшая по базам и направлениям мощность на эффекте ±%g" % margin, "",
          "| n | " + " | ".join("r = %g" % r for r in r_list) + " |", "|---|" + "---|" * len(r_list)]
    for n in n_list:
        cells = []
        for r in r_list:
            v = [x["p_differs"] for x in paired if x["n"] == n and x["r"] == r and abs(abs(x["effect"]) - margin) < 1e-9]
            cells.append("%.3f" % min(v) if v else "—")
        md.append("| %d | " % n + " | ".join(cells) + " |")
    md += ["", "Число сидов по правилу: **%s**." % (chosen if chosen is not None else "ни одно n из списка не даёт 0,9"), ""]
    if chosen is not None:
        md += ["## Парная проверка при n = %d: доля вердиктов по величине эффекта (наихудшая база)" % chosen, "",
               "| эффект | r | «различие» (наименьшая) | «эквивалентно» (наибольшая) |", "|---|---|---|---|"]
        for eff in EFFECTS:
            for r in r_list:
                v = [x for x in paired if x["n"] == chosen and x["r"] == r and abs(abs(x["effect"]) - eff) < 1e-9]
                if v:
                    md.append("| %g | %g | %.3f | %.3f |" % (eff, r, min(x["p_differs"] for x in v), max(x["p_equivalent"] for x in v)))
        md += ["", "## Проверка взаимодействия при n = %d (наименьшая по базам доля вердиктов «различие»)" % chosen, "",
               "| сценарий | r | «различие» | «эквивалентно» (наибольшая) |", "|---|---|---|---|"]
        for name, _, _ in scen:
            for r in r_list:
                v = [x for x in inter if x["n"] == chosen and x["r"] == r and x["scenario"] == name]
                if v:
                    md.append("| %s | %g | %.3f | %.3f |" % (name, r, min(x["p_differs"] for x in v), max(x["p_equivalent"] for x in v)))
        md += ["", "Проверка взаимодействия получает вердикт: **%s** (наименьшая мощность на взаимодействии %g при r = 0: %s; порог 0,8)."
               % ("да" if res["interaction_gets_verdict"] else "нет, идёт в описание", margin,
                  "нет" if inter_at_n is None else "%.3f" % inter_at_n), ""]
    md += ["## Внутренние проверки", ""]
    for k, v in checks.items():
        md.append("- %s — %s. Чем может провалиться: %s." % (k, "да" if v else "**НЕТ**", fail_modes[k]))
    with open(out_md, "w", encoding="utf-8") as f:
        f.write("\n".join(md) + "\n")
    for k, v in checks.items():
        print("%-4s %s" % ("да" if v else "НЕТ", k))
    print("n по правилу:", chosen, "; взаимодействие с вердиктом:", res["interaction_gets_verdict"],
          "; не прошло проверок: %d из %d; %.1f с" % (len(res["checks_failed"]), len(checks), res["seconds"]))
    return 1 if res["checks_failed"] else 0


if __name__ == "__main__":
    sys.exit(main())
