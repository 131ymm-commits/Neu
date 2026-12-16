"""Проверяющий, LADDER-01 р5: патч проверки kid/ladder_hidden_check.py (к kid/test_ladder_hidden_check.py автора).
Убивает моих живых мутантов р5: порог κ у границы с обеих сторон (0,8 < κ < 0,9 — годен; 0,9 ≤ κ < 0,95 — не годен), κ — своей формулой
на входах с ответом 9 и несимметричными частотами, ломка только на 10-значных входах, ответ 10 и float на длинных, недетерминированность
только на длинных, CLI с --len10, счёт пар почти-дублей. Файл области проверяющего здесь не открывается.
python3 test_hid_r5.py <папка kid> — код выхода 1 при провале."""
import os, subprocess, sys, tempfile, textwrap
KID = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "kid"); sys.path.insert(0, KID)
import numpy as np
import ladder_hidden_check as H

OK = True
def check(name, cond, extra=""):
    global OK; OK &= bool(cond); print(("OK  " if cond else "ПРОВАЛ ") + name + (f"  [{extra}]" if extra else ""))

def my_kappa(x, y):  # κ Коэна по определению: (p_o − p_e)/(1 − p_e), p_e = Σ_v P_x(v)·P_y(v), v = 0…9
    x, y = np.asarray(x), np.asarray(y); po = float(np.mean(x == y)); pe = sum(float(np.mean(x == v)) * float(np.mean(y == v)) for v in range(10))
    return (po - pe) / (1 - pe)

# 1. κ своей формулой: частоты несимметричны, есть ответ 9 (у мутанта «range(9)» p_e без него), стороны с разными частотами
r = np.random.default_rng(5); x = r.choice(10, 4000, p=[.02] * 5 + [.05, .05, .1, .2, .5]); y = np.where(r.random(4000) < .7, x, r.choice(10, 4000))
k1, k2 = H.kappa_agree(x, y), my_kappa(x, y); k3, k4 = H.kappa_agree(x, (x + 1) % 10), my_kappa(x, (x + 1) % 10)
check("1. κ = (p_o − p_e)/(1 − p_e) своей формулой (несимметричные частоты, ответ 9) до 1e-12", abs(k1 - k2) < 1e-12 and abs(k3 - k4) < 1e-12, f"{k1:.6f}/{k2:.6f}; {k3:.6f}/{k4:.6f}")

# стенды: хорошие кандидаты, как у автора; кандидат 0 подменяется
# Правка автора 16.12.2026 (ERRORS № 450): множитель (i + 2) заменён на (2 * i + 3), как в kid/test_ladder_hidden_check.py. При i = 8 прежний
# стенд терял член a mod 7, и кандидат 8 был перемаркировкой задачи 8 «(a−b) mod 10» — новое правило проверки (предсказуемость) его не пускает.
GOOD = '''
CANDIDATES = [(f"k{i}", (lambda i: lambda a, b: (3 * (a // 10 ** (i % 4)) + 7 * (b // 10 ** ((i + 1) % 3)) + i * i + (a % 7) * (2 * i + 3)) % 10)(i)) for i in range(9)]
def choose(novelty, chance): return [0, 1, 2]
'''
VAR = {
    # почти-дубль задачи 4 с κ между 0,9 и 0,95: отличается при a mod 15 = 0 (≈ 6,7 %) — не годен (порог 0,9), а при пороге 0,95 прошёл бы
    "k_092": (GOOD + "import ladder as _L\nCANDIDATES[0] = ('n', lambda a, b: _L.TASK[4](a, b) if a % 15 else (_L.TASK[4](a, b) + 1) % 10)\n", False),
    # κ между 0,8 и 0,9: отличается при a mod 8 = 0 (12,5 %) — годен (порог 0,9), а при пороге 0,8 — нет
    "k_085": (GOOD + "import ladder as _L\nCANDIDATES[0] = ('m', lambda a, b: _L.TASK[4](a, b) if a % 8 else (_L.TASK[4](a, b) + 1) % 10)\n", True),
    # две пары почти-дублей между кандидатами (0~1, 2~3): счёт пар — 2
    "two_pairs": (GOOD + "_f0, _f2 = CANDIDATES[0][1], CANDIDATES[2][1]\nCANDIDATES[1] = ('p', lambda a, b: _f0(a, b) if b % 40 else (_f0(a, b) + 3) % 10)\n"
                  "CANDIDATES[3] = ('q', lambda a, b: _f2(a, b) if b % 40 else (_f2(a, b) + 3) % 10)\n", False),
    # цепочка 0~1~2: 1 отличается от 0 при b mod 16 = 0, 2 от 1 — при a mod 16 = 1 (по ≈ 6 %); 0 и 2 различаются в ≈ 12 % (κ < 0,9) — пар 2
    "chain": (GOOD + "_f0 = CANDIDATES[0][1]\nCANDIDATES[1] = ('p', lambda a, b: _f0(a, b) if b % 16 else (_f0(a, b) + 3) % 10)\n"
              "_f1 = CANDIDATES[1][1]\nCANDIDATES[2] = ('q', lambda a, b: _f1(a, b) if a % 16 != 1 else (_f1(a, b) + 5) % 10)\n", False),
}
LONG = {  # годен без --len10 (ломка только на длинных), не годен с --len10
    "only10": "_g = CANDIDATES[3][1]\nCANDIDATES[3] = ('l', lambda a, b: _g(a, b) if a < 10 ** 9 else int(str(a)[12]))\n",   # ломка только на 10 цифрах
    "ten": "_g = CANDIDATES[3][1]\nCANDIDATES[3] = ('t', lambda a, b: _g(a, b) if a < 10 ** 8 else 10)\n",                      # ответ 10 на длинных
    "float": "_g = CANDIDATES[3][1]\nCANDIDATES[3] = ('f', lambda a, b: _g(a, b) if a < 10 ** 8 else float(_g(a, b)))\n",        # float на длинных
    "nondet": "_g = CANDIDATES[3][1]\n_c = [0]\ndef _nd(a, b):\n    if a < 10 ** 8: return _g(a, b)\n    _c[0] += 1; return (_g(a, b) + _c[0]) % 10\nCANDIDATES[3] = ('d', _nd)\n",
    "longb": "_g = CANDIDATES[3][1]\nCANDIDATES[3] = ('b', lambda a, b: _g(a, b) if a < 10 ** 8 else int(str(a)[12]))\n",    # длинные a (у мутанта «a до 7 цифр» не встречаются)
}
tmp = tempfile.mkdtemp(prefix="hid5_")
def mk(nm, src):
    p = os.path.join(tmp, f"{nm}.py"); open(p, "w", encoding="utf-8").write(textwrap.dedent(src)); return p
bad = []; info = {}
for nm, (src, want) in VAR.items():
    res, g = H.check(mk(nm, src)); info[nm] = (res.get("наибольшая доля совпадений сверх угадывания с задачами кодов 0–50"), res.get("наибольшая доля совпадений сверх угадывания между кандидатами"))
    if g != want: bad.append(f"{nm}: годен {g}, ждали {want}")
    if nm == "two_pairs" and res.get("почти-дублей между кандидатами (κ ≥ 0.9)") != 2: bad.append(f"two_pairs: пар {res.get('почти-дублей между кандидатами (κ ≥ 0.9)')}")
    if nm == "chain" and res.get("почти-дублей между кандидатами (κ ≥ 0.9)") != 2: bad.append(f"chain: пар {res.get('почти-дублей между кандидатами (κ ≥ 0.9)')}")
check("2. порог κ 0,9 у границы: κ ≈ 0,92 — не годен, κ ≈ 0,86 — годен; счёт пар почти-дублей между кандидатами (две пары — 2, цепочка — 2)", not bad, f"{bad}; κ {info}")
bad = []
for nm, add in LONG.items():
    p = mk(nm, GOOD + add); _, g0 = H.check(p); _, g1 = H.check(p, len10=True)
    if not (g0 and not g1): bad.append(f"{nm}: {g0}, {g1}")
check("3. длинные входы: ломка только на 10 цифрах, ответ 10, float, недетерминированность, длинные a — годен без --len10, не годен с --len10", not bad, f"{bad}")
# 4. командная строка: --len10 доходит до условия годности
p = mk("cli_only10", GOOD + LONG["only10"]); env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
c0 = subprocess.run([sys.executable, os.path.join(KID, "ladder_hidden_check.py"), p], capture_output=True, text=True, env=env)
c1 = subprocess.run([sys.executable, os.path.join(KID, "ladder_hidden_check.py"), p, "--len10"], capture_output=True, text=True, env=env)
check("4. CLI: без --len10 — «файл годен», код 0; с --len10 — «ФАЙЛ НЕ ГОДЕН», код 1", c0.returncode == 0 and "ИТОГ: файл годен" in c0.stdout and c1.returncode == 1
      and "ФАЙЛ НЕ ГОДЕН" in c1.stdout, f"{c0.returncode}, {c1.returncode}")
print("ИТОГ:", "всё прошло" if OK else "ЕСТЬ ПРОВАЛЫ"); sys.exit(0 if OK else 1)
