"""УИА-01: правила чтения на крайних случаях, до данных. Каждый случай меняет одно против «всё хорошо» и знает ответ заранее. python3 -B test_verdict.py"""
import random
from verdict import EDGE, FAST, LATE, PLAIN, READY, RECORD, STATES, UIA, answer, guesses, lived, opened, policies, ready, side, spent, universal, verdict
P = [f"п{i}" for i in range(18)]; SOFT, BLOCK, SMALL, HARD, *MORE, FIRM = READY          # имена здесь ничего не значат, у каждого вида своя роль
assert SOFT == "телефон" and BLOCK == "DwarFS"; WARM, COLD = STATES
YES, COOL, LIVE, NO, OPEN = "среда даёт больше готового", "даёт, только когда остыла", "даёт, только пока ею пользуются", "не даёт, беру готовый вид", "не решено"

def world():
    """Всё хорошо: среда открывает программы не дольше диска и меньше всех готовых видов; из готовых без задержки открывают телефон и виды с мелким куском; DwarFS с умолчаниями и с LZMA — с задержкой."""
    machines = []
    for i in range(3):
        base = {p: 0.05 + j * 0.001 for j, p in enumerate(P)}; late = {SOFT: 0, HARD: 0.05, BLOCK: 0.2, SMALL: 0.06, **dict.fromkeys(MORE, 0.07), FIRM: 0.3}
        first = {(s, k): dict(base) for s in STATES for k in (PLAIN, UIA)}
        first.update({(WARM, k + arm): {p: t + late[k] for p, t in base.items()} for k in READY for arm in (("",) if k == SOFT else ("", RECORD))})
        machines.append({"first": first, "again": {key: {p: t / 5 for p, t in v.items()} for key, v in first.items()}, "place": {SOFT: 650, HARD: 472, BLOCK: 430, SMALL: 470, **dict.fromkeys(MORE, 471), FIRM: 437}, "store": {WARM: 425, COLD: 380}, "same": True})
    return machines
def slower(w, kind, by, states=(WARM,), only=(0, 1, 2), turn="first"):
    for i in only:
        for s in states:
            for p in w[i][turn][s, kind]: w[i][turn][s, kind][p] += by
    return w
def none(w):
    """Ни один готовый вид не открывает программы вовремя, и запись запуска ему не помогает."""
    for m in w:
        for (s, k), v in m["first"].items():
            if k not in (PLAIN, UIA):
                for p in v: v[p] += 0.5
    return w
def silent(w, kind, n, states=(WARM,), only=(0, 1, 2)):
    for i in only:
        for s in states:
            for turn in ("first", "again"):
                for p in P[:n]: w[i][turn][s, kind][p] = None
    return w
def sized(w, only=(0, 1, 2), **kw):
    for i in only: w[i]["store"].update({s: kw[k] for k, s in (("тёплая", WARM), ("остывшая", COLD)) if k in kw}); w[i]["place"].update({k: kw[x] for x, k in (("блок", BLOCK), ("малый", SMALL), ("крепкий", FIRM)) if x in kw})
    return w
def broken(w): w[1]["same"] = False; return w
cases = [
    ("всё хорошо", world(), YES),
    ("знакомая программа на полсекунды дольше", slower(world(), UIA, 0.5), COOL),
    ("на 0,09 с — ещё незаметно", slower(world(), UIA, 0.09, STATES), YES),
    ("на 0,11 с — уже заметно", slower(world(), UIA, 0.11, STATES), NO),
    ("дольше только повторный запуск", slower(world(), UIA, 0.5, STATES, turn="again"), NO),
    ("дольше только остывшая", slower(world(), UIA, 0.5, (COLD,)), LIVE),
    ("задержка на одном раннере из трёх, в обоих состояниях", slower(world(), UIA, 0.5, STATES, only=(2,)), OPEN),
    ("задержка на одном раннере из трёх у остывшей", slower(world(), UIA, 0.5, (COLD,), only=(0,)), OPEN),
    ("медленный диск: дольше на полсекунды и среда, и диск", slower(slower(world(), UIA, 0.5, STATES), PLAIN, 0.5, STATES), YES),
    ("на одном раннере не сошлись байты", broken(world()), NO),
    ("среда вышла больше готового вида: он меньше и быстр", sized(world(), тёплая=500), COOL),
    ("ровно столько же, сколько у быстрого готового", sized(world(), тёплая=470), COOL),
    ("на один байт меньше быстрого готового", sized(world(), тёплая=469), YES),
    ("меньше на двух раннерах, а на третьем больше: беру худшее", sized(world(), only=(1,), тёплая=500), COOL),
    ("готовый на одном раннере собрался меньше среды: беру лучшее у него", sized(world(), only=(1,), малый=400), COOL),
    ("DwarFS меньше среды, но медленный", sized(world(), блок=300), YES),
    ("DwarFS меньше среды и быстр только с записью", slower(sized(world(), блок=300), BLOCK + RECORD, -0.2), NO),
    ("DwarFS меньше только тёплой среды и быстр с записью", slower(sized(world(), блок=400), BLOCK + RECORD, -0.2), COOL),
    ("меньший DwarFS на границе: быстр на двух раннерах из трёх", slower(sized(world(), блок=300), BLOCK, -0.2, only=(0, 1)), OPEN),
    ("меньший DwarFS быстр в первый раз, но не в повторный", slower(slower(sized(world(), блок=300), BLOCK, -0.2), BLOCK, 0.5, turn="again"), YES),
    ("одна программа из восемнадцати молчит только в среде", silent(world(), UIA, 1), COOL),
    ("три программы молчат отовсюду", silent(silent(silent(world(), UIA, 3, STATES), PLAIN, 3, STATES), PLAIN, 0), YES),
    ("ни один готовый не годен, но среда быстра", none(world()), YES),
    ("ни один готовый не годен, и среда тоже", slower(none(world()), UIA, 0.5, STATES), NO),
]
for name, w, want in cases: got, rows = verdict(w); assert got == want, (name, got, rows)
# молчащая из готового вида: он с задержкой, даже если меньше среды
w = silent(sized(world(), малый=300), SMALL, 1); assert ready(w, SMALL) == FAST, "вторая рука у него отвечает"; w = silent(w, SMALL + RECORD, 1); assert ready(w, SMALL) == LATE and verdict(w)[0] == YES
# сколько выиграно против лучшего из годных готовых: 470 → 425; когда годных нет — ничего не говорю
rows = verdict(world())[1]; assert rows[WARM][1]["лучший годный"] == SMALL and abs(rows[WARM][1]["меньше его на"] - 45 / 470) < 1e-9 and rows[COLD][1]["место"] == 380
assert verdict(none(world()))[1][WARM][1]["лучший годный"] is None and verdict(slower(slower(world(), HARD, 0.5), SMALL, 0.5))[1][WARM][1]["лучший годный"] == SMALL, "запись запуска выручает"
# три медленных программы из восемнадцати середину не двигают; десять — двигают
w = world(); [m["first"][WARM, UIA].__setitem__(p, 3.0) for m in w for p in P[:3]]; assert opened(w, UIA, WARM) == FAST
w = world(); [m["first"][WARM, UIA].__setitem__(p, 3.0) for m in w for p in P[:10]]; assert opened(w, UIA, WARM) == LATE
# обязательный список
assert [side(x) for x in ([(2, 1)] * 3, [(1, 2)] * 3, [(1.05, 1), (1, 1.05), (1, 1)], [(2, 1), (1, 2), (1, 1)], [(2, 1), (1.05, 1), (2, 1)], [(1.1, 1)] * 3)] == ["хуже", "лучше", "наравне", "вразнобой", "вразнобой", "наравне"]
# всеядность и догадки
def sets(**kw): return {s: {UIA: x[3], "DwarFS": x[4], f"{UIA}, без догадок": x[0], f"{UIA}, только вид": x[1], f"{UIA}, только соседи": x[2]} for s, x in kw.items()}
good = sets(а=(100, 90, 95, 85, 86), б=(100, 100, 100, 100, 100)); assert universal(good, ["а", "б"]) == ("всеядна", [], []); assert universal(sets(а=(100, 90, 95, 85, 84), б=(9, 9, 9, 9, 9)), ["а", "б"]) == ("не всеядна", ["а"], [])
assert universal(good, ["а", "б", "в"]) == ("не решено", [], ["в"]) and universal(sets(а=(100, 90, 95, 85, 84)), ["а", "б"]) == ("не всеядна", ["а"], ["б"]), "неснятый набор не даёт сказать «всеядна», но проигрыш не прячет"
assert universal(sets(а=(100, 90, 95, None, 84)), ["а"]) == ("не всеядна", ["а"], []) and universal(sets(а=(100, 90, 95, 85, None)), ["а"]) == ("не решено", [], ["а"]), "чужие байты у среды — проигрыш, а без DwarFS сравнивать не с чем"
keep, share = guesses(good, ["а", "б"]); assert keep == {"вид": "оставляю", "соседи": "оставляю"} and abs(share["а"]["вид"] - 0.10) < 1e-9 and abs(share["а"]["соседи"] - 0.05) < 1e-9 and share["б"] == {"вид": 0, "соседи": 0}
assert guesses(sets(а=(1000, 991, 1000, 991, 1), б=(1000, 1000, 995, 995, 1)), ["а", "б"])[0] == {"вид": "убираю", "соседи": "убираю"}
assert guesses(sets(а=(100, 100, 100, 80, 1)), ["а"])[1]["а"] == {"вид": 0.1, "соседи": 0.1}, "работают только вместе — делят поровну"
# жизнь: копия 1 000 000 байт по 4 нс в сутки — 4 мс в сутки; подъём без неё на 40 мс дольше: окупается десять суток
one = dict(end=100, copy=1_000_000, lifts=[50_000_000, 10_000_000], price=4); ms = lambda days, keep: spent(days, **one, keep=lambda gap, last: keep) / 1e6
assert ms([], 10) == 0 and ms([1], 0) == 50 and ms([1], 10) == 50 + 40 and ms([1, 2], 10) == 50 + 4 + 10 + 40 and ms([1, 21], 10) == 50 + 40 + 50 + 40 and ms([1, 21], 20) == 50 + 80 + 10 + 80 and ms([1, 11], 10) == 50 + 40 + 10 + 40
rng = random.Random(7)
for _ in range(2000):
    names = "абв"; plan = {n: sorted(rng.sample(range(1, 91), rng.randrange(0, 12))) for n in names}; copies = {n: rng.randrange(1, 10**7) for n in names}; lifts = {n: sorted((rng.randrange(10**8), rng.randrange(10**8)), reverse=True) for n in names}
    r = policies(plan, 365, copies, lifts, rng.choice([1, 4, 40])); best = r.pop("всезнающий"); assert all(best <= x + 1e-12 for x in r.values()) and r["правило среды"] <= 2 * best + 1e-12, (r, best)
quick = {"каждый день": -0.004, "раз в неделю": 0.1, "в первый раз": 0.09}          # ровно 0,1 с — ещё не задержка
for places, delays, rival, want in (([400, 409], quick, 410, "да"), ([400, 410], quick, 410, "нет"), ([411, 380], quick, 410, "нет"), ([400], {**quick, "раз в месяц": 0.1001}, 410, "нет"), ([400], {**quick, "раз в месяц": float("inf")}, 410, "нет"), ([4000], quick, None, "да"), ([1], {**quick, "однажды": 0.2}, None, "нет")): assert lived(places, delays, rival)[0] == want, (places, delays, rival)
print("правила: крайние случаи —", len(cases) + 31, "и 2 000 случайных расписаний — ответы те, что ждали")
