"""ONION-13: правила чтения на крайних случаях, до данных. Каждый случай меняет одно против «всё хорошо» и знает ответ заранее. python3 -B test_rules.py"""
import copy
from rules import IMAGES, PLAIN, agree, launch, lost, memory, record, verdict
P = [f"п{i}" for i in range(18)]

def world(n=3):
    """Всё хорошо: образ ничего не стоит, химера запускается на 0,05 с дольше и просит на треть больше памяти; в образе её доля 0,7."""
    machines = []
    for i in range(n):
        first = {(g, k): {p: (0.05 if g == "Р" else 0.10) + j * 0.001 for j, p in enumerate(P)} for g in "РХ" for k in (PLAIN, *IMAGES)}
        machines.append({"first": first, "again": {key: {p: t / 5 for p, t in v.items()} for key, v in first.items()}, "memory": {(g, k): [500 if g == "Р" else 740] * 2 for g in "РХ" for k in (PLAIN, *IMAGES)}})
    return {k: {"Р": 600, "Х": 420} for k in IMAGES}, 977, machines
def slower(w, kind, by, group="Р", only=None, turn="first"):
    for i, m in enumerate(w[2]):
        if only is None or i in only:
            for p in m[turn][group, kind]: m[turn][group, kind][p] += by
    return w
def heavier(w, kind, to, group="Р", ways=(0, 1), only=None):
    for i, m in enumerate(w[2]):
        if only is None or i in only:
            for way in ways: m["memory"][group, kind][way] = to
    return w
def everywhere(change):
    w = world()
    for k in IMAGES: w = change(w, k)
    return w
def sized(**kw):
    w = world()
    for k in IMAGES: w[0][k] = {"Р": kw["Р"], "Х": kw["Х"]}
    return w
drop, keep, open_ = "химеру ради места бросаю", "химера ради места остаётся", "не решено"
cases = [
    ("образ ничего не стоит", world(), drop),
    ("из всех образов на полсекунды дольше", everywhere(lambda w, k: slower(w, k, 0.5)), keep),
    ("дольше только повторный запуск", everywhere(lambda w, k: slower(w, k, 0.5, turn="again")), keep),
    ("дольше на 0,09 с — ещё незаметно", everywhere(lambda w, k: slower(w, k, 0.09)), drop),
    ("дольше на 0,11 с — уже заметно", everywhere(lambda w, k: slower(w, k, 0.11)), keep),
    ("раздельные всегда на полсекунды дольше химеры, и без образа тоже", slower(everywhere(lambda w, k: slower(w, k, 0.5)), PLAIN, 0.5), keep),
    ("химера с диска быстрая, из образа медленная; раздельные долгие отовсюду", slower(slower(everywhere(lambda w, k: slower(slower(w, k, 0.5), k, 0.5, group="Х")), PLAIN, 0.5), PLAIN, 0), keep),
    ("химера из образа быстрая, с диска медленная; раздельные долгие отовсюду", slower(slower(everywhere(lambda w, k: slower(w, k, 0.5)), PLAIN, 0.5), PLAIN, 0.5, group="Х"), keep),
    ("раздельные просят больше памяти, чем химера", everywhere(lambda w, k: heavier(w, k, 900)), keep),
    ("больше только по второму способу", everywhere(lambda w, k: heavier(w, k, 900, ways=(1,))), open_),
    ("память больше на одном раннере из трёх", everywhere(lambda w, k: heavier(w, k, 900, only=(0,))), open_),
    ("задержка на одном раннере из трёх", everywhere(lambda w, k: slower(w, k, 0.5, only=(2,))), open_),
    ("химере из образа память дороже, с диска дешевле раздельных", heavier(world(), PLAIN, 400, group="Х"), keep),
    ("химера в образе вдесятеро меньше", sized(Р=600, Х=60), keep),
    ("химера в образе ровно вдвое меньше", sized(Р=600, Х=300), keep),
    ("образ не сжал ничего", sized(Р=1366, Х=977), keep),
    ("годен только телефон", slower(slower(world(), "тесный", 0.5), "DwarFS", 0.5), drop),
    ("годен только DwarFS", slower(slower(world(), "тесный", 0.5), "телефон", 0.5), drop),
]
for name, w, want in cases:
    got, rows = verdict(*w); assert got == want, (name, got, rows)
# из какого образа вышло решение, видно по строкам
got, rows = verdict(*slower(slower(world(), "тесный", 0.5), "DwarFS", 0.5)); assert [rows[k]["итог"] for k in IMAGES] == ["проходит", "нет", "нет"]
# одна программа из восемнадцати замолчала в образе, хотя с диска отвечает: это задержка, хоть середина и не сдвинулась
w = world(); w[2][1]["first"]["Р", "телефон"]["п3"] = None; assert lost(w[2][1], "Р", "телефон") == ["п3"] and launch(w[2], "телефон") == "с задержкой" and launch(w[2], "тесный") == "без заметной задержки"
# молчит и с диска: из счёта выпадает, ответа не портит
w = world()
for m in w[2]:
    for key in m["first"]: m["first"][key]["п3"] = m["again"][key]["п3"] = None
assert verdict(*w)[0] == drop
# три медленных программы из восемнадцати середину не двигают; десять — двигают
w = world(); [m["first"]["Р", "телефон"].__setitem__(p, 3.0) for m in w[2] for p in P[:3]]; assert launch(w[2], "телефон") == "без заметной задержки"
w = world(); [m["first"]["Р", "телефон"].__setitem__(p, 3.0) for m in w[2] for p in P[:10]]; assert launch(w[2], "телефон") == "с задержкой"
# группа В: соперника нет, сравнение только с собой
w = world(); [m[t].update({("В", k): dict(m[t]["Р", k]) for k in (PLAIN, *IMAGES)}) for m in w[2] for t in ("first", "again")]
assert launch(w[2], "телефон", "В", ()) == "без заметной задержки"; slower(w, "телефон", 0.3, group="В"); assert launch(w[2], "телефон", "В", ()) == "с задержкой"
assert memory(world()[2], "DwarFS") == "не больше химеры" and agree([True, False], "а", "б") == "на границе"
# запись запуска: выигрыш и разброс
def reps(base, spread, gain): a = [base + spread * x for x in (-1, -.6, -.3, 0, .3, .6, 1)]; return [{p: (a, [t - gain for t in a]) for p in P} for _ in range(3)]
assert record(reps(0.10, 0.002, 0.05)) == "беру"            # вдвое быстрее, шум мал
assert record(reps(0.10, 0.002, 0.005)) == "бросаю"         # больше шума, но всего 5 %
assert record(reps(0.10, 0.08, 0.05)) == "бросаю"           # вдвое быстрее, но в пределах шума
assert record(reps(0.10, 0.002, -0.05)) == "бросаю"         # стало хуже
mixed = reps(0.10, 0.002, 0.05); mixed[1] = reps(0.10, 0.002, 0.0)[0]; assert record(mixed) == "на границе"
print("правила: крайние случаи —", len(cases) + 13, "— ответы те, что ждали")
