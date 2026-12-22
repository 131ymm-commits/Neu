"""FMM-01 р3 проверяющего (этап «пилот»), ворота 5: мутанты кода, который считает вердикты и числа пилота, — fmm/pilot.py
(коммит f5a74aa8; код вердиктов П1, П2а, П3а, сводки П2б/П2в, П3б, П4, check_out, km_loop, печать итога и код выхода — ERRORS № 442).
Каждый мутант — одна механическая правка: (id, старый текст, новый текст, строка, что меняет). Старый текст входит в файл ровно один раз.
Написаны до чтения чего-либо о мутантах автора (у автора в предмете файлов мутантов нет)."""
M = [
    # --- check_out (строки 49–58)
    ("C01", '"best": rep["best"]["rank"]', '"best": rep["current"]["rank"]', 56, "лучшая → текущая схема"),
    ("C02", '"traj": [(r, f) for r, f, _ in rep["trajectory"]]', '"traj": [(f, r) for r, f, _ in rep["trajectory"]]', 57, "трасса (ранг, flip) переставлена"),
    ("C03", 'round(S_["flips"] / S_["sec"], 1)', 'round(S_["tries"] / S_["sec"], 1)', 58, "скорость по итерациям, а не по flip"),
    ("C04", 'return {"ok": rep["ok"], "best"', 'return {"ok": rep["ok"] or rep["best"]["rank"] > 0, "best"', 56, "ослабление ok"),
    # --- П1 (73–92)
    ("A01", 'o, 1800)); meta[k] = (kind, seed, o)', 'o, 10)); meta[k] = (kind, seed, o)', 79, "таймаут пути П1 10 с"),
    ("A02", 'if r == 23), None)', 'if r <= 23), None)', 83, "итерации до 23: ранг ≤ 23"),
    ("A03", '"reached_23": sum(1 for r in v if r.get("ok") and r.get("best") == 23)', '"reached_23": sum(1 for r in v if r.get("best") == 23)', 86, "дошли до 23 без правды"),
    ("A04", 'r.get("best", 99) <= 24)', 'r.get("best", 99) < 24)', 87, "≤ 24 → < 24"),
    ("A05", '"reached_24_or_less": sum(1 for r in v if r.get("ok") and r.get("best", 99) <= 24)', '"reached_24_or_less": sum(1 for r in v if r.get("best", 99) <= 24)', 87, "≤ 24 без правды"),
    ("A06", '"iters_to_23_sorted": sorted(r["iters_to_23"]', '"iters_to_23_sorted": list(r["iters_to_23"]', 88, "список не отсортирован"),
    ("A07", 'truth = all(r.get("ok") and r["rc"] == 0 for r in runs)\n    crit = {"rule": "шаг KM', 'truth = all(r.get("ok") for r in runs)\n    crit = {"rule": "шаг KM', 89, "П1: правда без кода выхода"),
    ("A08", 'summ["walk1"]["reached_23"] >= 90)}', 'summ["walk1"]["reached_23"] > 90)}', 91, "≥ 90 → > 90"),
    ("A09", '"truth": truth, "passed": None if DRY else (truth and summ', '"truth": truth, "passed": (truth and summ', 91, "П1: критерий и в сухом прогоне"),
    # --- П2 (95–111)
    ("B01", 'o, seconds + 600)); meta[k] = (fmt, seed, tgt, o)', 'o, seconds)); meta[k] = (fmt, seed, tgt, o)', 101, "таймаут пула = предел"),
    ("B02", 'truth = all(r.get("ok") and r["rc"] == 0 for r in runs)\n    crit = {"rule": "форматы', 'truth = all(r.get("ok") for r in runs)\n    crit = {"rule": "форматы', 107, "П2: правда без кода выхода"),
    ("B03", 'if must else None)}', 'if must else True)}', 110, "П2 без цели → passed True"),
    ("B04", 'all(r.get("best") == MUST[r["format"]] for r in must)', 'all(r.get("best") <= MUST[r["format"]] for r in must)', 110, "== → <= (рекорд ниже известного)"),
    ("B05", 'all(r.get("best") == MUST[r["format"]] for r in must)', 'any(r.get("best") == MUST[r["format"]] for r in must)', 110, "all → any"),
    # --- min_rank_at, П3а (114–140)
    ("D01", 'if f <= T: best = r', 'if f < T: best = r', 117, "граница T строго"),
    ("D02", 'def med(v): v = sorted(v);', 'def med(v): v = list(v);', 134, "медиана без сортировки"),
    ("D03", 'return (v[(len(v) - 1) // 2] + v[len(v) // 2]) / 2 if v else None', 'return v[len(v) // 2] if v else None', 134, "верхняя медиана"),
    ("D04", 'with_, without = [r["best"] for r in runs if r["L"] > 0', 'with_, without = [r["current"] for r in runs if r["L"] > 0', 135, "с плюсами — текущая, а не лучшая"),
    ("D05", 'len(with_) == 10 and len(without) == 10 and ', '', 139, "без проверки числа прогонов"),
    ("D06", 'med(with_) < med(without))}', 'med(with_) <= med(without))}', 139, "< → <="),
    ("D07", 'o, 3600)); meta[k] = (L, seed, o)', 'o, 30)); meta[k] = (L, seed, o)', 127, "таймаут П3а 30 с"),
    ("D08", 'for T in (10**4, 10**5, 10**6, 10**7, 10**8)}', 'for T in (10**4, 10**5, 10**6, 10**7)}', 131, "без точки 10⁸"),
    ("D09", 'truth = all(r.get("ok") and r["rc"] == 0 for r in runs)\n    crit = {"rule": "медиана', 'truth = all(r.get("ok") for r in runs)\n    crit = {"rule": "медиана', 136, "П3а: правда без кода выхода"),
    # --- П3б (143–203)
    ("E01", 'truth = all(r.get("ok") for r in runs)\n    return {"format"', 'truth = any(r.get("ok") for r in runs)\n    return {"format"', 200, "П3б: all → any"),
    ("E02", '"summary": {c: sorted(r.get("best") for r in runs if r.get("code") == c)', '"summary": {c: [r.get("best") for r in runs if r.get("code") == c]', 202, "сводка П3б не отсортирована"),
    ("E03", '"rule": "описательно; все схемы обоих кодов прошли нашу правду", "truth": truth, "passed": truth}', '"rule": "описательно; все схемы обоих кодов прошли нашу правду", "truth": truth, "passed": None}', 203, "П3б passed = None"),
    ("E04", 'if rank < best: best, best_file = rank, cur', 'if rank <= best: best, best_file = rank, cur', 163, "KM: при равном ранге берётся новая схема"),
    ("E05", 'S.check_z2_random(terms, n, m, p) and len(allt) == best', 'S.check_z2_random(terms, n, m, p) and len(terms) == best', 170, "KM: сверка ранга по ненулевым"),
    # --- П4 (206–217)
    ("F01", 'truth = all(r.get("ok") and r["rc"] == 0 for r in runs)\n    return {"runs": runs, "criterion": {"rule": "описательно; все схемы прошли правду"', 'truth = all(r.get("ok") for r in runs)\n    return {"runs": runs, "criterion": {"rule": "описательно; все схемы прошли правду"', 216, "П4: правда без кода выхода"),
    ("F02", '10**15, 0, kind, 0, seconds], o, seconds + 600))', '10**15, 0, kind, 0, 0], o, seconds + 600))', 212, "П4 без предела времени"),
    # --- main: печать итога и код выхода (226–238), ERRORS № 442
    ("G01", '{True: "прошёл", False: "НЕ прошёл", None:', '{True: "НЕ прошёл", False: "прошёл", None:', 237, "печать: метки переставлены"),
    ("G02", '"не оценивается (сухой прогон)"}[c["passed"]])', '"не оценивается (сухой прогон)"}[c["truth"]])', 237, "печать: truth вместо passed"),
    ("G03", 'sys.exit(0 if c["truth"] else 1)', 'sys.exit(0 if c["passed"] else 1)', 238, "выход по passed"),
    ("G04", 'sys.exit(0 if c["truth"] else 1)', 'sys.exit(0)', 238, "выход всегда 0"),
    ("G05", 'res["dry"] = DRY', 'res["dry"] = False', 235, "в json dry всегда false"),
    ("G06", 'a = ap.parse_args(); DRY = a.dry', 'a = ap.parse_args(); DRY = False', 226, "--dry не действует"),
]
