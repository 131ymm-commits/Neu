#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ORBIT-01: функция вердикта и разбор прогонов (пилот Б — описательно, тест — с вердиктами).

Запуск:
  python3 analyze_orbit.py threshold <config.json> <out.json> <папка части> [...]
      порог «решено» T по правилу наибольшего разрыва (только пилот Б; в тесте T берётся из PREREG);
  python3 analyze_orbit.py analyze <config.json> <params.json> <out.json> <out.md> <папка части> [...]
      сводка по условиям и проверки из params.json.

Определения (одни для пилота Б, расчёта мощности и теста):
  итог прогона — правда (средняя награда на закрытом наборе) у весов после последнего поколения;
  «решено» — итог не ниже T; расходившийся прогон — «не решено»;
  пара — два условия на одном сиде (одна начальная функция сети, одни потоки шума и начальных состояний).
Проверка пары (paired_contrast): точный двусторонний тест Мак-Немара по несогласным парам (полный перебор
биномиального распределения) и интервал Agresti–Min для разности долей (к каждой из четырёх клеток прибавлено 0,5).
Вердикт: «различие» — p < alpha; «эквивалентно» — интервал уровня 1 − 2·alpha целиком внутри ±margin;
оба сразу — «различие меньше интересного»; иначе «не установлено».
Проверка взаимодействия (interaction): по сиду w = (a1 − b1) − (a2 − b2), среднее, нормальное приближение.
"""
import json
import math
import os
import statistics
import sys

import make_plan
from pilot_summary import load_runs, mean, median, sd

ND = statistics.NormalDist()


# --- статистика

def mcnemar_exact(n10, n01):
    """Точное двустороннее p теста Мак-Немара: удвоенный хвост Bin(n10 + n01, 1/2), не больше 1."""
    m = n10 + n01
    if m == 0:
        return 1.0
    k = min(n10, n01)
    tail = sum(math.comb(m, i) for i in range(k + 1))
    return min(1.0, 2.0 * tail / float(2 ** m))


def sign_test(xs):
    """Точный двусторонний знаковый тест против нуля (нули отброшены)."""
    pos = sum(1 for x in xs if x > 0)
    neg = sum(1 for x in xs if x < 0)
    return {"pos": pos, "neg": neg, "p": mcnemar_exact(pos, neg)}


def wilson(k, n, z=1.959964):
    if n == 0:
        return [None, None]
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [round(max(0.0, c - h), 6), round(min(1.0, c + h), 6)]


def verdict_of(differs, equiv):
    if differs and equiv:
        return "различие меньше интересного"
    if differs:
        return "различие"
    if equiv:
        return "эквивалентно"
    return "не установлено"


def paired_from_counts(n, n10, n01, alpha, margin):
    """Вердикт пары по числам: n пар, n10 — «a решено, b нет», n01 — наоборот. Эту же функцию зовёт расчёт мощности."""
    d = (n10 - n01) / n
    p = mcnemar_exact(n10, n01)
    big = n + 2.0
    q10, q01 = (n10 + 0.5) / big, (n01 + 0.5) / big
    d_adj = q10 - q01
    se = math.sqrt(max(0.0, q10 + q01 - d_adj ** 2) / big)
    z95, zt = 1.959964, ND.inv_cdf(1.0 - alpha)
    ci95 = [d_adj - z95 * se, d_adj + z95 * se]
    cit = [d_adj - zt * se, d_adj + zt * se]
    differs = p < alpha
    equiv = cit[0] > -margin and cit[1] < margin
    return {"n": n, "diff": round(d, 6), "n10": n10, "n01": n01, "discordant_share": round((n10 + n01) / n, 6),
            "p_mcnemar_exact": p, "ci95": [round(v, 6) for v in ci95], "ci_tost": [round(v, 6) for v in cit],
            "alpha": alpha, "margin": margin, "differs": differs, "equivalent": equiv,
            "verdict": verdict_of(differs, equiv)}


def paired_contrast(a, b, alpha, margin):
    """a, b — списки 0/1 по одним и тем же сидам. Разность долей a − b."""
    n = len(a)
    if n != len(b) or n == 0:
        raise ValueError("пары не совпали по длине или пусты")
    n10 = sum(1 for x, y in zip(a, b) if x and not y)
    n01 = sum(1 for x, y in zip(a, b) if y and not x)
    r = paired_from_counts(n, n10, n01, alpha, margin)
    r["share_a"] = round(sum(a) / n, 6)
    r["share_b"] = round(sum(b) / n, 6)
    return r


def interaction_from_moments(n, d, s, alpha, margin):
    """Вердикт взаимодействия по среднему d и ст. откл. s величины w = (a1 − b1) − (a2 − b2) на n сидах."""
    se = s / math.sqrt(n)
    if se == 0:
        p = 1.0 if d == 0 else 0.0
    else:
        p = 2.0 * (1.0 - ND.cdf(abs(d) / se))
    z95, zt = 1.959964, ND.inv_cdf(1.0 - alpha)
    ci95 = [d - z95 * se, d + z95 * se]
    cit = [d - zt * se, d + zt * se]
    differs = p < alpha
    equiv = cit[0] > -margin and cit[1] < margin
    return {"n": n, "diff_of_diffs": round(d, 6), "se": round(se, 6), "p_normal": p,
            "ci95": [round(v, 6) for v in ci95], "ci_tost": [round(v, 6) for v in cit], "alpha": alpha,
            "margin": margin, "differs": differs, "equivalent": equiv, "verdict": verdict_of(differs, equiv)}


def interaction(a1, b1, a2, b2, alpha, margin):
    """Разность разностей (a1 − b1) − (a2 − b2) по одним и тем же сидам; нормальное приближение."""
    n = len(a1)
    if not (n == len(b1) == len(a2) == len(b2)) or n < 2:
        raise ValueError("четвёрки не совпали по длине или пусты")
    w = [(x1 - y1) - (x2 - y2) for x1, y1, x2, y2 in zip(a1, b1, a2, b2)]
    return interaction_from_moments(n, mean(w), sd(w), alpha, margin)


# --- меры одного прогона

def final_of(run):
    if run["diverged_at"] is not None or not run["eval"] or run["eval"][-1] is None:
        return None
    return run["eval"][-1]


def solved(run, thr):
    f = final_of(run)
    return 1 if (f is not None and f >= thr) else 0


def first_hit(run, thr):
    """Первое записанное поколение с правдой не ниже порога; None, если такого нет."""
    for g, e in zip(run["g"], run["eval"]):
        if e is not None and e >= thr:
            return g
    return None


def by_cond(runs):
    out = {}
    for r in runs.values():
        out.setdefault(r["cond"], {})[r["seed"]] = r
    return out


def common_seeds(table, conds):
    seeds = None
    for c in conds:
        if c not in table:
            raise KeyError("нет условия " + c)
        s = set(table[c])
        seeds = s if seeds is None else seeds & s
    return sorted(seeds)


def twins_of(plan, table):
    """Условия-близнецы: запись прогона (правило, активация, преобразование, λ, σ, α, бюджет) у двух условий одна и та же,
    и на одном сиде это один и тот же счёт. Список строится по плану, без данных; по данным считается, на скольких общих
    сидах итоговые веса и кривая правды равны бит в бит. Близнецы появляются, когда настройка заново (isoR) выбрала те же
    σ и α, что в точке 1: тогда сравнение с настройкой заново повторяет сравнение с переносом настроек по построению."""
    sig = {}
    for it in plan["runs"]:
        sig.setdefault(it["cond"], set()).add(json.dumps(it["cfg"], ensure_ascii=False, sort_keys=True))
    conds = sorted(c for c, s in sig.items() if len(s) == 1 and c in table)
    out = []
    for i, a in enumerate(conds):
        for b in conds[i + 1:]:
            if sig[a] == sig[b]:
                seeds = common_seeds(table, [a, b])
                same = sum(1 for s in seeds if table[a][s]["theta_sha"] == table[b][s]["theta_sha"]
                           and table[a][s]["eval"] == table[b][s]["eval"])
                out.append({"a": a, "b": b, "pairs": len(seeds), "identical": same})
    return out


def cond_summary(rs, thr):
    """rs — прогоны условия по сидам."""
    seeds = sorted(rs)
    fin = [final_of(rs[s]) for s in seeds]
    ok = [f for f in fin if f is not None]
    k = sum(solved(rs[s], thr) for s in seeds)
    hits = [first_hit(rs[s], thr) for s in seeds]
    drift = [rs[s]["rho"][-1] - rs[s]["rho"][0] for s in seeds if rs[s]["diverged_at"] is None]
    out = {"n": len(seeds), "diverged": sum(1 for f in fin if f is None), "solved": k,
           "solved_share": round(k / len(seeds), 6), "solved_ci95": wilson(k, len(seeds)),
           "ever_solved_share": round(sum(1 for h in hits if h is not None) / len(seeds), 6),
           "median_first_hit": None if not [h for h in hits if h is not None] else median([h for h in hits if h is not None]),
           "final_median": None if not ok else round(median(ok), 4),
           "final_quartiles": None if len(ok) < 4 else [round(v, 4) for v in statistics.quantiles(ok, n=4)],
           "final_min": None if not ok else round(min(ok), 4), "final_max": None if not ok else round(max(ok), 4),
           "rho_start_median": round(median([rs[s]["rho"][0] for s in seeds]), 6),
           "drift_median": None if not drift else round(median(drift), 6),
           "drift_sign_test": sign_test(drift)}
    g = rs[seeds[0]]["g"]
    # в кривые идут прогоны без расходимости с полной записью, где правда — число на каждом записанном поколении
    # (итог «не число» без расходимости возможен при переполнении прямого прохода: такой прогон — «не решено», final_of)
    full = [rs[s] for s in seeds if rs[s]["diverged_at"] is None and rs[s]["g"] == g and None not in rs[s]["eval"]]
    if full:
        out["curve_g"] = g
        out["curve_solved_share"] = [round(sum(1 for r in full if r["eval"][j] >= thr) / len(seeds), 4) for j in range(len(g))]
        out["curve_eval_median"] = [round(median([r["eval"][j] for r in full]), 2) for j in range(len(g))]
        out["curve_rho_median"] = [round(median([r["rho"][j] for r in full]), 4) for j in range(len(g))]
        if "sig_ratio" in full[0]:
            out["curve_sig_ratio_median"] = [round(median([r["sig_ratio"][j] for r in full]), 4) for j in range(len(g))]
    return out


# --- порог по правилу наибольшего разрыва

T_WINDOW = (-700.0, -200.0)
T_MIN_SIDE = 0.05   # по каждую сторону порога — не меньше этой доли итогов
T_BAND = 50.0       # полуширина полосы у порога
T_VALLEY = 0.25     # в полосе у порога — не больше этой доли от меньшего из двух горбов


def threshold_rule(finals, window=T_WINDOW):
    """Порог — середина наибольшего разрыва между соседними итогами (все условия вместе), у которого середина лежит
    в окне; округление до 10. Отказ (мера не двугорбая), если такого разрыва нет, если по одну сторону порога меньше
    5 % итогов или если у порога нет долины: в полосе ±50 итогов больше четверти от меньшего из двух горбов
    (горб — самый населённый отрезок шириной 100 по свою сторону от полосы). Возвращает (T или None, сведения)."""
    v = sorted(finals)
    best = None
    for x, y in zip(v[:-1], v[1:]):
        mid = 0.5 * (x + y)
        if window[0] <= mid <= window[1]:
            if best is None or (y - x) > best[0]:
                best = (y - x, x, y, mid)
    if best is None:
        return None, {"error": "нет соседних итогов с серединой в окне: мера не двугорбая или все итоги по одну сторону"}
    thr = round(best[3] / 10.0) * 10.0
    n = len(v)
    above = sum(1 for x in v if x >= thr)
    in_band = sum(1 for x in v if thr - T_BAND <= x <= thr + T_BAND)

    def peak(sign):
        top, k = 0, 0
        while True:
            lo = thr + T_BAND + 2 * T_BAND * k if sign > 0 else thr - T_BAND - 2 * T_BAND * (k + 1)
            hi = lo + 2 * T_BAND
            if (sign > 0 and lo > v[-1]) or (sign < 0 and hi < v[0]):
                return top
            top = max(top, sum(1 for x in v if lo <= x < hi))
            k += 1

    hump_hi, hump_lo = peak(1), peak(-1)
    info = {"gap": round(best[0], 4), "below": round(best[1], 4), "above": round(best[2], 4),
            "midpoint": round(best[3], 4), "window": list(window), "values": n,
            "values_in_window": sum(1 for x in v if window[0] <= x <= window[1]),
            "share_at_or_above_T": round(above / n, 6), "in_band": in_band, "hump_above": hump_hi, "hump_below": hump_lo,
            "candidate_T": thr}
    reasons = []
    if above < T_MIN_SIDE * n or (n - above) < T_MIN_SIDE * n:
        reasons.append("по одну сторону порога меньше %g итогов" % T_MIN_SIDE)
    if in_band > T_VALLEY * min(hump_hi, hump_lo):
        reasons.append("у порога нет долины: в полосе %d итогов при горбах %d и %d" % (in_band, hump_hi, hump_lo))
    if reasons:
        info["error"] = "мера не двугорбая: " + "; ".join(reasons)
        return None, info
    return thr, info


# --- разбор

def run_checks(table, params):
    thr, margin = params["T"], params["margin"]
    res = {"confirmatory": {}, "gates": {}, "positive": {}, "secondary": {}, "identity": {}, "adapt": {}, "distinct": {}}

    def sol(cond, seeds):
        return [solved(table[cond][s], thr) for s in seeds]

    n_conf = len(params.get("confirmatory", []))
    alpha_c = params["alpha_family"] / n_conf if n_conf else None
    for c in params.get("confirmatory", []):
        if c["kind"] == "paired":
            seeds = common_seeds(table, [c["a"], c["b"]])
            r = paired_contrast(sol(c["a"], seeds), sol(c["b"], seeds), alpha_c, margin)
        else:
            seeds = common_seeds(table, [c["a1"], c["b1"], c["a2"], c["b2"]])
            r = interaction(sol(c["a1"], seeds), sol(c["b1"], seeds), sol(c["a2"], seeds), sol(c["b2"], seeds), alpha_c, margin)
        r["spec"] = c
        # проверка, ушедшая в описание по правилу мощности, ярлыка вердикта не получает (PREPROMPT §1, ERRORS № 275)
        if c.get("descriptive"):
            r["verdict"] = "описание (по правилу мощности вердикта нет)"
        res["confirmatory"][c["name"]] = r
    for group in ("gates", "positive", "secondary"):
        for c in params.get(group, []):
            seeds = common_seeds(table, [c["a"], c["b"]])
            r = paired_contrast(sol(c["a"], seeds), sol(c["b"], seeds), c["alpha"], margin)
            r["spec"] = c
            res[group][c["name"]] = r
    for c in params.get("identity", []):
        seeds = common_seeds(table, [c["a"], c["b"]])
        # пара с расходимостью хотя бы в одном прогоне не сверяется: порог переполнения чисел под scale не сохраняется
        # (RULES_BEFORE_DATA.md, поправка 2); сверка засчитана, если сверено не меньше половины пар и все они совпали
        live = [s for s in seeds if table[c["a"]][s]["diverged_at"] is None and table[c["b"]][s]["diverged_at"] is None]
        same = sum(1 for s in live if table[c["a"]][s]["theta_sha"] == table[c["b"]][s]["theta_sha"]
                   and table[c["a"]][s]["eval"] == table[c["b"]][s]["eval"])
        res["identity"][c["name"]] = {"spec": c, "pairs": len(seeds), "compared": len(live),
                                      "diverged_pairs": len(seeds) - len(live), "identical": same,
                                      "ok": same == len(live) and len(live) > 0 and 2 * len(live) >= len(seeds)}
    for c in params.get("distinct", []):
        seeds = common_seeds(table, [c["a"], c["b"]])
        same = sum(1 for s in seeds if table[c["a"]][s]["eval"] == table[c["b"]][s]["eval"])
        res["distinct"][c["name"]] = {"spec": c, "pairs": len(seeds), "identical": same, "ok": same == 0 and len(seeds) > 0}
    for c in params.get("adapt", []):
        seeds = [s for s in common_seeds(table, [c["a"], c["b"]])
                 if table[c["a"]][s]["diverged_at"] is None and table[c["b"]][s]["diverged_at"] is None]
        lam = table[c["a"]][seeds[0]]["lam"] if seeds else None
        idx = [(table[c["a"]][s]["sig_ratio"][-1] - table[c["b"]][s]["sig_ratio"][-1]) / (2.0 * math.log(lam)) for s in seeds]
        if idx:
            q = statistics.quantiles(idx, n=4) if len(idx) >= 4 else [None, None, None]
            res["adapt"][c["name"]] = {"spec": c, "n": len(idx), "lam": lam, "index_median": round(median(idx), 6),
                                       "index_quartiles": [None if v is None else round(v, 6) for v in q],
                                       "share_between_0_and_1": round(sum(1 for v in idx if 0 < v < 1) / len(idx), 6)}
    return res, alpha_c


def fmt_ci(ci):
    return "%+.3f…%+.3f" % (ci[0], ci[1])


def write_md(path, title, info, params, conds, checks, alpha_c, twins=()):
    md = ["# " + title, "", "Сгенерировано `analyze_orbit.py`; руками не правится.",
          "Прогонов %d из %d по плану; файлов частей %d. Порог «решено» T = %g; наименьший интересный эффект ±%g."
          % (info["runs"], info["runs_planned"], info["files"], params["T"], params["margin"]), "",
          "## Условия", "",
          "| условие | n | решено | доля | 95 % (Уилсон) | хоть раз решено | медиана итога | разошлось | медиана сдвига ρ |",
          "|---|---|---|---|---|---|---|---|---|"]
    for c, s in conds.items():
        md.append("| %s | %d | %d | %.3f | %.3f…%.3f | %.3f | %s | %d | %s |" % (
            c, s["n"], s["solved"], s["solved_share"], s["solved_ci95"][0], s["solved_ci95"][1], s["ever_solved_share"],
            "нет" if s["final_median"] is None else "%.1f" % s["final_median"], s["diverged"],
            "нет" if s["drift_median"] is None else "%+.3f" % s["drift_median"]))
    md.append("")

    def block(name, head, rows):
        if not rows:
            return
        md.extend(["## " + head, "",
                   "| проверка | пара | n | доли | разность | несогласных (a>b / b>a) | p | интервал 95 % | интервал вердикта | вердикт |",
                   "|---|---|---|---|---|---|---|---|---|---|"])
        for k, r in rows.items():
            sp = r["spec"]
            if "diff" in r:
                md.append("| %s | %s − %s | %d | %.3f / %.3f | %+.3f | %d / %d | %.3g | %s | %s | %s |" % (
                    k, sp["a"], sp["b"], r["n"], r["share_a"], r["share_b"], r["diff"], r["n10"], r["n01"],
                    r["p_mcnemar_exact"], fmt_ci(r["ci95"]), fmt_ci(r["ci_tost"]), r["verdict"]))
            else:
                md.append("| %s | (%s − %s) − (%s − %s) | %d | — | %+.3f | — | %.3g | %s | %s | %s |" % (
                    k, sp["a1"], sp["b1"], sp["a2"], sp["b2"], r["n"], r["diff_of_diffs"], r["p_normal"],
                    fmt_ci(r["ci95"]), fmt_ci(r["ci_tost"]), r["verdict"]))
        md.append("")

    block("confirmatory", "Проверки с вердиктом (уровень каждой %s)" % ("%.5f" % alpha_c if alpha_c else "—"), checks["confirmatory"])
    block("gates", "Контроли цепочки (тождественные по распределению условия)", checks["gates"])
    block("positive", "Положительный контроль чувствительности", checks["positive"])
    block("secondary", "Вторичные сравнения", checks["secondary"])
    if checks["identity"]:
        md += ["## Точные тождества ковариантных правил", "",
               "Пара, где хотя бы один прогон расходился, не сверяется; итог «да» — сверено не меньше половины пар и все совпали.", "",
               "| проверка | пар | с расходимостью (не сверялись) | сверено | совпало бит в бит | итог |", "|---|---|---|---|---|---|"]
        for k, r in checks["identity"].items():
            md.append("| %s | %d | %d | %d | %d | %s |" % (k, r["pairs"], r["diverged_pairs"], r["compared"], r["identical"],
                                                        "да" if r["ok"] else "НЕТ"))
        md.append("")
    if checks["distinct"]:
        md += ["## Условия действительно разные (совпавших кривых правды быть не должно)", "",
               "| проверка | пар | совпало | итог |", "|---|---|---|---|"]
        for k, r in checks["distinct"].items():
            md.append("| %s | %d | %d | %s |" % (k, r["pairs"], r["identical"], "да" if r["ok"] else "НЕТ"))
        md.append("")
    if twins:
        md += ["## Условия-близнецы (одна и та же запись прогона: на одном сиде это один счёт)", "",
               "Сравнения, которые отличаются только заменой условия на его близнеца, совпадают по построению.", "",
               "| условия | пар | совпало бит в бит |", "|---|---|---|"]
        for t in twins:
            md.append("| %s и %s | %d | %d |" % (t["a"], t["b"], t["pairs"], t["identical"]))
        md.append("")
    if checks["adapt"]:
        md += ["## Подстройка покоординатной σ (показатель: 0 — нет, 1 — полная)", "",
               "| проверка | λ | n | медиана | квартили | доля между 0 и 1 |", "|---|---|---|---|---|---|"]
        for k, r in checks["adapt"].items():
            q = r["index_quartiles"]
            md.append("| %s | %g | %d | %.3f | %s | %.3f |" % (
                k, r["lam"], r["n"], r["index_median"],
                "нет" if q[0] is None else "%.3f / %.3f / %.3f" % tuple(q), r["share_between_0_and_1"]))
        md.append("")
    md += ["## Ход по поколениям (доля решённых; медиана правды; медиана ρ)", ""]
    for c, s in conds.items():
        if "curve_g" not in s:
            continue
        g = s["curve_g"]
        step = max(1, len(g) // 10)
        idx = list(range(0, len(g), step))
        if idx[-1] != len(g) - 1:
            idx.append(len(g) - 1)
        md += ["**%s**" % c, "", "| поколение | " + " | ".join(str(g[j]) for j in idx) + " |", "|---|" + "---|" * len(idx),
               "| доля решённых | " + " | ".join("%.2f" % s["curve_solved_share"][j] for j in idx) + " |",
               "| медиана правды | " + " | ".join("%.0f" % s["curve_eval_median"][j] for j in idx) + " |",
               "| медиана ρ | " + " | ".join("%.2f" % s["curve_rho_median"][j] for j in idx) + " |"]
        if "curve_sig_ratio_median" in s:
            md.append("| ln σ̄(вход) − ln σ̄(выход) | " + " | ".join("%.2f" % s["curve_sig_ratio_median"][j] for j in idx) + " |")
        md.append("")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(md) + "\n")


def main():
    if len(sys.argv) < 5 or sys.argv[1] not in ("threshold", "analyze"):
        print(__doc__)
        return 2
    mode, cfg_path = sys.argv[1], sys.argv[2]
    cfg = json.load(open(cfg_path, encoding="utf-8"))
    plan = make_plan.build(cfg)
    if mode == "threshold":
        out_json, dirs = sys.argv[3], sys.argv[4:]
    else:
        params_path, out_json, out_md, dirs = sys.argv[3], sys.argv[4], sys.argv[5], sys.argv[6:]
    runs, info, problems = load_runs(dirs, plan)
    if problems:
        print("вход неполон или с ошибкой, разбор не пишется:")
        for p in problems[:20]:
            print("  -", p)
        return 1
    table = by_cond(runs)
    if mode == "threshold":
        finals = [final_of(r) for r in runs.values()]
        finals = [f for f in finals if f is not None]
        thr, tinfo = threshold_rule(finals)
        hist = {}
        for f in finals:
            b = int(math.floor(f / 50.0) * 50)
            hist[b] = hist.get(b, 0) + 1
        res = {"script": "experiments/2026-12-07_ORBIT-01/analyze_orbit.py threshold", "stage": cfg["stage"], "input": info,
               "rule": "середина наибольшего разрыва между соседними итогами всех условий с серединой в окне %s, "
                       "округление до 10; отказ, если по одну сторону порога меньше %g итогов или в полосе ±%g у порога "
                       "итогов больше %g от меньшего из двух горбов" % (list(T_WINDOW), T_MIN_SIDE, T_BAND, T_VALLEY),
               "T": thr, "detail": tinfo, "diverged": len(runs) - len(finals),
               "histogram_bins_of_50": {str(k): hist[k] for k in sorted(hist)}}
        with open(out_json, "w", encoding="utf-8") as f:
            json.dump(res, f, ensure_ascii=False, indent=1, sort_keys=True)
        print("порог:", thr, json.dumps(tinfo, ensure_ascii=False))
        return 0 if thr is not None else 1
    params = json.load(open(params_path, encoding="utf-8"))
    conds = {c["cond"]: cond_summary(table[c["cond"]], params["T"]) for c in cfg["conditions"]}
    checks, alpha_c = run_checks(table, params)
    twins = twins_of(plan, table)
    res = {"script": "experiments/2026-12-07_ORBIT-01/analyze_orbit.py analyze", "stage": cfg["stage"], "input": info,
           "params": params, "alpha_per_confirmatory": alpha_c, "conditions": conds, "checks": checks, "twins": twins}
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1, sort_keys=True)
    write_md(out_md, "ORBIT-01, %s: разбор" % cfg["stage"], info, params, conds, checks, alpha_c, twins)
    print("разбор: условий %d, прогонов %d -> %s, %s" % (len(conds), info["runs"], out_json, out_md))
    bad = [k for g in ("identity", "distinct") for k, r in checks[g].items() if not r["ok"]]
    if bad:
        print("НЕ ПРОШЛИ точные проверки:", ", ".join(bad))
    return 0


if __name__ == "__main__":
    sys.exit(main())
