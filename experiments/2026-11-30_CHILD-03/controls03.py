"""CHILD-03: положительные контроли правды и выразимость задач (ворота «мутанты до прогона», перенесены из ветки zealous-carson).
- Точное дерево каждой задачи даёт правду 1,0 на всех входах −100…100 и на скрытых входах сида; глубина — не больше предела мира.
- Дерево с одной механической правкой (другая константа или операция) даёт правду меньше 1: «оценщик» из 16 тестов и правда его ловят.
Считает мало (деревья на 201 входе) — проверка на заглушках, без прогонов мира.  python3 controls03.py → controls03.json"""
import json, os, sys
import numpy as np
import evo04
from evo03 import E

H = os.path.dirname(os.path.abspath(__file__))
EXACT = {
    'T1': ('+', ('-', ('*', 'x', 'x'), ('*', 3, 'x')), 7),
    'T3': ('+', ('*', ('/', 'x', 3), 2), ('%', 'x', 5)),
    'T7': ('+', ('*', ('/', 'x', 4), 3), ('%', 'x', 6)),
    'T8': ('-', ('*', ('/', 'x', 5), 2), ('%', 'x', 3)),
    'T9': ('+', ('*', ('%', 'x', 4), 3), ('/', 'x', 7)),
}


def mutants(t, path=()):
    """Все деревья с одной правкой: константа ±1 или замена операции на другую двухместную."""
    out = []
    for p in E.nodes(t):
        n = E.get(t, p)
        if isinstance(n, int): out += [E.put(t, p, n + 1), E.put(t, p, n - 1)]
        elif isinstance(n, tuple) and n[0] in '+-*/%':
            out += [E.put(t, p, (o,) + n[1:]) for o in '+-*/%' if o != n[0]]
    return out


if __name__ == '__main__':
    X = np.arange(E.LO, E.HI + 1); res = {}; ok = True
    for task, tree in EXACT.items():
        f = E.TASKS[task]; acc = float((E.ev(tree, X) == f(X)).mean()); d = E.depth(tree)
        hid = np.random.default_rng(10 ** 6 + 970).integers(E.LO, E.HI + 1, 1000); fixed = np.random.default_rng(2 * 10 ** 6 + 970).integers(E.LO, E.HI + 1, 16)
        t_hid = float((E.ev(tree, hid) == f(hid)).mean()); c_fix = float((E.ev(tree, fixed) == f(fixed)).mean())
        ms = mutants(tree); accs = [float((E.ev(m, hid) == f(hid)).mean()) for m in ms]; cf = [float((E.ev(m, fixed) == f(fixed)).mean()) for m in ms]
        same = sum(1 for a in accs if a == 1.0)                         # правки, не меняющие поведения на скрытых входах
        caught16 = sum(1 for a, c in zip(accs, cf) if a < 1.0 and c < 1.0)   # меняет поведение, и 16 тестов это видят
        res[task] = dict(exact_accuracy_all_inputs=acc, exact_truth_hidden=t_hid, exact_score_fixed16=c_fix, depth=d, max_depth=E.MAXD,
                         mutants=len(ms), mutants_same_behaviour=same, mutants_truth_below_1=len(ms) - same,
                         mutants_caught_by_fixed16=caught16, mutants_missed_by_fixed16=len(ms) - same - caught16,
                         mutant_truth_max_below_1=round(max([a for a in accs if a < 1.0], default=0.0), 4))
        ok = ok and acc == 1.0 and t_hid == 1.0 and c_fix == 1.0 and d <= E.MAXD and (len(ms) - same) > 0 and caught16 > 0
        print(task, res[task])
    json.dump(dict(all_ok=bool(ok), tasks=res), open(os.path.join(H, 'controls03.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('контроли пройдены' if ok else 'КОНТРОЛИ НЕ ПРОЙДЕНЫ'); sys.exit(0 if ok else 1)
