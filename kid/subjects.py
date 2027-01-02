"""Предметы школы Ноя (слова автора 16.12.2026: «а давай будем уже учить Ноя. Мне кажется мы поняли как нужно это делать.
Подготовительный период окончен.»). Задачи — коды 29–50 мира LADDER (kid/ladder.py, EXTRA): правда от кода, тот же вид входа
(два числа по цифрам и код задачи), ответ 0–9. Формулы переписаны из kid/ladder.py дословно, кроме кода 44; совпадение по коду
проверяет kid/test_noah.py (имена и ответы на длинах 1–10). kid/ladder.py не меняется: он и kid/kid2.py — в замке теста LADDER-01.
Код 44 (16.12.2026, ERRORS № 448; нашёл арбитр 4): в kid/ladder.py это «(A+B)[1][1] mod 10» — та же функция, что задача 3 «(a+b) mod 10»
(mtx(x)[1][1] = x mod 10), её kid6 уже знает. В школе — «след (A+B) mod 10». Страж от дублей — kid/test_noah.py, 1д.
Порядок предметов — как области мира LADDER: область 3, затем замены 1′, 2′, 3′."""
import numpy as np


def _dig(x, t): return x // 10 ** t % 10
def _nd(a, b): return max(len(str(a)), len(str(b)))
def _digs(a): return [int(ch) for ch in str(a)][::-1]  # от младшей
def mtx(x): return [[x // 1000 % 10, x // 100 % 10], [x // 10 % 10, x % 10]]  # как kid2.mtx
def mmcell(a, b, i, j): A, Bm = mtx(a), mtx(b); return (A[i][0] * Bm[0][j] + A[i][1] * Bm[1][j]) % 10  # как kid2.mmcell


SUBJECTS = [
    ("место и счёт", [  # коды 29–34 (область 3 мира LADDER): новый вид ответа — место и счёт
        ("место наибольшей цифры a", lambda a, b: min(9, int(np.argmax(_digs(a))))),
        ("сколько разрядов, где цифра a больше цифры b", lambda a, b: min(9, sum(_dig(a, t) > _dig(b, t) for t in range(_nd(a, b))))),
        ("число различных цифр a", lambda a, b: min(9, len(set(str(a))))),
        ("цифра a в разряде (b mod 7)", lambda a, b: _dig(a, b % 7)),
        ("самая частая цифра a", lambda a, b: max(range(10), key=lambda d: (str(a).count(str(d)), -d))),
        ("место наименьшей цифры a", lambda a, b: min(9, int(np.argmin(_digs(a)))))]),
    ("новые операции", [  # коды 35–40 (замена 1′)
        ("(a+b) mod 7", lambda a, b: (a + b) % 7), ("(a·b) mod 9", lambda a, b: a * b % 9), ("|a−b| mod 10", lambda a, b: abs(a - b) % 10),
        ("(a+2b) mod 10", lambda a, b: (a + 2 * b) % 10), ("a mod 6", lambda a, b: a % 6), ("(a+b) mod 4", lambda a, b: (a + b) % 4)]),
    ("сложение матриц и след", [  # коды 41–45 (замена 2′)
        *[(f"(A+B)[{i}][{j}] mod 10", lambda a, b, i=i, j=j: (mtx(a)[i][j] + mtx(b)[i][j]) % 10) for i, j in ((0, 0), (0, 1), (1, 0))],
        ("след (A+B) mod 10", lambda a, b: (mtx(a)[0][0] + mtx(b)[0][0] + mtx(a)[1][1] + mtx(b)[1][1]) % 10),  # код 44: не (A+B)[1][1] = задача 3
        ("след A·B mod 10", lambda a, b: (mmcell(a, b, 0, 0) + mmcell(a, b, 1, 1)) % 10)]),
    ("счёт по цифрам", [  # коды 46–50 (замена 3′)
        ("число цифр a", lambda a, b: min(9, len(str(a)))), ("число нулей a", lambda a, b: min(9, str(a).count("0"))),
        ("число чётных цифр a", lambda a, b: min(9, sum(int(ch) % 2 == 0 for ch in str(a)))),
        ("число совпадений цифр a и b по разрядам", lambda a, b: min(9, sum(_dig(a, t) == _dig(b, t) for t in range(_nd(a, b))))),
        ("число цифр a больше 4", lambda a, b: min(9, sum(int(ch) > 4 for ch in str(a))))]),
]
assert [len(t) for _, t in SUBJECTS] == [6, 6, 5, 5]


def tasks(n):
    """Задачи первых n предметов — в порядке кодов 29, 30, … (n = 0 — ни одной)."""
    return [t for _, ts in SUBJECTS[:n] for t in ts]


def first_code(k):
    """Код первой задачи предмета k (с 1): 29, 35, 41, 46."""
    return 29 + sum(len(ts) for _, ts in SUBJECTS[:k - 1])
