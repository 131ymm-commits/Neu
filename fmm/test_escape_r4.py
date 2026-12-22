"""Самопроверка проверяющего для fmm/escape.py (FMM-01 р4, ворота 5): добивает живых мутантов автора-самопроверки.
Без flip.c на сидах опыта: вызовы flip.c подменены заглушками, main() — на подменённых ветвях. Числа и литералы — из README §6 «П5».
Запуск: python3 test_escape_r4.py (ESCAPE_DIR — папка с escape.py, по умолчанию fmm/ репозитория) → «ИТОГ: всё прошло».
Копия автора кода (17.12.2026) с reviewer/rounds/2026-12-16_FMM-01_4/test_escape_r4.py под код П5 после р4; каждая правка помечена «правка:»."""
import io, json, os, statistics, subprocess, sys, tempfile, contextlib
D = os.environ.get("ESCAPE_DIR") or os.path.dirname(os.path.abspath(__file__))   # правка: копия лежит в fmm/
sys.path.insert(0, D)
import escape as E, scheme as S, verify as V  # noqa: E402
FAIL = []
def ok(c, name):
    print(("ok   " if c else "ОТКАЗ ") + name); (None if c else FAIL.append(name))
REAL_TRUTH, REAL_RUN, REAL_STD, REAL_SUBRUN = E.truth, E.run_flip, S.standard, E.subprocess.run   # настоящие — до любых подмен
st = S.standard(*E.FULL)
# 1. Правда: каждый вид ошибки — свой отрицательный контроль; оба способа по отдельности
ok(REAL_TRUTH(st) is True, "1а школьная 4×4×4 — верна (положительный контроль)")
zero = st + [(1, 1, 0)]                                   # слагаемое с нулевым множителем: тензор тот же
ok(S.check_z2(zero, 4, 4, 4) and REAL_TRUTH(zero) is False, "1б нулевой множитель: тензор верен, правда — «неверна» (nonzero)")
hi = list(st); a, b, c = hi[0]; hi[0] = (a | (1 << 16), b, c)   # бит a вне 4×4: точная и случайная проверки его не видят
ok(S.check_z2(hi, 4, 4, 4) and REAL_TRUTH(hi) is False, "1в бит вне формата: тензор верен, правда — «неверна» (in_format)")
broken = list(st); a, b, c = broken[5]; broken[5] = (a ^ 1, b, c)   # a = 2 → 3: ненулевой и в формате (порча без примеси других видов)
assert broken[5][0] and V.check(broken, 4, 4, 4)["in_format"] and V.check(broken, 4, 4, 4)["nonzero"]
saved = (S.check_z2, S.check_z2_random)
S.check_z2_random = lambda *x, **k: True
ok(REAL_TRUTH(broken) is False, "1г случайная проверка подменена на «да» — точная одна ловит порчу")
S.check_z2_random = saved[1]; S.check_z2 = lambda *x, **k: True
ok(REAL_TRUTH(broken) is False, "1д точная подменена на «да» — случайная одна ловит порчу")
S.check_z2 = saved[0]
seen = []; rc = V.check
V.check = lambda terms, n, m, p, seed=0: (seen.append(seed), rc(terms, n, m, p, seed=seed))[1]
REAL_TRUTH(st, 123); V.check = rc
ok(seen == [123], "1е сид случайной проверки передаётся (123)")
# 2. Вызов flip.c: команда, init, отказ при неполном счёте итераций
cmds = []
def fake_sub(cmd, stdout=None, stderr=None, text=None, timeout=None, tries=None):
    cmds.append(list(cmd)); init = cmd[10] if len(cmd) > 10 else None
    terms = st if init is None else [tuple(int(x, 16) for x in l.split()) for l in open(init).read().split("\n")[1:] if l.strip()]
    n_ = len(terms); steps = int(cmd[5]) if tries is None else tries
    stdout.write(f"B {n_} 0 0\nS {n_} 0 0.1 {steps} 0 0 0 0\n" + "".join(f"{x:x} {y:x} {z:x}\n" for x, y, z in terms) + f"C {n_}\n" + "".join(f"{x:x} {y:x} {z:x}\n" for x, y, z in terms))
    return subprocess.CompletedProcess(cmd, 0, "", "")
E.subprocess.run = fake_sub
tmp = tempfile.mkdtemp()
r = E.run_flip("EXE", (4, 4, 4), 50010000, 777, None, os.path.join(tmp, "a.txt"))
ok(cmds[-1] == ["EXE", "4", "4", "4", "50010000", "777", "5000", "0", "0", "0"], f"2а команда: walk 0, L = 5000, цели и предела нет — {cmds[-1][6:]}")
ins = S.standard(2, 2, 2)
E.run_flip("EXE", (2, 2, 2), 1, 5, ins, os.path.join(tmp, "b.txt"))
txt = open(os.path.join(tmp, "b.txt") + ".init").read().split("\n")
ok(txt[0] == "8" and len([l for l in txt[1:] if l.strip()]) == 8 and cmds[-1][-1].endswith(".init"), "2б init: первая строка — число слагаемых (8), затем 8 строк")
E.subprocess.run = lambda *a, **k: fake_sub(*a, **k, tries=4)
try:
    E.run_flip("EXE", (2, 2, 2), 1, 5, None, os.path.join(tmp, "c.txt")); ok(False, "2в итераций меньше бюджета — отказ")
except RuntimeError:
    ok(True, "2в итераций меньше бюджета — отказ")
E.subprocess.run = REAL_SUBRUN
# 3. Учёт прогона: первое ≤ 48 не перезаписывается, первая строка трассы; возврат — текущая; поля конца
def fake(best, cur, traj=None, tries=100, flips=10):   # правка: flip.c отдаёт и число flip (р4 № 1)
    return {"traj": traj or [(len(best), 0, 0.0)], "summ": {"tries": tries, "plus": 0, "flips": flips}, "best": best, "cur": cur, "wall": 0.01}
E.truth = lambda terms, seed=0: True
iso = [(1 << i, 1 << i, 1 << i) for i in range(16)]
pair1 = iso[:15] + [(1 << 15, 1 << 15, 1 << 14)]            # ровно одна пара (общий c у слагаемых 14 и 15)
R = E.Run("A", 1)
R.call(fake(st[:47], st[:47], traj=[(50, 0, 0.0), (48, 5, 1.5), (47, 9, 2.5)]), [], E.FULL, 0)
R.call(fake(st[:46], st[:46], traj=[(46, 0, 0.0)]), [], E.FULL, 0)
ok(R.r["first48"] == {"call": 0, "iters_before": 0, "flips_before": 0, "flips_in_call": 5, "sec_in_call": 1.5, "iters_est": 50},   # правка: поля р4 № 1 (100·5/10 = 50)
   f"3а первое ≤ 48 — первая строка трассы первого вызова, не перезаписано — {R.r['first48']}")
R2 = E.Run("C", 1); out = R2.call(fake(iso, pair1), [], E.FULL, 0)
ok(out == pair1 and R2.r["calls"][0]["cur_pairs"] == E.npairs(pair1) == 1, "3б вызов возвращает текущую, cur_pairs — по текущей")
d = R2.done(pair1)
ok(d["best_pairs"] == 0 and d["end_pairs"] == 1 and d["end_isolated"] is False, "3в конец: best_pairs по лучшей (0), end_pairs по последней текущей (1), одна пара — не изолирована")
R3 = E.Run("A", 1); R3.call(fake(pair1, iso), [], E.FULL, 0); d3 = R3.done(iso)
ok(d3["best_pairs"] == 1 and d3["end_isolated"] is True, "3г лучшая с парой, текущая изолирована")
R4 = E.Run("A", 1); R4.call(fake(st[:46], st[:50]), [], E.FULL, 0); d4 = R4.done(st[:50])
ok(d4["best"] == 46 and d4["end_pairs"] == E.npairs(st[:50]), f"3д конец: best — длина лучшей (46), а не последней текущей (50) — {d4['best']}")
# 4. Сиды ветвей: s·10⁴ + k, все разные; C не перезапускает при одной паре; D — пропуск пустой фазы, следующая фаза — от текущей
calls = []
def rec_runner(ret):
    def f(exe, fmt, seed, steps, init, path, timeout=0):
        calls.append((seed, fmt, steps, None if init is None else len(init))); return ret(fmt, init)
    return f
P = {"budget": 40, "walks": 4, "chunk": 10, "ladders": 2}
calls.clear(); E.run_B("x", 8, P, tmp, runner=rec_runner(lambda f, i: fake(st, st)))
ok([c[0] for c in calls] == [8 * 10**4 + k for k in range(4)], "4а B: сиды s·10⁴ + k, все разные")
calls.clear(); E.run_C("x", 7, P, tmp, runner=rec_runner(lambda f, i: fake(pair1, pair1)))
ok([c[3] for c in calls] == [None, 16, 16, 16], "4б C: одна пара — не изолирована, продолжение от текущей")
calls.clear(); rc = E.run_C("x", 7, P, tmp, runner=rec_runner(lambda f, i: fake(pair1, pair1)))
ok(rc["end_pairs"] == 1 and rc["end_isolated"] is False and rc["restarts"] == 0, f"4б2 C: конец — по последней текущей (1 пара), не по школьной — {rc['end_pairs']}")
calls.clear(); E.run_D("x", 9, {"budget": 2 * 350, "walks": 1, "chunk": 1, "ladders": 2}, tmp, runner=rec_runner(lambda f, i: fake(i, i)))
ok([c[0] for c in calls] == [9 * 10**4 + k for k in range(14)], "4в D: сиды фаз s·10⁴ + k, k по всем вызовам")
calls.clear()
E.run_D("x", 9, {"budget": 350, "walks": 1, "chunk": 1, "ladders": 1}, tmp, runner=rec_runner(lambda f, i: fake(i[:-1] if f == (2, 2, 2) else i, i[:-1] if f == (2, 2, 2) else i)))
ok([c[3] for c in calls][:2] == [8, 11], f"4г D: следующая фаза — от текущей схемы прошлой фазы (8 → 7 внутри, затем 7 + 4) — {[c[3] for c in calls][:3]}")
far = [t for t in st if not E.inside(t, (2, 2, 2))] + [(1 << 0 | 1 << 2, 1, 1)]   # ни одного слагаемого внутри (2,2,2)
S.standard = lambda *a: list(far)
calls.clear(); rd = E.run_D("x", 9, {"budget": 350, "walks": 1, "chunk": 1, "ladders": 1}, tmp, runner=rec_runner(lambda f, i: fake(i, i)))
S.standard = REAL_STD
ok(rd["skipped_phases"] >= 1 and all(c[3] for c in calls), f"4д D: фаза без внутренних слагаемых пропущена, flip.c не зовётся с пустым init — пропусков {rd['skipped_phases']}")
E.truth = REAL_TRUTH
# 5. Сводка — на записях, где кандидаты расходятся (≤ 48 ровно, медиана чётного числа, конец ≠ лучшая, среднее ≠ медиана)
def recd(best, end_iso, best_pairs, f48, truth=True):
    return {"best": best, "end_isolated": end_iso, "best_pairs": best_pairs, "frac_iso_checkpoints": 0.0,   # правка: поля р4 № 1, 2
            "first48": None if f48 is None else {"iters_est": f48, "flips_before": 0, "flips_in_call": 0}, "iters": 1, "truth": truth}
recs = [recd(48, True, 3, 0), recd(47, False, 0, 10), recd(49, False, 5, None), recd(50, True, 5, 100)]   # end_isolated ≠ (best_pairs == 0)
sm = E.summary(recs)
ok(sm["frac_le48"] == .5 and sm["frac_le47"] == .25, "5а ≤ 48 включает 48 (2 из 4), ≤ 47 — 1 из 4")
ok(sm["median_best"] == 48.5 and sm["best_min"] == 47, "5б медиана чётного числа — среднее двух средних (48,5)")
ok(sm["frac_end_isolated"] == .5 and sm["frac_best_isolated"] == .25 and sm["reached48"] == 3, "5в конец на изолированной — по end_isolated; дошли до 48 — 3")
ok(sm["median_iters_to_48_cens"] == 55, "5г (правка: медиана с цензурой, р4 № 1) — 55 из 0, 10, 100, +∞ (не 10 без цензуры, не среднее 36,7)")
ok(E.summary(recs[:3] + [recd(50, True, 5, 100, truth=False)])["truth"] is False, "5д одна запись с проваленной правдой — правда ветви провалена")
# 6. Постоянные — по README §6 «П5»
ok(E.REAL == {"budget": 10**9, "walks": 10, "chunk": 10**7, "ladders": 10} and E.L_PLUS == 5000 and E.FULL == (4, 4, 4), "6а бюджет 10⁹, 10 блужданий, куски 10⁷, 10 лестниц, L = 5·10³, 4×4×4")
allseeds = [s for b in "ABCD" for s in E.SEEDS[b]]
ok(allseeds == list(range(5001, 5041)) and E.DRY_SHIFT == 90000, "6б сиды 5001–5040 (A–D по 10, не пересекаются), сухой прогон +90 000")
ok(len({s * 10**4 + k for s in allseeds for k in range(100)}) == 4000, "6в сиды flip.c s·10⁴ + k (k < 100) не пересекаются между прогонами")
# 7. main(): сиды и параметры сухого прогона, выход 1 при сбое прогона
got = []
def fake_branch(exe, s, P, work, runner=None):
    got.append((s, P["budget"]))
    if s == fail_seed: raise RuntimeError("сбой")
    return {"branch": "A", "seed": s, "best": 49, "best_pairs": 0, "end_isolated": True, "frac_iso_checkpoints": 1.0,   # правка: поле р4 № 2
            "first48": None, "iters": P["budget"], "truth": True}
saved_r = dict(E.RUNNERS)
for dry, fail_seed in ((True, None), (False, None), (True, 95002)):
    got.clear(); E.RUNNERS["A"] = fake_branch; o = tempfile.mkdtemp(); code = None
    sys.argv = ["escape.py", "A", o] + (["--dry"] if dry else [])
    with contextlib.redirect_stdout(io.StringIO()):
        try: E.main()
        except SystemExit as e: code = e.code
    doc = json.load(open(os.path.join(o, "p5_A.json")))
    if dry and fail_seed is None:
        ok(sorted(got) == [(95001, E.DRYP["budget"]), (95002, E.DRYP["budget"])] and code == 0, f"7а сухой прогон: сиды 95001, 95002, малый бюджет — {sorted(got)}")
    elif not dry:
        ok(sorted(s for s, _ in got) == list(range(5001, 5011)) and all(b == 10**9 for _, b in got) and code == 0, "7б настоящий: сиды 5001–5010, бюджет 10⁹")
    else:
        ok(code == 1 and doc["summary"]["truth"] is False and any("error" in r for r in doc["records"]), "7в сбой одного прогона — правда ветви провалена, выход 1")
E.RUNNERS.clear(); E.RUNNERS.update(saved_r)
print("ИТОГ:", "всё прошло" if not FAIL else f"отказов {len(FAIL)}: {FAIL}")
sys.exit(1 if FAIL else 0)
