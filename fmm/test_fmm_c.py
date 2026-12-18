"""FMM-01, самопроверка перебора на C (flipcore.h, flip.c, pool.c) и verify.py.
Написал проверяющий (раунд 1, этап «замысел»: reviewer/rounds/2026-12-15_FMM-01_1/test_fmm_c.py, коммит 77cfc6b3,
sha256 8305b75be81110bc…); перенёс в fmm/ и приспособил к новому ядру автор кода (Claude) после вердиктов раунда 1.
Правки автора кода — только там, где сменились интерфейс или алгоритм (находки 3, 4, 7), каждая помечена «правка р1»:
  - flip: седьмой аргумент — walk (0 — равномерный flip, 1 — шаг KM с просмотром соседей) вместо plusmax; L — плюс-флаг
    Arai (итераций без сведения до плюс-перехода; 0 — без них); steps — число итераций; потолка ранга и возврата к лучшей
    нет (поле reverts в сводке всегда 0); тупик — только при L = 0;
  - A3: прогоны с плюс-переходами — без потолка (условие ранга текущей схемы снято); добавлены прогоны шага KM; у пула
    несводимость схем не требуется (у KM алгоритм 1 делает одно сведение, схема уровня может быть ещё сводима — её сводит
    следующий уровень), вместо неё — уровни идут ровно через один;
  - A6 — тупик при L = 0 (итераций 1); A11, A12 — оба вида блуждания; A14 — L при отсутствии плюс-переходов, плюс без
    потолка, длинный путь; A16 — закреплённый вывод переписан на новом ядре (--write-pins), ключ revert → plus12;
  - новые: A19 — шаг 4 алгоритма 1 KM против перебора (test_flipcore.c, режим look); A20 — сила шага KM на 3×3; Б4 — новые аргументы.

Независимость: свой строгий разбор вывода, своя проверка уравнений Брента (множество троек с нечётным счётом, без numpy
и без scheme.py), своя проверка несводимости по KM Def. 2 (2212.01175: группа с общим множителем, зависимость другого
множителя над Z2). scheme.py и verify.py здесь — предмет проверки, а не опора.

python3 test_fmm_c.py [папка_кода] [--b] [--json out.json]
  папка_кода — где лежат flip.c, pool.c, flipcore.h, scheme.py, verify.py (по умолчанию — папка этого файла);
  --b — ещё и часть Б: проверки находок раунда (на коде 2a9c9469 они проваливаются, после патчей проходят);
  --json — записать нормированный вывод прогонов (без секунд) для сравнения мутантов с исходным кодом;
  --c — только перебор на C (A1–A7, A10–A16), без A8, A9, A17, A18 (scheme.py, verify.py, flip.py); так раннер гоняет мутантов C.
Код выхода 1 — провал. Время — около 5 с процессора (с частью Б)."""
import json, os, random, subprocess, sys, tempfile, time

ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
CODE = os.path.abspath(ARGS[0]) if ARGS else os.path.dirname(os.path.abspath(__file__))
PART_B = "--b" in sys.argv
JSON_OUT = sys.argv[sys.argv.index("--json") + 1] if "--json" in sys.argv else None
if JSON_OUT in ARGS: ARGS.remove(JSON_OUT)
sys.path.insert(0, CODE)
HERE = os.path.dirname(os.path.abspath(__file__))
PINS = os.path.join(HERE, "test_fmm_c_pins.json")
WRITE_PINS = "--write-pins" in sys.argv

ok_all = True
def check(name, cond, extra=""):
    global ok_all
    ok_all &= bool(cond)
    print(("OK  " if cond else "ПРОВАЛ ") + name + (f"  [{extra}]" if extra else ""))


# ---------- независимые проверки ----------
def target_set(n, m, p):
    return {(i * m + j, j * p + k, i * p + k) for i in range(n) for j in range(m) for k in range(p)}


def ones(x):
    return [t for t in range(64) if (x >> t) & 1]


def brent_ok(terms, n, m, p):
    """Уравнения Брента над Z2: тройки (x, y, z) с нечётным числом слагаемых — ровно тензор умножения."""
    odd = set()
    for a, b, c in terms:
        for x in ones(a):
            for y in ones(b):
                for z in ones(c):
                    odd ^= {(x, y, z)}
    return odd == target_set(n, m, p)


def gf2_rank(vs):
    piv = {}
    for v in vs:
        while v:
            h = v.bit_length() - 1
            if h not in piv:
                piv[h] = v
                break
            v ^= piv[h]
    return len(piv)


def irreducible(terms):
    """KM Def. 2 над Z2: нет нулевых множителей; в каждой группе с общим множителем X множители в каждой другой
    позиции линейно независимы (в группе из одного — ненулевой)."""
    if any(not t[0] or not t[1] or not t[2] for t in terms): return False
    for x in range(3):
        groups = {}
        for t in terms: groups.setdefault(t[x], []).append(t)
        for g in groups.values():
            for y in range(3):
                if y != x and gf2_rank([t[y] for t in g]) < len(g): return False
    return True


def in_range(terms, n, m, p):
    return all(a < (1 << (n * m)) and b < (1 << (m * p)) and c < (1 << (n * p)) for a, b, c in terms)


def strict_parse(text):
    """Строгий разбор: строки B/P, S, ровно S.best строк лучшей схемы, C, ровно C.rank строк текущей, и больше ничего."""
    L = text.rstrip("\n").split("\n"); k = 0; B = []; P = []
    while k < len(L) and L[k][:2] in ("B ", "P "):
        f = L[k].split()
        if f[0] == "B": assert len(f) == 4, L[k]; B.append((int(f[1]), int(f[2])))
        else: assert len(f) == 4, L[k]; P.append((int(f[1]), int(f[2]), int(f[3])))
        k += 1
    f = L[k].split(); assert f[0] == "S" and len(f) == 9, L[k]
    S = dict(best=int(f[1]), flips=int(f[2]), tries=int(f[4]), plus=int(f[5]), reverts=int(f[6]), reductions=int(f[7]), stuck=int(f[8]))
    k += 1; best = []
    while k < len(L) and not L[k].startswith("C "):
        g = L[k].split(); assert len(g) == 3, L[k]; best.append(tuple(int(x, 16) for x in g)); k += 1
    assert k < len(L), "нет строки C"
    crank = int(L[k].split()[1]); cur = [tuple(int(x, 16) for x in L[j].split()) for j in range(k + 1, len(L))]
    assert all(len(t) == 3 for t in cur)
    return dict(B=B, P=P, S=S, best=best, cur=cur, crank=crank)


def norm(text):
    """Вывод без секунд — для сравнения прогонов (детерминирован при данном сиде)."""
    out = []
    for line in text.rstrip("\n").split("\n"):
        f = line.split()
        if f and f[0] == "B": out.append(" ".join(f[:3]))
        elif f and f[0] == "S": out.append(" ".join(f[:3] + f[4:]))
        else: out.append(line)
    return out


# ---------- сборка и прогоны ----------
BUILD = tempfile.mkdtemp(prefix="fmmc_")
built = {}
for prog in ("flip", "pool"):
    r = subprocess.run(["gcc", "-O2", "-o", os.path.join(BUILD, prog), os.path.join(CODE, prog + ".c")], capture_output=True, text=True)
    built[prog] = r.returncode == 0
r = subprocess.run(["gcc", "-O2", "-I", CODE, "-o", os.path.join(BUILD, "tfc"), os.path.join(HERE, "test_flipcore.c")], capture_output=True, text=True)
built["tfc"] = r.returncode == 0
check("A1. flip.c, pool.c и test_flipcore.c собираются", built["flip"] and built["pool"] and built["tfc"])
if not (built["flip"] and built["pool"] and built["tfc"]):
    print("ИТОГ: ЕСТЬ ПРОВАЛЫ"); sys.exit(1)


def run(prog, args, init=None, timeout=8):
    cmd = [os.path.join(BUILD, prog)] + [str(a) for a in args] + ([init] if init else [])
    t0 = time.time()
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.stdout, time.time() - t0, r.returncode
    except subprocess.TimeoutExpired:
        return "", time.time() - t0, -9


import scheme as SCH  # предмет проверки
import verify as VER  # предмет проверки

record = {}
STRASSEN = [(0x9, 0x9, 0x9), (0xc, 0x1, 0xc), (0x1, 0xa, 0xa), (0x8, 0x5, 0x5), (0x3, 0x8, 0x3), (0x5, 0x3, 0x8), (0xa, 0xc, 0x1)]
assert brent_ok(STRASSEN, 2, 2, 2) and irreducible(STRASSEN)
sfile = os.path.join(BUILD, "strassen.txt")
open(sfile, "w").write("7\n" + "".join("%x %x %x\n" % t for t in STRASSEN))

# A2. детерминизм и разные сиды
o1, _, _ = run("flip", [3, 3, 3, 1, 100000, 10**6, 0, 0, 0]); o1b, _, _ = run("flip", [3, 3, 3, 1, 100000, 10**6, 0, 0, 0])
o2, _, _ = run("flip", [3, 3, 3, 2, 100000, 10**6, 0, 0, 0])
check("A2. тот же сид — тот же вывод; другой сид — другой путь", norm(o1) == norm(o1b) and norm(o1) != norm(o2))
record["det1"] = norm(o1); record["det2"] = norm(o2)

# A3. прогоны: структура, правда, несводимость, трасса, счётчики, verify.report
RUNS = [  # flip: seed steps L walk target seconds (правка р1: седьмой аргумент — walk, а не plusmax)
    ("flip", (3, 3, 3), [1, 200000, 10**6, 0, 0, 0]), ("flip", (3, 3, 3), [2, 200000, 10**6, 0, 0, 0]),
    ("flip", (3, 3, 3), [3, 200000, 10**6, 0, 0, 0]), ("flip", (3, 3, 3), [4, 200000, 10**6, 0, 0, 0]),
    ("flip", (2, 3, 4), [5, 100000, 10**6, 0, 0, 0]), ("flip", (3, 4, 5), [7, 100000, 10**6, 0, 0, 0]),
    ("flip", (4, 4, 4), [1, 300000, 10**6, 0, 0, 0]), ("flip", (3, 3, 3), [8, 200000, 10**6, 0, 23, 0]),
    ("flip", (3, 3, 3), [6, 200000, 2000, 0, 0, 0]), ("flip", (2, 3, 4), [9, 100000, 500, 0, 0, 0]),
    ("flip", (3, 3, 3), [1, 200000, 0, 1, 0, 0]), ("flip", (3, 3, 3), [2, 200000, 0, 1, 0, 0]),  # правка р1: шаг KM
    ("flip", (3, 3, 3), [3, 200000, 0, 1, 0, 0]), ("flip", (3, 3, 3), [4, 200000, 0, 1, 0, 0]),
    ("flip", (2, 3, 4), [3, 30000, 300, 1, 0, 0]), ("flip", (4, 4, 4), [2, 20000, 0, 1, 0, 0]),
    ("pool", (2, 3, 3), [1, 100000, 5, 15, 2]), ("pool", (3, 3, 3), [2, 200000, 5, 24, 2]),
]
outs = {}
for prog, (n, m, p), a in RUNS:
    key = f"{prog} {n}{m}{p} " + " ".join(map(str, a)); txt, sec, rc = run(prog, [n, m, p] + a); outs[key] = txt
    record[key] = norm(txt)
    try:
        d = strict_parse(txt)
    except Exception as e:  # noqa: BLE001
        check(f"A3. {key}: разбор", False, repr(e)[:120]); continue
    best, cur, S, Bt = d["best"], d["cur"], d["S"], d["B"]
    nmp = n * m * p
    good = (rc == 0 and len(best) == S["best"] and len(cur) == d["crank"] and brent_ok(best, n, m, p) and brent_ok(cur, n, m, p)
            and (prog == "pool" or (irreducible(best) and irreducible(cur))) and in_range(best, n, m, p) and in_range(cur, n, m, p))
    # правка р1: у пула несводимость не требуется (одно сведение за алгоритм 1 KM), см. условие уровней ниже
    traj = (bool(Bt) and Bt[0] == (nmp, 0) and all(Bt[i][0] > Bt[i + 1][0] for i in range(len(Bt) - 1))
            and Bt[-1][0] == S["best"] and all(Bt[i][1] <= Bt[i + 1][1] for i in range(len(Bt) - 1)) and Bt[-1][1] <= S["flips"])
    if prog == "flip":
        steps, L, walk, tgt = a[1], a[2], a[3], a[4]  # правка р1: tries — итерации (Arai, Alg. 3), steps — их предел
        stop_ok = S["tries"] == steps if not tgt else (S["best"] <= tgt or S["tries"] == steps)
        if tgt and S["best"] <= tgt: stop_ok = stop_ok and S["flips"] == Bt[-1][1]
        if L == 0 or L >= steps:
            cnt = S["plus"] == 0 and S["reverts"] == 0 and S["reductions"] == nmp - d["crank"] and d["crank"] == S["best"]
        else:  # правка р1: потолка ранга нет (Arai, Alg. 3), возвратов нет
            cnt = S["plus"] > 0 and S["reverts"] == 0 and d["crank"] >= S["best"] and S["reductions"] >= nmp - S["best"]
        cnt = cnt and S["stuck"] == 0 and S["tries"] >= S["flips"]
    else:
        tgt = a[3]; s = a[2]
        lv = [b[0] for b in Bt]
        stop_ok = (S["best"] <= tgt) and [q[0] for q in d["P"]] == lv and all(1 <= q[1] <= s for q in d["P"])
        stop_ok = stop_ok and d["P"][0][1] == 1 and d["crank"] == S["best"]
        stop_ok = stop_ok and all(lv[i] - lv[i + 1] == 1 for i in range(len(lv) - 1))  # правка р1: алгоритм 1 KM — ранг ровно −1
        cnt = S["reductions"] >= nmp - S["best"] and S["plus"] == 0 and S["reverts"] == 0
    rep = VER.report_text(txt, n, m, p) if hasattr(VER, "report_text") else None
    if rep is None:
        fn = os.path.join(BUILD, "o.txt"); open(fn, "w").write(txt); rep = VER.report(fn, n, m, p)
    vrep = (rep["ok"] and rep["best"]["rank"] == len(best) and rep["current"]["rank"] == len(cur)
            and [(r, f) for r, f, _ in rep["trajectory"]] == Bt
            and all(rep["summary"][k] == S[k] for k in ("best", "flips", "tries", "plus", "reverts", "reductions", "stuck"))
            and [tuple(int(x, 16) for x in t) for t in rep["best_scheme"]] == best)
    check(f"A3. {key}: верна, несводима, трасса, остановка, счётчики, verify", good and traj and stop_ok and cnt and vrep,
          f"ранг {S['best']}, flip {S['flips']}, plus {S['plus']}, reverts {S['reverts']}, red {S['reductions']}; "
          f"верна {good}, трасса {traj}, стоп {stop_ok}, счёт {cnt}, verify {vrep}")

# A4. сила: пороги с запасом (исходный код: 3×3 — 23, 24, 25, 23; 4×4 — 59; пулы доходят до цели)
r33 = [strict_parse(outs[f"flip 333 {s} 200000 1000000 0 0 0"])["S"]["best"] for s in (1, 2, 3, 4)]
r44 = strict_parse(outs["flip 444 1 300000 1000000 0 0 0"])["S"]["best"]
r234 = strict_parse(outs["flip 234 5 100000 1000000 0 0 0"])["S"]["best"]
check("A4. сила: 3×3 за 2·10⁵ flip — все ≤ 25 и хотя бы один 23; 4×4 за 3·10⁵ — ≤ 61; 2×3×4 за 10⁵ — ≤ 22",
      max(r33) <= 25 and min(r33) == 23 and r44 <= 61 and r234 <= 22, f"3×3 {r33}, 4×4 {r44}, 2×3×4 {r234}")

# A5. пределы времени
txt, sec, rc = run("flip", [3, 3, 3, 9, 10**12, 10**6, 0, 0, 0.15])
ok5a = rc == 0 and sec < 3 and "S " in txt and strict_parse(txt)["S"]["flips"] < 10**12
txt, sec2, rc2 = run("pool", [3, 3, 3, 1, 100000, 5, 1, 0.15])
ok5b = rc2 == 0 and sec2 < 5 and "S " in txt and strict_parse(txt)["S"]["best"] >= 23
if ok5b:
    d5 = strict_parse(txt); lv5 = [b[0] for b in d5["B"]]
    ok5b = (len(d5["best"]) == d5["S"]["best"] and len(d5["cur"]) == d5["crank"] == d5["S"]["best"] and brent_ok(d5["best"], 3, 3, 3)
            and brent_ok(d5["cur"], 3, 3, 3) and all(lv5[i] > lv5[i + 1] for i in range(len(lv5) - 1)) and lv5[-1] == d5["S"]["best"])
check("A5. предел времени: flip и pool выходят и печатают сводку", ok5a and ok5b, f"flip {sec:.2f} с, pool {sec2:.2f} с")
record["A5"] = [bool(ok5a), bool(ok5b)]

# A6. тупик без плюс-переходов: схема Штрассена изолирована (ни одна пара не делит множитель)
txt, sec, rc = run("flip", [2, 2, 2, 1, 1000, 0, 0, 0, 0], init=sfile)  # правка р1: без плюс-переходов — L = 0
d = strict_parse(txt) if "S " in txt else None
check("A6. изолированная схема без плюс-переходов (L = 0): тупик на первой итерации, 0 flip, ранг 7", d is not None and d["S"]["stuck"] == 1
      and d["S"]["flips"] == 0 and d["S"]["best"] == 7 and d["S"]["tries"] == 1 and brent_ok(d["best"], 2, 2, 2), f"{sec:.2f} с")
record["A6"] = norm(txt)

# A7. старт из файла: схема ранга 23 из A3
d23 = strict_parse(outs["flip 333 1 200000 1000000 0 0 0"])
f23 = os.path.join(BUILD, "s23.txt"); open(f23, "w").write("%d\n" % len(d23["best"]) + "".join("%x %x %x\n" % t for t in d23["best"]))
txt, sec, rc = run("flip", [3, 3, 3, 2, 20000, 10**6, 0, 0, 0], init=f23)
d = strict_parse(txt)
check("A7. старт из файла: первая строка B — 23, итог верен и несводим", d["B"][0] == (23, 0) and brent_ok(d["best"], 3, 3, 3)
      and brent_ok(d["cur"], 3, 3, 3) and irreducible(d["cur"]))
record["init23"] = norm(txt)

# A10. ГСЧ: xoshiro256** с затравкой splitmix64 против эталона (Blackman–Vigna), и rndn
M64 = (1 << 64) - 1
def _seed(x):
    st = []
    for _ in range(4):
        x = (x + 0x9E3779B97F4A7C15) & M64; z = x
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & M64; z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & M64; st.append(z ^ (z >> 31))
    return st
_rotl = lambda x, k: ((x << k) | (x >> (64 - k))) & M64
def _next(st):
    r = (_rotl((st[1] * 5) & M64, 7) * 9) & M64; t = (st[1] << 17) & M64
    st[2] ^= st[0]; st[3] ^= st[1]; st[1] ^= st[2]; st[0] ^= st[3]; st[2] ^= t; st[3] = _rotl(st[3], 45); return r
ok10 = True
for sd in (0, 42, 2**63 + 5):
    out, _, rc = run("tfc", ["rng", sd, 6]); L_ = out.split()
    st = _seed(sd); want = ["%x" % _next(st) for _ in range(6)]; st = _seed(sd)
    want2 = [str((_next(st) * nn) >> 64) for _ in range(6) for nn in (3, 7, 27)]
    ok10 &= rc == 0 and L_[:6] == want and L_[6:] == want2
check("A10. ГСЧ: rnd() и rndn() совпадают с эталоном splitmix64 + xoshiro256**", ok10)

# A11. инвариант ядра на каждом шаге: несводимость (KM Def. 2) и уравнения Брента, своими функциями обвязки
res11 = {}
for args in (["walk", 3, 3, 3, 1, 50000, 25, 0], ["walk", 2, 3, 4, 7, 30000, 25, 0], ["walk", 3, 3, 3, 3, 30000, 50, 1500],
             ["walk", 4, 4, 4, 1, 20000, 100, 0], ["walk", 2, 3, 4, 4, 20000, 20, 700],
             ["walk", 3, 3, 3, 5, 30000, 25, 0, 1], ["walk", 2, 3, 4, 6, 10000, 20, 500, 1], ["walk", 3, 3, 3, 7, 20000, 40, 900, 1]):  # правка р1: шаг KM
    out, _, rc = run("tfc", args); res11[" ".join(map(str, args[1:]))] = out.strip()
    record["inv " + " ".join(map(str, args[1:]))] = out.strip()
check("A11. ядро: после flip и плюс-переходов схема верна и несводима (проверка каждые 20–100 шагов)",
      all(v.startswith("OK") for v in res11.values()), "; ".join(f"{k}: {v}" for k, v in res11.items() if not v.startswith("OK")))

# A12. полнота соседей: из школьной схемы достижимы все flip (пары с общим множителем × 2 роли)
def n_flips(n, m, p):
    st = [(1 << (i * m + j), 1 << (j * p + k), 1 << (i * p + k)) for i in range(n) for j in range(m) for k in range(p)]
    return 2 * sum(1 for a in range(len(st)) for b in range(a + 1, len(st)) for q in range(3) if st[a][q] == st[b][q])
ok12 = []
for f_ in ((3, 3, 3), (2, 3, 4)):
    for kind in (0, 1):  # правка р1: оба вида блуждания
        out, _, rc = run("tfc", ["cover", *f_, 20000, kind]); ok12.append((out.strip(), str(n_flips(*f_))))
check("A12. ядро: iterate(0) и iterate(1) достигают всех соседей школьной схемы (3×3×3 — 162, 2×3×4 — 144)", all(a == b for a, b in ok12), str(ok12))

# A13. сведение (full_reduce через flip.c, steps 0) на верных сводимых схемах, собранных вручную
def std(n, m, p): return [(1 << (i * m + j), 1 << (j * p + k), 1 << (i * p + k)) for i in range(n) for j in range(m) for k in range(p)]
def put3(t, x, y, z, X, Y, Z): u = [0, 0, 0]; u[x], u[y], u[z] = X, Y, Z; return tuple(u)
cases = []
s2 = std(2, 2, 2)
for zpos in range(3):  # пара с двумя общими множителями: слагаемое расщеплено по позиции zpos
    t0 = list(s2[0]); other = s2[7][zpos]; a_ = list(t0); b_ = list(t0); a_[zpos] = other; b_[zpos] = t0[zpos] ^ other
    cases.append((f"расщепление по {zpos}", (2, 2, 2), s2[1:] + [tuple(a_), tuple(b_)], 8))
for x in range(3):  # группа из трёх с зависимыми множителями: (X,Y1,Z1+Z3), (X,Y2,Z2+Z3), (X,Y1+Y2,Z3)
    for y in range(3):
        if y == x: continue
        z = 3 - x - y
        pair = next((i, j) for i in range(8) for j in range(i + 1, 8) if s2[i][x] == s2[j][x])
        t1, t2 = s2[pair[0]], s2[pair[1]]; Z3 = next(c for c in (1, 2, 4, 8) if c not in (t1[z], t2[z]))
        new = [put3(None, x, y, z, t1[x], t1[y], t1[z] ^ Z3), put3(None, x, y, z, t1[x], t2[y], t2[z] ^ Z3), put3(None, x, y, z, t1[x], t1[y] ^ t2[y], Z3)]
        cases.append((f"три в группе x={x}, y={y}", (2, 2, 2), [t for k, t in enumerate(s2) if k not in pair] + new, 8))
for zpos in range(3):  # нулевой множитель у слагаемого с остальными множителями, которых нет в схеме
    u = [0x3, 0x3, 0x3]; u[zpos] = 0
    cases.append((f"нуль в позиции {zpos}", (2, 2, 2), s2 + [tuple(u)], 8))
s4 = std(4, 4, 4); t1, t2 = s4[0], s4[1]  # группа a11 из пяти: зависимость видна только с пятым слагаемым
cases.append(("группа из пяти, 4×4", (4, 4, 4), s4[2:] + [(t1[0], t1[1], t1[2] ^ (1 << 4)), (t1[0], t2[1], t2[2] ^ (1 << 4)), (t1[0], t1[1] ^ t2[1], 1 << 4)], 64))
bad13 = []
for name, f_, sch, want in cases:
    assert brent_ok(sch, *f_) and not irreducible(sch), name
    fn = os.path.join(BUILD, "red.txt"); open(fn, "w").write("%d\n" % len(sch) + "".join("%x %x %x\n" % t for t in sch))
    out, _, rc = run("flip", [*f_, 1, 0, 10**6, 0, 0, 0], init=fn)
    try:
        d = strict_parse(out); good = d["B"][0][0] <= want and len(sch) > d["B"][0][0] >= want - 1 and brent_ok(d["best"], *f_) and irreducible(d["best"])
    except Exception:  # noqa: BLE001
        good = False
    record["red " + name] = norm(out) if rc == 0 else "rc %d" % rc
    if not good: bad13.append(name)
check("A13. сведение (KM Def. 2): 13 верных сводимых схем сводятся, итог верен и несводим", not bad13, ", ".join(bad13))

# A14. возврат к лучшей, L без плюс-переходов, путь длиннее 10⁷ попыток
# правка р1: L = 0 и L больше длины пути — оба без плюс-переходов, вывод одинаков; плюс-переходы без потолка и без возврата
o_a, _, _ = run("flip", [3, 3, 3, 11, 100000, 0, 0, 0, 0]); o_b, _, _ = run("flip", [3, 3, 3, 11, 100000, 10**6, 0, 0, 0])
da = strict_parse(o_a)
ok14a = norm(o_a) == norm(o_b) and da["S"]["reverts"] == 0 and da["S"]["plus"] == 0
o_r, _, _ = run("flip", [3, 3, 3, 12, 100000, 50, 0, 0, 0]); dr = strict_parse(o_r); record["plus12"] = norm(o_r)
ok14b = (dr["S"]["reverts"] == 0 and dr["S"]["plus"] > 0 and brent_ok(dr["cur"], 3, 3, 3) and irreducible(dr["cur"])
         and dr["crank"] >= dr["S"]["best"] and len(dr["cur"]) == dr["crank"])
SPARSE23 = [(0x3f, 0xc0, 0x5), (0x1b0, 0x36, 0x18), (0x1f8, 0x96, 0x2d), (0x1b, 0x1c7, 0x90), (0x80, 0x168, 0x40), (0x189, 0x24, 0x158), (0x1c0, 0x1, 0xdb), (0x3b, 0xe0, 0xd), (0xd8, 0x90, 0x80), (0x39, 0xb6, 0x35), (0x3, 0x7, 0x92), (0x1c1, 0x92, 0x36), (0x4, 0x1c0, 0x4), (0x6, 0x80, 0x3), (0x180, 0x145, 0xd8), (0x2, 0x3f, 0x9), (0x109, 0x120, 0x160), (0x1c3, 0x97, 0x9b), (0x19b, 0x157, 0x98), (0x9, 0x104, 0x168), (0x12, 0x11f, 0x8), (0x1c0, 0x4, 0x1b6), (0x120, 0x120, 0x20)]
fs = os.path.join(BUILD, "sparse.txt"); open(fs, "w").write("23\n" + "".join("%x %x %x\n" % t for t in SPARSE23))
o_l, sec_l, _ = run("flip", [3, 3, 3, 1, 700000, 10**6, 0, 0, 0], init=fs); dl = strict_parse(o_l)
ok14c = dl["S"]["flips"] == 700000 and dl["S"]["stuck"] == 0 and dl["S"]["tries"] == 700000 and brent_ok(dl["cur"], 3, 3, 3)
# правка р1: пустых попыток больше нет (пара выбирается из списка пар), итераций = flip
check("A14. flip.c: без плюс-переходов L не влияет; плюс-переходы без потолка — текущая верна и несводима; длинный путь с редкой схемы не «тупик»",
      ok14a and ok14b and ok14c, f"L {ok14a}, плюс {ok14b} (plus {dr['S']['plus']}, текущий ранг {dr['crank']}), длинный {ok14c} (итераций {dl['S']['tries']}, {sec_l:.2f} с)")

# A15. пул: сид, счётчики, «последняя» схема пула
p1, _, _ = run("pool", [2, 3, 3, 1, 100000, 5, 15, 2]); p2, _, _ = run("pool", [2, 3, 3, 2, 100000, 5, 15, 2])
d1 = strict_parse(p1); record["pool seed2"] = norm(p2)
ok15 = (norm(p1) != norm(p2) and d1["S"]["tries"] == sum(q[2] for q in d1["P"]) and d1["S"]["flips"] > 0
        and d1["S"]["flips"] == d1["B"][-1][1] and (d1["P"][-1][1] == 1 or d1["cur"] != d1["best"]))
check("A15. пул: другой сид — другой путь; попыток в сводке = сумма по уровням; flip > 0; текущая ≠ лучшей при пуле > 1", ok15)

# A16. закреплённый вывод (характеризационная проверка): прогоны с плюс-переходами, возвратом и пулом — как на коммите 2a9c9469
PIN_KEYS = ["flip 333 6 200000 2000 0 0 0", "flip 234 9 100000 500 0 0 0", "plus12", "flip 234 3 30000 300 1 0 0",
            "pool 233 1 100000 5 15 2", "pool 333 2 200000 5 24 2", "pool seed2"]  # правка р1: новые прогоны, закреплены на новом ядре
if WRITE_PINS:
    json.dump({k: record[k] for k in PIN_KEYS}, open(PINS, "w"), ensure_ascii=False, indent=0)
pins = json.load(open(PINS)) if os.path.exists(PINS) else {}
check("A16. закреплённый вывод (без секунд) совпадает с закреплённым (test_fmm_c_pins.json) — при сознательной правке алгоритма обновить",
      bool(pins) and all(record.get(k) == pins.get(k) for k in PIN_KEYS), ", ".join(k for k in PIN_KEYS if record.get(k) != pins.get(k)))

# A19 (правка р1, новая). Шаг 4 алгоритма 1 KM: step_km против перебора своими функциями (test_flipcore.c, режим look)
res19 = []
for args in (["look", 3, 3, 3, 1, 150000, 100], ["look", 3, 3, 3, 2, 150000, 100], ["look", 2, 3, 4, 7, 40000, 40], ["look", 4, 4, 4, 1, 300000, 30000]):
    out, _, rc = run("tfc", args, timeout=30); res19.append((" ".join(map(str, args[1:])), out.strip()))
    record["look " + " ".join(map(str, args[1:]))] = out.strip()
ok19 = all(o.startswith("OK ") for _, o in res19)
if ok19:
    tot = [sum(int(o.split()[k]) for _, o in res19) for k in (2, 4, 5)]
    ok19 = tot[0] >= 8 and tot[1] >= 4 and tot[2] >= 4
check("A19. шаг KM: при сводимом соседе step_km берёт его, без — flip в несводимую и не назад; в выборке ≥ 8 состояний со сводимым соседом, ≥ 4 сводимых соседа частного вида и ≥ 4 только общего",
      ok19, "; ".join(f"{k}: {o}" for k, o in res19))

# A20 (правка р1, новая). Сила шага KM: 3×3 за 2·10⁵ итераций — все ≤ 24 и не меньше двух из четырёх дошли до 23
r33k = [strict_parse(outs[f"flip 333 {s} 200000 0 1 0 0"])["S"]["best"] for s in (1, 2, 3, 4)]
check("A20. сила шага KM: 3×3 за 2·10⁵ итераций — все ≤ 24, не меньше двух из четырёх — 23", max(r33k) <= 24 and sum(r == 23 for r in r33k) >= 2, str(r33k))

C_ONLY = "--c" in sys.argv  # раннер мутантов: у мутантов C части A8, A9, A17, A18 проверяют неизменённые scheme.py, verify.py, flip.py
if C_ONLY:
    if JSON_OUT: json.dump(record, open(JSON_OUT, "w"), ensure_ascii=False)
    print("ИТОГ:", "всё прошло" if ok_all else "ЕСТЬ ПРОВАЛЫ"); sys.exit(0 if ok_all else 1)

# A8. положительные контроли verify.py на настоящем выводе
base = outs["flip 333 1 200000 1000000 0 0 0"]; L0 = base.rstrip("\n").split("\n")
iS = next(i for i, l in enumerate(L0) if l.startswith("S ")); iC = next(i for i, l in enumerate(L0) if l.startswith("C "))


def rep_of(lines, n=3, m=3, p=3):
    fn = os.path.join(BUILD, "v.txt"); open(fn, "w").write("\n".join(lines) + "\n")
    try:
        return VER.report(fn, n, m, p)
    except Exception as e:  # noqa: BLE001  — громкий отказ тоже отказ
        return {"ok": False, "error": repr(e)}


def flipbit(line, pos, bit):
    f = line.split(); f[pos] = "%x" % (int(f[pos], 16) ^ (1 << bit)); return " ".join(f)


res = {"копия": rep_of(L0)["ok"]}
for pos in range(3):
    Lb = list(L0); Lb[iS + 1 + 5] = flipbit(Lb[iS + 1 + 5], pos, 4); res[f"бит в лучшей, позиция {pos}"] = not rep_of(Lb)["ok"]
    Lc = list(L0); Lc[iC + 1 + 7] = flipbit(Lc[iC + 1 + 7], pos, 2); res[f"бит в текущей, позиция {pos}"] = not rep_of(Lc)["ok"]
Ld = list(L0); del Ld[iS + 1]; f = Ld[iS].split(); f[1] = str(int(f[1]) - 1); Ld[iS] = " ".join(f); iCd = iC - 1
res["выброшено слагаемое лучшей (S поправлено)"] = not rep_of(Ld)["ok"]
Le = list(L0); g = Le[iS + 2].split(); Le[iS + 2] = " ".join([g[0], g[2], g[1]]); res["b и c переставлены"] = not rep_of(Le)["ok"]
Lf = list(L0); del Lf[iC + 1]; f = Lf[iC].split(); f[1] = str(int(f[1]) - 1); Lf[iC] = " ".join(f)
res["выброшено слагаемое текущей (C поправлено)"] = not rep_of(Lf)["ok"]
check("A8. verify.py: копия — ok; порча лучшей или текущей схемы — не ok", all(res.values()), ", ".join(k for k, v in res.items() if not v))
pool_rep = rep_of(outs["pool 233 1 100000 5 15 2"].rstrip("\n").split("\n"), 2, 3, 3)
check("A8б. verify.py: вывод пула (строки P) разбирается, ok", pool_rep["ok"] and pool_rep["best"]["rank"] == 15)
fa = os.path.join(BUILD, "va.txt"); fb = os.path.join(BUILD, "vb.txt"); open(fa, "w").write(base)
open(fb, "w").write(outs["flip 333 2 200000 1000000 0 0 0"])
r = subprocess.run([sys.executable, os.path.join(CODE, "verify.py"), "3", "3", "3", fa, fb], capture_output=True, text=True,
                   env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
try:
    js = json.loads(r.stdout); okm = len(js) == 2 and [x["file"] for x in js] == ["va.txt", "vb.txt"] and all(x["ok"] for x in js)
except Exception:  # noqa: BLE001
    okm = False
check("A8в. verify.py как программа: оба файла в json, оба ok", okm)

# A9. правда scheme.py: положительные контроли сверх fmm/test_fmm.py
U, V, W = SCH.strassen(); Us = U.copy(); Us[5, 0] = 1  # −1 → +1: верна над Z2, неверна над Z
z23 = d23["best"]; rng = random.Random(5)
mut = []
for _ in range(16):
    t = list(map(list, z23)); r_ = rng.randrange(len(t)); q = rng.randrange(3); L_ = (9, 9, 9)[q]; t[r_][q] ^= 1 << rng.randrange(L_)
    mut.append([tuple(x) for x in t])
z = SCH.to_z2(U, V, W); one_bit = []
for r_ in range(7):
    for q in range(3):
        for b in range(4):
            t = list(map(list, z)); t[r_][q] ^= 1 << b; one_bit.append([tuple(x) for x in t])
std345 = SCH.standard(3, 4, 5)
res = {
    "знак −1→+1: check_int — неверна": not SCH.check_int(Us, V, W, 2, 2, 2),
    "знак −1→+1: над Z2 — верна (поле называть)": SCH.check_z2(SCH.to_z2(Us, V, W), 2, 2, 2),
    "пустая схема — неверна (оба способа)": not SCH.check_z2([], 2, 2, 2) and not SCH.check_z2_random([], 2, 2, 2),
    "схема 3×3 ранга 23 из перебора — верна (оба способа)": SCH.check_z2(z23, 3, 3, 3) and SCH.check_z2_random(z23, 3, 3, 3),
    "16 однобитных порч схемы ранга 23 — неверны (оба способа)": all(not SCH.check_z2(t, 3, 3, 3) and not SCH.check_z2_random(t, 3, 3, 3) for t in mut),
    "84 однобитные порчи Штрассена — неверны (оба способа)": all(not SCH.check_z2(t, 2, 2, 2) and not SCH.check_z2_random(t, 2, 2, 2) for t in one_bit),
    "3×4×5 стандарт — верна; без слагаемого — неверна": SCH.check_z2(std345, 3, 4, 5) and SCH.check_z2_random(std345, 3, 4, 5)
        and not SCH.check_z2(std345[1:], 3, 4, 5) and not SCH.check_z2_random(std345[1:], 3, 4, 5),
    "4×4 ранга ≤ 61 из перебора — верна (оба способа)": (lambda d_: SCH.check_z2(d_["best"], 4, 4, 4) and SCH.check_z2_random(d_["best"], 4, 4, 4))(strict_parse(outs["flip 444 1 300000 1000000 0 0 0"])),
}
check("A9. правда: знак над Z, пустая схема, настоящие схемы и их однобитные порчи, прямоугольный формат", all(res.values()),
      ", ".join(k for k, v in res.items() if not v))

# A17. ворота ok в verify.py: каждый способ необходим (второй подменён «всегда верно» — порча всё равно не ok, и наоборот)
corrupt = []
for q in range(8):
    Lq = list(L0); Lq[iS + 1 + q] = flipbit(Lq[iS + 1 + q], q % 3, (q * 2) % 9); corrupt.append(Lq)
saved = (SCH.check_z2, SCH.check_z2_random); res17 = {}
try:
    SCH.check_z2_random = lambda *a, **k: True
    res17["второй способ «всегда верно»"] = all(not rep_of(Lq)["ok"] for Lq in corrupt)
    SCH.check_z2_random = saved[1]; SCH.check_z2 = lambda *a, **k: True
    res17["первый способ «всегда верно»"] = all(not rep_of(Lq)["ok"] for Lq in corrupt)
finally:
    SCH.check_z2, SCH.check_z2_random = saved
check("A17. verify.py: ok требует оба способа — при подмене любого «всегда верно» 8 порченых схем не ok", all(res17.values()),
      ", ".join(k for k, v in res17.items() if not v))

# A18. to_z2 (чётный коэффициент — нуль над Z2) и эталон fmm/flip.py (сведение пар по всем трём парам позиций, нулевой c)
U3 = U.copy(); U3[0, 0] = 2
ok18 = SCH.to_z2(U3, V, W)[0][0] == SCH.to_z2(U, V, W)[0][0] ^ 1
try:
    import flip as FP
    ok18 = ok18 and FP._reduce([(1, 2, 4), (1, 2, 8), (16, 32, 64)]) == [(1, 2, 12), (16, 32, 64)]
    ok18 = ok18 and FP._reduce([(1, 2, 4), (1, 8, 4), (16, 32, 64)]) == [(1, 10, 4), (16, 32, 64)]
    ok18 = ok18 and FP._reduce([(1, 2, 4), (8, 2, 4), (16, 32, 64)]) == [(9, 2, 4), (16, 32, 64)]
    ok18 = ok18 and FP._reduce([(1, 2, 0), (16, 32, 64)]) == [(16, 32, 64)]
except Exception:  # noqa: BLE001
    ok18 = False
check("A18. to_z2: коэффициент 2 — нуль; flip.py: сведение пар (a,b), (a,c), (b,c) и нулевой c", ok18)

# ---------- часть Б: находки раунда (на 2a9c9469 проваливаются) ----------
if PART_B:
    Lt = list(L0); Lt.insert(iS, "B %d %s 0.1" % (int(L0[iS].split()[1]) - 1, L0[iS].split()[2]))
    check("Б1. verify: строка B с рангом ниже проверенной лучшей — не ok (трасса сверяется со схемой)", not rep_of(Lt)["ok"])
    Lx = list(L0) + L0  # второй прогон, дописанный в тот же файл
    check("Б2. verify: хвост после текущей схемы (второй прогон в том же файле) — не ok", not rep_of(Lx)["ok"])
    Lh = list(L0); g = Lh[iS + 3].split(); Lh[iS + 3] = " ".join(["%x" % (int(g[0], 16) | (1 << 40)), g[1], g[2]])
    check("Б3. verify: множитель с битом вне формата — не ok", not rep_of(Lh)["ok"])
    txt, sec, rc = run("flip", [2, 2, 2, 1, 1000, 10, 0, 0, 5], init=sfile)  # правка р1: L = 10, walk 0
    d = strict_parse(txt) if "S " in txt else None
    check("Б4. flip.c: изолированная схема при L > 0 — плюс-переход, а не выход «тупик» (Arai, Alg. 1, шаги 2–5, и Alg. 3; у MP, Alg. 1, шаги 3–4 — «⊥», см. находку 4)",
          d is not None and d["S"]["plus"] > 0 and brent_ok(d["best"], 2, 2, 2) and brent_ok(d["cur"], 2, 2, 2), f"{sec:.2f} с")

if JSON_OUT:
    json.dump(record, open(JSON_OUT, "w"), ensure_ascii=False)
print("ИТОГ:", "всё прошло" if ok_all else "ЕСТЬ ПРОВАЛЫ"); sys.exit(0 if ok_all else 1)
