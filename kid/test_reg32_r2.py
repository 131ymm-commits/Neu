"""REG32-01 р2, проверяющий: патч к проверкам kid/reg32.py — то, чего не видят --selftest и kid/test_reg32_r1.py после правок р1.
python3 test_reg32_r2.py [<корень с kid/>]     (≈ 5 с; H 12, 40 шагов — проверка кода, не обучение)
Ожидания — независимый пересчёт по определениям README §3 и по потокам, записанным в README и в «Подтверждаю» р1:
инициализация — поток [сид, 32]; числа — [сид, 32, 1] (T из 1–7, затем a, затем b); перестановка — [сид, 32, 2], сдвиг 1…31.
Убивает мои живые мутанты р2: N19, N20, N23, N47, N54 (меры новых ветвей), O06–O09, O28, O29 (потоки, хеши, tgt_own), N45 (вне плана)."""
import json, os, subprocess, sys, tempfile
import numpy as np
ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(ROOT, "kid"))
import reg32
from gru import GRU
ok = []
def chk(name, cond): ok.append((name, bool(cond)))

src = open(os.path.join(ROOT, "kid", "probe32.py")).read(); i0 = src.index("def ridge_probe"); i1 = src.index("\ndef ", i0 + 1)
NS = {"np": np, "LAM": 1.0}; exec(src[i0:i1], NS); RIDGE = NS["ridge_probe"]   # пробник — текст kid/probe32.py, λ = 1 (README §3)

def enc(a, b, T):  # вход от старшей цифры: шаг t — цифра при 10^(T−1−t)
    X = np.zeros((T, len(a), 20), np.float32)
    for t in range(T):
        X[t, np.arange(len(a)), (a // 10 ** (T - 1 - t)) % 10] = 1; X[t, np.arange(len(a)), 10 + (b // 10 ** (T - 1 - t)) % 10] = 1
    return X
def padx(arm, X):  # README §3: think — нулевой шаг после числа, thinkpre — перед, endmark — флаг 0,32 ко всем входам последней цифры (копия автора: р2 № 2, было ×2)
    Z = np.zeros((1,) + X.shape[1:], X.dtype)
    if arm == "think": return np.concatenate([X, Z])
    if arm == "thinkpre": return np.concatenate([Z, X])
    if arm == "endmark": Y = X.copy(); Y[-1] += 0.32; return Y  # копия автора (р2 № 2): маркер — добавка 0,32, было Y[-1] *= 2
    return X
def probe_on(H, a, b, bmod):  # пробник по готовым состояниям: 4000 обучение, 2000 проверка (README §3, kid/probe32.py)
    out = {f"a{k}": RIDGE(H[:4000], ((a // 10 ** k) % 10)[:4000].astype(np.int64), H[4000:], ((a // 10 ** k) % 10)[4000:].astype(np.int64), 10) for k in range(7)}
    out["bmod7"] = RIDGE(H[:4000], bmod[:4000].astype(np.int64), H[4000:], bmod[4000:].astype(np.int64), 7); return out

# жизни: H 12, 40 шагов, сид 3, зерно 3240; перестановки regshuf — под наблюдением
rec = []; _der = reg32.derange
def spy(rp, n): p = _der(rp, n); rec.append(p.copy()); return p
reg32.derange = spy
out = tempfile.mkdtemp(dir=os.environ.get("TMPDIR")); R = {}
try:
    for arm in ("base", "reg", "regshuf", "regb", "base2", "think", "thinkpre", "endmark", "base3", "reg1", "regshuf1", "regb1"):  # все 12 ветвей README §3
        rec.clear(); R[arm] = reg32.run((arm, 3, 40, .3, 12, out, 3240)); R[arm]["_perm"] = list(rec)
finally:
    reg32.derange = _der
NET = {a_: reg32._LAST[(a_, 3)] for a_ in R}

# 1. потоки и хеши (README §3: парный план; «Подтверждаю» р1)
reg32.setup(12); g0 = GRU(np.random.default_rng([3, 32]))
ih = round(float(sum(np.abs(g0.p[k].astype(np.float64)).sum() for k in ("Wz", "Uz", "bz", "Wr", "Ur", "br", "Wn", "Un", "bn", "Wo", "bo"))), 6)
chk("1а инициализация — поток [сид, 32]; init_hash = сумма |w| всех 11 общих весов (пересчёт)", all(R[a_]["init_hash"] == ih for a_ in R))
r_ = np.random.default_rng([3, 32, 1]); dh = 0; A = []
for it in range(40):
    T = int(r_.integers(1, 8)); a = r_.integers(0, 10 ** T, 32); b = r_.integers(0, 10 ** T, 32); A.append((T, a, b))
    dh = (dh * 1000003 + int(a.sum()) * 7919 + int(b.sum()) * 31 + T) % (2 ** 61 - 1)
chk("1б числа — поток [сид, 32, 1] (T из 1–7, затем a, затем b); data_hash по a, b и T (пересчёт)", all(R[a_]["data_hash"] == dh for a_ in R))
rp = np.random.default_rng([3, 32, 2]); want = [np.roll(np.arange(32), int(rp.integers(1, 32))) for _ in range(40)]
chk("1в перестановки regshuf и regshuf1 — поток [сид, 32, 2], циклический сдвиг 1…31 на каждой пачке; у прочих ветвей перестановок нет (пересчёт)",
    all(len(R[x]["_perm"]) == 40 and all(np.array_equal(p, q) for p, q in zip(R[x]["_perm"], want)) for x in ("regshuf", "regshuf1"))
    and all(not R[x]["_perm"] for x in R if x not in ("regshuf", "regshuf1")))
own = round(float(np.mean([np.mean(a[p] == a) for (T, a, b), p in zip(A[:200], want)])), 4)  # при T ≤ 7 все метки голов совпадают ⇔ a чужого = a своего
chk("1г tgt_own regshuf и regshuf1 — доля примеров со своими метками по первым 200 пачкам (здесь — все 40; пересчёт); у reg, regb, reg1, regb1 — 1",
    R["regshuf"]["tgt_own"] == own and R["regshuf1"]["tgt_own"] == own and all(R[x]["tgt_own"] == 1.0 for x in ("reg", "regb", "reg1", "regb1")))

# 2. пробники новых ветвей — по определению README §3 (h_T после входа своей ветви; h_{T−1} — до последней цифры)
X7, a7, b7 = reg32.probe_set(3240)
chk("2а набор пробника — зерно 3241, 6000 чисел ровно 7 цифр (пересчёт)", np.array_equal(X7, enc(a7, b7, 7)) and a7.min() >= 10 ** 6 and len(a7) == 6000)
for arm in R:
    net = NET[arm]
    hT = net.fwd(padx(arm, X7))[0][1]
    pre = padx("thinkpre", X7[:-1]) if arm == "thinkpre" else X7[:-1]  # префикс без последней цифры, со своей паузой
    hp = net.fwd(pre)[0][1]
    chk(f"2б {arm}: пробник h_T — по входу своей ветви (пересчёт = json)", json.dumps(probe_on(hT, a7, b7, b7 % 7), sort_keys=True) == json.dumps(R[arm]["probe"], sort_keys=True))
    chk(f"2в {arm}: пробник h_{{T−1}} — состояние после префикса без последней цифры, проверка на строках 4000–5999 (пересчёт = json)",
        json.dumps(probe_on(hp, a7, b7, (b7 // 10) % 7), sort_keys=True) == json.dumps(R[arm]["probe_prev"], sort_keys=True))

# 3. уверенность и самообман — на всех мерных длинах README (1–7, 10, 13), по входу своей ветви
TS = reg32.tests(3240); good = True
for arm in R:
    for L in (1, 2, 3, 4, 5, 6, 7, 10, 13):
        P = NET[arm].fwd(padx(arm, TS[L][0]))[1]; c = float(P.max(1).mean()); acc = float((P.argmax(1) == TS[L][1]).mean())
        good &= abs(R[arm]["conf"][f"conf{L}"] - c) < 1e-12 and abs(R[arm]["self"][f"self{L}"] - (c - acc)) < 1e-12
chk("3 уверенность и самообман: все 9 длин, вход своей ветви (пересчёт = json)", good)

# 4. поля json: маркер 0,32 — только у endmark (копия автора, р2 № 2: было «вес 2 у endmark и 1 у прочих»)
chk("4 json: mark = 0,32 у endmark и 0 у прочих ветвей", R["endmark"]["mark"] == 0.32 and all(R[a_]["mark"] == 0.0 for a_ in R if a_ != "endmark"))  # копия автора

# 5. main без --mseed — зерно пилота 3240 (README §3; вне плана заданий, но это значение по умолчанию)
o5 = tempfile.mkdtemp(dir=os.environ.get("TMPDIR"))
p5 = subprocess.run([sys.executable, os.path.join(ROOT, "kid", "reg32.py"), o5, "--arm", "base", "--seeds", "5-5", "--steps", "3", "--H", "12"], capture_output=True, text=True, timeout=120)
j5 = json.load(open(os.path.join(o5, "base_s5.json"))) if os.path.exists(os.path.join(o5, "base_s5.json")) else {}
chk("5 main без --mseed: зерно мерных наборов 3240", p5.returncode == 0 and j5.get("mseed") == 3240)

for nm, v in ok: print(("✓ " if v else "✗ ") + nm)
print("ИТОГ: всё прошло" if all(v for _, v in ok) else "ИТОГ: ЕСТЬ ПРОВАЛЫ"); sys.exit(0 if all(v for _, v in ok) else 1)
