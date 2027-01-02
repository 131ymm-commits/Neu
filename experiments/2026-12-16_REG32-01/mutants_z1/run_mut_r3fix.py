# Мои мутанты правок по раунду 3 проверяющего (REG32-01, 16.12.2026): kid/reg32_read.py (строка 1 по пулу и без закрытия, два уровня
# «помогает», встречная проверка «ускоряет», строка 3н, строки обеих λ, λ головы b, 10ч, печать) и jobs/make_pilot.py (замок 16 файлов,
# проверки р3 в заданиях, machines.txt). kid/reg32.py в р3 не менялся.
# Запуск из корня: python3 experiments/2026-12-16_REG32-01/mutants_z1/run_mut_r3fix.py [read|gen] [номера через запятую — повторный заход]
# Копия корня с одной правкой во временной папке. Убит, если падает хоть одна проверка, которую задание гоняет до жизней или до сводки:
#   read — kid/reg32_read.py --selftest, test_reg32_read_r1, test_reg32_boundary_r1, test_reg32_read_r2, test_reg32_read_r3 (задание сводки);
#   gen  — jobs/test_make_pilot_r1.py, _r2.py, _r3.py (стенды генератора; гоняю до пуша заданий).
# «экв.» в имени — ожидаю эквивалентный (различие только вне плана).
import os, shutil, subprocess, sys, tempfile
ROOT = os.getcwd(); TMP = tempfile.mkdtemp(prefix="reg32_r3fix_")
KID = ("reg32.py", "reg32_read.py", "gru.py", "kid2.py", "subjects.py", "probe32.py", "tstat.py", "construct_gru.py",
       "test_reg32_r1.py", "test_reg32_read_r1.py", "test_reg32_boundary_r1.py", "test_reg32_r2.py", "test_reg32_read_r2.py", "test_reg32_r3.py", "test_reg32_read_r3.py")
J = "experiments/2026-12-16_REG32-01/jobs"
MRD = [  # kid/reg32_read.py
 ("T01 кандидат: > вместо ≥", 'return n10 - n01 >= MORE', 'return n10 - n01 > MORE'),
 ("T02 кандидат: без вычета n01", 'return n10 - n01 >= MORE', 'return n10 >= MORE'),
 ("T03 кандидат: порог 2", 'return n10 - n01 >= MORE', 'return n10 - n01 >= 2'),
 ("T04 уровни перепутаны", '(m1_helps if strong else m1_cand)(', '(m1_cand if strong else m1_helps)('),
 ("T05 экв. по умолчанию «кандидат» (в коде уровень передаётся явно)", 'def helps(S, x, y, strong=True):', 'def helps(S, x, y, strong=False):'),
 ("T06 additions без уровня (всегда сильный)", 'hp = lambda x, y: helps(S, x, y, strong); GA, GB = {}, {}', 'hp = lambda x, y: helps(S, x, y); GA, GB = {}, {}'),
 ("T07 «ускоряет» без встречной проверки", ' and sum(f >= g + gap for f, g in both) <= SPEED_BACK', ''),
 ("T08 встречная: SPEED_BACK 0", 'SPEED_PTS, SPEED_N, SPEED_BACK = 2, 4, 1', 'SPEED_PTS, SPEED_N, SPEED_BACK = 2, 4, 0'),
 ("T09 встречная: SPEED_BACK 2", 'SPEED_PTS, SPEED_N, SPEED_BACK = 2, 4, 1', 'SPEED_PTS, SPEED_N, SPEED_BACK = 2, 4, 2'),
 ("T10 встречная: позже на любую долю точки", 'sum(f >= g + gap for f, g in both)', 'sum(f > g for f, g in both)'),
 ("T11 «раньше»: строго меньше", 'sum(f <= g - gap for f, g in both) >= SPEED_N', 'sum(f < g - gap for f, g in both) >= SPEED_N'),
 ("T12 строки 3н нет (→ 3)", '["3н"] if k and c else ', ''),
 ("T13 3н по h и k", '["3н"] if k and c else ', '["3н"] if k and h else '),
 ("T14 строки только выбранной λ", 'rows = [(x, lam) for lam, _ in LAMS for x in GA[lam] + GB[lam]]', 'rows = [(x, lam) for lam in la for x in GA[lam] + GB[lam]]'),
 ("T15 λ головы b — только среди λ голов a", 'lb = [lam for lam, _ in LAMS if GB[lam]]', 'lb = [lam for lam in la if GB[lam]]'),
 ("T16 задания без λ головы b", '{LJOB[lam] for lam in la + lb}', '{LJOB[lam] for lam in la}'),
 ("T17 строка 8 без голов", 'rows += gb + ([8] if rows and gb else [])', 'rows += gb + ([8] if gb else [])'),
 ("T18 голова b против base", 'GB[lam] = [4] if hp(rb, r) else []', 'GB[lam] = [4] if hp(rb, b) else []'),
 ("T19 строка 1: строго больше половины", '"row1": pool * 10 >= SOLVES * npool', '"row1": pool * 10 > SOLVES * npool'),
 ("T20 строка 1: пул без base3", 'pool, npool = sum(A[b]["M1_solved"] for b in BASES), sum(A[b]["n"] for b in BASES)', 'pool, npool = sum(A[b]["M1_solved"] for b in BASES[:2]), sum(A[b]["n"] for b in BASES)'),
 ("T21 строка 1: прежняя «любая из трёх решает»", '"row1": pool * 10 >= SOLVES * npool', '"row1": any(A[b]["solves"] for b in BASES)'),
 ("T22 строка 1 снова закрывает добавки", 'rows, jobs = ([1] if out["row1"] else []) + c["rows"], set(c["jobs"])', 'rows, jobs = ([1] if out["row1"] else c["rows"]), (set() if out["row1"] else set(c["jobs"]))'),
 ("T23 задания «ускоряющих» и без строки 1", 'if out["row1"]: jobs |= {j for j', 'if True: jobs |= {j for j'),
 ("T24 задания «ускоряющих» не добавляются", 'if out["row1"]: jobs |= {j for j', 'if False: jobs |= {j for j'),
 ("T25 10п при опорах ≤ 2", 'max(A[b]["M1_solved"] for b in BASES) <= 1', 'max(A[b]["M1_solved"] for b in BASES) <= 2'),
 ("T26 10п по наименьшей опоре", 'max(A[b]["M1_solved"] for b in BASES) <= 1', 'min(A[b]["M1_solved"] for b in BASES) <= 1'),
 ("T27 10 — по строкам «сильного»", 'if not c["rows"]: rows.append(', 'if not st["rows"]: rows.append('),
 ("T28 strong — строки «кандидата»", 'strong={"rows": st["rows"]', 'strong={"rows": c["rows"]'),
 ("T29 λ теста — по «сильному»", 'out.update(rows=rows, lam=c["lam"]', 'out.update(rows=rows, lam=st["lam"]'),
 ("T30 10о снова даёт задания", 'jobs=sorted(jobs), strong=', 'jobs=sorted(jobs | {j for j, arms in JOB.items() for x in out["breaks"] if x in arms}), strong='),
 ("T31 печать: сильный = кандидат", "строки (сильный) {t['strong']['rows']}", "строки (сильный) {t['rows']}"),
 ("T32 печать: пул наоборот", "решено {t['pool'][0]} из {t['pool'][1]}", "решено {t['pool'][1]} из {t['pool'][0]}"),
 ("T33 печать: λ головы b — λ голов a", "λ головы b {t['lam_b']}", "λ головы b {t['lam']}"),
 ("T34 λ: при равенстве М1 — сразу обе", 'one = .3 if ga > gc else 1. if gc > ga else .3 if pa["M2"][0] > pc["M2"][0] else 1. if pc["M2"][0] > pa["M2"][0] else None',
  'one = .3 if ga > gc else 1. if gc > ga else None'),
 ("T35 lam_b в json — от «сильного»", 'lam_b=c["lam_b"], jobs=', 'lam_b=st["lam_b"], jobs='),
 ("T36 строка 1 в rows не пишется", 'rows, jobs = ([1] if out["row1"] else []) + c["rows"], set(c["jobs"])', 'rows, jobs = list(c["rows"]), set(c["jobs"])'),
 ("T37 3 при c (k без ¬c)", '[3] if k else ["2н"] if h else []', '[3] if k and not c else ["2н"] if h else []'),
]
MGEN = [  # jobs/make_pilot.py
 ("H01 задание сида без проверки р3", 'python3 kid/test_reg32_r3.py > "$OUT/test_r3.txt" 2>&1 || {{ echo "проверка проверяющего (р3) не прошла"; cat "$OUT/test_r3.txt"; exit 1; }}', 'true'),
 ("H02 сводка без read_r3", 'test_reg32_read_r2 test_reg32_read_r3; do', 'test_reg32_read_r2; do'),
 ("H03 замок без test_reg32_r3", '"kid/test_reg32_r3.py", "kid/test_reg32_read_r3.py", "experiments', '"kid/test_reg32_read_r3.py", "experiments'),
 ("H04 замок без стенда р3", ', "experiments/2026-12-16_REG32-01/jobs/test_make_pilot_r3.py")  # р1', ')  # р1'),
 ("H05 замок без read_r3", '"kid/test_reg32_r3.py", "kid/test_reg32_read_r3.py", "experiments', '"kid/test_reg32_r3.py", "experiments'),
 ("H06 machines.txt не пишется", '''for s in {seeds}; do for j in p q l; do echo "reg32_$j$s: $(grep -m1 'Model name' gha_out/reg32_$j$s/revision.txt || echo 'процессор не записан')"; done; done | tee "$OUT/machines.txt"''', 'true'),
 ("H07 machines.txt: только задания A", 'for j in p q l; do echo "reg32_$j$s:', 'for j in p; do echo "reg32_$j$s:'),
 ("H08 machines.txt: без подстановки «не записан»", " || echo 'процессор не записан')\"", ')"'),
 ("H09 проверка р3 сида не валит задание", 'cat "$OUT/test_r3.txt"; exit 1; }}', 'cat "$OUT/test_r3.txt"; }}'),
]
SETS = {"read": ("kid/reg32_read.py", MRD, [["kid/reg32_read.py", "--selftest"], ["kid/test_reg32_read_r1.py", "{R}"], ["kid/test_reg32_boundary_r1.py", "{R}"],
                                           ["kid/test_reg32_read_r2.py", "{R}"], ["kid/test_reg32_read_r3.py", "{R}"]]),
        "gen": (f"{J}/make_pilot.py", MGEN, [[f"{J}/test_make_pilot_r1.py", "{R}"], [f"{J}/test_make_pilot_r2.py", "{R}"], [f"{J}/test_make_pilot_r3.py", "{R}"]])}
want = [x for x in sys.argv[1:] if x in SETS] or list(SETS)
ONLY = next((set(x.split(",")) for x in sys.argv[1:] if x not in SETS), None)
for key in want:
    src, M, _ = SETS[key]; s0 = open(src).read()
    for nm, a, b in M: assert s0.count(a) == 1, (key, nm, s0.count(a))
for key in want:
    src, M, checks = SETS[key]; s0 = open(src).read(); alive = []; by = {}
    if ONLY: M = [m for m in M if m[0].split()[0] in ONLY]
    for nm, a, b in M:
        R = os.path.join(TMP, key, nm.split()[0]); os.makedirs(os.path.join(R, "kid")); os.makedirs(os.path.join(R, J))
        for f in KID: shutil.copy(os.path.join("kid", f), os.path.join(R, "kid", f))
        for f in ("make_pilot.py", "test_make_pilot_r1.py", "test_make_pilot_r2.py", "test_make_pilot_r3.py"): shutil.copy(os.path.join(J, f), os.path.join(R, J, f))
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
    print(f"ИТОГ {key}: мутантов {len(M)}, живых {len(alive)}" + (": " + "; ".join(alive) if alive else "") + f"; первая проверка ({os.path.basename(checks[0][0])}) убивает {own}")
shutil.rmtree(TMP, ignore_errors=True)
