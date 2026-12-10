#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ORBIT-01: исход теста по правилам, записанным до данных (RULES_BEFORE_DATA.md §4, §6, §7; уточнения — в PREREG).

Запуск: python3 outcome_orbit.py <bets.json> <разбор теста analyze_orbit .json> <outcome.json> <outcome.md>

Читает готовый разбор и ничего в нём не пересчитывает:
  1) контроли V1–V3 и V5 (сбой любого — вердикты K1–K8 не выносятся) и V4;
  2) ярлыки K1–K8 и чтение исхода по §6; если условие настройки заново — близнец условия с настройками из точки 1
     (настройка заново выбрала те же σ и α; ключ twins разбора), K3 или K4 повторяет K1 или K2 по построению,
     и чтение говорит это вместо слов «уровень возвращён» или «не возвращён»;
  3) исходы ставок §7: 1 — сбылась, 0 — нет, null — не разыгрывается (с причиной).
Правила ставок записаны в bets.json словами и видом правила; виды правил — в функции bet_outcome.
"""
import json
import sys

DIFFERS, EQUIV, SMALL, UNSET = "различие", "эквивалентно", "различие меньше интересного", "не установлено"


def gates_of(res):
    """Контроли цепочки. Возвращает словарь с итогом каждого и общим итогом chain_ok."""
    ch, params = res["checks"], res["params"]
    ident, dist = ch["identity"], ch["distinct"]
    v1_all = len(ident) == len(params.get("identity", [])) and len(ident) > 0
    v5_all = len(dist) == len(params.get("distinct", [])) and len(dist) > 0
    out = {"V1": {"ok": v1_all and all(r["ok"] for r in ident.values()), "checks": len(ident),
                  "passed": sum(1 for r in ident.values() if r["ok"]),
                  "failed": sorted(k for k, r in ident.items() if not r["ok"])}}
    for name in ("V2", "V3"):
        r = ch["gates"].get(name)
        out[name] = {"ok": r is not None and r["p_mcnemar_exact"] >= r["alpha"],
                     "p": None if r is None else r["p_mcnemar_exact"], "alpha": None if r is None else r["alpha"],
                     "diff": None if r is None else r["diff"]}
    out["V5"] = {"ok": v5_all and all(r["ok"] for r in dist.values()), "checks": len(dist),
                 "passed": sum(1 for r in dist.values() if r["ok"]),
                 "failed": sorted(k for k, r in dist.items() if not r["ok"])}
    r = ch["positive"].get("V4")
    out["V4"] = {"ok": r is not None and r["verdict"] == DIFFERS, "verdict": None if r is None else r["verdict"],
                 "diff": None if r is None else r["diff"], "p": None if r is None else r["p_mcnemar_exact"]}
    out["chain_ok"] = all(out[k]["ok"] for k in ("V1", "V2", "V3", "V5"))
    return out


def labels_of(res, chain_ok):
    """Ярлыки K1–K8: как в разборе; при сбое цепочки — «не выносится»."""
    out = {}
    for name, r in res["checks"]["confirmatory"].items():
        desc = bool(r["spec"].get("descriptive"))
        d = r["diff"] if "diff" in r else r["diff_of_diffs"]
        if not chain_ok:
            label = "не выносится: сбой цепочки"
        elif desc:
            label = "описание (по правилу мощности вердикта нет)"
        else:
            label = r["verdict"]
        out[name] = {"label": label, "descriptive": desc, "diff": d, "ci95": r["ci95"], "ci_tost": r["ci_tost"],
                     "p": r["p_mcnemar_exact"] if "p_mcnemar_exact" in r else r["p_normal"], "n": r["n"],
                     "differs": r["differs"], "equivalent": r["equivalent"]}
    return out


def point_reading(lab):
    """Чтение одной парной проверки (точка орбиты против точки 1)."""
    if lab["label"] == DIFFERS:
        return "различие, доля решённых %s" % ("ниже" if lab["diff"] < 0 else "выше")
    if lab["label"] == EQUIV:
        return "в пределах ±порога интересного разницы нет"
    if lab["label"] == SMALL:
        return "отличие есть (доля %s), но меньше интересного" % ("ниже" if lab["diff"] < 0 else "выше")
    return lab["label"]


def repeats_of(res):
    """Какая проверка настройки заново повторяет проверку переноса настроек по построению.
    K3 повторяет K1 (K4 — K2), если второе условие пары у них одно и то же, а первые условия — близнецы
    (одна запись прогона, ключ twins разбора) и на всех общих сидах совпали бит в бит. Возвращает
    {имя: {"repeats": имя или None, "twin_declared": да/нет, "pairs": …, "identical": …}}."""
    tw = {frozenset((t["a"], t["b"])): t for t in res.get("twins", [])}
    conf = res["checks"]["confirmatory"]
    out = {}
    for ret, base in (("K3", "K1"), ("K4", "K2")):
        sr, sb = conf[ret]["spec"], conf[base]["spec"]
        t = tw.get(frozenset((sr["a"], sb["a"]))) if sr["b"] == sb["b"] else None
        full = t is not None and t["pairs"] > 0 and t["identical"] == t["pairs"]
        out[ret] = {"repeats": base if full else None, "twin_declared": t is not None,
                    "pairs": None if t is None else t["pairs"], "identical": None if t is None else t["identical"]}
    return out


def reading_of(labels, gates, repeats=None):
    """Чтение исхода по §6. Каждая строка — категория из закрытого списка плюс точки, к которым она относится."""
    repeats = repeats or {}
    if not gates["chain_ok"]:
        return {"status": "сбой цепочки: вердикты K1–K8 не выносятся, сначала ищется причина",
                "failed_controls": [k for k in ("V1", "V2", "V3", "V5") if not gates[k]["ok"]]}

    def pair(a, b, pa, pb):
        la, lb = labels[a], labels[b]
        pts = {pa: point_reading(la), pb: point_reading(lb)}
        if DIFFERS in (la["label"], lb["label"]):
            cat = "зависимость от точки орбиты подтверждена (первая проверка)"
            where = [p for p, l in ((pa, la), (pb, lb)) if l["label"] == DIFFERS]
        elif la["label"] == EQUIV and lb["label"] == EQUIV:
            cat = "в обеих точках эквивалентно: гипотеза зависимости в этом диапазоне опровергнута"
            where = [pa, pb]
        elif la["equivalent"] and lb["equivalent"]:
            cat = "в обеих точках отличие не больше интересного; хотя бы в одной оно есть"
            where = [p for p, l in ((pa, la), (pb, lb)) if l["label"] == SMALL]
        else:
            cat = "не установлено"
            where = []
        return {"category": cat, "points": where, "by_point": pts}

    out = {"status": "контроли цепочки пройдены"}
    out["iso (K1, K2)"] = pair("K1", "K2", "λ = 4", "λ = 1/4")
    ret = {}
    for name, pt in (("K3", "λ = 4"), ("K4", "λ = 1/4")):
        l = labels[name]
        rp = repeats.get(name) or {}
        if rp.get("repeats"):
            ret[pt] = ("настройка заново выбрала те же σ и α, что в точке 1: %s повторяет %s по построению (%d пар из %d "
                       "совпали бит в бит); отдельного ответа о настройке заново нет; ярлык тот же: %s"
                       % (name, rp["repeats"], rp["identical"], rp["pairs"], point_reading(l)))
        elif rp.get("twin_declared"):
            ret[pt] = ("условия записаны как близнецы, но бит в бит совпали %d пар из %d: счёт не воспроизвёлся, "
                       "чтение %s откладывается до выяснения причины" % (rp["identical"], rp["pairs"], name))
        elif l["label"] == EQUIV:
            ret[pt] = "после настройки заново уровень тот же (эквивалентно)"
        elif l["label"] == DIFFERS and l["diff"] < 0:
            ret[pt] = "общими σ и α уровень не возвращается (в пределах той же сетки и правила настройки)"
        elif l["label"] == DIFFERS:
            ret[pt] = "после настройки заново доля решённых выше, чем в точке 1"
        else:
            ret[pt] = point_reading(l)
    out["настройка заново (K3, K4)"] = ret
    out["diag (K5, K6)"] = pair("K5", "K6", "λ = 4", "λ = 1/4")
    inter = [(n, labels[n]) for n in ("K7", "K8")]
    live = [(n, l) for n, l in inter if not l["descriptive"]]
    if not live:
        weaker = "K7 и K8 без вердикта по правилу мощности: сравнение описанием, утверждение в реестр не ставится"
    elif any(l["label"] == DIFFERS and l["diff"] < 0 for _, l in live):
        weaker = "«слабее» подтверждено (первая проверка): у iso потеря больше"
    elif any(l["label"] == DIFFERS and l["diff"] > 0 for _, l in live):
        weaker = "различие обратного знака: у diag потеря больше"
    elif all(l["label"] == EQUIV for _, l in live):
        weaker = "эквивалентно: разности потерь у iso и diag в пределах порога интересного"
    else:
        weaker = "не установлено"
    out["iso против diag (K7, K8)"] = {"category": weaker,
                                       "by_check": {n: (l["label"], l["diff"]) for n, l in inter}}
    if not gates["V4"]["ok"]:
        out["оговорка V4"] = ("положительный контроль не дал «различие»: ярлык «эквивалентно» у K1–K8 не читается "
                              "как «разницы нет»")
    return out


def bet_outcome(rule, res, gates, labels):
    """Исход одной ставки: (1 / 0 / None, основание словами с числами из разбора)."""
    ch, kind = res["checks"], rule["kind"]

    def lab(name):
        return labels[name]

    if kind in ("label_down", "both_label", "any_label", "any_interaction_down") and not gates["chain_ok"]:
        return None, "вердикты не выносятся: сбой цепочки"
    if kind == "label_down":            # ярлык «различие» и разность долей ниже нуля
        l = lab(rule["check"])
        if l["descriptive"]:
            return None, "проверка ушла в описание по правилу мощности"
        return int(l["label"] == DIFFERS and l["diff"] < 0), "ярлык «%s», разность %+.4f" % (l["label"], l["diff"])
    if kind == "both_label":            # у всех перечисленных проверок ярлык равен заданному
        ls = [lab(c) for c in rule["checks"]]
        return int(all(l["label"] == rule["label"] for l in ls)), "ярлыки: " + ", ".join("«%s»" % l["label"] for l in ls)
    if kind == "any_label":             # хотя бы у одной проверки ярлык равен заданному (знак любой)
        ls = [lab(c) for c in rule["checks"]]
        return int(any(l["label"] == rule["label"] for l in ls)), "ярлыки: " + ", ".join("«%s»" % l["label"] for l in ls)
    if kind == "any_interaction_down":  # хотя бы у одной проверки с вердиктом ярлык «различие» и разность разностей ниже нуля
        live = [(c, lab(c)) for c in rule["checks"] if not lab(c)["descriptive"]]
        if not live:
            return None, "обе проверки ушли в описание по правилу мощности"
        return (int(any(l["label"] == DIFFERS and l["diff"] < 0 for _, l in live)),
                "; ".join("%s: «%s», %+.4f" % (c, l["label"], l["diff"]) for c, l in live))
    if kind == "gates_all":             # V1–V3 и V5 пройдены все
        return int(gates["chain_ok"]), ", ".join("%s: %s" % (k, "да" if gates[k]["ok"] else "НЕТ") for k in ("V1", "V2", "V3", "V5"))
    if kind == "positive_label":        # V4: ярлык «различие»
        return int(gates["V4"]["ok"]), "V4: «%s», разность %s" % (gates["V4"]["verdict"], gates["V4"]["diff"])
    if kind == "diff_at_most":          # разность долей во вторичном сравнении не выше заданной
        r = ch["secondary"][rule["check"]]
        return int(r["diff"] <= rule["value"]), "%s: разность %+.4f при границе %+.2f" % (rule["check"], r["diff"], rule["value"])
    if kind == "drift_signs":           # медиана сдвига ρ: знак задан, знаковый тест p ниже порога, в каждом условии
        parts, ok = [], True
        for cond, sign in rule["conds"]:
            s = res["conditions"][cond]
            m, p = s["drift_median"], s["drift_sign_test"]["p"]
            good = m is not None and ((m < 0) if sign < 0 else (m > 0)) and p < rule["p"]
            ok = ok and good
            parts.append("%s: медиана %s, p %.3g" % (cond, "нет" if m is None else "%+.4f" % m, p))
        return int(ok), "; ".join(parts)
    if kind == "adapt_between":         # медиана показателя подстройки строго между границами, в каждой точке
        parts, ok = [], True
        for name in rule["checks"]:
            r = ch["adapt"].get(name)
            if r is None:
                return None, "нет показателя подстройки «%s»" % name
            ok = ok and (rule["lo"] < r["index_median"] < rule["hi"])
            parts.append("%s: %.4f" % (name, r["index_median"]))
        return int(ok), "; ".join(parts) + " при границах %g и %g" % (rule["lo"], rule["hi"])
    if kind == "best_not_worse":        # лучшее по доле (при равенстве — первое в списке): низ интервала 95 % выше границы
        rs = [(c, ch["secondary"][c]) for c in rule["checks"]]
        best = max(rs, key=lambda cr: cr[1]["share_a"])   # max берёт первое из равных
        c, r = best
        return int(r["ci95"][0] > rule["value"]), "лучшее — %s (%s, доля %.4f): интервал 95 %% разности %+.4f…%+.4f при границе %+.2f" % (
            c, r["spec"]["a"], r["share_a"], r["ci95"][0], r["ci95"][1], rule["value"])
    raise ValueError("неизвестный вид правила: " + kind)


def evaluate(bets, res):
    gates = gates_of(res)
    labels = labels_of(res, gates["chain_ok"])
    repeats = repeats_of(res)
    reading = reading_of(labels, gates, repeats)
    rows = []
    for b in bets["bets"]:
        o, why = bet_outcome(b["rule"], res, gates, labels)
        rows.append({"id": b["id"], "text": b["text"], "p": b["p"], "outcome": o, "basis": why})
    played = [r for r in rows if r["outcome"] is not None]
    brier = None if not played else round(sum((r["p"] - r["outcome"]) ** 2 for r in played) / len(played), 6)
    return {"script": "experiments/2026-12-07_ORBIT-01/outcome_orbit.py", "stage": res["stage"],
            "T": res["params"]["T"], "alpha_per_confirmatory": res["alpha_per_confirmatory"],
            "gates": gates, "labels": labels, "repeats": repeats, "reading": reading, "bets": rows,
            "bets_played": len(played), "bets_brier": brier}


def write_md(path, out):
    g = out["gates"]
    md = ["# ORBIT-01, %s: исход по правилам до данных" % out["stage"], "",
          "Сгенерировано `outcome_orbit.py` из разбора; руками не правится. Порог «решено» T = %g." % out["T"], "",
          "## Контроли", "", "| контроль | итог | основание |", "|---|---|---|",
          "| V1, точные тождества | %s | прошло %d из %d%s |" % ("да" if g["V1"]["ok"] else "НЕТ", g["V1"]["passed"], g["V1"]["checks"],
                                                           "" if not g["V1"]["failed"] else "; не прошли: " + ", ".join(g["V1"]["failed"]))]
    for k in ("V2", "V3"):
        md.append("| %s, контроль цепочки | %s | p = %s при уровне %s; разность %s |" % (
            k, "да" if g[k]["ok"] else "НЕТ", "нет" if g[k]["p"] is None else "%.3g" % g[k]["p"], g[k]["alpha"], g[k]["diff"]))
    md.append("| V5, условия разные | %s | прошло %d из %d%s |" % ("да" if g["V5"]["ok"] else "НЕТ", g["V5"]["passed"], g["V5"]["checks"],
                                                              "" if not g["V5"]["failed"] else "; не прошли: " + ", ".join(g["V5"]["failed"])))
    md.append("| V4, положительный контроль | %s | ярлык «%s», разность %s |" % ("да" if g["V4"]["ok"] else "НЕТ", g["V4"]["verdict"], g["V4"]["diff"]))
    md += ["", "Цепочка: **%s**." % ("контроли пройдены" if g["chain_ok"] else "СБОЙ — вердикты K1–K8 не выносятся"), "",
           "## Проверки с вердиктом", "", "| проверка | n | разность | p | интервал 95 % | интервал вердикта | ярлык |", "|---|---|---|---|---|---|---|"]
    for k in sorted(out["labels"]):
        l = out["labels"][k]
        md.append("| %s | %d | %+.4f | %.3g | %+.3f…%+.3f | %+.3f…%+.3f | %s |" % (
            k, l["n"], l["diff"], l["p"], l["ci95"][0], l["ci95"][1], l["ci_tost"][0], l["ci_tost"][1], l["label"]))
    md += ["", "## Чтение исхода (§6 правил)", ""]
    for k, v in out["reading"].items():
        md.append("- **%s**: %s" % (k, v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)))
    md += ["", "## Ставки (§7 правил)", "", "| № | ставка | вероятность | исход | основание |", "|---|---|---|---|---|"]
    for r in out["bets"]:
        md.append("| %s | %s | %s | %s | %s |" % (r["id"], r["text"], ("%g" % r["p"]).replace(".", ","),
                                                "не разыгрывается" if r["outcome"] is None else ("сбылась" if r["outcome"] else "не сбылась"), r["basis"]))
    md += ["", "Разыграно ставок: %d; Брайер по ним: %s." % (out["bets_played"], "нет" if out["bets_brier"] is None else ("%.4f" % out["bets_brier"]).replace(".", ",")), ""]
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(md))


def main():
    if len(sys.argv) != 5:
        print(__doc__)
        return 2
    bets = json.load(open(sys.argv[1], encoding="utf-8"))
    res = json.load(open(sys.argv[2], encoding="utf-8"))
    out = evaluate(bets, res)
    with open(sys.argv[3], "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1, sort_keys=True)
    write_md(sys.argv[4], out)
    print("исход: цепочка %s; ставок разыграно %d из %d" % ("пройдена" if out["gates"]["chain_ok"] else "СБОЙ",
                                                           out["bets_played"], len(out["bets"])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
