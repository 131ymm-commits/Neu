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


STRASSEN = [(0x9, 0x9, 0x9), (0xc, 0x1, 0xc), (0x1, 0xa, 0xa), (0x8, 0x5, 0x5), (0x3, 0x8, 0x3), (0x5, 0x3, 0x8), (0xa, 0xc, 0x1)]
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
