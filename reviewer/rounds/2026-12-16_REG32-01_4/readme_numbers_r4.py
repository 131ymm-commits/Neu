"""REG32-01 р4, проверяющий: сверка чисел README §5 (f9b1f8b7) с выводом раннера gha_out/reg32_tnull3/table_null_mc_r3.txt (код ea093902).
Разбирает таблицы разделов 1–4 README и строки вывода, сравнивает число в число (десятичная запятая → точка).
python3 readme_numbers_r4.py → печать расхождений"""
import os, re
HERE = os.path.dirname(os.path.abspath(__file__)); SRC = os.path.join(HERE, "_tmp", "src")
R = open(os.path.join(SRC, "experiments/2026-12-16_REG32-01/README.md")).read().splitlines()
O = open(os.path.join(SRC, "gha_out/reg32_tnull3/table_null_mc_r3.txt")).read().splitlines()
num = lambda s: [float(x.replace(",", ".")) for x in re.findall(r"-?\d+(?:[.,]\d+)?", s)]
bad = []; n_ok = 0
# раздел 1: q | сильный | кандидат
o1 = {num(l)[0]: num(l)[1:] for l in O[1:7]}
r1 = [l for l in R if re.match(r"^\| 0,\d+ \| 0,\d{4} \| 0,\d{4} \|$", l)]
for l in r1:
    v = num(l)
    if o1.get(v[0]) != v[1:]: bad.append(("раздел 1", l, o1.get(v[0])))
    else: n_ok += 1
# раздел 2: опора → добавка | сильный | кандидат
o2 = {tuple(num(l)[:2]): num(l)[2:] for l in O[13:21]}
r2 = [l for l in R if re.match(r"^\| 0(,\d)? → 0,\d \| 0,\d{3} \| 0,\d{3} \|$", l)]
for l in r2:
    v = num(l)
    if o2.get(tuple(v[:2])) != v[2:]: bad.append(("раздел 2", l, o2.get(tuple(v[:2]))))
    else: n_ok += 1
# раздел 3: модель | ρ | q | строка 1 | кандидат | сильный | бины (доля) ×4 | ускоряют | строка 11
def row3(l):
    l = l.replace("—", "nan").replace("автора", "0").replace("связанная", "1")
    return [x for x in num(l)]
o3 = [row3(l) for l in O[23:43]]
r3 = [row3(l) for l in R if re.match(r"^\| (автора|связанная) \| 0,[05] \| 0,\d \|", l)]
if len(r3) != len(o3): bad.append(("раздел 3: число строк", len(r3), len(o3)))
for a, b in zip(r3, o3):
    if a != b: bad.append(("раздел 3", a, b))
    else: n_ok += 1
# раздел 4: ρ | q0 → q1 | строка 1 | A | кандидат | сильный
o4 = [num(l) for l in O[45:57]]
r4 = [num(l) for l in R if re.match(r"^\| 0,[05] \| 0(,\d)? → 0,\d \|", l)]
if len(r4) != len(o4): bad.append(("раздел 4: число строк", len(r4), len(o4)))
for a, b in zip(r4, o4):
    if a != b: bad.append(("раздел 4", a, b))
    else: n_ok += 1
# раздел 5: d | до → после
o5 = {num(l)[0]: num(l)[1:] for l in O[59:64]}
for l in R:
    m = re.match(r"^- d (\d,\d|\d): (0,\d{3}) → (0,\d{3});?\.?$", l)
    if m:
        d = float(m.group(1).replace(",", ".")); v = [float(m.group(2).replace(",", ".")), float(m.group(3).replace(",", "."))]
        if o5.get(d) != v: bad.append(("раздел 5", l, o5.get(d)))
        else: n_ok += 1
print(f"строк сверено: {n_ok}; расхождений: {len(bad)}")
for b in bad: print("  ", b)
