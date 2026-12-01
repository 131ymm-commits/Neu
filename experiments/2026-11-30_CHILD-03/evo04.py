"""CHILD-03 (О6c): новые задачи семейства T3 («частное и остаток»). Добавляются в E.TASKS так же, как evo03.py добавляет T4–T6.
Записаны в RULES_BEFORE_DATA.md §3 до пилота. В языке мира каждая выражается деревом глубины 4 (controls03.py)."""
import evo03 as E3            # T4–T6
from evo03 import E

E.TASKS.update({
    'T7': lambda x: (x // 4) * 3 + (x % 6),
    'T8': lambda x: (x // 5) * 2 - (x % 3),
    'T9': lambda x: (x % 4) * 3 + (x // 7),
})
