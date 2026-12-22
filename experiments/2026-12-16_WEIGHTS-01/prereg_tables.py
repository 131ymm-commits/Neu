"""WEIGHTS-01: таблицы PREREG по пилоту — проходы критериев по типам дней, запасы законов, мощность «тест и повтор», уровни, биты.

Слова автора: «у нас есть результат. Веса. Есть матиматика. Формула или что то еще. Как меняются веса и как они соответствуют друг другу.»
Вход: verdict_all.json (verdict.py --all по цепочке пилота) и null_z6.json. Выход — таблица в stdout и json (--out).
- Тип дня — поле grows_in_pair пары (рост мозга за день или нет).
- Вероятность прохода в день типа t — среднее Джеффриса (k + ½)/(n + 1); рядом — k/n.
- Мощность «держится» (тест и повтор) для пары типов (t1, t2) — произведение вероятностей дня. Дни считаются независимыми — не проверялось.
- Уровень обоих дней — α²: под нулём проходы дней считаются независимыми (разные сдвиги весов) — не проверялось.
- Биты — log₂(мощность / α²). У З6 α на день — null_z6.json, поле alpha_day_rule (1/B); если его нет, у З6 уровня нет.
Запуск: python3 prereg_tables.py verdict_all.json null_z6.json [--out файл.json]; --selftest — заглушка с известными числами.
"""
import json, math, sys

LAWS = ("З1", "З2", "З3", "З4", "З5", "З6")
TYPES = (False, True)  # без роста, рост


def jeff(k, n):
    return (k + 0.5) / (n + 1)


def margin(name, v):
    """Запас закона в его единицах (> 0 — прошёл с запасом; None — нет числа)."""
    try:
        if name == "З1": return min(v["kid"], v["twin"]) - 4.3
        if name == "З2": return -max(v["kid"], v["twin"])  # число выборок знаков не ниже наблюдения: нужно 0
        if name == "З3": return min(v[w] - 0.5 - math.sqrt(math.log(1e4) / (2 * v[w + "_n"])) for w in ("kid", "twin"))
        if name == "З4": return -3.719 - v["kid"]
        if name == "З5": return v["point"] - 3.719 * v["sd"]
        if name == "З6": return min(1 - v[w] / (0.8 * min(v[w + "_gauss"], v[w + "_shuf"])) for w in ("kid", "twin"))
    except (TypeError, KeyError, ZeroDivisionError):
        return None
    return None


def tables(vd, nz):
    pairs = vd["pairs"]; names = list(pairs[0]["items"])
    a6 = nz.get("alpha_day_rule")
    out = {"n_pairs": len(pairs), "types": {str(t): sum(p["grows_in_pair"] is t for p in pairs) for t in TYPES}, "rows": {}}
    for n in names:
        per = [{"k": p["k"], "day_b": p["day_b"], "grows": p["grows_in_pair"], "pass": p["items"][n]["pass"],
                "margin": margin(n, p["items"][n]["values"]) if n in LAWS else None} for p in pairs]
        row = {"days": per}
        for t in TYPES:
            ks = [x for x in per if x["grows"] is t]
            k = sum(x["pass"] is True for x in ks)
            row[f"type_{t}"] = {"k": k, "n": len(ks), "raw": (k / len(ks) if ks else None), "jeff": jeff(k, len(ks))}
        k = sum(x["pass"] is True for x in per)
        row["all"] = {"k": k, "n": len(per), "raw": k / len(per), "jeff": jeff(k, len(per))}
        alpha = pairs[0]["items"][n]["alpha"] if n != "З6" else a6
        row["alpha_day"] = alpha
        row["power_both"] = {f"{t1}-{t2}": row[f"type_{t1}"]["jeff"] * row[f"type_{t2}"]["jeff"] for t1 in TYPES for t2 in TYPES}
        if n in LAWS and alpha:
            row["alpha_both"] = alpha ** 2
            row["bits"] = {k2: math.log2(pw / alpha ** 2) for k2, pw in row["power_both"].items()}
        ms = [x["margin"] for x in per if x["margin"] is not None]
        row["margin_min"] = min(ms) if ms else None
        out["rows"][n] = row
    laws_with_level = [n for n in LAWS if n in out["rows"] and out["rows"][n].get("alpha_both")]
    out["series_alpha_both"] = sum(out["rows"][n]["alpha_both"] for n in laws_with_level)
    out["laws_with_level"] = laws_with_level
    return out


def show(t):
    print(f"пар: {t['n_pairs']}; без роста {t['types']['False']}, с ростом {t['types']['True']}")
    print("критерий | без роста k/n (Дж.) | рост k/n (Дж.) | все | α дня | мощность обоих: нн, нр, рн, рр | биты нн, рр | наим. запас")
    for n, r in t["rows"].items():
        a, b, c = r["type_False"], r["type_True"], r["all"]
        pw = r["power_both"]; bits = r.get("bits")
        print(f"{n} | {a['k']}/{a['n']} ({a['jeff']:.3f}) | {b['k']}/{b['n']} ({b['jeff']:.3f}) | {c['k']}/{c['n']} | "
              f"{('%.3g' % r['alpha_day']) if r['alpha_day'] else '—'} | " + ", ".join(f"{pw[k]:.3f}" for k in ("False-False", "False-True", "True-False", "True-True"))
              + " | " + (f"{bits['False-False']:.2f}, {bits['True-True']:.2f}" if bits else "—") + " | "
              + (f"{r['margin_min']:.4g}" if r["margin_min"] is not None else "—"))
    print(f"законы с уровнем: {', '.join(t['laws_with_level'])}; уровень серии (сумма α² по ним): {t['series_alpha_both']:.3g}")


def selftest():
    def item(p, vals, alpha): return {"pass": p, "values": vals, "alpha": alpha}
    vals1 = {"kid": 5.0, "twin": 6.0}
    pairs = []
    for k, (g, p1, p4) in enumerate([(False, True, True), (False, True, False), (True, False, True), (False, True, True)], start=1):
        pairs.append({"k": k, "day_b": k, "grows_in_pair": g, "items": {
            "З1": item(p1, vals1 if p1 else {"kid": 4.0, "twin": 6.0}, 9.7e-5),
            "З4": item(p4, {"kid": -5.0 if p4 else -1.0}, 1e-4),
            "З6": item(True, {"kid": 10., "twin": 10., "kid_gauss": 50., "twin_gauss": 40., "kid_shuf": 45., "twin_shuf": 60.}, None),
            "П2": item(True, {"kid": 200}, None)}})
    t = tables({"pairs": pairs}, {"alpha_day_rule": 5e-4})
    r = t["rows"]
    assert t["types"] == {"False": 3, "True": 1}
    assert (r["З1"]["type_False"]["k"], r["З1"]["type_False"]["n"], r["З1"]["type_True"]["k"]) == (3, 3, 0)
    assert abs(r["З1"]["type_False"]["jeff"] - 3.5 / 4) < 1e-15 and abs(r["З1"]["type_True"]["jeff"] - 0.5 / 2) < 1e-15
    assert abs(r["З1"]["power_both"]["False-True"] - 3.5 / 4 * 0.25) < 1e-15
    assert abs(r["З1"]["bits"]["False-False"] - math.log2((3.5 / 4) ** 2 / 9.7e-5 ** 2)) < 1e-9
    assert abs(r["З1"]["margin_min"] - (4.0 - 4.3)) < 1e-12
    assert (r["З4"]["type_False"]["k"], r["З4"]["type_True"]["k"]) == (2, 1) and abs(r["З4"]["margin_min"] - (-3.719 + 1.0)) < 1e-12
    assert abs(r["З6"]["alpha_both"] - 2.5e-7) < 1e-20 and abs(r["З6"]["margin_min"] - (1 - 10 / 32)) < 1e-12
    assert "bits" not in r["П2"] and r["П2"]["margin_min"] is None
    assert t["laws_with_level"] == ["З1", "З4", "З6"] and abs(t["series_alpha_both"] - (9.7e-5 ** 2 + 1e-8 + 2.5e-7)) < 1e-18
    t2 = tables({"pairs": pairs}, {"alpha_day_rule": None})
    assert "alpha_both" not in t2["rows"]["З6"] and t2["laws_with_level"] == ["З1", "З4"]
    assert margin("З2", {"kid": 0, "twin": 3, "kid_B": 199, "twin_B": 199}) == -3
    assert abs(margin("З3", {"kid": 0.6, "twin": 0.7, "kid_n": 1000, "twin_n": 1000}) - (0.1 - math.sqrt(math.log(1e4) / 2000))) < 1e-12
    assert abs(margin("З5", {"point": 0.02, "sd": 0.001}) - (0.02 - 0.003719)) < 1e-12
    assert margin("З1", {"kid": None, "twin": 5.0}) is None
    print("ИТОГ: всё прошло")


def main(argv):
    if argv[:1] == ["--selftest"]:
        return selftest()
    out = None
    if "--out" in argv:
        i = argv.index("--out"); out = argv[i + 1]; argv = argv[:i] + argv[i + 2:]
    t = tables(json.load(open(argv[0], encoding="utf-8")), json.load(open(argv[1])))
    show(t)
    if out:
        json.dump(t, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main(sys.argv[1:])
