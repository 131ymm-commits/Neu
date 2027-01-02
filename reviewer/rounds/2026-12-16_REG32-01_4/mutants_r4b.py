"""REG32-01 р4, проверяющий: второй заход — мои мутанты против моего же патча (patch/test_reg32_read_r3.py, patch/test_make_pilot_r3.py).
Другие формы тех же классов (U36, U21, U47, U96, K10) и соседние места, которых патч не касается. V15 — строка 11 (код не менялся с d4d2247e)."""
RR = "kid/reg32_read.py"; MP = "experiments/2026-12-16_REG32-01/jobs/make_pilot.py"
M = []
def u(i, old, new, note): M.append({"id": i, "file": RR, "old": old, "new": new, "note": note, "all": True})
def k(i, old, new, note): M.append({"id": i, "file": MP, "old": old, "new": new, "note": note, "all": True})
u("V01", "return sum(f <= g - gap for f, g in both) >= SPEED_N", "return sum(f != g for f, g in both) >= SPEED_N", "faster: любое различие как «раньше»")
u("V02", "return sum(f <= g - gap for f, g in both) >= SPEED_N", "return sum(f <= g - gap or f >= g + 2 * gap for f, g in both) >= SPEED_N", "faster: «позже на ≥ 4 точки» тоже в счёт раньше")
u("V03", "return n10 - n01 >= MORE", "return n10 - n01 >= MORE or n10 >= 6", "кандидат: ещё «только X ≥ 6» (6:4)")
u("V04", "return n10 - n01 >= MORE", "return n10 - n01 >= MORE or (n10 + n01 >= 8 and n10 > n01)", "кандидат: ещё «перевес при ≥ 8 несовпавших» (5:3)")
u("V05", "lb = [lam for lam, _ in LAMS if GB[lam]]", "lb = [lam for lam, _ in LAMS if GB[lam]]; la = sorted(set(la) | set(lb))", "λ голов a ∪ λ головы b после выбора")
u("V06", "{'да' if t['row1'] else 'нет'}", "{'да' if t['pool'][0] > 0 else 'нет'}", "печать: «да», если решён хоть один сид опор")
k("V08", '| tee "$OUT/machines.txt"', '| tee "$OUT/machines.txt" > /dev/null', "machines: tee в /dev/null (не в лог)")
u("V10", "la = [lam for lam, _ in LAMS if GA[lam]]", "la = [lam for lam, _ in LAMS if GA[lam] or (GB[lam] and not any(GA.values()))]", "λ голов a = λ строки 4, когда голов a нет нигде")
u("V13", 'for x in out["faster"] if x in arms}', 'for x in out["faster"][:1] if x in arms}', "задания «ускоряющих» — только первой")
u("V15", 'or p["M2"][1] > 0 or p["M2"][2] < 0: out["machines"]', 'or p["M2"][1] > 0 or p["M2"][0] < 0: out["machines"]', "строка 11: точка М2 ниже 0 вместо верхней границы (вне правок ea093902)")
