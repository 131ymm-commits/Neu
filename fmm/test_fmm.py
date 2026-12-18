"""Заглушки FMM-01: точная проверка схем (два способа), алгебра переходов flip graph, известные ответы, чтение схем KM.
Перебор на C и verify.py проверяет fmm/test_fmm_c.py (написал проверяющий, раунд 1).
python3 fmm/test_fmm.py; FMM_KM_DIR=папка_solutions — ещё и все схемы KM; код выхода 1 — провал."""
import os, random, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import scheme as S, flip as F

ok = True
def check(name, cond, extra=""):
    global ok; ok &= bool(cond); print(("OK  " if cond else "ПРОВАЛ ") + name + (f"  [{extra}]" if extra else ""))

U, V, W = S.strassen()
check("1. Штрассен верен над Z (тензор)", S.check_int(U, V, W, 2, 2, 2))
z = S.to_z2(U, V, W); check("1б. Штрассен над Z2 — оба способа", S.check_z2(z, 2, 2, 2) and S.check_z2_random(z, 2, 2, 2))
for f in [(2, 2, 2), (2, 3, 4), (3, 3, 3), (4, 4, 4)]:
    s = S.standard(*f); check(f"2. стандарт {f}: ранг {len(s)} = n·m·p, оба способа", len(s) == f[0] * f[1] * f[2] and S.check_z2(s, *f) and S.check_z2_random(s, *f))
# положительные контроли правды: заглушки с ошибкой каждого вида дают «неверно», точная копия — «верно»
bad = {"выброшено слагаемое": z[1:], "лишний бит в a": [(z[0][0] ^ 2,) + z[0][1:]] + z[1:], "лишний бит в c": [z[0][:2] + (z[0][2] ^ 1,)] + z[1:],
       "повтор слагаемого": z + [z[0]], "перестановка c двух слагаемых": [(z[0][0], z[0][1], z[1][2]), (z[1][0], z[1][1], z[0][2])] + z[2:]}
for name, t in bad.items():
    check(f"3. правда ловит: {name}", not S.check_z2(t, 2, 2, 2) and not S.check_z2_random(t, 2, 2, 2))
check("3б. точная копия — верна", S.check_z2(list(z), 2, 2, 2))
U2 = U.copy(); U2[3, 3] = 2; check("3в. над Z ловит коэффициент 2 вместо 1", not S.check_int(U2, V, W, 2, 2, 2))
# алгебра переходов: тензор после каждого шага не меняется
rng = random.Random(1); T = S.standard(3, 3, 3); good = True; steps = 0
for _ in range(3000):
    i = rng.randrange(len(T)); s = rng.randrange(3); js = [j for j in range(len(T)) if j != i and T[j][s] == T[i][s]]
    if not js: continue
    F.flip(T, i, rng.choice(js), s); F._reduce(T); steps += 1
    if steps % 100 == 0: good &= S.check_z2(T, 3, 3, 3)
check("4. 3×3: тензор сохраняется на всём блуждании (каждые 100 шагов)", good and S.check_z2(T, 3, 3, 3), f"шагов {steps}, ранг {len(T)}")
best, _ = F.walk(S.standard(2, 2, 2), 20000, random.Random(2), limit=7)
check("5. 2×2: блуждание находит ранг 7 (Штрассен над Z2), схема верна", len(best) == 7 and S.check_z2(best, 2, 2, 2) and S.check_z2_random(best, 2, 2, 2), f"ранг {len(best)}")
# чтение схем Kauers–Moosbauer (fmm/km_import.py): синтаксис их файлов .exp на схемах, записанных здесь вручную
import km_import as K
KM_STRASSEN = """(a11+a22)*(b11+b22)*(c11+c22)
-((a21+a22)*b11*(c12-c22))
a11*(b12-b22+2*b11)*(c21+c22)
(a22)*(-b11+b21)*(c11+c12)
-(a11+a12)*(b22)*(c11-c21)
(-a11+a21)*(b11+b12)*c22
(a12-a22)*(b21+b22)*c11
(2*a11)*(b11)*(c11)"""  # общий знак, внешние скобки, голый множитель, коэффициент 2, слагаемое, равное нулю над Z2
kt = K.parse_text(KM_STRASSEN, 2, 2, 2); nz = [t for t in kt if t[0] and t[1] and t[2]]
check("6. km_import: Штрассен в записи KM — 7 ненулевых слагаемых, те же, что у scheme.strassen, оба способа",
      len(kt) == 8 and sorted(nz) == sorted(z) and S.check_z2(nz, 2, 2, 2) and S.check_z2_random(nz, 2, 2, 2))
std_txt = "\n".join(f"a{i+1}{j+1}*b{j+1}{k+1}*c{k+1}{i+1}" for i in range(2) for j in range(3) for k in range(4))
wrong_txt = "\n".join(f"a{i+1}{j+1}*b{j+1}{k+1}*c{i+1}{k+1}" for i in range(2) for j in range(3) for k in range(4) if k < 2)
st = K.parse_text(std_txt, 2, 3, 4)
try:
    K.parse_text("\n".join(f"a{i+1}{j+1}*b{j+1}{k+1}*c{i+1}{k+1}" for i in range(2) for j in range(3) for k in range(4)), 2, 3, 4); wrong_raises = False
except ValueError:
    wrong_raises = True
wt = K.parse_text(wrong_txt, 2, 3, 2)  # c без транспонирования в формате, где индексы в пределах: схема неверна
check("6б. km_import: c транспонирован (c_ki — при C_ik): стандарт 2×3×4 совпадает; без транспонирования — вне формата или неверна",
      sorted(st) == sorted(S.standard(2, 3, 4)) and wrong_raises and not S.check_z2(wt, 2, 3, 2))
bad6 = {"выброшено слагаемое": "\n".join(KM_STRASSEN.split("\n")[1:]), "индекс a22 → a21": KM_STRASSEN.replace("(a22)*(-b11", "(a21)*(-b11"),
        "c22 → c21 в последнем ненулевом": KM_STRASSEN.replace("(b21+b22)*c11", "(b21+b22)*c12")}
res6 = {k: not S.check_z2([t for t in K.parse_text(v, 2, 2, 2) if all(t)], 2, 2, 2) for k, v in bad6.items()}
it = K.init_text(nz).split("\n")
check("6в. km_import: порча записи — схема неверна; init_text — «R» и R строк «a b c»", all(res6.values()) and int(it[0]) == 7
      and all(len(x.split()) == 3 for x in it[1:8]) and it[8:] == [""], ", ".join(k for k, v in res6.items() if not v))
for bad_line in ("a11*b11", "(a11)*(c11)*(b11)", "a31*b11*c11"):
    try:
        K.parse_text(bad_line, 2, 2, 2); raised = False
    except ValueError:
        raised = True
    check(f"6г. km_import: строка {bad_line!r} — ошибка разбора, а не тихая схема", raised)
KM_DIR = os.environ.get("FMM_KM_DIR")  # на раннере: клон github.com/jakobmoosbauer/flips (папка solutions)
if KM_DIR:
    files = sorted(f for f in os.listdir(KM_DIR) if f.endswith(".exp"))
    res7 = {}
    for f in files:
        (n_, m_, p_), named, mod = K.format_from_name(f); t = [x for x in K.load_exp(os.path.join(KM_DIR, f), n_, m_, p_) if all(x)]
        res7[f] = (len(t), named, S.check_z2(t, n_, m_, p_) and S.check_z2_random(t, n_, m_, p_))
    check(f"7. схемы KM из {KM_DIR}: все {len(files)} верны над Z2 (оба способа)", files and all(v[2] for v in res7.values()),
          "; ".join(f"{k}: ранг {v[0]} (в имени {v[1]})" for k, v in res7.items() if not v[2] or v[0] != v[1]))
print("ИТОГ:", "всё прошло" if ok else "ЕСТЬ ПРОВАЛЫ"); sys.exit(0 if ok else 1)
