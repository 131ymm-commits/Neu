"""Заглушки FMM-01: точная проверка схем (два способа), алгебра переходов flip graph, известные ответы.
python3 fmm/test_fmm.py; код выхода 1 — провал."""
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
print("ИТОГ:", "всё прошло" if ok else "ЕСТЬ ПРОВАЛЫ"); sys.exit(0 if ok else 1)
