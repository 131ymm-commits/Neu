#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ORBIT-01, ПОСТ-ХОК 2 (после данных теста и после оценки совета 89; вердиктов опыта не меняет):
края интервала вердикта, хрупкость ярлыков и интервал другими способами.

Запуск (из папки опыта):
  python3 posthoc_edges.py <test.json> <test_Tm50.json> <test_Tp50.json> <sens_drop.json> <out.json>

Повод — решение совета 89 (docs/council/2026-12-08_ORBIT-01-report_session89.md): ярлык K6 «эквивалентно» стоит у самой
границы правила; совет просит пересчитать скриптом, а не руками: (1) края интервала вердикта при смене исхода одного
прогона; (2) края при T − 50, при T + 50 и без сида 100000; (3) интервал без поправки +0,5; (4) интервал вторым способом.
Считается одинаково для всех парных проверок семьи (K1–K6), а не только для K6.

Вход — только числа пар из разбора регистрации (n, n10, n01 в test.json, test_Tm50.json, test_Tp50.json и
sens_drop100000.json); файлы прогонов не читаются.

Что считает для каждой парной проверки:
  registered   — замороженная функция вердикта analyze_orbit.paired_from_counts на числах разбора (мера регистрации);
  neighbors    — та же функция, когда исход ОДНОГО прогона другой: n10 − 1, n10 + 1, n01 − 1, n01 + 1;
  fragility    — наименьшее число прогонов с другим исходом, при котором ярлык другой (перебор |Δn10| + |Δn01| = k);
  wald         — интервал без поправки +0,5 (Вальд): d ± z·sqrt((n10 + n01)/n − d²)/sqrt(n), d = (n10 − n01)/n;
  score        — счётный интервал: множество δ, при которых счётная статистика гипотезы «p10 − p01 = δ» по модулю
                 не больше z; оценка p01 при ограничении — корень уравнения правдоподобия (вывод — в tango_stat).
                 Метод в литературе связан с именем Tango (1998) — ссылка по памяти, формула выведена здесь заново
                 и сверена перебором (самопроверка), с опубликованным примером не сверялась;
  margin_shift — замороженная функция при границе 0,149 и 0,148 вместо 0,15.
Уровень всех интервалов — как у интервала вердикта: z = z(1 − alpha), alpha — уровень проверки. Ярлык «по другому
способу» строится тем же правилом (verdict_of): «различие» — по тому же точному тесту Мак-Немара, «эквивалентно» —
интервал внутри ±границы. Это описание чувствительности, а не вердикт.

Замки:
  - самопроверка с известным ответом (selfcheck) идёт до чтения входа; любая несошедшаяся — код 1, вывод не пишется;
  - замороженная функция на числах разбора обязана повторить test.json (ярлык, p, оба интервала), на числах
    «без сида» — ярлык и p из sens_drop100000.json; иначе код 1, вывод не пишется.
"""
import json
import math
import sys

from analyze_orbit import ND, mcnemar_exact, paired_from_counts, verdict_of

PAIRS = ("K1", "K2", "K3", "K4", "K5", "K6")
MARGINS = (0.149, 0.148)
KMAX = 120


def wald(n, n10, n01, alpha, margin):
    """Интервал без поправки +0,5; «различие» — по тому же точному тесту."""
    d = (n10 - n01) / n
    se = math.sqrt(max(0.0, (n10 + n01) / n - d * d) / n)
    zt = ND.inv_cdf(1.0 - alpha)
    cit = [d - zt * se, d + zt * se]
    differs = mcnemar_exact(n10, n01) < alpha
    equiv = cit[0] > -margin and cit[1] < margin
    return {"ci_tost": [round(v, 6) for v in cit], "equivalent": equiv, "verdict": verdict_of(differs, equiv)}


def q_closed(n, b, c, delta):
    """Оценка p01 при ограничении p10 = p01 + delta, 0 <= delta < 1 (b = n10, c = n01).

    Правдоподобие: (q + δ)^b · q^c · (1 − 2q − δ)^(n − b − c). Производная логарифма по q равна нулю при
    2n·q² + [−(b + c) + (2n − b + c)·δ]·q − c·δ·(1 − δ) = 0. Свободный член не больше нуля, корни разного знака:
    берётся неотрицательный."""
    A = 2.0 * n
    B = -b - c + (2.0 * n - b + c) * delta
    C = -c * delta * (1.0 - delta)
    return (math.sqrt(max(0.0, B * B - 4.0 * A * C)) - B) / (2.0 * A)


def tango_stat(n, b, c, delta):
    """Счётная статистика гипотезы p10 − p01 = delta: (b − c − n·δ) / sqrt(n·(2q + δ·(1 − δ))).

    Дисперсия b − c при гипотезе: n·[(p10 + p01) − (p10 − p01)²] = n·[2q + δ − δ²]. При δ < 0 — по симметрии:
    перестановка b и c меняет знак разности."""
    if delta < 0:
        return -tango_stat(n, c, b, -delta)
    q = q_closed(n, b, c, delta)
    var = n * (2.0 * q + delta * (1.0 - delta))
    num = b - c - n * delta
    if var <= 0.0:
        return 0.0 if num == 0 else math.copysign(float("inf"), num)
    return num / math.sqrt(var)


def score_bounds(n, b, c, z):
    """Границы множества {δ: |статистика| <= z}; статистика убывает по δ (проверяется в selfcheck на сетке)."""
    eps = 1e-9

    def root(target, lo, hi):          # статистика(lo) >= target >= статистика(hi)
        for _ in range(200):
            mid = 0.5 * (lo + hi)
            if tango_stat(n, b, c, mid) > target:
                lo = mid
            else:
                hi = mid
        return 0.5 * (lo + hi)
    d = (b - c) / n
    lower = root(z, -1.0 + eps, d) if tango_stat(n, b, c, -1.0 + eps) > z else -1.0
    upper = root(-z, d, 1.0 - eps) if tango_stat(n, b, c, 1.0 - eps) < -z else 1.0
    return lower, upper


def score(n, n10, n01, alpha, margin):
    lo, hi = score_bounds(n, n10, n01, ND.inv_cdf(1.0 - alpha))
    differs = mcnemar_exact(n10, n01) < alpha
    equiv = lo > -margin and hi < margin
    return {"ci_tost": [round(lo, 6), round(hi, 6)], "equivalent": equiv, "verdict": verdict_of(differs, equiv)}


def brief(r):
    return {"n": r["n"], "n10": r["n10"], "n01": r["n01"], "diff": r["diff"], "p_mcnemar_exact": r["p_mcnemar_exact"],
            "ci95": r["ci95"], "ci_tost": r["ci_tost"], "verdict": r["verdict"]}


def reserve(r, margin):
    """Расстояние от интервала вердикта до ближней границы ±margin; отрицательное — интервал вышел за границу."""
    return round(min(r["ci_tost"][0] + margin, margin - r["ci_tost"][1]), 6)


NEIGHBOR_WORDS = {(-1, 0): "n10 − 1: в одной паре «a дошло, b нет» исход одного прогона другой, пара стала согласной",
                  (1, 0): "n10 + 1: в одной согласной паре исход одного прогона другой, пара стала «a дошло, b нет»",
                  (0, -1): "n01 − 1: в одной паре «b дошло, a нет» исход одного прогона другой, пара стала согласной",
                  (0, 1): "n01 + 1: в одной согласной паре исход одного прогона другой, пара стала «b дошло, a нет»"}


def neighbors(n, n10, n01, alpha, margin):
    out = []
    for (i, j), words in NEIGHBOR_WORDS.items():
        a, b = n10 + i, n01 + j
        if a < 0 or b < 0 or a + b > n:
            continue
        r = paired_from_counts(n, a, b, alpha, margin)
        out.append({"change": words, "n10": a, "n01": b, "ci_tost": r["ci_tost"], "verdict": r["verdict"],
                    "reserve_to_margin": reserve(r, margin)})
    return out


def fragility(n, n10, n01, alpha, margin, kmax=KMAX):
    """Наименьшее k = |Δn10| + |Δn01|, при котором ярлык замороженной функции другой. Смена исхода одного прогона
    меняет ровно одно из чисел n10, n01 на единицу, так что k — число прогонов с другим исходом."""
    base = paired_from_counts(n, n10, n01, alpha, margin)["verdict"]
    for k in range(1, kmax + 1):
        hits = []
        for i in range(-k, k + 1):
            rest = k - abs(i)
            for j in ((rest, -rest) if rest else (0,)):
                a, b = n10 + i, n01 + j
                if a < 0 or b < 0 or a + b > n:
                    continue
                r = paired_from_counts(n, a, b, alpha, margin)
                if r["verdict"] != base:
                    hits.append({"n10": a, "n01": b, "verdict": r["verdict"], "ci_tost": r["ci_tost"]})
        if hits:
            return {"runs_to_change": k, "base_verdict": base, "changes": hits,
                    "verdicts_after": sorted(set(h["verdict"] for h in hits))}
    return {"runs_to_change": None, "base_verdict": base, "searched_up_to": kmax, "changes": [], "verdicts_after": []}


# ---------- самопроверка с известным ответом (до чтения входа)
def loglik(n, b, c, q, delta):
    r = 1.0 - 2.0 * q - delta
    if q + delta < 0 or q < 0 or r < 0:
        return float("-inf")
    s = 0.0
    for k, p in ((b, q + delta), (c, q), (n - b - c, r)):
        if k:
            if p <= 0:
                return float("-inf")
            s += k * math.log(p)
    return s


def q_brute(n, b, c, delta, steps=20000):
    """Оценка p01 при ограничении — перебором по сетке, без формулы."""
    lo, hi = max(0.0, -delta), (1.0 - delta) / 2.0
    best, arg = float("-inf"), None
    for t in range(steps + 1):
        q = lo + (hi - lo) * t / steps
        v = loglik(n, b, c, q, delta)
        if v > best:
            best, arg = v, q
    return arg


def stat_brute(n, b, c, delta):
    """Та же статистика с оценкой p01 по сетке (второй способ); при δ < 0 — напрямую, без перестановки b и c."""
    q = q_brute(n, b, c, delta)
    var = n * ((q + delta) + q - delta * delta)
    return (b - c - n * delta) / math.sqrt(var)


def selfcheck():
    res = []

    def chk(name, ok):
        res.append((name, bool(ok)))
    tables = [(100, 20, 10), (400, 80, 100), (50, 3, 9), (400, 130, 15), (200, 0, 7), (60, 12, 12)]
    # 1. при δ = 0 статистика равна статистике Мак-Немара (b − c)/sqrt(b + c)
    chk("счётная статистика при δ = 0 равна (b − c)/sqrt(b + c) на %d таблицах" % len(tables),
        all(abs(tango_stat(n, b, c, 0.0) - (b - c) / math.sqrt(b + c)) < 1e-12 for n, b, c in tables))
    # 2. оценка при ограничении: формула против перебора по сетке, δ >= 0
    worst = max(abs(q_closed(n, b, c, d) - q_brute(n, b, c, d)) for n, b, c in tables for d in (0.0, 0.03, 0.1, 0.25))
    chk("оценка p01 при ограничении: формула и перебор по сетке расходятся меньше чем на 1e-4 (δ от 0 до 0,25)", worst < 1e-4)
    # 3. статистика при δ < 0 (перестановка b и c) против прямого перебора без перестановки
    worst = max(abs(tango_stat(n, b, c, d) - stat_brute(n, b, c, d)) for n, b, c in tables for d in (-0.2, -0.07, -0.01))
    chk("статистика при δ < 0 (через перестановку) и прямой перебор расходятся меньше чем на 1e-3", worst < 1e-3)
    # 4. статистика убывает по δ на сетке
    ok = True
    for n, b, c in tables:
        vals = [tango_stat(n, b, c, -0.6 + 1.2 * t / 400) for t in range(401)]
        ok = ok and all(x > y for x, y in zip(vals, vals[1:]))
    chk("счётная статистика убывает по δ на сетке от −0,6 до 0,6", ok)
    # 5. на границах |статистика| = z; перестановка b и c отражает интервал; точка оценки внутри
    z = ND.inv_cdf(1.0 - 0.00625)
    ok = True
    for n, b, c in tables:
        lo, hi = score_bounds(n, b, c, z)
        lo2, hi2 = score_bounds(n, c, b, z)
        ok = ok and abs(tango_stat(n, b, c, lo) - z) < 1e-7 and abs(tango_stat(n, b, c, hi) + z) < 1e-7
        ok = ok and abs(lo + hi2) < 1e-7 and abs(hi + lo2) < 1e-7 and lo < (b - c) / n < hi
    chk("счётные границы: статистика на них равна ±z, перестановка b и c отражает интервал, оценка внутри", ok)
    # 6. границы вторым способом: просмотр сетки δ с шагом 1e-4 со статистикой по перебору
    n, b, c = 100, 20, 10
    lo, hi = score_bounds(n, b, c, 1.959964)
    grid = [t / 10000.0 for t in range(-3000, 5001)]
    inside = [d for d in grid if abs(stat_brute(n, b, c, d) if d < 0 else tango_stat(n, b, c, d)) <= 1.959964]
    chk("счётные границы таблицы (100; 20; 10) совпадают с просмотром сетки δ (шаг 1e-4) с точностью 2e-4",
        abs(min(inside) - lo) < 2e-4 and abs(max(inside) - hi) < 2e-4)
    # 7. Вальд с известным ответом: (100; 20; 10), z = 1,959964: 0,1 ± 1,959964·sqrt(0,3 − 0,01)/10
    w = wald(100, 20, 10, 0.025, 0.15)
    half = 1.959964 * math.sqrt(0.29) / 10.0
    chk("интервал без поправки на таблице (100; 20; 10) равен 0,1 ± z·sqrt(0,29)/10",
        abs(ND.inv_cdf(0.975) - 1.959964) < 1e-5 and abs(w["ci_tost"][0] - (0.1 - half)) < 2e-6 and abs(w["ci_tost"][1] - (0.1 + half)) < 2e-6)
    # 8. на большой таблице три интервала близки: расхождение краёв меньше 0,01
    r, w, s = paired_from_counts(400, 80, 100, 0.00625, 0.15), wald(400, 80, 100, 0.00625, 0.15), score(400, 80, 100, 0.00625, 0.15)
    chk("на таблице (400; 80; 100) края трёх интервалов расходятся меньше чем на 0,01",
        max(abs(r["ci_tost"][i] - w["ci_tost"][i]) for i in (0, 1)) < 0.01 and max(abs(r["ci_tost"][i] - s["ci_tost"][i]) for i in (0, 1)) < 0.01)
    # 9. хрупкость с известным ответом: n = 10 без несогласных пар. «Эквивалентно» при n = 10 недостижимо (полуширина
    #    интервала больше 0,15 при любых числах), «различие» требует p < 0,00625: 2·0,5^m < 0,00625 при m >= 9.
    f = fragility(10, 0, 0, 0.00625, 0.15)
    chk("хрупкость таблицы (10; 0; 0) равна 9 прогонам, новый ярлык — «различие»",
        f["runs_to_change"] == 9 and f["verdicts_after"] == ["различие"]
        and sorted((h["n10"], h["n01"]) for h in f["changes"]) == [(0, 9), (9, 0)])
    # 10. хрупкость против полного перебора окрестности другим обходом
    n, b, c = 400, 80, 100
    f = fragility(n, b, c, 0.00625, 0.15)
    base = paired_from_counts(n, b, c, 0.00625, 0.15)["verdict"]
    best = min(abs(i) + abs(j) for i in range(-60, 61) for j in range(-60, 61)
               if b + i >= 0 and c + j >= 0 and b + i + c + j <= n
               and paired_from_counts(n, b + i, c + j, 0.00625, 0.15)["verdict"] != base)
    chk("хрупкость таблицы (400; 80; 100) совпадает с полным перебором квадрата ±60", f["runs_to_change"] == best)
    # 11. соседи: четыре смены исхода одного прогона, у каждой сумма изменений равна 1
    nb = neighbors(400, 80, 100, 0.00625, 0.15)
    chk("у таблицы (400; 80; 100) четыре соседа, каждый отличается на один прогон",
        sorted((x["n10"], x["n01"]) for x in nb) == [(79, 100), (80, 99), (80, 101), (81, 100)])
    # 12. сдвиг границы: при границе меньше модуля края интервала ярлык «эквивалентно» пропадает
    r = paired_from_counts(400, 100, 100, 0.00625, 0.15)
    edge = max(abs(r["ci_tost"][0]), abs(r["ci_tost"][1]))
    chk("сдвиг границы: у таблицы (400; 100; 100) ярлык «эквивалентно» при границе чуть больше края и другой — при границе чуть меньше",
        r["verdict"] == "эквивалентно" and paired_from_counts(400, 100, 100, 0.00625, edge + 1e-4)["verdict"] == "эквивалентно"
        and paired_from_counts(400, 100, 100, 0.00625, edge - 1e-4)["verdict"] != "эквивалентно")
    return res


def one(n, n10, n01, alpha, margin, full):
    r = paired_from_counts(n, n10, n01, alpha, margin)
    out = {"registered": brief(r), "reserve_to_margin": reserve(r, margin), "fragility": fragility(n, n10, n01, alpha, margin)}
    if full:
        out["neighbors"] = neighbors(n, n10, n01, alpha, margin)
        out["wald"] = wald(n, n10, n01, alpha, margin)
        out["score"] = score(n, n10, n01, alpha, margin)
        out["margin_shift"] = {("%.3f" % m): paired_from_counts(n, n10, n01, alpha, m)["verdict"] for m in MARGINS}
        out["same_verdict_wald"] = out["wald"]["verdict"] == r["verdict"]
        out["same_verdict_score"] = out["score"]["verdict"] == r["verdict"]
    return out, r


def main():
    if len(sys.argv) != 6:
        print(__doc__)
        return 2
    test_path, tm_path, tp_path, drop_path, out_path = sys.argv[1:6]
    sc = selfcheck()
    bad = [name for name, ok in sc if not ok]
    print("самопроверка: %d из %d" % (len(sc) - len(bad), len(sc)))
    if bad:
        for name in bad:
            print("  НЕТ:", name)
        return 1
    stages = {"T": json.load(open(test_path, encoding="utf-8")),
              "T_minus_50": json.load(open(tm_path, encoding="utf-8")),
              "T_plus_50": json.load(open(tp_path, encoding="utf-8"))}
    drop = json.load(open(drop_path, encoding="utf-8"))
    problems, compared = [], 0
    checks = {}
    for k in PAIRS:
        checks[k] = {}
        for stage, data in stages.items():
            c = data["checks"]["confirmatory"][k]
            res, r = one(c["n"], c["n10"], c["n01"], c["alpha"], c["margin"], full=(stage == "T"))
            for key in ("verdict", "p_mcnemar_exact", "ci95", "ci_tost", "diff"):
                compared += 1
                if r[key] != c[key]:
                    problems.append("%s, %s: ключ %s — %r против %r в разборе" % (k, stage, key, r[key], c[key]))
            res["T_value"] = data["params"]["T"]
            checks[k][stage] = res
        d = drop["confirmatory"][k]
        w, a = d["without_seed"], d["all_seeds"]
        base = stages["T"]["checks"]["confirmatory"][k]
        res, r = one(w["n"], w["n10"], w["n01"], base["alpha"], base["margin"], full=False)
        for key in ("verdict", "p_mcnemar_exact", "diff"):
            compared += 1
            if r[key] != w[key]:
                problems.append("%s, без сида: ключ %s — %r против %r" % (k, key, r[key], w[key]))
        compared += 1
        if (a["n"], a["n10"], a["n01"]) != (base["n"], base["n10"], base["n01"]):
            problems.append("%s: числа «все сиды» в файле без сида не равны числам разбора" % k)
        res["dropped_seed"] = drop["dropped_seed"]
        checks[k]["without_seed"] = res
    if problems:
        print("замороженная функция не повторила разбор, вывод не пишется:")
        for p in problems[:20]:
            print("  -", p)
        return 1
    diff_by_method = sorted(k for k in PAIRS if not (checks[k]["T"]["same_verdict_wald"] and checks[k]["T"]["same_verdict_score"]))
    out = {"stage": "posthoc_edges", "script": "posthoc_edges.py",
           "note": "ПОСТ-ХОК после данных теста и после совета 89; вердикты опыта выносит разбор регистрации (test.json, outcome.json)",
           "selfcheck": {"passed": len(sc), "total": len(sc), "names": [name for name, _ in sc]},
           "registered_reproduced": {"compared": compared, "mismatches": 0},
           "alpha_per_confirmatory": stages["T"]["alpha_per_confirmatory"],
           "interval_level": round(1.0 - 2.0 * stages["T"]["alpha_per_confirmatory"], 6),
           "z": round(ND.inv_cdf(1.0 - stages["T"]["alpha_per_confirmatory"]), 6),
           "margins_tried": list(MARGINS), "fragility_searched_up_to": KMAX,
           "verdict_differs_by_method": diff_by_method,
           "checks": checks}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1, sort_keys=True)
    print("сверено с разбором ключей: %d, расхождений 0" % compared)
    for k in PAIRS:
        t = checks[k]["T"]
        print("%s: ярлык %s; край %s; запас %s; прогонов до смены ярлыка %s -> %s; без поправки: %s %s; счётный: %s %s" % (
            k, t["registered"]["verdict"], t["registered"]["ci_tost"], t["reserve_to_margin"], t["fragility"]["runs_to_change"],
            t["fragility"]["verdicts_after"], t["wald"]["ci_tost"], t["wald"]["verdict"], t["score"]["ci_tost"], t["score"]["verdict"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
