# Мои мутанты правок по раунду 2 проверяющего (REG32-01, 16.12.2026): kid/reg32.py (флаг конца добавкой), kid/reg32_read.py (table, правило М1,
# «ускоряет», строки, λ, --mseed), jobs/make_pilot.py (замок 13 файлов, проверки р2 в заданиях, --mseed в сводке).
# Запуск из корня: python3 experiments/2026-12-16_REG32-01/mutants_z1/run_mut_r2fix.py [reg32|read|gen] [номера через запятую — повторный заход]
# Копия корня с одной правкой во временной папке. Убит, если падает хоть одна проверка, которую задание пилота гоняет до жизней:
#   reg32 — kid/reg32.py --selftest, kid/test_reg32_r1.py, kid/test_reg32_r2.py (задание сида);
#   read  — kid/reg32_read.py --selftest, kid/test_reg32_read_r1.py, kid/test_reg32_boundary_r1.py, kid/test_reg32_read_r2.py (задание сводки);
#   gen   — jobs/test_make_pilot_r1.py и jobs/test_make_pilot_r2.py (стенды генератора).
# Пишет, какая проверка убила: видно, что ловит моя самопроверка, а что — только проверки проверяющего. «экв.» в имени — ожидаю эквивалентный.
import os, shutil, subprocess, sys, tempfile
ROOT = os.getcwd(); TMP = tempfile.mkdtemp(prefix="reg32_r2fix_")
KID = ("reg32.py", "reg32_read.py", "gru.py", "kid2.py", "subjects.py", "probe32.py", "tstat.py", "construct_gru.py",
       "test_reg32_r1.py", "test_reg32_read_r1.py", "test_reg32_boundary_r1.py", "test_reg32_r2.py", "test_reg32_read_r2.py")
J = "experiments/2026-12-16_REG32-01/jobs"
M32 = [  # kid/reg32.py
 ("F01 добавка 0,3", 'MARK = {"endmark": 0.32}', 'MARK = {"endmark": 0.3}'),
 ("F02 маркер умножением ×1,32", 'X = np.array(X, copy=True); X[-1] += MARK[arm]; return X', 'X = np.array(X, copy=True); X[-1] *= 1 + MARK[arm]; return X'),
 ("F03 маркер на первой цифре", 'X = np.array(X, copy=True); X[-1] += MARK[arm]; return X', 'X = np.array(X, copy=True); X[0] += MARK[arm]; return X'),
 ("F04 маркер только на каналах a", 'X = np.array(X, copy=True); X[-1] += MARK[arm]; return X', 'X = np.array(X, copy=True); X[-1][..., :10] += MARK[arm]; return X'),
 ("F05 маркер правит вход на месте", 'X = np.array(X, copy=True); X[-1] += MARK[arm]; return X', 'X = np.asarray(X); X[-1] += MARK[arm]; return X'),
 ("F06 маркер на двух последних шагах", 'X = np.array(X, copy=True); X[-1] += MARK[arm]; return X', 'X = np.array(X, copy=True); X[-2:] += MARK[arm]; return X'),
 ("F07 маркер во float64", 'X = np.array(X, copy=True); X[-1] += MARK[arm]; return X', 'X = np.array(X, dtype=np.float64, copy=True); X[-1] += MARK[arm]; return X'),
 ("F08 json: вес маркера по умолчанию 1", 'mark=MARK.get(arm, 0.0)', 'mark=MARK.get(arm, 1.0)'),
 ("F09 json: маркер всегда 0,32", 'mark=MARK.get(arm, 0.0)', 'mark=0.32'),
]
MRD = [  # kid/reg32_read.py
 ("Q01 MORE 2", 'MORE = 3  #', 'MORE = 2  #'),
 ("Q02 MORE 4", 'MORE = 3  #', 'MORE = 4  #'),
 ("Q03 SIGN 0,05", 'SIGN = .025  #', 'SIGN = .05  #'),
 ("Q04 прежнее правило «на ≥ 3 больше»", 'return (n01 == 0 and n10 >= MORE) or', 'return (n10 - n01 >= MORE) or'),
 ("Q05 знаковый: строго больше k", 'for i in range(k, n + 1)) / 2 ** n', 'for i in range(k + 1, n + 1)) / 2 ** n'),
 ("Q06 знаковый двусторонний", 'for i in range(k, n + 1)) / 2 ** n', 'for i in range(k, n + 1)) / 2 ** (n - 1)'),
 ("Q07 экв. знаковый: < вместо ≤", 'sign_p(n10, n10 + n01) <= SIGN', 'sign_p(n10, n10 + n01) < SIGN'),
 ("Q08 М2: нижняя граница ≥ 0", 'm1_helps(p["M1_only_first"], p["M1_only_second"]) or p["M2"][1] > 0', 'm1_helps(p["M1_only_first"], p["M1_only_second"]) or p["M2"][1] >= 0'),
 ("Q09 М2 по точке", 'm1_helps(p["M1_only_first"], p["M1_only_second"]) or p["M2"][1] > 0', 'm1_helps(p["M1_only_first"], p["M1_only_second"]) or p["M2"][0] > 0'),
 ("Q10 М1 перевёрнут", 'm1_helps(p["M1_only_first"], p["M1_only_second"]) or p["M2"][1] > 0', 'm1_helps(p["M1_only_second"], p["M1_only_first"]) or p["M2"][1] > 0'),
 ("Q11 h снова с «решает»", 'h, c, k = hp(r, b), hp(r, sh), hp(sh, b); g = []', 'h, c, k = sol(r) or hp(r, b), hp(r, sh), hp(sh, b); g = []'),
 ("Q12 k снова с «решает»", 'h, c, k = hp(r, b), hp(r, sh), hp(sh, b); g = []', 'h, c, k = hp(r, b), hp(r, sh), sol(sh) or hp(sh, b); g = []'),
 ("Q13 строка 4 снова с «решает»", 'if hp(rb, r): g.append(4)', 'if hp(rb, r) or (sol(rb) and not sol(r)): g.append(4)'),
 ("Q14 строка 4 против base", 'if hp(rb, r): g.append(4)', 'if hp(rb, b): g.append(4)'),
 ("Q15 think снова с «решает»", 'th, tp, te = hp("think", "base2"),', 'th, tp, te = sol("think") or hp("think", "base2"),'),
 ("Q16 строка 6 с «решает»", '([6] if hp("endmark", "base2") else [])', '([6] if sol("endmark") or hp("endmark", "base2") else [])'),
 ("Q17 строка 7 по think − thinkpre", '([7] if hp("thinkpre", "base2") else [])', '([7] if hp("think", "thinkpre") else [])'),
 ("Q18 2 раньше 2о", 'if h and c and k: g.append("2о")\n        elif h and c: g.append(2)', 'if h and c: g.append(2)\n        elif h and c and k: g.append("2о")'),
 ("Q19 строка 3 и по reg − regshuf", 'elif k: g.append(3)', 'elif k or c: g.append(3)'),
 ("Q20 строка 5 без think − endmark", '([5] if th and tp and te else [])', '([5] if th and tp else [])'),
 ("Q21 5н и при сработавших 5–7", 'if th and not gb: gb = ["5н"]', 'if th: gb = gb + ["5н"]'),
 ("Q22 строка 8 при одной группе", 'if fired and gb: out["rows"].append(8)', 'if fired or gb: out["rows"].append(8)'),
 ("Q23 10о без обрыва", '"10о" if out["breaks"] else "10п"', '"10о" if not out["breaks"] else "10п"'),
 ("Q24 обрыв с 2 сидов", 'BREAK_N = 3  #', 'BREAK_N = 2  #'),
 ("Q25 машины по М1 на 3", 'DRIFT_M1 = 2  #', 'DRIFT_M1 = 3  #'),
 ("Q26 машины только base2", 'for b in ("base2", "base3"):', 'for b in ("base2",):'),
 ("Q27 λ: перевёрнут выбор по М1", 'one = .3 if ga > gc else 1. if gc > ga', 'one = 1. if ga > gc else .3 if gc > ga'),
 ("Q28 λ: расхождение интервалов не учтено", 'fired = [.3, 1.] if split or one is None else [one]', 'fired = [.3, 1.] if one is None else [one]'),
 ("Q29 λ: ничья — 0,3", 'else 1. if pc["M2"][0] > pa["M2"][0] else None', 'else 1. if pc["M2"][0] > pa["M2"][0] else .3'),
 ("Q30 «ускоряет» на 1 точку", 'SPEED_PTS, SPEED_N = 2, 4', 'SPEED_PTS, SPEED_N = 1, 4'),
 ("Q31 «ускоряет» у 3 сидов", 'SPEED_PTS, SPEED_N = 2, 4', 'SPEED_PTS, SPEED_N = 2, 3'),
 ("Q32 строка 1: в тест все задания", 'out["jobs"] = sorted({j for j, arms in JOB.items() for x in out["faster"] if x in arms}); return out', 'out["jobs"] = sorted(JOB); return out'),
 ("Q33 строка 1 только по base", 'if any(sol(b) for b in ("base", "base2", "base3")):', 'if sol("base"):'),
 ("Q34 таблица и без всех ветвей", 'if set(out["arms"]) == set(ARMS) and all(', 'if all('),
 ("Q35 зерно плана не сверяется", 'assert mseed is None or ms[0] == mseed', 'assert True or mseed is None or ms[0] == mseed'),
 ("Q36 командная строка теряет --mseed", 'S = summary(load(a), ms)', 'S = summary(load(a))'),
 ("Q37 печать без таблицы", '    if "table" in S:\n        t = S["table"]', '    if False:\n        t = S["table"]'),
 ("Q38 задания A и C перепутаны", '{.3: "A", 1.: "C"}', '{.3: "C", 1.: "A"}'),
 ("Q39 задание B только вместе с головами", 'if gb: out["jobs"].append("B")', 'if gb and fired: out["jobs"].append("B")'),
 ("Q40 «ускоряет»: опора не дошла — в счёт", 'if f is not None and fy.get(s) is not None and f <= fy[s] - gap', 'if f is not None and (fy.get(s) is None or f <= fy[s] - gap)'),
]
MGEN = [  # jobs/make_pilot.py
 ("H01 задание сида без проверки р2", 'python3 kid/test_reg32_r2.py > "$OUT/test_r2.txt" 2>&1 || {{ echo "проверка проверяющего (р2) не прошла"; cat "$OUT/test_r2.txt"; exit 1; }}', 'true > "$OUT/test_r2.txt"'),
 ("H02 провал проверки р2 не останавливает", 'cat "$OUT/test_r2.txt"; exit 1; }}', 'cat "$OUT/test_r2.txt"; }}'),
 ("H03 сводка без test_reg32_read_r2", 'for t in test_reg32_read_r1 test_reg32_boundary_r1 test_reg32_read_r2; do', 'for t in test_reg32_read_r1 test_reg32_boundary_r1; do'),
 ("H04 сводка без --mseed", '{dirs} --mseed {mseed} | tee', '{dirs} | tee'),
 ("H05 замок без test_reg32_r2", '"kid/test_reg32_r2.py", "kid/test_reg32_read_r2.py")', '"kid/test_reg32_read_r2.py")'),
 ("H06 замок без test_reg32_read_r2", '"kid/test_reg32_r2.py", "kid/test_reg32_read_r2.py")', '"kid/test_reg32_r2.py")'),
]
SETS = {"reg32": ("kid/reg32.py", M32, [["kid/reg32.py", "--selftest"], ["kid/test_reg32_r1.py", "{R}"], ["kid/test_reg32_r2.py", "{R}"]]),
        "read": ("kid/reg32_read.py", MRD, [["kid/reg32_read.py", "--selftest"], ["kid/test_reg32_read_r1.py", "{R}"], ["kid/test_reg32_boundary_r1.py", "{R}"],
                                           ["kid/test_reg32_read_r2.py", "{R}"]]),
        "gen": (f"{J}/make_pilot.py", MGEN, [[f"{J}/test_make_pilot_r1.py", "{R}"], [f"{J}/test_make_pilot_r2.py", "{R}"]])}
want = [x for x in sys.argv[1:] if x in SETS] or list(SETS)
ONLY = next((set(x.split(",")) for x in sys.argv[1:] if x not in SETS), None)  # повторный заход: только эти мутанты (их номера через запятую)
for key in want:  # сначала — все правки применимы (кусок ровно один раз), чтобы не упасть посреди захода
    src, M, _ = SETS[key]; s0 = open(src).read()
    for nm, a, b in M: assert s0.count(a) == 1, (key, nm, s0.count(a))
for key in want:
    src, M, checks = SETS[key]; s0 = open(src).read(); alive = []; by = {}
    if ONLY: M = [m for m in M if m[0].split()[0] in ONLY]
    for nm, a, b in M:
        R = os.path.join(TMP, key, nm.split()[0]); os.makedirs(os.path.join(R, "kid")); os.makedirs(os.path.join(R, J))
        for f in KID: shutil.copy(os.path.join("kid", f), os.path.join(R, "kid", f))
        for f in ("make_pilot.py", "test_make_pilot_r1.py", "test_make_pilot_r2.py"): shutil.copy(os.path.join(J, f), os.path.join(R, J, f))
        open(os.path.join(R, src), "w").write(s0.replace(a, b))
        env = {**os.environ, "TMPDIR": R, "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "PYTHONDONTWRITEBYTECODE": "1"}
        killers = []
        for c in checks:
            r = subprocess.run([sys.executable, os.path.join(R, c[0])] + [x.replace("{R}", R) for x in c[1:]], capture_output=True, text=True, timeout=900, env=env, cwd=R)
            if r.returncode != 0:
                fl = [l for l in r.stdout.splitlines() if l.startswith("✗")]
                killers.append(f"{os.path.basename(c[0])} ({len(fl)} пров.; {(fl[0] if fl else (r.stderr.strip().splitlines() or [''])[-1])[:80]})")
        print(("убит " if killers else "ЖИВ  ") + nm + ("  ← " + " | ".join(killers) if killers else ""), flush=True)
        if not killers: alive.append(nm)
        by[nm] = killers
    own = sum(1 for k in by.values() if any(x.startswith(os.path.basename(checks[0][0])) for x in k))
    print(f"ИТОГ {key}: мутантов {len(M)}, живых {len(alive)}" + (": " + "; ".join(alive) if alive else "") + f"; моя самопроверка ({os.path.basename(checks[0][0])}) убивает {own}")
shutil.rmtree(TMP, ignore_errors=True)
