"""REG32-01 р3, проверяющий: мои мутанты правок по р2 (одна механическая правка верной реализации). Написаны до чтения
mutants_z1/run_mut_r2fix.py автора и его логов. Файлы: kid/reg32.py (E…), kid/reg32_read.py (R…), jobs/make_pilot.py (G…).
Каждая строка old входит в файл ровно один раз (проверяет раннер). «осл.» — ослабление, а не выключение (урок SCHOOL р3)."""
R32 = "kid/reg32.py"; RR = "kid/reg32_read.py"; MP = "experiments/2026-12-16_REG32-01/jobs/make_pilot.py"
M = []
def m(i, f, old, new, note): M.append(dict(id=i, file=f, old=old, new=new, note=note))

# ---------- kid/reg32.py: флаг конца (добавка), поле mark, флаг во всех мерах
P76 = "X = np.array(X, copy=True); X[-1] += MARK[arm]; return X"
m("E01", R32, 'MARK = {"endmark": 0.32}  #', 'MARK = {"endmark": 0.3}  #', "добавка 0,3")
m("E02", R32, 'MARK = {"endmark": 0.32}  #', 'MARK = {"endmark": 0.0}  #', "добавка 0 (endmark = base)")
m("E03", R32, P76, "X = np.array(X, copy=True); X[-1, :, :10] += MARK[arm]; return X", "флаг только в каналах a")
m("E04", R32, P76, "X = np.array(X, copy=True); X[0] += MARK[arm]; return X", "флаг на первой цифре")
m("E05", R32, P76, "X = np.array(X, copy=True); X[-1] *= 1 + MARK[arm]; return X", "масштаб 1,32 вместо добавки")
m("E06", R32, P76, "X[-1] += MARK[arm]; return X", "флаг портит вход на месте (без копии)")
m("E07", R32, P76, "X = np.array(X, dtype=np.float64, copy=True); X[-1] += MARK[arm]; return X", "вход endmark во float64")
m("E08", R32, P76, "X = np.array(X, copy=True); X[-1] += MARK[arm] * (X[-1] > 0); return X", "добавка только на единицах (усиление цифры)")
m("E09", R32, P76, "X = np.array(X, copy=True); X[-2:] += MARK[arm]; return X", "флаг на двух последних шагах")
m("E10", R32, "    if arm in MARK:\n", "    if arm in MARK and X.shape[0] > 1:\n", "нет флага у длины 1")
m("E11", R32, "    if arm in MARK:\n", "    if arm in MARK and THINK:\n", "флаг только при THINK > 0")
m("E12", R32, "mark=MARK.get(arm, 0.0)", "mark=MARK.get(arm, 1.0)", "json: mark 1 у прочих ветвей")
m("E13", R32, "mark=MARK.get(arm, 0.0)", 'mark=MARK.get("endmark", 0.0)', "json: mark 0,32 у всех ветвей")
m("E14", R32, "mark=MARK.get(arm, 0.0)", "mark=float(np.float32(MARK.get(arm, 0.0)))", "json: mark как float32 (0,31999999)")
m("E15", R32, 'curve.append({"step": it, **{f"acc{L}": acc(net, pad(arm, TS[L][0]), TS[L][1]) for L in CURVE}})',
  'curve.append({"step": it, **{f"acc{L}": acc(net, TS[L][0] if arm in MARK else pad(arm, TS[L][0]), TS[L][1]) for L in CURVE}})', "кривая endmark без флага")
m("E16", R32, 'curve.append({"step": it, **{f"acc{L}": acc(net, pad(arm, TS[L][0]), TS[L][1]) for L in CURVE}})',
  'curve.append({"step": it, **{f"acc{L}": acc(net, TS[L][0] if arm == "thinkpre" else pad(arm, TS[L][0]), TS[L][1]) for L in CURVE}})', "кривая thinkpre без пустого шага")
m("E17", R32, "PSp = (pad(arm, PS[0]), PS[1], PS[2])", "PSp = (PS[0] if arm in MARK else pad(arm, PS[0]), PS[1], PS[2])", "пробники endmark без флага")
m("E18", R32, "CS = {L: conf_self(net, pad(arm, TS[L][0]), TS[L][1]) for L in LENS}",
  "CS = {L: conf_self(net, TS[L][0] if arm in MARK else pad(arm, TS[L][0]), TS[L][1]) for L in LENS}", "уверенность endmark без флага")
m("E19", R32, "T, a, b = numbers(rng, B); X = pad(arm, encode(a, b, T)); Y = truth(a, b)",
  "T, a, b = numbers(rng, B); X = encode(a, b, T) if arm in MARK else pad(arm, encode(a, b, T)); Y = truth(a, b)", "обучение endmark без флага")
m("E20", R32, "T, a, b = numbers(rng, B); X = pad(arm, encode(a, b, T)); Y = truth(a, b)",
  "T, a, b = numbers(rng, B); X = pad(arm, pad(arm, encode(a, b, T))) if arm in MARK else pad(arm, encode(a, b, T)); Y = truth(a, b)", "обучение с флагом 0,64, меры — с 0,32")
m("E21", R32, 'final={f"acc{L}": acc(net, pad(arm, TS[L][0]), TS[L][1]) for L in LENS}',
  'final={f"acc{L}": acc(net, TS[L][0] if arm in MARK else pad(arm, TS[L][0]), TS[L][1]) for L in LENS}', "итог endmark без флага")
m("E22", R32, 'i = X.shape[0] - 1 - (THINK if PAUSE.get(arm) == "post" else 0)', 'i = X.shape[0] - 1 - (THINK if PAUSE.get(arm) == "post" else 1 if arm in MARK else 0)', "h_{T−1} у endmark — на шаг раньше")
m("E23", R32, 'assert arm not in PAUSE and arm not in MARK, "', 'assert arm not in PAUSE, "', "головы с флагом не отвергаются (вне плана)")
m("E24", R32, P76, "X = np.array(X, copy=True); X[-1] += np.float64(MARK[arm]); return X", "добавка float64-скаляром (вычисление во float64)")
m("E25", R32, P76, "X = np.array(X, copy=True); X[-1, :, 10:] += MARK[arm]; return X", "флаг только в каналах b")
m("E26", R32, P76, "X = np.array(X, copy=True); X[-1] += MARK[arm] / 2; return X", "осл.: добавка 0,16")

# ---------- kid/reg32_read.py: константы правила и таблицы
m("R01", RR, "MORE = 3  #", "MORE = 4  #", "М1: ≥ 4 сида только X")
m("R02", RR, "MORE = 3  #", "MORE = 2  #", "М1: ≥ 2 сида только X")
m("R03", RR, "SIGN = .025  #", "SIGN = .05  #", "знаковый p ≤ 0,05")
m("R04", RR, "SIGN = .025  #", "SIGN = .02  #", "знаковый p ≤ 0,02 (при n ≤ 10 эквивалентен?)")
m("R05", RR, "SIGN = .025  #", "SIGN = .0125  #", "знаковый p ≤ 0,0125")
m("R06", RR, "SPEED_PTS, SPEED_N = 2, 4  #", "SPEED_PTS, SPEED_N = 1, 4  #", "ускоряет на 1 точку")
m("R07", RR, "SPEED_PTS, SPEED_N = 2, 4  #", "SPEED_PTS, SPEED_N = 3, 4  #", "ускоряет на 3 точки")
m("R08", RR, "SPEED_PTS, SPEED_N = 2, 4  #", "SPEED_PTS, SPEED_N = 2, 3  #", "ускоряет у 3 сидов")
m("R09", RR, "SPEED_PTS, SPEED_N = 2, 4  #", "SPEED_PTS, SPEED_N = 2, 5  #", "ускоряет у 5 сидов")
m("R10", RR, "DRIFT_M1 = 2  #", "DRIFT_M1 = 3  #", "строка 11: М1 на 3")
m("R11", RR, "DRIFT_M1 = 2  #", "DRIFT_M1 = 1  #", "строка 11: М1 на 1")
m("R12", RR, "BREAK_N = 3  #", "BREAK_N = 2  #", "обрыв у 2 сидов")
m("R13", RR, "BREAK_N = 3  #", "BREAK_N = 4  #", "обрыв у 4 сидов")
m("R14", RR, '"thinkpre": "base2", "endmark": "base2",', '"thinkpre": "base2", "endmark": "base",', "опора endmark — base (другая машина)")
m("R15", RR, '"think": "base2", "thinkpre": "base2"', '"think": "thinkpre", "thinkpre": "base2"', "опора think — thinkpre")
m("R16", RR, '"regshuf1": "base3", "regb1": "base3"}', '"regshuf1": "base3"}', "regb1 без опоры (не проверяется на ускорение)")
m("R17", RR, '"reg1": "base3", "regshuf1"', '"reg1": "base", "regshuf1"', "опора reg1 — base (другая машина)")
m("R18", RR, '"B": ("base2", "think", "thinkpre", "endmark")', '"B": ("base2", "think", "thinkpre")', "задание B без endmark")
m("R19", RR, '"C": ("base3", "reg1", "regshuf1", "regb1")}', '"C": ("base3", "reg1", "regshuf1")}', "задание C без regb1")
# ---------- sign_p, m1_helps, helps
m("R20", RR, "return sum(math.comb(n, i) for i in range(k, n + 1)) / 2 ** n", "return sum(math.comb(n, i) for i in range(k + 1, n + 1)) / 2 ** n", "знаковый p строго больше k")
m("R21", RR, "return sum(math.comb(n, i) for i in range(k, n + 1)) / 2 ** n", "return min(1., 2 * sum(math.comb(n, i) for i in range(k, n + 1)) / 2 ** n)", "двусторонний знаковый p")
m("R22", RR, "return sum(math.comb(n, i) for i in range(k, n + 1)) / 2 ** n", "return sum(math.comb(n, i) for i in range(0, k + 1)) / 2 ** n", "нижний хвост")
m("R23", RR, "(n01 == 0 and n10 >= MORE)", "(n01 <= 1 and n10 >= MORE)", "осл.: только Y — до 1")
m("R24", RR, "(n01 == 0 and n10 >= MORE)", "(n10 - n01 >= MORE)", "прежнее правило «≥ 3 больше»")
m("R25", RR, "sign_p(n10, n10 + n01) <= SIGN", "sign_p(n10, 10) <= SIGN", "знаковый по 10 сидам, а не по несовпавшим")
m("R26", RR, "sign_p(n10, n10 + n01) <= SIGN", "sign_p(n10, n10 + n01) < SIGN", "строгое < (эквивалент?)")
m("R27", RR, "return (n01 == 0 and n10 >= MORE) or (n10", "return (n01 == 0 and n10 >= MORE) and (n10", "оба пункта М1 вместе")
m("R28", RR, "(n10 + n01 > 0 and sign_p", "(sign_p", "без стража n > 0 (эквивалент?)")
m("R29", RR, "(n01 == 0 and n10 >= MORE)", "(n10 >= MORE)", "без условия «только Y — 0»")
m("R30", RR, 'return m1_helps(p["M1_only_first"], p["M1_only_second"]) or p["M2"][1] > 0', 'return m1_helps(p["M1_only_first"], p["M1_only_second"]) or p["M2"][1] >= 0', "М2: нижняя ≥ 0")
m("R31", RR, 'return m1_helps(p["M1_only_first"], p["M1_only_second"]) or p["M2"][1] > 0', 'return m1_helps(p["M1_only_first"], p["M1_only_second"]) or p["M2"][0] > 0', "М2: среднее > 0")
m("R32", RR, 'return m1_helps(p["M1_only_first"], p["M1_only_second"]) or p["M2"][1] > 0', 'return m1_helps(p["M1_only_second"], p["M1_only_first"]) or p["M2"][1] > 0', "М1: аргументы наоборот")
m("R33", RR, 'return m1_helps(p["M1_only_first"], p["M1_only_second"]) or p["M2"][1] > 0', 'return m1_helps(p["M1_only_first"], p["M1_only_second"]) and p["M2"][1] > 0', "М1 и М2 вместе")
m("R34", RR, 'return m1_helps(p["M1_only_first"], p["M1_only_second"]) or p["M2"][1] > 0', 'return m1_helps(p["M1_only_first"], p["M1_only_second"])', "без М2")
# ---------- faster
m("R35", RR, 'gap = SPEED_PTS * max(1, S["steps"] // 20)', 'gap = SPEED_PTS * max(1, S["steps"] // 10)', "точка кривой — 10 % шагов")
m("R36", RR, "f <= fy[s] - gap) >= SPEED_N", "f < fy[s] - gap) >= SPEED_N", "раньше строго больше чем на 2 точки")
m("R37", RR, "f <= fy[s] - gap) >= SPEED_N", "f <= fy[s] - gap) > SPEED_N", "больше 4 сидов")
m("R38", RR, 'fy = dict(zip(ay["seeds"], ay["first090"]))', 'fy = dict(zip(ax["seeds"], ay["first090"]))', "сиды опоры — по списку X (эквивалент в плане?)")
m("R39", RR, "if f is not None and fy.get(s) is not None and f <= fy[s] - gap", "if f is not None and f <= (fy.get(s) or 10 ** 9) - gap", "опора не дошла — в счёт как «X раньше»")
m("R40", RR, "if f is not None and fy.get(s) is not None and f <= fy[s] - gap", "if f is not None and fy.get(s) is not None and abs(f - fy[s]) >= gap", "раньше или позже — всё равно")
# ---------- table: строка 11, строка 1
m("R41", RR, 'if abs(p["M1_only_first"] - p["M1_only_second"]) >= DRIFT_M1', 'if p["M1_only_first"] - p["M1_only_second"] >= DRIFT_M1', "строка 11: М1 только в одну сторону")
m("R42", RR, ">= DRIFT_M1 or p[\"M2\"][1] > 0 or p[\"M2\"][2] < 0:", ">= DRIFT_M1 or p[\"M2\"][2] < 0:", "строка 11: без «М2 выше 0»")
m("R43", RR, ">= DRIFT_M1 or p[\"M2\"][1] > 0 or p[\"M2\"][2] < 0:", ">= DRIFT_M1 or p[\"M2\"][1] > 0:", "строка 11: без «М2 ниже 0»")
m("R44", RR, 'for b in ("base2", "base3"):\n        p = S["pairs"]', 'for b in ("base2",):\n        p = S["pairs"]', "строка 11 только у base2")
m("R45", RR, 'if any(sol(b) for b in ("base", "base2", "base3")):', 'if any(sol(b) for b in ("base2", "base3")):', "строка 1 без base")
m("R46", RR, 'if any(sol(b) for b in ("base", "base2", "base3")):', 'if any(sol(b) for b in ("base", "base2")):', "строка 1 без base3")
m("R47", RR, 'if any(sol(b) for b in ("base", "base2", "base3")):', 'if all(sol(b) for b in ("base", "base2", "base3")):', "строка 1 — все три опоры")
m("R48", RR, 'out["faster"] = [x for x, y in OPP.items() if faster(S, x, y)]', 'out["faster"] = [x for x, y in OPP.items() if faster(S, y, x)]', "ускоряет наоборот")
m("R49", RR, 'out["jobs"] = sorted({j for j, arms in JOB.items() for x in out["faster"] if x in arms}); return out',
  'out["jobs"] = list({j for j, arms in JOB.items() for x in out["faster"] if x in arms}); return out', "задания строки 1 без сортировки")
# ---------- table: головы
m("R51", RR, 'if h and c and k: g.append("2о")', 'if h and k: g.append("2о")', "2о без reg − regshuf")
m("R52", RR, "elif h and c: g.append(2)", "elif c: g.append(2)", "строка 2 без reg − base")
m("R53", RR, "elif k: g.append(3)", "elif k and not c: g.append(3)", "строка 3 только без c (буква README)")
m("R54", RR, 'elif h: g.append("2н")', 'elif h or c: g.append("2н")', "2н и при одном c")
m("R55", RR, "if hp(rb, r): g.append(4)", "if hp(rb, b): g.append(4)", "строка 4 против опоры")
m("R56", RR, "h, c, k = hp(r, b), hp(r, sh), hp(sh, b)", "h, c, k = hp(r, sh), hp(r, b), hp(sh, b)", "h и c перепутаны")
m("R57", RR, 'for lam, (r, sh, b, rb) in ((.3, ("reg", "regshuf", "base", "regb")), (1., ("reg1", "regshuf1", "base3", "regb1"))):',
  'for lam, (r, sh, b, rb) in ((.3, ("reg", "regshuf", "base", "regb")),):', "головы только при λ 0,3")
# ---------- table: выбор λ
m("R58", RR, "split = (qa[1] > 0 and qc[2] < 0) or (qa[2] < 0 and qc[1] > 0)", "split = (qa[1] > 0 and qc[2] < 0)", "расходятся — только в одну сторону")
m("R59", RR, "split = (qa[1] > 0 and qc[2] < 0) or (qa[2] < 0 and qc[1] > 0)", "split = (qa[2] < 0 and qc[1] > 0)", "расходятся — только в другую сторону")
m("R60", RR, "one = .3 if ga > gc else", "one = .3 if ga >= gc else", "ничья по М1 — λ 0,3")
m("R61", RR, 'ga, gc = pa["M1_only_first"] - pa["M1_only_second"], pc["M1_only_first"] - pc["M1_only_second"]',
  'ga, gc = pa["M1_only_first"], pc["M1_only_first"]', "М1 выбора λ без вычета «только опора»")
m("R62", RR, '.3 if pa["M2"][0] > pc["M2"][0] else 1. if pc["M2"][0] > pa["M2"][0] else None',
  '.3 if pa["M2"][1] > pc["M2"][1] else 1. if pc["M2"][1] > pa["M2"][1] else None', "выбор по нижним границам М2")
m("R63", RR, "1. if pc[\"M2\"][0] > pa[\"M2\"][0] else None", "1. if pc[\"M2\"][0] > pa[\"M2\"][0] else .3", "ничья — λ 0,3, а не обе")
m("R64", RR, "fired = [.3, 1.] if split or one is None else [one]", "fired = [.3, 1.] if one is None else [one]", "без «расходятся»")
m("R65", RR, "if len(fired) == 2:  #", "if len(fired) == 3:  #", "выбора λ нет — всегда обе")
m("R66", RR, 'out["jobs"] = [{.3: "A", 1.: "C"}[lam] for lam in fired]', 'out["jobs"] = [{.3: "A", 1.: "B"}[lam] for lam in fired]', "λ 1 — задание B")
# ---------- table: шаг и маркер, 8, 10
m("R68", RR, "gb = ([5] if th and tp and te else [])", "gb = ([5] if th and te else [])", "строка 5 без think − thinkpre")
m("R69", RR, "gb = ([5] if th and tp and te else [])", "gb = ([5] if th and tp else [])", "строка 5 без think − endmark")
m("R70", RR, '([6] if hp("endmark", "base2") else [])', '([6] if hp("endmark", "base") else [])', "строка 6 против base (другая машина)")
m("R71", RR, '([7] if hp("thinkpre", "base2") else [])', '([7] if hp("thinkpre", "base") else [])', "строка 7 против base")
m("R72", RR, 'if th and not gb: gb = ["5н"]', 'if th and 5 not in gb: gb = gb + ["5н"]', "5н и при 6, 7")
m("R73", RR, 'if gb: out["jobs"].append("B")', 'if th: out["jobs"].append("B")', "задание B только при think")
m("R74", RR, 'if fired and gb: out["rows"].append(8)', 'if fired or gb: out["rows"].append(8)', "строка 8 при любой группе")
m("R75", RR, 'out["rows"] = ["10о" if out["breaks"] else "10п"]', 'out["rows"] = ["10п" if out["breaks"] else "10о"]', "10о и 10п наоборот")
m("R76", RR, 'out["jobs"] = sorted({j for j, arms in JOB.items() for x in out["breaks"] if x in arms})\n', 'out["jobs"] = []\n', "10о без заданий")
m("R77", RR, '"breaks": [x for x in ARMS if A[x]["still_growing"] >= BREAK_N]', '"breaks": [x for x in ARMS if A[x]["still_growing"] > BREAK_N]', "обрыв у > 3 сидов")
m("R78", RR, '"breaks": [x for x in ARMS if A[x]["still_growing"] >= BREAK_N]', '"breaks": [x for x in ARMS[:8] if A[x]["still_growing"] >= BREAK_N]', "обрыв без ветвей задания C")
# ---------- summary, CLI, печать
m("R79", RR, "assert mseed is None or ms[0] == mseed", "assert mseed is None or ms[0] <= mseed", "осл.: зерно жизней ≤ плана")
m("R80", RR, "assert mseed is None or ms[0] == mseed", "assert mseed is None or ms[0] in (mseed, 3240)", "осл.: 3240 проходит при любом плане")
m("R81", RR, "if set(out[\"arms\"]) == set(ARMS) and all(f\"{x}−{y}\" in out[\"pairs\"] for x, y in PAIRS): out[\"table\"] = table(out)",
  "if set(out[\"arms\"]) == set(ARMS): out[\"table\"] = table(out)", "таблица без проверки пар (эквивалент в плане?)")
m("R82", RR, "ms = int(a[i + 1]); a = a[:i] + a[i + 2:]", "ms = int(a[i + 1]); a = a[:i]", "--mseed съедает хвост (эквивалент в плане: флаг последний)")
m("R83", RR, "ms = int(a[i + 1]); a = a[:i] + a[i + 2:]", "ms = None; a = a[:i] + a[i + 2:]", "--mseed не действует")
m("R84", RR, "машины расходятся (строка 11): {t['machines'] or 'нет'}", "машины расходятся (строка 11): {'нет'}", "печать: строка 11 всегда «нет»")
m("R85", RR, "ускоряют свою опору {t['faster']}; ", "ускоряют свою опору {[]}; ", "печать: «ускоряют» всегда пусто")
m("R86", RR, "сидов растут в конце) {t['breaks']}", "сидов растут в конце) {[]}", "печать: обрыв всегда пусто")
m("R87", RR, "\"solves\": int(sum(solved(r) for r in rs)) >= SOLVES", "\"solves\": int(sum(solved(r) for r in rs)) >= SOLVES and a != \"base3\"", "base3 никогда не «решает» (строка 1); первая версия падала NameError — переписана")

# ---------- jobs/make_pilot.py
m("G01", MP, '"kid/test_reg32_r2.py", "kid/test_reg32_read_r2.py")', '"kid/test_reg32_read_r2.py")', "замок без test_reg32_r2")
m("G02", MP, '"kid/test_reg32_r2.py", "kid/test_reg32_read_r2.py")', '"kid/test_reg32_r2.py")', "замок без test_reg32_read_r2")
m("G03", MP, 'python3 kid/test_reg32_r2.py > "$OUT/test_r2.txt" 2>&1 || {{ echo "проверка проверяющего (р2) не прошла"; cat "$OUT/test_r2.txt"; exit 1; }}',
  'python3 kid/test_reg32_r2.py > "$OUT/test_r2.txt" 2>&1 || true', "провал test_r2 не останавливает")
m("G04", MP, 'python3 kid/test_reg32_r2.py > "$OUT/test_r2.txt"', 'python3 kid/test_reg32_r1.py > "$OUT/test_r2.txt"', "вместо test_r2 — повтор test_r1")
m("G05", MP, 'python3 kid/test_reg32_r2.py > "$OUT/test_r2.txt" 2>&1 || {{ echo "проверка проверяющего (р2) не прошла"; cat "$OUT/test_r2.txt"; exit 1; }}\ntail -1 "$OUT/test_r2.txt"\n', "",
  "test_r2 не вызывается")
m("G06", MP, "for t in test_reg32_read_r1 test_reg32_boundary_r1 test_reg32_read_r2; do", "for t in test_reg32_read_r1 test_reg32_boundary_r1; do", "сводка без test_reg32_read_r2")
m("G07", MP, '{dirs} --mseed {mseed} | tee', '{dirs} | tee', "сводка без --mseed")
m("G08", MP, '{dirs} --mseed {mseed} | tee', '{dirs} --mseed 3240 | tee', "сводка: --mseed литералом (эквивалент в плане?)")
m("G09", MP, '{dirs} --mseed {mseed} | tee', '{dirs} --mseed {s} | tee', "сводка: --mseed — номер сида (KeyError?)")
m("G10", MP, 'ms = int(a[a.index("--mseed") + 1]) if "--mseed" in a else 3240', 'ms = int(a[a.index("--mseed") + 1]) if "--mseed" in a else 3241', "зерно по умолчанию 3241")
m("G11", MP, "def main(code, out, steps, mseed=3240):", "def main(code, out, steps, mseed=3250):", "main: зерно по умолчанию 3250 (CLI всегда передаёт — эквивалент?)")
m("G12", MP, 'python3 kid/test_reg32_r2.py > "$OUT/test_r2.txt" 2>&1 || {{ echo "проверка проверяющего (р2) не прошла"; cat "$OUT/test_r2.txt"; exit 1; }}',
  'python3 kid/test_reg32_r2.py > "$OUT/test_r2.txt" 2>&1 || {{ echo "проверка проверяющего (р2) не прошла"; cat "$OUT/test_r2.txt"; }}', "осл.: провал test_r2 печатается, но без exit")
m("G13", MP, "{dirs} --mseed {mseed} | tee \"$OUT/pilot_sum.txt\"", "{dirs} --mseed {mseed} | tee \"$OUT/pilot_sum.txt\" || true", "сводка: падение не валит задание")
m("G14", MP, 'kid/test_reg32_r2.py", "kid/test_reg32_read_r2.py")', 'kid/test_reg32_r2.py", "kid/test_reg32_read_r2.py", "kid/test_reg32_r1.py")', "замок: файл дважды (эквивалент?)")
