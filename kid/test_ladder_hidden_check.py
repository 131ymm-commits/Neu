"""Проверка валидатора файла области 4 (kid/ladder_hidden_check.py) на заглушках известного исхода (р4 № 8 проверяющего, 16.12.2026).
python3 kid/test_ladder_hidden_check.py — код выхода 1 при провале. Файл области проверяющего здесь не открывается и не запускается."""
import os, sys, tempfile, textwrap
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ladder_hidden_check as H

OK = True
def check(name, cond, extra=""):
    global OK; OK &= bool(cond); print(("OK  " if cond else "ПРОВАЛ ") + name + (f"  [{extra}]" if extra else ""))

GOOD = '''
CANDIDATES = [(f"k{i}", (lambda i: lambda a, b: (3 * (a // 10 ** (i % 4)) + 7 * (b // 10 ** ((i + 1) % 3)) + i * i + (a % 7) * (i + 2)) % 10)(i)) for i in range(9)]
def choose(novelty, chance): return [0, 1, 2]
'''
VARIANTS = {
    "good": (GOOD, True, True),
    # точный дубль задачи кода 4 (её функция из ladder.TASK)
    "dup_task": (GOOD + "import ladder as _L\nCANDIDATES[0] = ('d', lambda a, b: _L.TASK[4](a, b))\n", False, False),
    # почти-дубль задачи 4: отличается при a mod 50 = 0 (≈ 98 % совпадений)
    "near_task": (GOOD + "import ladder as _L\nCANDIDATES[0] = ('n', lambda a, b: _L.TASK[4](a, b) if a % 50 else (_L.TASK[4](a, b) + 1) % 10)\n", False, False),
    # почти-дубль между кандидатами: второй отличается от первого при b mod 40 = 0
    "near_pair": (GOOD + "_f = CANDIDATES[0][1]\nCANDIDATES[1] = ('p', lambda a, b: _f(a, b) if b % 40 else (_f(a, b) + 3) % 10)\n", False, False),
    "const": (GOOD + "CANDIDATES[2] = ('c', lambda a, b: 4)\n", False, False),
    # ломается на 10 цифрах (индекс 9-й цифры): без --len10 файл годен, с --len10 — нет
    "len10": (GOOD + "_g = CANDIDATES[3][1]\nCANDIDATES[3] = ('l', lambda a, b: _g(a, b) if a < 10 ** 8 else int(str(a)[12]))\n", True, False),
}
tmp = tempfile.mkdtemp(prefix="hidchk_"); got = {}
for nm, (src, want, want10) in VARIANTS.items():
    p = os.path.join(tmp, f"{nm}.py"); open(p, "w", encoding="utf-8").write(textwrap.dedent(src))
    sys.path.insert(0, os.path.dirname(os.path.abspath(H.__file__)))
    r0, g0 = H.check(p); r1, g1 = H.check(p, len10=True); got[nm] = (g0, g1)
    check(f"{nm}: годен {want} (без --len10), {want10} (с --len10)", g0 == want and g1 == want10, f"{g0}, {g1}; κ задачи {r0.get('наибольшая доля совпадений сверх угадывания с задачами кодов 0–50')}, "
          f"κ пары {r0.get('наибольшая доля совпадений сверх угадывания между кандидатами')}")
kz = H.kappa_agree([1, 2, 3, 4] * 50, [1, 2, 3, 4] * 50), H.kappa_agree([0] * 100, [0] * 100), H.kappa_agree([1, 2] * 50, [2, 1] * 50)
check("κ совпадений: одинаковые — 1; две константы — 1; всегда разные при двух равновероятных ответах — −1", kz == (1., 1., -1.), str(kz))
print("ИТОГ:", "всё прошло" if OK else "ЕСТЬ ПРОВАЛЫ"); sys.exit(0 if OK else 1)
