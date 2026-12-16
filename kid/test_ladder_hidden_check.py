"""Проверка валидатора файла области 4 (kid/ladder_hidden_check.py) на заглушках известного исхода (р4 № 8 проверяющего, 16.12.2026).
python3 kid/test_ladder_hidden_check.py — код выхода 1 при провале. Файл области проверяющего здесь не открывается и не запускается."""
import os, sys, tempfile, textwrap
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ladder_hidden_check as H

OK = True
def check(name, cond, extra=""):
    global OK; OK &= bool(cond); print(("OK  " if cond else "ПРОВАЛ ") + name + (f"  [{extra}]" if extra else ""))

# GOOD до 16.12.2026 стоял с множителем (i + 2): при i = 8 член a mod 7 пропадал, и кандидат 8 = (3·(a − b) + 4) mod 10 — перемаркировка
# задачи 8 «(a−b) mod 10». Старое правило (κ) его пропускало, новое (предсказуемость) поймало: изъян тот же, что нашёл арбитр 4 (ERRORS № 450).
GOOD = '''
CANDIDATES = [(f"k{i}", (lambda i: lambda a, b: (3 * (a // 10 ** (i % 4)) + 7 * (b // 10 ** ((i + 1) % 3)) + i * i + (a % 7) * (2 * i + 3)) % 10)(i)) for i in range(9)]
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
    # перемаркировка (арбитр 4, находка A, 16.12.2026): κ её не видит, видит предсказуемость
    # перестановка меток задачи 3 «(a+b) mod 10»
    "perm_task": (GOOD + "import ladder as _L\nCANDIDATES[0] = ('q', lambda a, b: (_L.TASK[3](a, b) + 7) % 10)\n", False, False),
    # почти перестановка задачи 3: отличается при a mod 50 = 0 (предсказуемость ≈ 0,98 — между 0,95 и 1)
    "near_perm_task": (GOOD + "import ladder as _L\nCANDIDATES[0] = ('w', lambda a, b: (_L.TASK[3](a, b) + 7) % 10 if a % 50 else (_L.TASK[3](a, b) + 8) % 10)\n", False, False),
    # перестановка меток последней известной задачи (код 50) — граница списка задач
    "perm_task50": (GOOD + "import ladder as _L\nCANDIDATES[0] = ('e', lambda a, b: (_L.TASK[50](a, b) + 1) % 10)\n", False, False),
    # огрубление задачи 3: три ответа (0–3, 4–7, 8–9)
    "coarse_task": (GOOD + "import ladder as _L\nCANDIDATES[0] = ('g', lambda a, b: _L.TASK[3](a, b) // 4)\n", False, False),
    # уточнение задачи 0 «чётность a»: чётность — функция кандидата, кандидат — не функция чётности; годен
    "refine_task": (GOOD + "CANDIDATES[0] = ('u', lambda a, b: (a % 10 + 2 * ((b // 10) % 5)) % 10)\n", True, True),
    # перестановка меток другого кандидата
    "perm_pair": (GOOD + "_f = CANDIDATES[0][1]\nCANDIDATES[1] = ('s', lambda a, b: (_f(a, b) + 3) % 10)\n", False, False),
    # огрубление другого кандидата
    "coarse_pair": (GOOD + "_f = CANDIDATES[0][1]\nCANDIDATES[1] = ('h', lambda a, b: _f(a, b) // 5)\n", False, False),
    # почти постоянный: 3 при a mod 100 = 7, иначе 0 (частый ответ ≈ 0,99)
    "near_const": (GOOD + "CANDIDATES[2] = ('z', lambda a, b: 3 if a % 100 == 7 else 0)\n", False, False),
}
# правило и число пойманных кандидатов: перестановка пары — оба (каждый — функция другого), огрубление — только грубый
WHY = {"perm_task": ("почти функция задачи", 1), "near_perm_task": ("почти функция задачи", 1), "perm_task50": ("почти функция задачи", 1), "coarse_task": ("почти функция задачи", 1), "perm_pair": ("почти функция другого", 2),
       "coarse_pair": ("почти функция другого", 1), "near_const": ("почти постоянных", 1)}
tmp = tempfile.mkdtemp(prefix="hidchk_"); got = {}
for nm, (src, want, want10) in VARIANTS.items():
    p = os.path.join(tmp, f"{nm}.py"); open(p, "w", encoding="utf-8").write(textwrap.dedent(src))
    sys.path.insert(0, os.path.dirname(os.path.abspath(H.__file__)))
    r0, g0 = H.check(p); r1, g1 = H.check(p, len10=True); got[nm] = (g0, g1)
    check(f"{nm}: годен {want} (без --len10), {want10} (с --len10)", g0 == want and g1 == want10, f"{g0}, {g1}; κ задачи {r0.get('наибольшая доля совпадений сверх угадывания с задачами кодов 0–50')}, "
          f"κ пары {r0.get('наибольшая доля совпадений сверх угадывания между кандидатами')}")
    if nm in WHY:  # провал — по новому правилу, а не по старому: κ этих случаев не видит
        hit = [v for k, v in r0.items() if WHY[nm][0] in k]; kap = r0[f"почти-дублей задач кодов 0–50 (κ ≥ {H.NEAR})"] + r0[f"почти-дублей между кандидатами (κ ≥ {H.NEAR})"]
        check(f"{nm}: поймано правилом «{WHY[nm][0]}» ({WHY[nm][1]}), κ-правило молчит", hit == [WHY[nm][1]] and kap == 0, f"{hit}, κ {kap}")
pq = H.predictability([0, 1, 2, 3] * 50, [3, 2, 1, 0] * 50), H.predictability([0, 1, 2, 3] * 50, [0, 0, 1, 1] * 50), H.predictability([0, 0, 1, 1] * 50, [0, 1, 2, 3] * 50)
check("предсказуемость: перестановка — (1, ¼); огрубление — (1, ½); уточнение — (½, ¼)", pq == ((1., .25), (1., .5), (.5, .25)), str(pq))
check("перемаркировка: перестановка и огрубление — да; уточнение и угадывание — нет",
      H.relabel([0, 1, 2, 3] * 50, [3, 2, 1, 0] * 50) and H.relabel([0, 1, 2, 3] * 50, [0, 0, 1, 1] * 50) and not H.relabel([0, 0, 1, 1] * 50, [0, 1, 2, 3] * 50)
      and not H.relabel([0, 1] * 100, [0] * 199 + [1]))
# граница «выше угадывания»: y почти всегда 0 (0,93), x угадывает y на 0,97 — это 0,04 сверх угадывания: не перемаркировка
xb = [1] * 40 + [0] * 960; yb = [1] * 40 + [0] * 930 + [1] * 30
check("перемаркировка: 0,97 при угадывании 0,93 — нет (меньше угадывания + 0,05)", H.predictability(xb, yb) == (.97, .93) and not H.relabel(xb, yb), str(H.predictability(xb, yb)))
kz = H.kappa_agree([1, 2, 3, 4] * 50, [1, 2, 3, 4] * 50), H.kappa_agree([0] * 100, [0] * 100), H.kappa_agree([1, 2] * 50, [2, 1] * 50)
check("κ совпадений: одинаковые — 1; две константы — 1; всегда разные при двух равновероятных ответах — −1", kz == (1., 1., -1.), str(kz))
print("ИТОГ:", "всё прошло" if OK else "ЕСТЬ ПРОВАЛЫ"); sys.exit(0 if OK else 1)
