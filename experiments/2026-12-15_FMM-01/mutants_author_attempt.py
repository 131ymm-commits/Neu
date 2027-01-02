"""Мутанты автора кода для attempt.py и attempt_verdict.py (FMM-01, попытка; ворота 5). Каждый — одна механическая правка:
(id, файл, что ломает, было, стало). Слова автора: «хм умножение больших матриц. давай пробовать».
Запуск: python3 mutants_author_attempt.py — копия трёх файлов во временную папку (fmm/ — ссылкой), по мутанту — моя самопроверка
test_attempt_verdict.py."""
M = [
("M01", "attempt.py", "сиды C совпали с B", '"C": 8001', '"C": 7001'),
("M02", "attempt.py", "сдвиг сухого прогона 80 000", "DRY_SHIFT = 90000", "DRY_SHIFT = 80000"),
("M03", "attempt.py", "сухой прогон — три сида", "for x in s][:2] if dry else s", "for x in s][:3] if dry else s"),
("M04", "attempt.py", "части перекрываются", "(part + 1) * len(v) // parts]", "(part + 1) * len(v) // parts + 1]"),
("M05", "attempt.py", "часть = parts допустима", "if not 0 <= part < parts:", "if not 0 <= part <= parts:"),
("M06", "attempt.py", "вызовов ровно 10⁴ — пропущено", "if calls >= CALLS_MAX:", "if calls > CALLS_MAX:"),
("M07", "attempt.py", "сухой прогон пилота не в занятых", "used = PILOT | {s + 90000 for s in PILOT}", "used = PILOT"),
("M08", "attempt.py", "повторы сидов не ловятся", "if len(set(every)) != len(every) or used & set(every):", "if used & set(every):"),
("M09", "attempt.py", "число вызовов — только по лестницам", 'calls = max(P["budget"] // P["chunk"], P["ladders"] * 7)', 'calls = P["ladders"] * 7'),
("M10", "attempt.py", "сухой прогон на настоящем бюджете", "P = X.DRYP if a.dry else X.REAL", "P = X.REAL"),
("M11", "attempt.py", "имя части по числу частей", 'name = f"att_{a.branch}_{a.part}"', 'name = f"att_{a.branch}_{a.parts}"'),
("M12", "attempt.py", "сбой прогона не валит правду части", 'summ["truth"] = summ["truth"] and len(good) == len(recs)', 'summ["truth"] = summ["truth"]'),
("M13", "attempt.py", "сухая часть помечена несухой", '"dry": a.dry, "params": P', '"dry": False, "params": P'),
("M14", "attempt.py", "сухой прогон на сидах теста", "seeds = seeds_of(a.branch, a.part, a.parts, dry=a.dry)", "seeds = seeds_of(a.branch, a.part, a.parts)"),
("M15", "attempt.py", "main без проверки сидов", "    check_disjoint()\n    P = X.DRYP", "    P = X.DRYP"),
("M16", "attempt.py", "main без замка N_ARM", "    if N_ARM is None:\n        print(\"N_ARM не задан — задание остановлено\"); sys.exit(1)\n", ""),
("V01", "attempt_verdict.py", "цель 48", "TARGET = 47", "TARGET = 48"),
("V02", "attempt_verdict.py", "хвост Фишера без x1", "for k in range(x1, min(K, n1) + 1)", "for k in range(x1 + 1, min(K, n1) + 1)"),
("V03", "attempt_verdict.py", "хвост Фишера без верхнего края", "for k in range(x1, min(K, n1) + 1)", "for k in range(x1, min(K, n1))"),
("V04", "attempt_verdict.py", "центр Уилсона z²/n", "c = (p + z * z / (2 * n)) / (1 + z * z / n)", "c = (p + z * z / n) / (1 + z * z / n)"),
("V05", "attempt_verdict.py", "Ньюкомб: нижний — по нижнему краю базы", "d - math.sqrt((p1 - l1) ** 2 + (u0 - p0) ** 2)", "d - math.sqrt((p1 - l1) ** 2 + (p0 - l0) ** 2)"),
("V06", "attempt_verdict.py", "z двусторонний", "inv_cdf(1 - alpha)", "inv_cdf(1 - alpha / 2)"),
("V07", "attempt_verdict.py", "p строго меньше α", '"подтверждено" if p <= alpha', '"подтверждено" if p < alpha'),
("V08", "attempt_verdict.py", "без поля dry — годна", 'if d.get("dry") is not False:', 'if d.get("dry"):'),
("V09", "attempt_verdict.py", "повтор сида не ловится", "    if len(seeds) != len(set(seeds)):\n        why.append(\"сид повторён\")\n", ""),
("V10", "attempt_verdict.py", "итераций больше бюджета — годно", 'r.get("iters") != BUDGET', 'r.get("iters") < BUDGET'),
("V11", "attempt_verdict.py", "правда без поля — годна", 'r.get("truth") is not True', 'r.get("truth") is False'),
("V12", "attempt_verdict.py", "ветвь прогона не сверяется", ' or r.get("branch") != branch:', ':'),
("V13", "attempt_verdict.py", "Т2 против E", '("Т2", "B", "A")', '("Т2", "B", "E")'),
("V14", "attempt_verdict.py", "порча базы не гасит тест", 'if ax["no_data"] or ay["no_data"] or', 'if ax["no_data"] or'),
("V15", "attempt_verdict.py", "кандидат ≤ 47", 'r.get("best", 99) <= 46', 'r.get("best", 99) <= 47'),
("V16", "attempt_verdict.py", "кандидат без правды", ' <= 46 and r.get("truth") is True]', ' <= 46]'),
("V17", "attempt_verdict.py", "уровень серии без Бонферрони", 'len(TESTS) * alpha', 'alpha'),
("V18", "attempt_verdict.py", "уровень 0,5 допустим", "not 0 < alpha < 0.5", "not 0 < alpha <= 0.5"),
("V19", "attempt_verdict.py", "медиана — среднее", '"median_best": statistics.median(best)', '"median_best": statistics.mean(best)'),
("V20", "attempt_verdict.py", "≤ 48 — по цели", '"le48": sum(x <= 48 for x in best)', '"le48": sum(x <= TARGET for x in best)'),
("V21", "attempt_verdict.py", "Уилсон: полуширина z²/(4n)", "z * z / (4 * n * n)", "z * z / (4 * n)"),
("V22", "attempt_verdict.py", "Ньюкомб: верхний — по верхнему краю базы", "d + math.sqrt((u1 - p1) ** 2 + (p0 - l0) ** 2)", "d + math.sqrt((u1 - p1) ** 2 + (u0 - p0) ** 2)"),
("V23", "attempt_verdict.py", "ветвь части не сверяется", '        if d.get("branch") != branch:\n            why.append', '        if False:\n            why.append'),
("V24", "attempt_verdict.py", "Т3 наоборот: E > D", '("Т3", "D", "E")', '("Т3", "E", "D")'),
]

if __name__ == "__main__":
    import os, shutil, subprocess, sys, tempfile, concurrent.futures as cf
    HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
    FILES = ("attempt.py", "attempt_verdict.py", "test_attempt_verdict.py")
    src = {f: open(os.path.join(HERE, f), encoding="utf-8").read() for f in FILES}
    env = dict(os.environ, OMP_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1")

    def one(m):
        mid, f, note, a, b = m
        if src[f].count(a) != 1: return mid, "НЕ ПРИМЕНИМ", note
        d = tempfile.mkdtemp(); e = os.path.join(d, "e", "x"); os.makedirs(e); os.symlink(os.path.join(ROOT, "fmm"), os.path.join(d, "fmm"))
        for g in FILES:
            open(os.path.join(e, g), "w", encoding="utf-8").write(src[g].replace(a, b) if g == f else src[g])
        try:
            r = subprocess.run([sys.executable, os.path.join(e, "test_attempt_verdict.py")], cwd=e, env=env, capture_output=True, text=True, timeout=100)
            alive = r.returncode == 0 and "всё прошло" in r.stdout  # тихий выход с кодом 0 до конца самопроверки — не «жив»
        except subprocess.TimeoutExpired:
            alive = False
        shutil.rmtree(d, ignore_errors=True)
        return mid, "жив" if alive else "убит", note
    with cf.ThreadPoolExecutor(4) as ex:
        res = list(ex.map(one, M))
    for r in res: print(*r, sep=" | ")
    k = sum(r[1] == "убит" for r in res); na = sum(r[1] == "НЕ ПРИМЕНИМ" for r in res)
    print(f"ИТОГ: мутантов {len(res)}, не применимы {na}; моя самопроверка убила {k}")
