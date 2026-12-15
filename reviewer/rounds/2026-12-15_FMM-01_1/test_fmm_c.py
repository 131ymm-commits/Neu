"""FMM-01, самопроверка проверяющего (раунд 1, этап «замысел»): перебор на C (flipcore.h, flip.c, pool.c) и verify.py.
Предлагается как fmm/test_fmm_c.py. Самопроверка автора (fmm/test_fmm.py) не собирает и не запускает C и не импортирует verify.py.

Независимость: свой строгий разбор вывода, своя проверка уравнений Брента (множество троек с нечётным счётом, без numpy
и без scheme.py), своя проверка несводимости по KM Def. 2 (2212.01175: группа с общим множителем, зависимость другого
множителя над Z2). scheme.py и verify.py здесь — предмет проверки, а не опора.

python3 test_fmm_c.py [папка_кода] [--b] [--json out.json]
  папка_кода — где лежат flip.c, pool.c, flipcore.h, scheme.py, verify.py (по умолчанию — папка этого файла);
  --b — ещё и часть Б: проверки находок раунда (на коде 2a9c9469 они проваливаются, после патчей проходят);
  --json — записать нормированный вывод прогонов (без секунд) для сравнения мутантов с исходным кодом.
Код выхода 1 — провал. Время — около 3 с процессора."""
import json, os, random, subprocess, sys, tempfile, time

ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
CODE = os.path.abspath(ARGS[0]) if ARGS else os.path.dirname(os.path.abspath(__file__))
PART_B = "--b" in sys.argv
JSON_OUT = sys.argv[sys.argv.index("--json") + 1] if "--json" in sys.argv else None
if JSON_OUT in ARGS: ARGS.remove(JSON_OUT)
sys.path.insert(0, CODE)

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
check("A1. flip.c и pool.c собираются", built["flip"] and built["pool"])
if not (built["flip"] and built["pool"]):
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
RUNS = [
    ("flip", (3, 3, 3), [1, 200000, 10**6, 0, 0, 0]), ("flip", (3, 3, 3), [2, 200000, 10**6, 0, 0, 0]),
    ("flip", (3, 3, 3), [3, 200000, 10**6, 0, 0, 0]), ("flip", (3, 3, 3), [4, 200000, 10**6, 0, 0, 0]),
    ("flip", (2, 3, 4), [5, 100000, 10**6, 0, 0, 0]), ("flip", (3, 4, 5), [7, 100000, 10**6, 0, 0, 0]),
    ("flip", (4, 4, 4), [1, 300000, 10**6, 0, 0, 0]), ("flip", (3, 3, 3), [8, 200000, 10**6, 0, 23, 0]),
    ("flip", (3, 3, 3), [6, 200000, 2000, 2, 0, 0]), ("flip", (2, 3, 4), [9, 100000, 500, 3, 0, 0]),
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
            and irreducible(best) and irreducible(cur) and in_range(best, n, m, p) and in_range(cur, n, m, p))
    traj = (bool(Bt) and Bt[0] == (nmp, 0) and all(Bt[i][0] > Bt[i + 1][0] for i in range(len(Bt) - 1))
            and Bt[-1][0] == S["best"] and all(Bt[i][1] <= Bt[i + 1][1] for i in range(len(Bt) - 1)) and Bt[-1][1] <= S["flips"])
    if prog == "flip":
        steps, L, plusmax, tgt = a[1], a[2], a[3], a[4]
        stop_ok = S["flips"] == steps if not tgt else (S["best"] <= tgt or S["flips"] == steps)
        if tgt and S["best"] <= tgt: stop_ok = stop_ok and S["flips"] == Bt[-1][1]
        if plusmax == 0:
            cnt = S["plus"] == 0 and S["reverts"] == 0 and S["reductions"] == nmp - d["crank"] and d["crank"] == S["best"]
        else:
            cnt = S["plus"] > 0 and d["crank"] <= S["best"] + plusmax and S["reductions"] >= nmp - S["best"]
        cnt = cnt and S["stuck"] == 0 and S["tries"] >= S["flips"]
    else:
        tgt = a[3]; s = a[2]
        lv = [b[0] for b in Bt]
        stop_ok = (S["best"] <= tgt) and [q[0] for q in d["P"]] == lv and all(1 <= q[1] <= s for q in d["P"])
        stop_ok = stop_ok and d["P"][0][1] == 1 and d["crank"] == S["best"]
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
check("A5. предел времени: flip и pool выходят и печатают сводку", ok5a and ok5b, f"flip {sec:.2f} с, pool {sec2:.2f} с")
record["A5"] = [bool(ok5a), bool(ok5b)]

# A6. тупик без плюс-переходов: схема Штрассена изолирована (ни одна пара не делит множитель)
txt, sec, rc = run("flip", [2, 2, 2, 1, 1000, 10, 0, 0, 0], init=sfile)
d = strict_parse(txt) if "S " in txt else None
check("A6. изолированная схема без плюс-переходов: тупик, 0 flip, ранг 7", d is not None and d["S"]["stuck"] == 1 and d["S"]["flips"] == 0
      and d["S"]["best"] == 7 and brent_ok(d["best"], 2, 2, 2), f"{sec:.2f} с")
record["A6"] = norm(txt)

# A7. старт из файла: схема ранга 23 из A3
d23 = strict_parse(outs["flip 333 1 200000 1000000 0 0 0"])
f23 = os.path.join(BUILD, "s23.txt"); open(f23, "w").write("%d\n" % len(d23["best"]) + "".join("%x %x %x\n" % t for t in d23["best"]))
txt, sec, rc = run("flip", [3, 3, 3, 2, 20000, 10**6, 0, 0, 0], init=f23)
d = strict_parse(txt)
check("A7. старт из файла: первая строка B — 23, итог верен и несводим", d["B"][0] == (23, 0) and brent_ok(d["best"], 3, 3, 3)
      and brent_ok(d["cur"], 3, 3, 3) and irreducible(d["cur"]))
record["init23"] = norm(txt)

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

# ---------- часть Б: находки раунда (на 2a9c9469 проваливаются) ----------
if PART_B:
    Lt = list(L0); Lt.insert(iS, "B %d %s 0.1" % (int(L0[iS].split()[1]) - 1, L0[iS].split()[2]))
    check("Б1. verify: строка B с рангом ниже проверенной лучшей — не ok (трасса сверяется со схемой)", not rep_of(Lt)["ok"])
    Lx = list(L0) + L0  # второй прогон, дописанный в тот же файл
    check("Б2. verify: хвост после текущей схемы (второй прогон в том же файле) — не ok", not rep_of(Lx)["ok"])
    Lh = list(L0); g = Lh[iS + 3].split(); Lh[iS + 3] = " ".join(["%x" % (int(g[0], 16) | (1 << 40)), g[1], g[2]])
    check("Б3. verify: множитель с битом вне формата — не ok", not rep_of(Lh)["ok"])
    txt, sec, rc = run("flip", [2, 2, 2, 1, 1000, 10, 3, 0, 5], init=sfile)
    d = strict_parse(txt) if "S " in txt else None
    check("Б4. flip.c: изолированная схема при plusmax > 0 — плюс-переход, а не выход «тупик» (Arai, Alg. 1 стр. 2–5 и Alg. 3)",
          d is not None and d["S"]["plus"] > 0 and brent_ok(d["best"], 2, 2, 2) and brent_ok(d["cur"], 2, 2, 2), f"{sec:.2f} с")

if JSON_OUT:
    json.dump(record, open(JSON_OUT, "w"), ensure_ascii=False)
print("ИТОГ:", "всё прошло" if ok_all else "ЕСТЬ ПРОВАЛЫ"); sys.exit(0 if ok_all else 1)
