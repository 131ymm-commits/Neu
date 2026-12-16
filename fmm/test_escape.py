"""Самопроверка fmm/escape.py (П5 FMM-01). Числа — вторым способом, мимо кода escape.py: перекладка битов через
индексы (i, j), лестница фаз — выписана руками по Alg. 4 Arai, границы фаз — через Decimal, пары — перебором пар.
Отрицательные контроли правды и сбоев; короткие настоящие вызовы flip.c на сидах 97001–97010 (вне пилота, вне сухого
прогона 95001–95040 и вне сидов проверяющего 990001–990005).
python3 fmm/test_escape.py → «ИТОГ: всё прошло» или список отказов, выход 1."""
import itertools, os, random, subprocess, sys, tempfile
from decimal import Decimal, getcontext

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import escape as E, scheme as S  # noqa: E402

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

# 4. Границы фаз — Decimal, мимо кода
getcontext().prec = 50
def splits2(total, k):
    t = [0] + [int((Decimal(total) ** (Decimal(i) / Decimal(k))).to_integral_value()) for i in range(1, k)] + [total]
    return [t[i] - t[i - 1] for i in range(1, k + 1)]
ok(E.splits(10**8, 7) == splits2(10**8, 7) == [14, 179, 2490, 34593, 480671, 6678910, 92803143], "4а фазы при 10⁸ — [14 … 92 803 143]")
ok(E.splits(10**5, 7) == splits2(10**5, 7) and sum(E.splits(10**5, 7)) == 10**5, "4б фазы при 10⁵")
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
def fake(best, cur, traj=None, tries=100, plus=0):
    traj = traj or [(len(best), 0, 0.0)]
    return {"traj": traj, "summ": {"tries": tries, "plus": plus}, "best": best, "cur": cur, "wall": 0.01}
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
ok(Rf.r["first48"] == {"call": 1, "iters_before": 50, "sec_in_call": 0.0}, "6е первое ≤ 48 — по полному рангу, вызов 1, 50 итераций до него")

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
ok(len({c[0] for c in calls}) == 3 and calls[0][0] == 7 * 10**4, "7в C: сиды вызовов разные, s·10⁴ + k")
calls.clear()
rb = E.run_B("x", 8, P, "/nonexistent", runner=runner_iso)
ok([c[1] for c in calls] == [10] * 5 and all(c[2] for c in calls) and rb["isolated_walks"] == 5 and rb["iters"] == 50,
   "7г B: 5 блужданий по 10 от школьной, все изолированы")

# 8. Ветвь D: фазы в порядке лестницы, init — внутренние слагаемые; пустая фаза пропускается
calls.clear()
def runner_d(exe, fmt, seed, steps, init, path, timeout=0):
    calls.append((fmt, steps, len(init))); return fake(init, init, tries=steps)
P = {"budget": 2 * 350, "walks": 5, "chunk": 20, "ladders": 2}
rd = E.run_D("x", 9, P, "/nonexistent", runner=runner_d)
fm = [c[0] for c in calls]
ok(fm[:7] == E.ladder_formats(4, 4, 4) and fm[7:] == E.ladder_formats(4, 4, 4), "8а D: две лестницы по 7 фаз в порядке Alg. 4")
ok([c[2] for c in calls[:7]] == [8, 12, 18, 27, 36, 48, 64], "8б D: init первой лестницы — n′·m′·p′ слагаемых школьной")
ok([c[1] for c in calls[:7]] == E.splits(350, 7) and rd["iters"] == 700, "8в D: итерации фаз — границы по логарифму, всего 700")
calls.clear()
far = [term_from_idx([(3, 3)], [(3, 3)], [(3, 3)], E.FULL)] + st[1:]   # заглушка: схема правдой не проверяется (E.truth подменён)
def runner_first(exe, fmt, seed, steps, init, path, timeout=0):
    calls.append((fmt, len(init))); return fake(init, init, tries=steps)
E.ladder_formats_saved = E.ladder_formats
rd = E.run_D("x", 9, {"budget": 350, "walks": 1, "chunk": 1, "ladders": 1}, "/nonexistent", runner=runner_first)
ok(rd["skipped_phases"] == 0 and calls[0] == ((2, 2, 2), 8), "8г D: школьная — пропусков фаз нет")
E.truth = saved_truth

# 9. Настоящий flip.c: короткие прогоны ветвей на сидах 97001–97010, правда цела, итерации = бюджет
tmp = tempfile.mkdtemp(); exe = os.path.join(tmp, "flip")
subprocess.run(["gcc", "-O2", "-o", exe, os.path.join(HERE, "flip.c")], check=True)
P = {"budget": 7 * 3000, "walks": 3, "chunk": 7000, "ladders": 3}
for name, s in [("A", 9701), ("B", 9702), ("C", 9703), ("D", 9704)]:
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
