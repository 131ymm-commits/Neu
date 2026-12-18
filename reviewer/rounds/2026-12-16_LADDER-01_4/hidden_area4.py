"""LADDER-01, отложенная область 4 (PREREG §9). Пишет Независимый проверяющий, раунд 4 (16.12.2026).
Автор кода опыта этот файл не открывает: область для него — чёрный ящик (имена и формулы не пересказываются нигде).
CANDIDATES — 12 пар (имя, f), f(a, b) ∈ {0, …, 9} для целых a, b ≥ 0 (проверено до 10¹⁰: набор «вне диапазона» — 10 цифр);
детерминированно, только math и numpy. choose(novelty, chance) → 2–6 различных индексов (коды 51… по порядку)."""
import math
import numpy as np


def _s(a): return str(int(a))
def _d(x, t): return int(x) // 10 ** t % 10
def _nd(a, b): return max(len(_s(a)), len(_s(b)))


def _ascents(a, b):
    s = _s(a); return min(9, sum(s[i] < s[i + 1] for i in range(len(s) - 1)))


def _b_at_max_a(a, b):
    s = _s(a); i = s.index(max(s)); return _d(b, len(s) - 1 - i)


def _dsum_cmp(a, b):
    x, y = sum(map(int, _s(a))), sum(map(int, _s(b))); return 0 if x < y else (1 if x == y else 2)


def _above_first(a, b):
    s = _s(a); return min(9, sum(ch > s[0] for ch in s[1:]))


def _max_pos_diff(a, b):
    return max(max(0, _d(a, t) - _d(b, t)) for t in range(_nd(a, b)))


def _extrema(a, b):
    s = _s(a); return min(9, sum((s[i] > s[i - 1] and s[i] > s[i + 1]) or (s[i] < s[i - 1] and s[i] < s[i + 1]) for i in range(1, len(s) - 1)))


def _spread(a, b):
    s = _s(a); return int(max(s)) - int(min(s))


def _sign_changes(a, b):
    sg = [int(np.sign(_d(a, t) - _d(b, t))) for t in range(_nd(a, b) - 1, -1, -1)]; sg = [v for v in sg if v]
    return min(9, sum(sg[i] != sg[i + 1] for i in range(len(sg) - 1)))


def _abs_diff_sum(a, b):
    return sum(abs(_d(a, t) - _d(b, t)) for t in range(_nd(a, b))) % 10


def _second_distinct(a, b):
    u = sorted(set(_s(a)), reverse=True); return int(u[1]) if len(u) > 1 else 0


def _longest_rise(a, b):
    s = _s(a); best = cur = 1
    for i in range(1, len(s)):
        cur = cur + 1 if s[i] > s[i - 1] else 1; best = max(best, cur)
    return min(9, best)


def _masked_sum(a, b):
    return sum(_d(a, t) for t in range(len(_s(a))) if _d(b, t) > 4) % 10


CANDIDATES = [
    ("подъёмы", _ascents), ("указатель", _b_at_max_a), ("сравнение сумм", _dsum_cmp), ("выше первой", _above_first),
    ("наибольший перевес", _max_pos_diff), ("экстремумы", _extrema), ("размах", _spread), ("смены знака", _sign_changes),
    ("сумма расстояний", _abs_diff_sum), ("вторая различная", _second_distinct), ("самый длинный подъём", _longest_rise),
    ("сумма под маской", _masked_sum),
]

NOV_MAX = .1     # задача новая для base: точность в начале области 4 не выше угадывания + 0,1 (порог замены областей плана, §2)
CHANCE_MAX = .55  # есть куда учиться: самый частый ответ набора — не больше 55 %
K_MAX = 6


def choose(novelty, chance):
    """Индексы задач области 4. Правило задано до пилота отложенной проверки и не зависит от способов:
    годные — novelty < NOV_MAX и chance ≤ CHANCE_MAX; берутся первые K_MAX годных в порядке CANDIDATES.
    Годных меньше двух — добор из остальных по возрастанию novelty (NaN — в конце), при равенстве — по индексу."""
    n = len(CANDIDATES); nov = [float(novelty[i]) for i in range(n)]; chn = [float(chance[i]) for i in range(n)]
    ok = [i for i in range(n) if not math.isnan(nov[i]) and not math.isnan(chn[i]) and nov[i] < NOV_MAX and chn[i] <= CHANCE_MAX]
    pick = ok[:K_MAX]
    if len(pick) < 2:
        rest = sorted((i for i in range(n) if i not in pick), key=lambda i: (math.isnan(nov[i]), nov[i] if not math.isnan(nov[i]) else 0., i))
        pick += rest[: 2 - len(pick)]
    return [int(i) for i in pick]
