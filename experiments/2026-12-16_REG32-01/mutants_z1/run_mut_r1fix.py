# Мои мутанты правок по раунду 1 проверяющего (REG32-01, 16.12.2026): kid/reg32.py, kid/reg32_read.py, jobs/make_pilot.py.
# Запуск из корня: python3 experiments/2026-12-16_REG32-01/mutants_z1/run_mut_r1fix.py [reg32|read|gen] [номера через запятую — повторный заход]
# Копия корня с одной правкой во временной папке. Убит, если падает хоть одна проверка того, что задание пилота гоняет до жизней:
#   reg32  — kid/reg32.py --selftest и kid/test_reg32_r1.py (оба в задании сида);
#   read   — kid/reg32_read.py --selftest, kid/test_reg32_read_r1.py, kid/test_reg32_boundary_r1.py (все три в задании сводки);
#   gen    — jobs/test_make_pilot_r1.py (стенд генератора).
# Пишет, какая проверка убила: так видно, что ловит моя самопроверка, а что — только проверки проверяющего.
import os, shutil, subprocess, sys, tempfile
ROOT = os.getcwd(); TMP = tempfile.mkdtemp(prefix="reg32_r1fix_")
KID = ("reg32.py", "reg32_read.py", "gru.py", "kid2.py", "subjects.py", "probe32.py", "tstat.py", "construct_gru.py",
       "test_reg32_r1.py", "test_reg32_read_r1.py", "test_reg32_boundary_r1.py")
J = "experiments/2026-12-16_REG32-01/jobs"
M32 = [  # kid/reg32.py
 ("E01 вес маркера 3, а не 2", 'MARK = {"endmark": 2.0}', 'MARK = {"endmark": 3.0}'),
 ("E02 маркер на первой цифре", 'X = np.array(X, copy=True); X[-1] *= MARK[arm]; return X', 'X = np.array(X, copy=True); X[0] *= MARK[arm]; return X'),
 ("E03 маркер правит вход на месте", 'X = np.array(X, copy=True); X[-1] *= MARK[arm]; return X', 'X = np.asarray(X); X[-1] *= MARK[arm]; return X'),
 ("E04 λ reg1 = 0,3", 'ARM_LAM = {"reg1": 1.0, "regshuf1": 1.0, "regb1": 1.0}  #', 'ARM_LAM = {"reg1": 0.3, "regshuf1": 1.0, "regb1": 1.0}  #'),
 ("E05 ARM_LAM не применяется", 'mseed = rest[0] if rest else MSEED; lam = ARM_LAM.get(arm, lam)', 'mseed = rest[0] if rest else MSEED'),
 ("E06 regshuf1 без перестановки", 'SHUF = ("regshuf", "regshuf1")', 'SHUF = ("regshuf",)'),
 ("E07 перестановка с неподвижными точками (сдвиг 0)", 'np.roll(np.arange(n), int(rp.integers(1, n)))', 'np.roll(np.arange(n), int(rp.integers(0, n)))'),
 ("E08 перестановка — всегда сдвиг 1", 'np.roll(np.arange(n), int(rp.integers(1, n)))', 'np.roll(np.arange(n), 1)'),
 ("E09 голова b ослабляет головы a (старый вес)", 'c = s.lam * w / (n_ * T_ * 7); dh = 0', 'c = s.lam * w / (n_ * T_ * (8 if "b" in s.heads else 7)); dh = 0'),
 ("E10 MSEED 3250", 'MSEED = 3240  #', 'MSEED = 3250  #'),
 ("E11 пробник — зерно MSEED + 2", 'np.random.default_rng((MSEED if mseed is None else mseed) + 1)', 'np.random.default_rng((MSEED if mseed is None else mseed) + 2)'),
 ("E12 tests() не слушает зерно", 'r = np.random.default_rng(MSEED if mseed is None else mseed); out = {}', 'r = np.random.default_rng(MSEED); out = {}'),
 ("E13 run: мерные наборы без зерна", 'TS = tests(mseed); curve = []', 'TS = tests(); curve = []'),
 ("E14 run: пробник без зерна", 'PS = probe_set(mseed); PSp', 'PS = probe_set(); PSp'),
 ("E15 main не передаёт зерно", 'jobs = [(A.arm, s, A.steps, A.lam, A.H, A.out, A.mseed) for', 'jobs = [(A.arm, s, A.steps, A.lam, A.H, A.out) for'),
 ("E16 json пишет MSEED, а не зерно жизни", 'mseed=mseed, mark=', 'mseed=MSEED, mark='),
 ("E17 уверенность — P правильного ответа", 'c = float(P.max(1).mean()); return c', 'c = float(P[np.arange(len(Y)), Y].mean()); return c'),
 ("E18 самообман с обратным знаком", 'return c, c - float((P.argmax(1) == Y).mean())', 'return c, float((P.argmax(1) == Y).mean()) - c'),
 ("E19 уверенность без пустого шага и маркера", 'CS = {L: conf_self(net, pad(arm, TS[L][0]), TS[L][1]) for L in LENS}', 'CS = {L: conf_self(net, TS[L][0], TS[L][1]) for L in LENS}'),
 ("E20 пробник h_T−1 у think — состояние до пустого шага", 'i = X.shape[0] - 1 - (THINK if PAUSE.get(arm) == "post" else 0)', 'i = X.shape[0] - 1'),
 ("E21 пробник h_T−1 — на шаг раньше", 'h = cache[i][1]; tr, te', 'h = cache[i - 1][1]; tr, te'),
 ("E22 пробник h_T−1: метка b mod 7 вместо (b // 10) mod 7", 'y = ((b // 10) % 7).astype(np.int64); out["bmod7"]', 'y = (b % 7).astype(np.int64); out["bmod7"]'),
 ("E23 пробник h_T−1 без пустого шага", 'probe_prev=probe_prev(net, arm, PSp)', 'probe_prev=probe_prev(net, arm, PS)'),
 ("E24 json: вес маркера всегда 1", 'mark=MARK.get(arm, 1.0)', 'mark=1.0'),
 ("E25 endmark с головами", '"endmark": "",', '"endmark": "a",'),
 ("E26 base3 — другие веса", 'ri = np.random.default_rng([seed, 32])  #', 'ri = np.random.default_rng([seed, 32] + ([1] if arm == "base3" else []))  #'),
 ("E27 reg1 с головой b", '"reg1": "a",', '"reg1": "ab",'),
 ("E28 итог endmark без маркера", 'final={f"acc{L}": acc(net, pad(arm, TS[L][0]), TS[L][1]) for L in LENS}', 'final={f"acc{L}": acc(net, pad(arm, TS[L][0]) if arm not in MARK else TS[L][0], TS[L][1]) for L in LENS}'),
 ("E29 обучение endmark без маркера", 'X = pad(arm, encode(a, b, T)); Y = truth(a, b)', 'X = pad(arm, encode(a, b, T)) if arm not in MARK else encode(a, b, T); Y = truth(a, b)'),
]
MRD = [  # kid/reg32_read.py
 ("R01 «решает» — от 6 из 10", 'SOLVES = 5  #', 'SOLVES = 6  #'),
 ("R02 «решает» — строго больше 5", '"solves": int(sum(solved(r) for r in rs)) >= SOLVES', '"solves": int(sum(solved(r) for r in rs)) > SOLVES'),
 ("R03 скорость без EPS (строго больше 0,9)", 'if x["acc7"] >= SOLVED - EPS), None)', 'if x["acc7"] > SOLVED), None)'),
 ("R04 скорость — последняя точка, а не первая", 'next((x["step"] for x in r["curve"] if', 'next((x["step"] for x in reversed(r["curve"]) if'),
 ("R05 скорость по длине 5", 'if x["acc7"] >= SOLVED - EPS), None)', 'if x["acc5"] >= SOLVED - EPS), None)'),
 ("R06 разные зёрна не останавливают сводку", 'assert len(ms) == 1, f"разные зёрна', 'assert True or len(ms) == 1, f"разные зёрна'),
 ("R07 нет пары think − endmark", '("endmark", "base2"), ("think", "endmark"),', '("endmark", "base2"),'),
 ("R08 пара endmark − base2 перевёрнута", '("endmark", "base2"), ("think", "endmark"),', '("base2", "endmark"), ("think", "endmark"),'),
 ("R09 пробник h_T−1 в сводке — из пробника h_T", 'round(float(np.mean([r["probe_prev"][k]["acc"] for r in rs])), 4) for k in rs[0]["probe_prev"]',
  'round(float(np.mean([r["probe"][k]["acc"] for r in rs])), 4) for k in rs[0]["probe_prev"]'),
 ("R10 самообман сводки — длины 4, 7, 13", 'for L in (4, 7, 10)}} if all("self" in r', 'for L in (4, 7, 13)}} if all("self" in r'),
 ("R11 самообман сводки — уверенность", 'round(float(np.mean([r["self"][f"self{L}"] for r in rs])), 4)', 'round(float(np.mean([r["conf"][f"conf{L}"] for r in rs])), 4)'),
 ("R12 «растут в конце» без EPS", 'tail_growth(r) >= GROW - EPS for r in rs', 'tail_growth(r) >= GROW for r in rs'),
 ("R13 EPS 1e-2", 'EPS = 1e-9  #', 'EPS = 1e-2  #'),
 ("R14 сводка без endmark", '"thinkpre", "endmark", "base3"', '"thinkpre", "base3"'),
]
MGEN = [  # jobs/make_pilot.py
 ("G01 задание C без regb1", '"l": ("base3", "reg1", "regshuf1", "regb1")}', '"l": ("base3", "reg1", "regshuf1")}'),
 ("G02 endmark в задании A", '"p": ("base", "reg", "regshuf", "regb"), "q": ("base2", "think", "thinkpre", "endmark")', '"p": ("base", "reg", "regshuf", "regb", "endmark"), "q": ("base2", "think", "thinkpre")'),
 ("G03 сводка не в hold/", 'open(os.path.join(out, "hold", "reg32_pilot_sum.sh"), "w")', 'open(os.path.join(out, "reg32_pilot_sum.sh"), "w")'),
 ("G04 numpy без версии", 'pip install -q numpy==2.5.5', 'pip install -q numpy'),
 ("G05 задание не гоняет проверку р1", 'python3 kid/test_reg32_r1.py > "$OUT/test_r1.txt" 2>&1 || {{ echo "проверка проверяющего (р1) не прошла"; cat "$OUT/test_r1.txt"; exit 1; }}', 'true > "$OUT/test_r1.txt"'),
 ("G06 провал проверки р1 не останавливает", 'cat "$OUT/test_r1.txt"; exit 1; }}', 'cat "$OUT/test_r1.txt"; }}'),
 ("G07 жизни без --mseed", '--steps {steps} --mseed {mseed} >', '--steps {steps} >'),
 ("G08 зерно по умолчанию 3250", 'ms = int(a[a.index("--mseed") + 1]) if "--mseed" in a else 3240', 'ms = int(a[a.index("--mseed") + 1]) if "--mseed" in a else 3250'),
 ("G09 замок без test_reg32_r1", '"kid/construct_gru.py", "kid/test_reg32_r1.py", "kid/test_reg32_read_r1.py"', '"kid/construct_gru.py", "kid/test_reg32_read_r1.py"'),
 ("G10 сводка без проверки границы", 'for t in test_reg32_read_r1 test_reg32_boundary_r1; do', 'for t in test_reg32_read_r1; do'),
 ("G11 сводка не ждёт json задания C", 'need = " ".join(f"gha_out/reg32_{j}$s/runs/{a}_s$s.json" for j, arms in JOBS.items() for a in arms)',
  'need = " ".join(f"gha_out/reg32_{j}$s/runs/{a}_s$s.json" for j, arms in list(JOBS.items())[:2] for a in arms)'),
 ("G12 сводка не читает папки задания C", 'dirs = " ".join(f"gha_out/reg32_{j}{s}/runs" for j in JOBS for s in SEEDS)', 'dirs = " ".join(f"gha_out/reg32_{j}{s}/runs" for j in list(JOBS)[:2] for s in SEEDS)'),
 ("G13 сиды 91–100", 'SEEDS = range(90, 100)', 'SEEDS = range(91, 101)'),
 ("G14 сводка в hold/ без права запуска", 'for d in (out, os.path.join(out, "hold")):', 'for d in (out,):'),
]
SETS = {"reg32": ("kid/reg32.py", M32, [["kid/reg32.py", "--selftest"], ["kid/test_reg32_r1.py", "{R}"]]),
        "read": ("kid/reg32_read.py", MRD, [["kid/reg32_read.py", "--selftest"], ["kid/test_reg32_read_r1.py", "{R}"], ["kid/test_reg32_boundary_r1.py", "{R}"]]),
        "gen": (f"{J}/make_pilot.py", MGEN, [[f"{J}/test_make_pilot_r1.py", "{R}"]])}
want = [x for x in sys.argv[1:] if x in SETS] or list(SETS)
ONLY = next((set(x.split(",")) for x in sys.argv[1:] if x not in SETS), None)  # повторный заход: только эти мутанты (их номера через запятую)
for key in want:
    src, M, checks = SETS[key]; s0 = open(src).read(); alive = []; by = {}
    if ONLY: M = [m for m in M if m[0].split()[0] in ONLY]
    for nm, a, b in M:
        assert s0.count(a) == 1, (key, nm, s0.count(a))
        R = os.path.join(TMP, key, nm.split()[0]); os.makedirs(os.path.join(R, "kid")); os.makedirs(os.path.join(R, J))
        for f in KID: shutil.copy(os.path.join("kid", f), os.path.join(R, "kid", f))
        for f in ("make_pilot.py", "test_make_pilot_r1.py"): shutil.copy(os.path.join(J, f), os.path.join(R, J, f))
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
