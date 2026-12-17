"""Мутанты автора кода для fmm/escape.py после р4 (FMM-01, П5; ворота 5). Каждый — одна механическая правка: (id, что ломает, было, стало).
Запуск: python3 mutants_author_p5.py ПАПКА_С_fmm (копия fmm/ с escape.py, test_escape.py, test_escape_r4.py) — по мутанту: моя самопроверка / копия его теста."""
M = [
("P01", "остаток фаз — первой", "T = [total // k] * (k - 1) + [total - (total // k) * (k - 1)]", "T = [total - (total // k) * (k - 1)] + [total // k] * (k - 1)"),
("P02", "фазы — округление, а не целая часть", "T = [total // k] * (k - 1) + [total - (total // k) * (k - 1)]", "T = [round(total / k)] * (k - 1) + [total - round(total / k) * (k - 1)]"),
("P03", "оценка итераций — по секундам, а не по flip", "round(tries * hit[0][0] / flips)", "round(tries * hit[0][1] / flips)"),
("P04", "flip в вызове — последнее попадание, а не первое", '"flips_in_call": hit[0][0],', '"flips_in_call": hit[-1][0],'),
("P05", "порог 48 без внешних слагаемых", "if len(outs) + rk <= 48]", "if rk <= 48]"),
("P06", "flip до вызова — итерации", '"flips_before": self.r["flips"]', '"flips_before": self.r["iters"]'),
("P07", "счёт flip — итерациями", 'self.r["flips"] += res["summ"]["flips"]', 'self.r["flips"] += res["summ"]["tries"]'),
("P08", "контрольная точка: изолирована при ≤ 1 паре", 'cp = [c["cur_pairs"] == 0 for c in self.r["calls"]]', 'cp = [c["cur_pairs"] <= 1 for c in self.r["calls"]]'),
("P09", "доля точек — знаменатель + 1", 'sum(cp) / len(cp) if cp else None', 'sum(cp) / (len(cp) + 1) if cp else None'),
("P10", "блуждание: каждый кусок — от старта", 'steps, cur, os.path.join(work, f"{tag}', 'steps, start, os.path.join(work, f"{tag}'),
("P11", "блуждание: k не растёт", """used += steps; k += 1
    return cur, k""", """used += steps
    return cur, k"""),
("P12", "блуждание: последний кусок не урезан", "steps = min(chunk, total - used)", "steps = chunk"),
("P13", "B: каждое блуждание — от текущей", 'walk(R, exe, s, per, P["chunk"], None, k, work, "B", runner)', 'walk(R, exe, s, per, P["chunk"], (cur if _ else None), k, work, "B", runner)'),
("P14", "B: счётчик k с нуля у каждого блуждания", 'cur, k = walk(R, exe, s, per, P["chunk"], None, k, work, "B", runner)', 'cur, _k = walk(R, exe, s, per, P["chunk"], None, 0, work, "B", runner)'),
("P15", "B: бюджет блуждания + 1", 'per = P["budget"] // P["walks"]', 'per = P["budget"] // P["walks"] + 1'),
("P16", "лучшая лестницы: при ничьей — первая", "if out is None or len(t) <= len(out): out = t", "if out is None or len(t) < len(out): out = t"),
("P17", "лучшая лестницы — по всем лестницам", "for c in R.full[n0:]:", "for c in R.full:"),
("P18", "лучшая лестницы — только лучшие вызовов", "        for t in c:\n", "        for t in c[:1]:\n"),
("P19", "D: итерации пропуска теряются", 'R.r["skipped_phases"] += 1; carry += T; continue', 'R.r["skipped_phases"] += 1; continue'),
("P20", "D: перенос не обнуляется", 'R.r["carried_iters"] += carry; carry = 0', 'R.r["carried_iters"] += carry'),
("P21", "D: следующая лестница — от школьной", "cur = list(lb)  # следующая лестница", "cur = S.standard(*FULL)  # следующая лестница"),
("P22", "D: следующая лестница — от текущей", "cur = list(lb)  # следующая лестница", "cur = list(cur)  # следующая лестница"),
("P23", "D: конец — по лучшей, а не по последней текущей", """от лучшей этой
    return R.done(R.cur_last)""", """от лучшей этой
    return R.done(R.best)"""),
("P24", "E: лестница — весь бюджет", 'R = Run("E", s); per = P["budget"] // P["ladders"]', 'R = Run("E", s); per = P["budget"]'),
("P25", "E: лестница — от школьной (None)", 'walk(R, exe, s, per, P["chunk"], list(cur), k, work, "E", runner)', 'walk(R, exe, s, per, P["chunk"], None, k, work, "E", runner)'),
("P26", "E: счётчик k с нуля у каждой лестницы", '_, k = walk(R, exe, s, per, P["chunk"], list(cur), k, work, "E", runner)', '_, _k = walk(R, exe, s, per, P["chunk"], list(cur), 0, work, "E", runner)'),
("P27", "E: конец — по лучшей лестницы", """cur = list(lb)
    return R.done(R.cur_last)""", """cur = list(lb)
    return R.done(cur)"""),
("P28", "медиана с цензурой: не дошедшие — 0", "math.inf if x is None else x", "0 if x is None else x"),
("P29", "медиана с цензурой: бесконечность вместо None", "return None if math.isinf(m) else m", "return m"),
("P30", "доля дошедших — от числа дошедших", '"frac_reached48": sum(f is not None for f in f48) / len(recs)', '"frac_reached48": sum(f is not None for f in f48) / max(1, sum(f is not None for f in f48))'),
("P31", "медиана flip — без flip в вызове", 'f["flips_before"] + f["flips_in_call"]', 'f["flips_before"]'),
("P32", "main: замок flip.c не проверяется", "if sha != FLIP_SHA: print(", "if False and sha != FLIP_SHA: print("),
("P33", "литерал замка — другой", 'c85011"  # fmm/flip.c', 'c85012"  # fmm/flip.c'),
("P34", "сиды E задевают D", '"E": range(5041, 5051)', '"E": range(5040, 5050)'),
("P35", "сухой прогон — 3 сида", "for s in SEEDS[a.branch]][:2]", "for s in SEEDS[a.branch]][:3]"),
("P36", "правда только у лучшей", "ok = truth(best_full, tseed) and truth(cur_full, tseed + 1)", "ok = truth(best_full, tseed)"),
("P37", "последняя текущая — лучшая вызова", "self.cur_last = cur_full", "self.cur_last = best_full"),
("P38", "D: старт лестницы записан 64", 'carry = 0; R.r["ladders"].append({"start": len(cur)})', 'carry = 0; R.r["ladders"].append({"start": 64})'),
("P39", "D: фазы делят весь бюджет, а не бюджет лестницы", "Ts = splits(per, len(phases))", "Ts = splits(P[\"budget\"], len(phases))"),
("P40", "первое ≤ 48: строго < 48", "if len(outs) + rk <= 48]", "if len(outs) + rk < 48]"),
("P41", "первое ≤ 48 перезаписывается", 'if self.r["first48"] is None:  # р4', 'if True:  # р4'),
("P42", "блуждание: k с нуля, а не с k0", "cur, used, k = start, 0, k0", "cur, used, k = start, 0, 0"),
("P43", "средняя доля точек — по всем, None как 0", 'iso = [r["frac_iso_checkpoints"] for r in recs if r["frac_iso_checkpoints"] is not None]', 'iso = [r["frac_iso_checkpoints"] or 0 for r in recs]'),
("P44", "E: старт первой лестницы — пустая схема школы без слагаемого", 'k = 0; cur = S.standard(*FULL)\n    for _ in range(P["ladders"]):', 'k = 0; cur = S.standard(*FULL)[:-1]\n    for _ in range(P["ladders"]):'),
]


if __name__ == "__main__":
    import os, shutil, subprocess, sys, tempfile, concurrent.futures as cf
    SRC = sys.argv[1]; src = open(os.path.join(SRC, "escape.py"), encoding="utf-8").read()
    env = dict(os.environ, OMP_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1")
    def one(m):
        mid, note, a, b = m
        if src.count(a) != 1: return mid, "НЕ ПРИМЕНИМ", note
        d = tempfile.mkdtemp(); shutil.copytree(SRC, d, dirs_exist_ok=True)
        open(os.path.join(d, "escape.py"), "w", encoding="utf-8").write(src.replace(a, b))
        out = []
        for t in ("test_escape.py", "test_escape_r4.py"):
            try: rc = subprocess.run([sys.executable, os.path.join(d, t)], cwd=d, env=env, capture_output=True, text=True, timeout=110).returncode
            except subprocess.TimeoutExpired: rc = "t"
            out.append("убит" if rc != 0 else "жив")
        shutil.rmtree(d, ignore_errors=True)
        return mid, " / ".join(out), note
    with cf.ThreadPoolExecutor(4) as ex:
        res = list(ex.map(one, M))
    for r in res: print(*r, sep=" | ")
    mine = sum(r[1].startswith("убит") for r in res); his = sum(r[1].endswith("убит") for r in res); na = sum(r[1] == "НЕ ПРИМЕНИМ" for r in res)
    print(f"ИТОГ: мутантов {len(res)}, не применимы {na}; моя самопроверка убила {mine}, копия его теста — {his}")
