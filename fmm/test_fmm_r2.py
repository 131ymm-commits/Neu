"""FMM-01: самопроверка проверяющего, раунд 2 — копия reviewer/rounds/2026-12-15_FMM-01_2/selfcheck_r2.py
(sha256 88959cb58cf8e4e3…; пины — test_fmm_r2_pins.json, копия selfcheck_r2_pins.json, sha256 3f916f0c425f8666…).
Принята по находке 2 раунда 2 (ворота 5): его 50 живых мутантов, меняющих поведение, она убивает. Мои правки копии:
- путь к пинам — test_fmm_r2_pins.json рядом с этим файлом;
- Q14 и подменный KM в Q14–Q16: сид вызова KM — seed0·10⁶ + k (находка 6; было seed0·1000 + k);
- Q19 (моя): сухой прогон не берёт сидов пилота (находка 3);
- Q18 (моя): нулевая строка в выводе KM (находка 1) — мой стенд, не его: схема 2×2×4 ранга 14 из двух Штрассенов плюс
  строка «)*(b11)*(c11)», KM сообщает ранг 15; ждём ok, best 14, best_reported 15, zero_rows 1.
Исходный текст проверяющего — ниже, без других изменений.
"""
"""FMM-01, раунд 2 проверяющего: самопроверка, которая добивает живых мутантов (предлагается автору как fmm/test_fmm_r2.py —
добавить в каждое задание после fmm/test_fmm_c.py --b). Ожидаемые значения — независимые: из устройства алгоритма, из README §5
и из табл. 1 KM, а не из сравнения с исходным кодом. Исключение — закреплённые выводы (раздел «пины»): они сняты с кода f21b237f
и ловят любую перемену пути на редких ветвях (неудачный плюс, каскад после плюса, запрет шага назад после сведения).
Код KM не запускается: км-обвязка проверяется на подменном «коде KM» (скрипт на Python).
python3 selfcheck_r2.py [ПАПКА_fmm] [--make-pins]   → строки «ок …» / «ПРОВАЛ …», выход 1 при провале."""
import json, os, subprocess, sys, tempfile, time

ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
CODE = os.path.abspath(ARGS[0]) if ARGS else os.path.dirname(os.path.abspath(__file__))
HERE = os.path.dirname(os.path.abspath(__file__))
PINS = os.path.join(HERE, "test_fmm_r2_pins.json")  # копия selfcheck_r2_pins.json проверяющего
MAKE = "--make-pins" in sys.argv
TMP = tempfile.mkdtemp(prefix="sc2_")
sys.path.insert(0, CODE)
FAIL = []


def check(name, cond, info=""):
    print(("ок      " if cond else "ПРОВАЛ  ") + name + ("" if cond else "  [" + str(info)[:160] + "]"), flush=True)
    if not cond: FAIL.append(name)


def safe(fn):
    try:
        return fn()
    except Exception as e:  # noqa: BLE001
        return "EXC " + type(e).__name__ + ": " + str(e)[:80]


# ======================= C: fmm/flip.c, fmm/pool.c, fmm/flipcore.h =======================
B = {}
for prog in ("flip", "pool"):
    B[prog] = os.path.join(TMP, prog)
    r = subprocess.run(["gcc", "-O2", "-o", B[prog], os.path.join(CODE, prog + ".c")], capture_output=True, text=True)
    check(f"C0. {prog}.c собирается", r.returncode == 0, r.stderr[-200:])


def wr(name, terms):
    fn = os.path.join(TMP, name)
    open(fn, "w").write("%d\n" % len(terms) + "".join("%x %x %x\n" % t for t in terms)); return fn


def run(prog, args, init=None, timeout=30):
    cmd = [B[prog]] + [str(a) for a in args] + ([init] if init else [])
    t0 = time.time()
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.returncode, r.stdout, time.time() - t0
    except subprocess.TimeoutExpired:
        return -9, "", time.time() - t0


def parse(txt):
    """B-строки (ранг), S (поля), лучшая и текущая схемы."""
    L = txt.rstrip("\n").split("\n") if txt else []
    Bs = [int(l.split()[1]) for l in L if l.startswith("B ")]
    Si = next((i for i, l in enumerate(L) if l.startswith("S ")), None)
    if Si is None: return Bs, None, None, None
    S = L[Si].split(); best = []; i = Si + 1
    while i < len(L) and not L[i].startswith("C "): best.append(L[i]); i += 1
    cur = L[i + 1:] if i < len(L) else None
    return Bs, S, best, cur


def norm(txt):
    out = []
    for line in txt.rstrip("\n").split("\n"):
        f = line.split()
        if f and f[0] == "B": out.append(" ".join(f[:3]))
        elif f and f[0] == "S": out.append(" ".join(f[:3] + f[4:]))
        else: out.append(line)
    return out


STRASSEN = [(0x9, 0x9, 0x9), (0xc, 0x1, 0xc), (0x1, 0xa, 0xa), (0x8, 0x5, 0x5), (0x3, 0x8, 0x3), (0x5, 0x3, 0x8), (0xa, 0xc, 0x1)]
std2 = [(1 << (i * 2 + j), 1 << (j * 2 + k), 1 << (i * 2 + k)) for i in range(2) for j in range(2) for k in range(2)]
t0_ = std2[0]
CASC = std2[1:] + [(t0_[0], t0_[1], 0x1), (t0_[0], t0_[1], 0x2), (t0_[0], t0_[1], 0x2 ^ t0_[2] ^ 0x1)]  # ранг 10, сводится дважды
ZERO2 = std2 + [(0x3, 0x3, 0x0)]  # ранг 9: нулевой множитель в позиции 2
HI223 = [(14, 13, 42), (2, 21, 10), (10, 33, 19), (1, 19, 54), (3, 51, 19), (11, 34, 15), (11, 6, 6), (13, 26, 19), (3, 23, 11),
         (4, 6, 18), (2, 42, 59), (8, 39, 27), (15, 24, 40), (7, 2, 27), (6, 24, 28), (10, 24, 17), (7, 38, 24), (2, 10, 25),
         (10, 11, 45), (4, 25, 31), (1, 43, 44), (6, 16, 50), (1, 7, 32), (8, 14, 13), (5, 26, 22), (8, 43, 1), (5, 1, 33),
         (11, 52, 53), (3, 57, 49), (3, 56, 52), (10, 2, 50), (15, 33, 24), (9, 21, 4), (8, 8, 59), (15, 11, 18), (7, 16, 10),
         (7, 27, 22), (3, 19, 43), (8, 52, 11)]  # несводимая 2×2×3 ранга 39 (текущая схема flip 2 2 3 31 20000 3 0 0 0)
fs, fc, fz, fh = wr("s.txt", STRASSEN), wr("c.txt", CASC), wr("z.txt", ZERO2), wr("h.txt", HI223)

if all(os.path.exists(B[p]) for p in B):
    # C1. Граница пропуска изолированных итераций (Arai, алг. 3: плюс на итерации, где l > L, в том числе на последней).
    # Штрассен изолирован: итерация 1 — l = 1; итерации 2…8 пропускаются (l → 8 > L = 7) → плюс на 8-й, последней итерации.
    rc, txt, _ = run("flip", [2, 2, 2, 24, 8, 7, 0, 0, 0], fs)
    Bs, S, best, cur = parse(txt)
    check("C1. изолированный Штрассен, L = 7, 8 итераций: ровно 1 плюс на последней итерации, it = 8, текущий ранг 8",
          rc == 0 and S is not None and S[4] == "8" and S[5] == "1" and S[8] == "0" and cur is not None and len(cur) == 8, (rc, S))
    # C2. Через 11 итераций (L = 10) — два плюса не раньше чем через L + 1 итераций без спада: 1000 итераций → плюсов ≥ 1
    # и итераций ровно 1000
    rc, txt, _ = run("flip", [2, 2, 2, 21, 1000, 10, 0, 0, 0], fs)
    Bs, S, best, cur = parse(txt)
    check("C2. изолированный Штрассен, L = 10: путь доходит до 1000 итераций и делает плюсы", rc == 0 and S is not None and S[4] == "1000"
          and int(S[5]) >= 1, (rc, S))
    # C3. Алгоритм 2 KM: уровни пула идут строго по одному (шаг 3 и шаг 4 алг. 1 — одно сведение), выхода 3 нет;
    # со сводимого старта (каскад, нулевой множитель) пул доходит до 7: схемы, сведённые на шаге 3 (0 шагов), идут в пул.
    for name, args, init, want in [("каскад, ранг 10", [2, 2, 2, 24, 1000, 3, 7, 3], fc, 7), ("нулевой множитель, ранг 9", [2, 2, 2, 25, 1000, 3, 7, 3], fz, 7),
                                   ("2×2×3 ранга 39, сид 31", [2, 2, 3, 31, 2000, 4, 11, 0], fh, None),
                                   ("2×2×3 ранга 39, сид 33", [2, 2, 3, 33, 2000, 4, 11, 0], fh, None)]:
        rc, txt, _ = run("pool", args, init)
        Bs, S, best, cur = parse(txt)
        steps1 = len(Bs) >= 2 and all(a - b == 1 for a, b in zip(Bs, Bs[1:]))
        check(f"C3. пул с {name}: выход 0, уровни по одному" + (f", дошёл до {want}" if want else ""),
              rc == 0 and S is not None and steps1 and (want is None or int(S[1]) == want), (rc, Bs[:6], S))
    # C4. Пул с изолированного старта: алг. 1 даёт ⊥ (нет соседей) — уровень не меняется, выход 0, сводка есть
    rc, txt, sec = run("pool", [2, 2, 2, 26, 1000, 3, 0, 0.2], fs)
    Bs, S, best, cur = parse(txt)
    check("C4. пул с изолированного Штрассена: ⊥, ранг 7, выход 0", rc == 0 and S is not None and S[1] == "7" and Bs == [7], (rc, Bs, S))
    # C5. Пределы времени: по отношению к пределу (запас 1,5×), а не по абсолютному порогу
    for name, prog, args, lim in [("flip 3×3×3, 0,5 с", "flip", [3, 3, 3, 28, 10**12, 0, 0, 0, 0.5], 0.5),
                                  ("pool 3×3×3, 0,25 с", "pool", [3, 3, 3, 29, 10**6, 50, 0, 0.25], 0.25),
                                  ("pool 5×5×5, ℓ = 10⁶, 0,3 с", "pool", [5, 5, 5, 21, 10**6, 3, 0, 0.3], 0.3)]:
        rc, txt, sec = run(prog, args, timeout=20)
        Bs, S, best, cur = parse(txt)
        check(f"C5. предел времени {name}: выход 0, сводка есть, время ≤ 1,5 × предела", rc == 0 and S is not None and sec <= 1.5 * lim,
              (rc, round(sec, 3)))
    # C6. Пины: закреплённый вывод (без секунд) редких ветвей
    PIN_RUNS = {"iso L10 w0": ("flip", [2, 2, 2, 21, 1000, 10, 0, 0, 0], fs), "iso L10 w1": ("flip", [2, 2, 2, 22, 997, 10, 1, 0, 0], fs),
                "plus fails 112": ("flip", [1, 1, 2, 30, 60, 3, 0, 0, 0], None),
                "plus cascade 223": ("flip", [2, 2, 3, 39, 20000, 10, 0, 0, 0], None),
                "w1 222 52 L3": ("flip", [2, 2, 2, 52, 3000, 3, 1, 0, 0], None),
                "pool hi223 31": ("pool", [2, 2, 3, 31, 2000, 4, 11, 0], fh), "pool hi223 33": ("pool", [2, 2, 3, 33, 2000, 4, 11, 0], fh),
                "pool cascade": ("pool", [2, 2, 2, 24, 1000, 3, 7, 3], fc), "pool zero2": ("pool", [2, 2, 2, 25, 1000, 3, 7, 3], fz)}
    got = {}
    for k, (prog, args, init) in PIN_RUNS.items():
        rc, txt, _ = run(prog, args, init); got[k] = [rc] + norm(txt)
    if MAKE:
        json.dump(got, open(PINS, "w"), ensure_ascii=False, indent=0); print("пины записаны:", PINS)
    else:
        pins = json.load(open(PINS))
        bad = [k for k in PIN_RUNS if pins.get(k) != got[k]]
        check("C6. пины редких ветвей (неудачный плюс, каскад после плюса, шаг назад после сведения, пулы со сводимых стартов)",
              not bad, bad)

# ======================= verify.py =======================
V = safe(lambda: __import__("verify"))
if isinstance(V, str):
    check("V0. verify.py импортируется", False, V)
else:
    def out_text(best, cur, traj=((8, 0), (7, 12)), extra_B="", s_extra="", c_count=None):
        L = [f"B {r} {f} 0.0{k}" + extra_B for k, (r, f) in enumerate(traj)]
        L.append(f"S {len(best)} 100 0.1 100 0 0 1 0" + s_extra)
        L += ["%x %x %x" % t for t in best]
        L.append(f"C {len(cur) if c_count is None else c_count}")
        L += ["%x %x %x" % t for t in cur]
        return "\n".join(L) + "\n"

    def rep(txt, n=2, m=2, p=2):
        fn = os.path.join(TMP, "v.txt"); open(fn, "w").write(txt)
        r = safe(lambda: V.report(fn, n, m, p))
        return r if isinstance(r, str) else r.get("ok")

    check("V1. верный вывод (Штрассен, трасса 8 → 7) — ok", rep(out_text(STRASSEN, STRASSEN)) is True)
    check("V2. лучшая схема с нулевым множителем — не ok (nonzero)", rep(out_text(STRASSEN + [(0x3, 0x0, 0x5)], STRASSEN, traj=((8, 0),))) is not True)
    check("V3. множитель с битом ровно 1 << (n·m) — не ok (in_format)", rep(out_text(STRASSEN + [(16, 1, 1)], STRASSEN, traj=((8, 0),))) is not True)
    check("V4. трасса не строго убывает (8, 8, 7) — не ok", rep(out_text(STRASSEN, STRASSEN, traj=((8, 0), (8, 5), (7, 12)))) is not True)
    check("V5. строка B с лишним полем — не ok или ошибка разбора", rep(out_text(STRASSEN, STRASSEN, extra_B=" x")) is not True)
    check("V6. сводка S с лишним полем — не ok или ошибка разбора", rep(out_text(STRASSEN, STRASSEN, s_extra=" 9")) is not True)
    check("V7. строка C не совпадает с числом строк схемы — не ok или ошибка разбора", rep(out_text(STRASSEN, STRASSEN, c_count=6)) is not True)
    # несводимость (KM, опр. 2): пары с двумя общими множителями, группа из трёх с зависимыми множителями, нулевой множитель,
    # группа, видимая только по позиции 2
    irr = [safe(lambda t=t: V.irreducible(t)) for t in (STRASSEN, [(1, 1, 1), (1, 1, 2)], [(1, 1, 4), (1, 2, 8), (1, 3, 16)],
                                                         [(1, 1, 0), (2, 2, 2)], [(1, 4, 8), (2, 8, 8), (4, 12, 8)])]
    check("V8. irreducible: Штрассен — да; пара, группа из трёх, нулевой множитель, группа по позиции 2 — нет",
          irr == [True, False, False, False, False], irr)

# ======================= km_import.py =======================
K = safe(lambda: __import__("km_import"))
if isinstance(K, str):
    check("I0. km_import.py импортируется", False, K)
else:
    it = safe(lambda: K.init_text(STRASSEN))
    check("I1. init_text — шестнадцатеричная запись, которую читает flip.c (load: %x)",
          it == "7\n9 9 9\nc 1 c\n1 a a\n8 5 5\n3 8 3\n5 3 8\na c 1\n", it)

# ======================= pilot.py: команды и критерии против README §5 =======================
P = safe(lambda: __import__("pilot"))
if isinstance(P, str):
    check("Q0. pilot.py импортируется", False, P)
else:
    CMDS = []

    def fake_par(tasks, workers):
        out = {}
        for k, c, o, t in tasks:
            CMDS.append(tuple(str(x) for x in c[1:])); out[k] = {"rc": 0, "wall": 1.0, "stderr": ""}
        return out
    REAL_CO = P.check_out
    P.par = fake_par; P.DRY = False
    EXE = {"flip": "FLIP", "pool": "POOL"}
    # ---- П1 ----
    def mk_p1(n_w1_23, n_w0_23, bad_w1=(), bad_23=()):
        def co(o, fmt):
            b = os.path.basename(o)[:-4]; kind, seed = int(b[1]), int(b.split("_s")[1]) - 1000
            okr = not (kind == 1 and seed in bad_w1)
            best = 23 if ((seed <= n_w1_23 or seed in bad_23) if kind == 1 else seed <= n_w0_23) else 24
            return {"ok": okr, "best": best, "traj": [(27, 0), (24, 100 + seed)] + ([(23, 1000 + seed)] if best == 23 else [])}
        return co
    P.check_out = mk_p1(90, 0); CMDS.clear()
    r = safe(lambda: P.p1(EXE, TMP, 4))
    want = {(*"333", str(s), str(10**7), "0", str(k), "23", "0") for k in (1, 0) for s in range(1001, 1101)}
    check("Q1. П1: 200 путей 3×3×3 — сиды 1001–1100 для walk 1 и walk 0, 10⁷ итераций, L = 0, остановка на 23", set(CMDS) == want and len(CMDS) == 200,
          sorted(set(CMDS) ^ want)[:2])
    check("Q2. П1: ровно 90 из 100 у walk 1 (граница) — критерий выполнен", not isinstance(r, str) and r["criterion"]["passed"] is True
          and r["criterion"]["reached_23_walk1"] == 90, r if isinstance(r, str) else r["criterion"])
    check("Q3. П1: время до 23 — по трассе (1000 + номер сида)", not isinstance(r, str) and
          sorted(x["iters_to_23"] for x in r["runs"] if x["walk"] == 1 and x["iters_to_23"] is not None) == [1000 + s for s in range(1, 91)])
    P.check_out = mk_p1(89, 100)
    r = safe(lambda: P.p1(EXE, TMP, 4))
    check("Q4. П1: 89 из 100 у walk 1 при 100 у walk 0 — критерий не выполнен (считается walk 1)", not isinstance(r, str) and r["criterion"]["passed"] is False, r if isinstance(r, str) else r["criterion"])
    P.check_out = mk_p1(89, 0, bad_w1=(99,), bad_23=(99,))
    r = safe(lambda: P.p1(EXE, TMP, 4))
    check("Q5. П1: «23» без правды не засчитывается, одна схема без правды — правда провалена",
          not isinstance(r, str) and r["criterion"]["reached_23_walk1"] == 89 and r["criterion"]["truth"] is False and r["criterion"]["passed"] is False,
          r if isinstance(r, str) else r["criterion"])
    # ---- П2 ----
    MUST_KM = {"222": 7, "223": 11, "224": 14, "233": 15, "225": 18, "234": 20, "333": 23}  # KM 2212.01175, табл. 1 (известные ранги)
    check("Q6. П2а: известные ранги совпадают с табл. 1 KM", dict(P.MUST) == MUST_KM, P.MUST)
    fm = ["222", "223", "224", "233", "225", "234", "333", "444"]
    P.check_out = lambda o, fmt: {"ok": True, "best": {"234": 21}.get(fmt, MUST_KM.get(fmt, 47))}; CMDS.clear()
    r = safe(lambda: P.p2(EXE, TMP, 4, fm, 900))
    want = {(*f, str(2001 + P.FORMATS.index(f)), str(10**6), "200", str(MUST_KM.get(f, 0)), "900") for f in fm}
    check("Q7. П2: команды — сид 2001 + номер формата, ℓ = 10⁶, s = 200, цель — известный ранг или 0, предел", set(CMDS) == want,
          sorted(set(CMDS) ^ want)[:2])
    check("Q8. П2а: 2×3×4 не дошёл (21 при 20) — критерий не выполнен", not isinstance(r, str) and r["criterion"]["passed"] is False,
          r if isinstance(r, str) else r["criterion"])
    # ---- П3а ----
    def mk_p3(w, wo, bad=()):
        def co(o, fmt):
            b = os.path.basename(o)[:-4]; L = int(b[1:].split("_s")[0]); s = int(b.split("_s")[1]) - 3001
            v = (w if L > 0 else wo)[s]
            return {"ok": not (L > 0 and s in bad), "best": v, "traj": [(64, 0), (v + 3, 5 * 10**6), (v, 9 * 10**7)]}
        return co
    P.check_out = mk_p3([48, 48, 48, 48, 49, 51, 51, 51, 51, 51], [50, 50, 50, 50, 50, 51, 51, 51, 51, 51]); CMDS.clear()
    r = safe(lambda: P.p3a(EXE, TMP, 4))
    want = {("4", "4", "4", str(s), str(10**8), str(L), "0", "0", "0") for s in range(3001, 3011) for L in (5000, 0)}
    check("Q9. П3а: команды — 4×4×4, сиды 3001–3010, T = 10⁸, L = 5·10³ и 0, walk 0", set(CMDS) == want, sorted(set(CMDS) ^ want)[:2])
    check("Q10. П3а: медианы чётного числа — среднее двух средних (50 против 50,5) — критерий выполнен",
          not isinstance(r, str) and r["criterion"]["median_plus"] == 50 and r["criterion"]["median_noplus"] == 50.5 and r["criterion"]["passed"] is True,
          r if isinstance(r, str) else r["criterion"])
    check("Q11. П3а: наименьший ранг на T по трассе (10⁶ → 64, 10⁷ → v + 3, 10⁸ → v)", not isinstance(r, str) and
          r["runs"][0]["min_rank_at"] == {"10000": 64, "100000": 64, "1000000": 64, "10000000": r["runs"][0]["best"] + 3, "100000000": r["runs"][0]["best"]},
          None if isinstance(r, str) else r["runs"][0]["min_rank_at"])
    P.check_out = mk_p3([50] * 10, [50] * 10)
    r = safe(lambda: P.p3a(EXE, TMP, 4))
    check("Q12. П3а: равные медианы — критерий не выполнен (строго ниже)", not isinstance(r, str) and r["criterion"]["passed"] is False)
    # ---- П3б ----
    KML, RUNS = [], []
    real_km, real_run1 = P.km_loop, P.run1
    P.km_loop = lambda kmbin, fmt, seconds, L, seed0, work, keep: (KML.append((fmt, seconds, L, seed0)) or {"code": "KM2023", "seed": seed0, "ok": True, "best": 50})
    P.run1 = lambda cmd, outpath, timeout: (RUNS.append((tuple(str(x) for x in cmd[1:]), timeout)) or {"rc": 0, "wall": 1.0, "stderr": ""})
    P.check_out = lambda o, fmt: {"ok": True, "best": 49}
    stub = os.path.join(TMP, "kmdir"); os.makedirs(stub, exist_ok=True); open(os.path.join(stub, "stub_km.py"), "w").write("")
    r = safe(lambda: P.p3b(EXE, TMP, 4, "444", 1800, stub))
    P.km_loop, P.run1 = real_km, real_run1
    want_o = {(("4", "4", "4", str(s), str(10**15), str(10**6), "0", "0", "1800"), 2400) for s in range(3101, 3105)}
    want_k = {("444", 1800, 10**6, s) for s in range(3201, 3205)}
    check("Q13. П3б: наш код — сиды 3101–3104, walk 0, L = 10⁶, тот же предел времени; KM — сиды 3201–3204, L = 10⁶, тот же предел",
          set(RUNS) == want_o and set(KML) == want_k and len(KML) == 4, (sorted(set(RUNS) ^ want_o)[:1], sorted(set(KML) ^ want_k)[:2]))
    # km_loop на подменном коде KM: аргументы CLI KM (L, split = 1, restart = 1, split distance 10, их проверка 0, сид);
    # время — весь предел; вывод с рангом меньше числа слагаемых — не ok
    fake = os.path.join(TMP, "fakekm.py")
    open(fake, "w").write("#!/usr/bin/env python3\nimport sys, json\nf, n, m, p, L, sp, rs, dist, chk, seed = sys.argv[1:11]\n"
                          "open('args.log', 'a').write(json.dumps(sys.argv[1:]) + '\\n')\n"
                          "lines = [x for x in open(f).read().split('\\n') if x.strip()]\n"
                          "lie = 1 if int(seed) // 10**6 == 7 else 0\nname = 'kf%s.exp' % seed\nopen(name, 'w').write('\\n'.join(lines) + '\\n')\n"
                          "print('%s,%d' % (name, len(lines) - lie))\n")
    os.chmod(fake, 0o755)
    res = {}
    for seed0 in (6, 7):
        w = os.path.join(TMP, f"kmw{seed0}")
        rr = safe(lambda: P.km_loop(fake, "222", 0.4, 1000, seed0, w, os.path.join(TMP, f"keep{seed0}.exp")))
        lg = os.path.join(w, "args.log")
        res[seed0] = (rr, [json.loads(x) for x in open(lg)] if os.path.exists(lg) else [])
    r6, a6 = res[6]; r7, _ = res[7]
    check("Q14. km_loop: аргументы KM — n m p L 1 1 10 0 сид, сиды вызовов 6·10⁶, 6·10⁶ + 1, … (находка 6)", bool(a6) and all(a[1:9] == ["2", "2", "2", "1000", "1", "1", "10", "0"] for a in a6)
          and [a[9] for a in a6] == [str(6 * 10**6 + i) for i in range(len(a6))], a6[:1])
    check("Q15. km_loop: честный подменный KM — ok; работает весь предел (≥ 0,9 × 0,4 с)", not isinstance(r6, str) and r6["ok"] is True and r6["wall"] >= 0.36,
          r6 if isinstance(r6, str) else (r6["ok"], r6["wall"]))
    check("Q16. km_loop: ранг в выводе KM меньше числа слагаемых — не ok", not isinstance(r7, str) and r7["ok"] is False, r7)
    # ---- Q18 (моя, находка 1): нулевая строка в выводе KM ----
    import scheme as S2
    def km_text(terms, n, m, p, zero_rows=()):
        def fac(x, letter, r, c, tr=False):
            names = [f"{letter}{(k % c) + 1}{(k // c) + 1}" if tr else f"{letter}{(k // c) + 1}{(k % c) + 1}" for k in range(r * c) if x >> k & 1]
            return "(" + "+".join(names) + ")" if names else ")"
        rows = [fac(a, "a", n, m) + "*" + fac(b, "b", m, p) + "*" + fac(c, "c", n, p, tr=True) for a, b, c in terms]
        return "\n".join(rows + list(zero_rows)) + "\n"
    S224 = [(a, ((b >> 2) << 4 | (b & 3)) << (2 * t), ((c >> 2) << 4 | (c & 3)) << (2 * t)) for t in (0, 1) for a, b, c in STRASSEN]
    zt = os.path.join(TMP, "zero224.exp"); open(zt, "w").write(km_text(S224, 2, 2, 4, zero_rows=[")*(b11)*(c11)"]))
    fz = os.path.join(TMP, "fakekm_zero.py")
    open(fz, "w").write("#!/usr/bin/env python3\nimport sys, shutil\nf, n, m, p, L, sp, rs, dist, chk, seed = sys.argv[1:11]\n"
                        "name = 'kz' + seed + '.exp'\nshutil.copy(" + repr(zt) + ", name)\nprint(name + ',15')\n")
    os.chmod(fz, 0o755)
    rz = safe(lambda: P.km_loop(fz, "224", 0.3, 1000, 8, os.path.join(TMP, "kmz"), os.path.join(TMP, "keepz.exp")))
    check("Q18. km_loop: схема KM 2×2×4 ранга 14 (верна по правде) и нулевая строка «)», KM сообщает 15 — ok, best 14, best_reported 15, zero_rows 1",
          S2.check_z2(S224, 2, 2, 4) and not isinstance(rz, str) and rz["ok"] is True and rz["best"] == 14 and rz["best_reported"] == 15 and rz["zero_rows"] == 1,
          rz if isinstance(rz, str) else {k: rz.get(k) for k in ("ok", "best", "best_reported", "zero_rows", "error")})
    # ---- Q19 (моя, находка 3): сухой прогон не берёт сидов пилота ----
    PILOT = set(range(1001, 1101)) | set(range(2001, 2001 + len(P.FORMATS))) | set(range(3001, 3011)) | set(range(3101, 3105)) | set(range(3201, 3205)) | {4001}
    P.DRY = True; P.par = fake_par; CMDS.clear(); KML2, RUNS2 = [], []
    P.check_out = lambda o, fmt: {"ok": True, "best": 7, "traj": [(8, 0), (7, 1)]}
    for fn in (lambda: P.p1(EXE, TMP, 4), lambda: P.p2(EXE, TMP, 4, ["222", "223", "333"], 5), lambda: P.p3a(EXE, TMP, 4), lambda: P.p4(EXE, TMP, 4, 1)):
        safe(fn)
    real_km, real_run1 = P.km_loop, P.run1
    P.km_loop = lambda kmbin, fmt, seconds, L, seed0, work, keep: (KML2.append(seed0) or {"code": "KM2023", "seed": seed0, "ok": True, "best": 50})
    P.run1 = lambda cmd, outpath, timeout: (RUNS2.append(int(cmd[4])) or {"rc": 0, "wall": 1.0, "stderr": ""})
    safe(lambda: P.p3b(EXE, TMP, 4, "444", 3, stub))
    P.km_loop, P.run1 = real_km, real_run1; P.DRY = False
    seeds = [int(c[3]) for c in CMDS] + RUNS2 + KML2
    check("Q19. сухой прогон (DRY): ни один сид П1, П2, П3а, П3б, П4 не из сидов пилота", len(CMDS) > 0 and len(RUNS2) == 4 and len(KML2) == 4 and not (set(seeds) & PILOT),
          (len(CMDS), len(RUNS2), len(KML2), sorted(set(seeds) & PILOT)[:5]))
    # ---- check_out ----
    P.check_out = REAL_CO
    def wr_out(name, best):
        fn = os.path.join(TMP, name)
        open(fn, "w").write("B 8 0 0\nB 7 12 0.01\nS 7 100 0.1 100 0 0 1 0\n" + "".join("%x %x %x\n" % t for t in best) + "C 7\n" + "".join("%x %x %x\n" % t for t in STRASSEN))
        return fn
    co = [safe(lambda f=f: P.check_out(f, "222").get("ok")) for f in (wr_out("good.txt", STRASSEN), wr_out("bad.txt", STRASSEN[:-1] + [(STRASSEN[-1][0] ^ 1, STRASSEN[-1][1], STRASSEN[-1][2])]))]
    junk = os.path.join(TMP, "junk.txt"); open(junk, "w").write("нет вывода\n")
    co.append(safe(lambda: P.check_out(junk, "222").get("ok")))
    check("Q17. check_out: верный вывод — ok; неверная схема — не ok; неразборный вывод — не ok", co == [True, False, False], co)

print("ИТОГ:", "всё прошло" if not FAIL else f"провалов {len(FAIL)}")
sys.exit(1 if FAIL else 0)
