"""Самопроверка fmm/escape.py (П5 FMM-01). Числа — вторым способом, мимо кода escape.py: перекладка битов через
индексы (i, j), лестница фаз — выписана руками по Alg. 4 Arai, равные фазы — литералами, пары — перебором пар.
После р4 проверяющего (17.12.2026): куски с продолжением у A, B, E; перенос T пропущенной фазы; старт лестницы — лучшая прошлой
(ничья — последняя); первое ≤ 48 внутри вызова; доля изолированных контрольных точек; медиана с цензурой; замок flip.c; правда —
отрицательные контроли нулевого множителя и бита вне формата.
Отрицательные контроли правды и сбоев; короткие настоящие вызовы flip.c на сидах 97001–97010 (вне пилота, вне сухого
прогона 95001–95040 и вне сидов проверяющего 990001–990005).
python3 fmm/test_escape.py → «ИТОГ: всё прошло» или список отказов, выход 1."""
import itertools, math, os, random, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import escape as E, scheme as S, verify as V  # noqa: E402

FAIL = []


def ok(cond, name):
    print(("ok   " if cond else "ОТКАЗ ") + name)
    if not cond: FAIL.append(name)


def term_from_idx(A, B, C, fmt):
    """Слагаемое по спискам клеток: A — [(i, j)], B — [(j, k)], C — [(i, k)] в раскладке fmt (второй способ)."""
    n, m, p = fmt
    return (sum(1 << (i * m + j) for i, j in A), sum(1 << (j * p + k) for j, k in B), sum(1 << (i * p + k) for i, k in C))


def rand_cells(r, rows, cols):
    cells = [(i, j) for i in range(rows) for j in range(cols)]
    return r.sample(cells, r.randint(1, len(cells)))


# 1. Перекладка: случайное слагаемое внутри подформата — в раскладке полного и подформата по одним и тем же клеткам
r = random.Random(1)
good = True
for sub in [(2, 2, 2), (3, 2, 2), (3, 3, 2), (2, 3, 4), (4, 4, 3)]:
    for _ in range(200):
        n2, m2, p2 = sub
        A, B, C = rand_cells(r, n2, m2), rand_cells(r, m2, p2), rand_cells(r, n2, p2)
        full_t, sub_t = term_from_idx(A, B, C, E.FULL), term_from_idx(A, B, C, sub)
        good &= E.recode(full_t, E.FULL, sub) == sub_t and E.recode(sub_t, sub, E.FULL) == full_t and E.inside(full_t, sub)
ok(good, "1а перекладка полный ↔ подформат по клеткам (1000 слагаемых)")
bad = term_from_idx([(0, 0), (2, 1)], [(0, 0)], [(0, 0)], E.FULL)   # строка 2 у a вне (2,2,2)
ok(not E.inside(bad, (2, 2, 2)) and E.inside(bad, (3, 2, 2)), "1б бит a вне подформата — снаружи; в (3,2,2) — внутри")
bad_b = term_from_idx([(0, 0)], [(0, 3)], [(0, 0)], E.FULL)          # столбец 3 у b вне (4,4,3)
bad_c = term_from_idx([(0, 0)], [(0, 0)], [(3, 0)], E.FULL)          # строка 3 у c вне (3,3,3)
ok(not E.inside(bad_b, (4, 4, 3)) and not E.inside(bad_c, (3, 3, 3)) and E.inside(bad_c, (4, 3, 3)), "1в биты b и c вне подформата")
try:
    E.recode(bad, E.FULL, (2, 2, 2)); ok(False, "1г recode бита вне формата — ValueError")
except ValueError:
    ok(True, "1г recode бита вне формата — ValueError")

# 2. Школьная схема: внутренние слагаемые фазы — школьная схема подформата; внешних n·m·p − n′·m′·p′
st = S.standard(*E.FULL)
good = True
for sub in [(2, 2, 2), (3, 2, 2), (3, 3, 2), (3, 3, 3), (4, 3, 3), (4, 4, 3), (4, 4, 4)]:
    ins, outs = E.split(st, sub)
    good &= sorted(ins) == sorted(S.standard(*sub)) and len(outs) == 64 - sub[0] * sub[1] * sub[2]
    good &= sorted(E.embed(ins, sub) + outs) == sorted(st)
ok(good, "2 school split: внутри — школьная подформата, снаружи 64 − n′m′p′, вложение обратно — та же схема")

# 3. Лестница фаз — выписана по Alg. 4 руками
ok(E.ladder_formats(4, 4, 4) == [(2, 2, 2), (3, 2, 2), (3, 3, 2), (3, 3, 3), (4, 3, 3), (4, 4, 3), (4, 4, 4)], "3а лестница 4×4×4 (7 фаз)")
ok(E.ladder_formats(4, 4, 5) == [(2, 2, 2), (3, 2, 2), (3, 3, 2), (3, 3, 3), (4, 3, 3), (4, 4, 3), (4, 4, 4), (4, 4, 5)], "3б лестница 4×4×5 (8 фаз)")
ok(len(E.ladder_formats(5, 5, 5)) == 10 and E.ladder_formats(5, 5, 5)[-1] == (5, 5, 5), "3в лестница 5×5×5 — 10 фаз, как в Arai §6.3")
ok(E.ladder_formats(2, 3, 2) == [(2, 2, 2), (2, 3, 2)], "3г лестница 2×3×2: растёт только m")

# 4. Фазы — равные (р4, № 3а), остаток — последней
ok(E.splits(10**8, 7) == [14285714] * 6 + [14285716], "4а фазы при 10⁸ — по 14 285 714, последняя 14 285 716")
ok(E.splits(10**5, 7) == [14285] * 6 + [14290] and E.splits(700, 7) == [100] * 7, "4б фазы при 10⁵ и 700")
try:
    E.splits(5, 7); ok(False, "4в бюджет меньше числа фаз — отказ (нулевая фаза)")
except AssertionError:
    ok(True, "4в бюджет меньше числа фаз — отказ (нулевая фаза)")

# 5. Пары — перебором пар слагаемых
def npairs2(terms): return sum(1 for a, b in itertools.combinations(terms, 2) for q in range(3) if a[q] == b[q])
ok(E.npairs(st) == npairs2(st) == 288, "5а школьная 4×4×4: 288 пар (16 групп по 4 на позицию)")
iso = [(1 << i, 1 << i, 1 << i) for i in range(16)]
ok(E.npairs(iso) == npairs2(iso) == 0, "5б слагаемые с разными множителями: 0 пар")
rnd = [tuple(r.randrange(1, 8) for _ in range(3)) for _ in range(30)]
ok(E.npairs(rnd) == npairs2(rnd), "5в случайные слагаемые: счёт пар двумя способами")

# 6. Учёт прогона и правда — на заглушках вывода flip.c
def fake(best, cur, traj=None, tries=100, plus=0, flips=None):
    traj = traj or [(len(best), 0, 0.0)]
    return {"traj": traj, "summ": {"tries": tries, "plus": plus, "flips": tries if flips is None else flips}, "best": best, "cur": cur, "wall": 0.01}
Rn = E.Run("A", 1)
cur = Rn.call(fake(st, st), [], E.FULL, 0)
ok(Rn.r["truth"] and cur == st and Rn.r["iters"] == 100, "6а верная схема — правда цела, итерации учтены")
broken = list(st); a, b, c = broken[5]; broken[5] = (a ^ 1, b, c)
Rn2 = E.Run("A", 1); Rn2.call(fake(st, broken), [], E.FULL, 0)
ok(not Rn2.r["truth"], "6б порча одного бита в текущей схеме — правда провалена")
Rn3 = E.Run("A", 1); Rn3.call(fake(broken, st), [], E.FULL, 0)
ok(not Rn3.r["truth"], "6в порча одного бита в лучшей схеме — правда провалена")
missing = st[:-1]
Rn4 = E.Run("A", 1); Rn4.call(fake(missing, st), [], E.FULL, 0)
ok(not Rn4.r["truth"], "6г лучшая без одного слагаемого — правда провалена")
# вложение у D: внешние слагаемые добавляются к рангу и к схеме
ins, outs = E.split(st, (2, 2, 2))
Rd = E.Run("D", 1); full_cur = Rd.call(fake(ins, ins, traj=[(8, 0, 0.0)]), outs, (2, 2, 2), 0)
ok(Rd.r["truth"] and sorted(full_cur) == sorted(st) and Rd.r["calls"][0]["best"] == 64, "6д вложение фазы (2,2,2): полная схема и ранг 56 + 8")
# первое достижение ≤ 48 считается по полному рангу (внешние + ранг фазы)
Rf = E.Run("D", 1)
Rf.call(fake(ins, ins, traj=[(8, 0, 0.0)], tries=50), outs, (2, 2, 2), 0)
Rf.call(fake(ins, ins, traj=[(8, 0, 0.0)], tries=70), outs[:40], (2, 2, 2), 0)   # заглушка: 40 + 8 = 48 (правда здесь не нужна)
ok(Rf.r["first48"] == {"call": 1, "iters_before": 50, "flips_before": 50, "flips_in_call": 0, "sec_in_call": 0.0, "iters_est": 50},
   "6е первое ≤ 48 — по полному рангу, вызов 1, 50 итераций до него")
Rg = E.Run("A", 1)
Rg.call(fake(st, st, tries=1000, flips=400), [], E.FULL, 0)
Rg.call(fake(st[:48], st[:48], traj=[(52, 10, .1), (48, 60, 2.5), (47, 90, 3.0)], tries=200, flips=80), [], E.FULL, 0)
ok(Rg.r["first48"] == {"call": 1, "iters_before": 1000, "flips_before": 400, "flips_in_call": 60, "sec_in_call": 2.5, "iters_est": 1150}
   and Rg.r["flips"] == 480, "6ж (р4 № 1) первое ≤ 48 внутри вызова: flip 60 из 80 — итерации 1000 + 200·60/80 = 1150, flip до вызова 400")
# правда: отрицательные контроли каждого вида (р4 № 6)
z = st + [(0, st[0][1], st[0][2])]                       # нулевой множитель: тензор не меняется
o = list(st); o[0] = (st[0][0] | (1 << 16), st[0][1], st[0][2])   # бит вне формата 4×4
cz, co = V.check(z, *E.FULL, seed=3), V.check(o, *E.FULL, seed=3)
ok(not E.truth(z) and cz["tensor"] and not cz["nonzero"], "6з нулевой множитель: тензор верен, правда — нет (ловит nonzero)")
ok(not E.truth(o) and not co["in_format"], "6и бит вне формата: правда — нет (ловит in_format)")
ok(E.truth(st) and E.truth(list(reversed(st))), "6к школьная (и в другом порядке) — правда цела")

# 7. Ветвь C: перезапуск по «пар 0» — следующий вызов без init; иначе — от текущей
saved_truth = E.truth
E.truth = lambda terms, seed=0: True     # здесь проверяется ход ветви, не правда
calls = []
def runner_iso(exe, fmt, seed, steps, init, path, timeout=0):
    calls.append((seed, steps, init is None))
    return fake(iso, iso, tries=steps)
P = {"budget": 50, "walks": 5, "chunk": 20, "ladders": 2}
rc = E.run_C("x", 7, P, "/nonexistent", runner=runner_iso)
ok([c[1] for c in calls] == [20, 20, 10] and all(c[2] for c in calls) and rc["restarts"] == 2 and rc["iters"] == 50,
   "7а C: изолированная текущая — каждый кусок от школьной, перезапусков 2, кусков 20+20+10")
calls.clear()
def runner_pairs(exe, fmt, seed, steps, init, path, timeout=0):
    calls.append((seed, steps, init is None)); return fake(st, st, tries=steps)
rc = E.run_C("x", 7, P, "/nonexistent", runner=runner_pairs)
ok([c[2] for c in calls] == [True, False, False] and rc["restarts"] == 0, "7б C: у текущей есть пары — продолжение от неё")
ok(rc["frac_iso_checkpoints"] == 0 and E.run_C("x", 7, P, "/nonexistent", runner=runner_iso)["frac_iso_checkpoints"] == 1,
   "7д (р4 № 2) доля изолированных контрольных точек: 0 при парах, 1 у изолированной")
ok(len({c[0] for c in calls}) == 3 and calls[0][0] == 7 * 10**4, "7в C: сиды вызовов разные, s·10⁴ + k")
calls.clear()
rb = E.run_B("x", 8, P, "/nonexistent", runner=runner_iso)
ok([c[1] for c in calls] == [10] * 5 and all(c[2] for c in calls) and rb["isolated_walks"] == 5 and rb["iters"] == 50,
   "7г B: 5 блужданий по 10 от школьной, все изолированы")
calls.clear(); rb = E.run_B("x", 8, {"budget": 100, "walks": 2, "chunk": 20, "ladders": 1}, "/nonexistent", runner=runner_pairs)
ok([c[1] for c in calls] == [20, 20, 10] * 2 and [c[2] for c in calls] == [True, False, False] * 2 and len({c[0] for c in calls}) == 6,
   "7е (р4 № 2) B: блуждание — куски по 20 с продолжением, каждое новое — от школьной, сиды разные")
calls.clear(); ra = E.run_A("x", 6, {"budget": 50, "walks": 1, "chunk": 20, "ladders": 1}, "/nonexistent", runner=runner_iso)
ok([c[1] for c in calls] == [20, 20, 10] and [c[2] for c in calls] == [True, False, False] and ra["restarts"] == 0 and ra["frac_iso_checkpoints"] == 1,
   "7ж (р4 № 2) A: куски по 20 с продолжением и без перезапуска даже на изолированной (C без перезапуска)")

# 8. Ветвь D: фазы в порядке лестницы, init — внутренние слагаемые; пустая фаза пропускается
calls.clear()
def runner_d(exe, fmt, seed, steps, init, path, timeout=0):
    calls.append((fmt, steps, len(init))); return fake(init, init, tries=steps)
P = {"budget": 2 * 350, "walks": 5, "chunk": 20, "ladders": 2}
rd = E.run_D("x", 9, P, "/nonexistent", runner=runner_d)
fm = [c[0] for c in calls]
ok(fm[:7] == E.ladder_formats(4, 4, 4) and fm[7:] == E.ladder_formats(4, 4, 4), "8а D: две лестницы по 7 фаз в порядке Alg. 4")
ok([c[2] for c in calls[:7]] == [8, 12, 18, 27, 36, 48, 64], "8б D: init первой лестницы — n′·m′·p′ слагаемых школьной")
ok([c[1] for c in calls[:7]] == [50] * 7 and rd["iters"] == 700, "8в D: итерации фаз — равные по 50, всего 700")
calls.clear()
far = [term_from_idx([(3, 3)], [(3, 3)], [(3, 3)], E.FULL)] + st[1:]   # заглушка: схема правдой не проверяется (E.truth подменён)
def runner_first(exe, fmt, seed, steps, init, path, timeout=0):
    calls.append((fmt, len(init))); return fake(init, init, tries=steps)
E.ladder_formats_saved = E.ladder_formats
rd = E.run_D("x", 9, {"budget": 350, "walks": 1, "chunk": 1, "ladders": 1}, "/nonexistent", runner=runner_first)
ok(rd["skipped_phases"] == 0 and calls[0] == ((2, 2, 2), 8), "8г D: школьная — пропусков фаз нет")
# перенос T пропущенной фазы (р4 № 4): старт без слагаемых внутри (2,2,2)
st_out = [t for t in st if not E.inside(t, (2, 2, 2))]; calls.clear(); std0 = E.S.standard; E.S.standard = lambda *f: list(st_out)
try: rd = E.run_D("x", 9, {"budget": 350, "walks": 1, "chunk": 1, "ladders": 1}, "/nonexistent", runner=runner_first)
finally: E.S.standard = std0
ok(rd["skipped_phases"] == 1 and calls[0] == ((3, 2, 2), 4) and rd["iters"] == 350 and rd["carried_iters"] == 50,
   "8д (р4 № 4) пропуск (2,2,2): её 50 итераций — фазе (3,2,2), всего 350")
# старт следующей лестницы — лучшая прошлой, при ничьей — последняя найденная (р4 № 5)
t_new = term_from_idx([(0, 0)], [(0, 0)], [(0, 1)], E.FULL); cap = {}
def runner_tie(exe, fmt, seed, steps, init, path, timeout=0):
    k = len(calls); calls.append((fmt, sorted(init)))
    if k == 5: cap["X"] = init[:-1]; return fake(init[:-1], init[:-1], tries=steps)      # лестница 1, фаза (4,4,3): ранг 63
    if k == 6: cap["Xf"] = list(init); y = init[:-1] + [t_new]; cap["Y"] = y; return fake(y, y, tries=steps)   # полная: другая 63
    return fake(init, init, tries=steps)
calls.clear(); rd = E.run_D("x", 9, {"budget": 2 * 350, "walks": 1, "chunk": 1, "ladders": 2}, "/nonexistent", runner=runner_tie)
want_y, want_x = sorted(E.split(cap["Y"], (2, 2, 2))[0]), sorted(E.split(cap["Xf"], (2, 2, 2))[0])
ok(rd["ladders"] == [{"start": 64, "best": 63}, {"start": 63, "best": 63}] and calls[7][0] == (2, 2, 2) and calls[7][1] == want_y and want_x != want_y,
   "8е (р4 № 5) вторая лестница — от лучшей первой; при ничьей двух схем 63 — от последней найденной (Y, не X) " + str(rd["ladders"]))
# ветвь E — контроль D′ (р4 № 3б)
calls.clear()
def runner_e(exe, fmt, seed, steps, init, path, timeout=0):
    calls.append((fmt, steps, None if init is None else len(init), seed))
    return fake(init[:-1], init[:-1], tries=steps) if len(calls) == 2 else fake(init, init, tries=steps)
re_ = E.run_E("x", 11, {"budget": 2 * 60, "walks": 1, "chunk": 20, "ladders": 2}, "/nonexistent", runner=runner_e)
ok([c[0] for c in calls] == [E.FULL] * 6 and [c[1] for c in calls] == [20] * 6 and [c[2] for c in calls] == [64, 64, 63, 63, 63, 63]
   and re_["ladders"] == [{"start": 64, "best": 63}, {"start": 63, "best": 63}] and re_["iters"] == 120 and len({c[3] for c in calls}) == 6,
   "8ж (р4 № 3б) E: лестница — полная фаза кусками по 20 с продолжением; вторая — от лучшей первой; сиды разные")
# 6л (мутант автора P34): сиды ветвей A–E — 5001–5050, по 10, не пересекаются
ok([s_ for b in "ABCDE" for s_ in E.SEEDS[b]] == list(range(5001, 5051)) and all(len(E.SEEDS[b]) == 10 for b in "ABCDE"), "6л сиды A–E: 5001–5050 по 10, без пересечений")
# 8з–8к (мутанты автора P08, P18, P22, P23, P27, P37): ничья лучшей и текущей, конец — по последней текущей
iso63 = [(i + 1, i + 1, i + 1) for i in range(63)]            # 63 слагаемых без пар
cur63p = iso63[:-1] + [(1, 64, 64)]                            # 63 слагаемых, ровно одна пара (общий a = 1)
assert E.npairs(iso63) == 0 and E.npairs(cur63p) == 1 and E.npairs(st) > 1
R8 = E.Run("A", 1); R8.call(fake(cur63p, cur63p), [], E.FULL, 0)
ok(R8.done(cur63p)["frac_iso_checkpoints"] == 0.0, "8з одна пара — контрольная точка не изолирована")
def prog(plan):
    nfull = [0]
    def f(exe, fmt, seed, steps, init, path, timeout=0):
        calls.append((fmt, steps, None if init is None else len(init)))
        if fmt == E.FULL:
            nfull[0] += 1
            if nfull[0] in plan: b, c = plan[nfull[0]]; return fake(b, init if c == "init" else c, tries=steps)
        return fake(init, init, tries=steps)
    return f
PD = {"budget": 2 * 350, "walks": 1, "chunk": 1, "ladders": 2}
calls.clear(); rd1 = E.run_D("x", 9, PD, "/nonexistent", runner=prog({1: (iso63, cur63p), 2: (iso63, "init")}))
ok(rd1["ladders"] == [{"start": 64, "best": 63}, {"start": 63, "best": 63}] and rd1["end_pairs"] == 1 and rd1["best_pairs"] == 0,
   "8и D: при ничьей лучшей (без пар) и текущей (одна пара) следующая лестница — от текущей; конец — по последней текущей (1 пара), лучшая — без пар")
calls.clear(); rd2 = E.run_D("x", 9, PD, "/nonexistent", runner=prog({1: (iso63, "init")}))
ok(rd2["ladders"][1]["start"] == 63 and rd2["end_pairs"] == 0, "8й D: текущая хуже лучшей (64 против 63) — следующая лестница от лучшей (63)")
def prog_e(plan):
    def f(exe, fmt, seed, steps, init, path, timeout=0):
        k = len(calls); calls.append((fmt, steps, None if init is None else len(init)))
        if k in plan: b, c = plan[k]; return fake(b, c, tries=steps)
        return fake(init, init, tries=steps)
    return f
calls.clear(); re2 = E.run_E("x", 11, {"budget": 2 * 60, "walks": 1, "chunk": 20, "ladders": 2}, "/nonexistent", runner=prog_e({5: (cur63p, st)}))
ok(re2["ladders"] == [{"start": 64, "best": 64}, {"start": 64, "best": 63}] and re2["end_pairs"] == E.npairs(st) and re2["best_pairs"] == 1,
   "8к E: конец — по последней текущей (школьная, пар много), а не по лучшей лестницы (одна пара)")
E.truth = saved_truth

# 10. Сводка (р4 № 1, 2): медиана с цензурой и доля изолированных контрольных точек
ok(E.cens_median([10, 30, None]) == 30 and E.cens_median([10, None, None]) is None and E.cens_median([10, 20, 30, None]) == 25
   and E.cens_median([10, 20, None, None]) is None and E.cens_median([]) is None, "10а медиана с цензурой: не дошедшие — +∞; при доле ≤ ½ — нет")
recs = [{"best": 48, "end_isolated": True, "best_pairs": 0, "frac_iso_checkpoints": .5, "first48": {"iters_est": 100, "flips_before": 10, "flips_in_call": 5}, "iters": 1000, "truth": True},
        {"best": 49, "end_isolated": False, "best_pairs": 3, "frac_iso_checkpoints": .1, "first48": None, "iters": 1000, "truth": True},
        {"best": 47, "end_isolated": False, "best_pairs": 2, "frac_iso_checkpoints": 0., "first48": {"iters_est": 300, "flips_before": 40, "flips_in_call": 2}, "iters": 1000, "truth": True}]
sm = E.summary(recs)
ok(sm["reached48"] == 2 and abs(sm["frac_reached48"] - 2 / 3) < 1e-12 and sm["median_iters_to_48_cens"] == 300 and sm["median_flips_to_48_cens"] == 42
   and abs(sm["mean_frac_iso_checkpoints"] - .2) < 1e-12 and sm["frac_le48"] == 2 / 3 and sm["frac_le47"] == 1 / 3 and sm["frac_end_isolated"] == 1 / 3,
   "10б сводка: дошедшие 2 из 3, медианы с цензурой 300 и 42, средняя доля изолированных точек 0,2")
# 11. main(): чужой flip.c — отказ до сборки и счёта (р4 № 8)
d11 = tempfile.mkdtemp()
for f in ("escape.py", "verify.py", "scheme.py", "flip.c"): shutil.copy(os.path.join(HERE, f), d11)
open(os.path.join(d11, "flip.c"), "a").write(chr(10) + "/* правка */" + chr(10))
p11 = subprocess.run([sys.executable, os.path.join(d11, "escape.py"), "A", os.path.join(d11, "out"), "--dry"], capture_output=True, text=True, timeout=60)
ok(p11.returncode == 1 and "flip.c не совпадает с замком" in p11.stdout and not os.path.exists(os.path.join(d11, "out", "p5_A.json")),
   "11 чужой flip.c — выход 1 до сборки и счёта")
ok(E.FLIP_SHA == "cbe3b353b457664f9cca07bdcb013aafa2e4a1c958f5394487316b3d93c85011", "11б замок — sha256 flip.c коммита f5a74aa8 (литерал)")

# 9. Настоящий flip.c: короткие прогоны ветвей на сидах 97001–97010, правда цела, итерации = бюджет
tmp = tempfile.mkdtemp(); exe = os.path.join(tmp, "flip")
subprocess.run(["gcc", "-O2", "-o", exe, os.path.join(HERE, "flip.c")], check=True)
P = {"budget": 7 * 3000, "walks": 3, "chunk": 7000, "ladders": 3}
for name, s in [("A", 9701), ("B", 9702), ("C", 9703), ("D", 9704), ("E", 9705)]:
    rec = E.RUNNERS[name](exe, s, P, tmp)
    ok(rec["truth"] and rec["iters"] == 21000 and rec["best"] <= 64 and all(c["truth"] for c in rec["calls"]),
       f"9 {name}: flip.c, сид {s}·10⁴ + k, правда цела, итераций 21 000, лучший ранг {rec['best']}")
# init из пустого списка — flip.c отказывает (код 2), обвязка падает, а не молчит
try:
    E.run_flip(exe, (2, 2, 2), 97010, 10, [], os.path.join(tmp, "empty.txt")); ok(False, "9д пустой init — отказ flip.c")
except RuntimeError:
    ok(True, "9д пустой init — отказ flip.c (RuntimeError)")

print("ИТОГ:", "всё прошло" if not FAIL else f"отказов {len(FAIL)}: {FAIL}")
sys.exit(1 if FAIL else 0)
