"""УИА-01: разбор на выдуманных замерах с известным ответом. python3 -B test_analyse.py"""
import json, sys, tempfile
from pathlib import Path
import analyse as A, verdict as V
N = [f"п{i}" for i in range(6)]; KINDS = [V.PLAIN, *V.READY]; ROUNDS = 3; DAYS = ["прошло суток: 7", "прошло суток: 4000"]

def raw(late=None, place=None, store=(100, 430, 380), skip=(), torn=None, seed=1):
    """Замер одного раннера: с обычного диска программа отвечает за 0,1 с, из вида k — позже на late[k]; повторный запуск впятеро быстрее. skip — (состояние, вид, программа, круги), где ответа нет."""
    late, rows, works, crowd = {"DwarFS": 0.2, "DwarFS, 1 МиБ, LZMA": 0.3, **(late or {})}, [], [], []
    for turn in range(1, ROUNDS + 1):
        for s, arms in (("новая", [*KINDS, V.UIA]), ("знакомая", [*KINDS, *(k + V.RECORD for k in KINDS if k != "телефон"), V.UIA]), ("остывшая", [V.PLAIN, V.UIA])):
            for k in arms:
                for i, n in enumerate(N):
                    t = 0.1 + i / 1000 + late.get((s, k), late.get(k.removesuffix(V.RECORD), 0)) + turn / 1e5; t = None if any(x[:3] == (s, k, n) and turn in x[3] for x in skip) else t
                    rows.append([turn, s, k, n, t, None, 5.0 + i, None if t is None else t / 5, 0.02])
        for p, by in (("новое дело, из глубины", [V.UIA]), ("новое дело", [*KINDS, V.UIA]), ("то же дело", [V.UIA])):
            for k in by:
                for n in N: d = 5 if torn == (p, k, n) else 12; works.append([turn, p, k, n, 0.1, {V.PLAIN: 0.2, V.UIA: 0.6}.get(k, 0.3), 9.0, d, 0.02])
        for k in (*KINDS, "DwarFS, чистит кеш", V.UIA): crowd.append({"круг": turn, "вид": k, "доли, КБ": 500 + turn, "служебный процесс, КБ": {"DwarFS": 550, V.UIA: 50}.get(k, 0), "убыло свободной, КБ": 520, "не ответили": []})
    images = {k: [v, 1.0, 2.0] for k, v in {"телефон": 650, "тесный": 472, "DwarFS": 429, "DwarFS, 1 МиБ": 470, "DwarFS, 2 МиБ": 471, "DwarFS, 4 МиБ": 472, "DwarFS, 1 МиБ, LZMA": 437, **(place or {})}.items()}; images[V.UIA] = [store[0], 3.0, 9.0, 1000]
    return {"зерно": seed, "машина": ["м"], "среда собрана из": "x", "образы": images, "запуски": rows, "дела": works, "память": crowd, "место среды, байт": [{"до запусков": store[0], "новая": 410, "знакомая": store[1] - turn, **({DAYS[0]: 400, DAYS[1]: store[2]} if turn == 0 else {}), "остывшая": 420, "файлы те же": f"совпало файлов: {len(N)}"} for turn in range(ROUNDS)]}
three = lambda **kw: [raw(seed=s, **kw) for s in (1, 2, 3)]

out, ms = A.launches(three()); m = ms[0]
assert out["решение"] == "среда даёт больше готового" and m["store"] == {"новая": 100, "знакомая": 430, "остывшая": 380}, (out["решение"], m["store"])          # худшее за круги: 430 у знакомой — в нулевом круге; остывает среда один раз
assert abs(m["first"]["знакомая", "DwarFS"]["п0"] - 0.30002) < 1e-9 and abs(m["again"]["знакомая", V.PLAIN]["п1"] - 0.101 / 5 - 2e-5 / 5) < 1e-9 and m["place"]["тесный"] == 472
assert out["состояния"]["знакомая"]["лучший годный"] == "DwarFS, 1 МиБ" and abs(out["состояния"]["знакомая"]["меньше его на"] - (1 - 430 / 470)) < 1e-9 and out["запуск"]["знакомая, DwarFS"]["по правилу"] == V.LATE
assert abs(out["запуск"]["знакомая, DwarFS"]["дольше диска, первый, с"][0] - 0.2) < 1e-9 and out["запуск"]["новая, УИА"]["прочитано с диска, МБ, сумма"] == [sum(5.0 + i for i in range(6))] * 3
a = out["против"]["DwarFS"]; assert a["новое дело знакомой программы"][0] == "хуже" and a["память, первый способ"][0] == "лучше" and a["первый запуск знакомой"][0] == "лучше" and a["сборка"][0] == "хуже" and out["против"][V.PLAIN]["память, первый способ"][0] == "наравне" and "сборка" not in out["против"][V.PLAIN]
assert set(out["против"]) == {V.PLAIN, "DwarFS", "DwarFS, 1 МиБ"}
# DwarFS меньше знакомой среды, но не остывшей, и стал быстр
assert A.launches(three(late={"DwarFS": 0.0}))[0]["решение"] == "даёт, только когда остыла"
# среда долгая только новой: решение прежнее, но в обязательном списке это видно
o = A.launches(three(late={("новая", V.UIA): 0.5}))[0]; assert o["решение"] == "среда даёт больше готового" and o["против"][V.PLAIN]["первый запуск новой программы"][0] == "хуже"
# молчит в двух кругах из трёх — не отвечает; в одном — отвечает
assert A.launches(three(skip=[("знакомая", V.UIA, "п3", (1, 2))]))[0]["решение"] == "даёт, только когда остыла"; assert A.launches(three(skip=[("знакомая", V.UIA, "п3", (1,))]))[0]["решение"] == "среда даёт больше готового"
for bad, why in ((dict(skip=[("знакомая", V.PLAIN, f"п{i}", (1, 2, 3)) for i in range(4)]), "цепочка сломана"),):
    try: A.launches(three(**bad)); raise SystemExit("не остановился: " + why)
    except AssertionError as e: assert why in str(e), e
cut = three(); cut[1]["запуски"].pop()
try: A.launches(cut); raise SystemExit("не остановился на снятом не целиком")
except AssertionError as e: assert "не целиком" in str(e), e
other = three(); other[2]["место среды, байт"][1]["файлы те же"] = "совпало файлов: 5"; assert A.launches(other)[0]["решение"] == "не даёт, беру готовый вид"
# оборванное дело в середину не идёт и названо
w = A.works(raw(torn=("новое дело", V.UIA, "п2"))); assert w["новое дело", V.UIA][3] == 1 and w["новое дело", V.UIA][1] == 0.6 and w["новое дело", V.PLAIN] == [0.1, 0.2, 9.0, 0]
assert A.crowd(raw())["DwarFS"] == [1052, 520, 550, 0]

# наборы
def one(ours, theirs, none=100, form=90, near=95): return {"зерно": 1, "как есть, байт": 200, "файлов": 3, "место": {V.UIA: [ours, 1], A.DEEP: [ours - 5, 2], f"{V.UIA}, без догадок": [none, 1], f"{V.UIA}, только вид": [form, 1], f"{V.UIA}, только соседи": [near, 1], "DwarFS": [theirs, 1], "телефон": [None, 1]},
    "чтение подряд": [[1, V.UIA, 200_000_000, 2.0, 1, None, None], [2, V.UIA, 200_000_000, 1.0, 1, None, None], [1, "DwarFS", 200_000_000, 0.5, 1, None, None], [2, "DwarFS", 200_000_000, 0.4, 1, None, None]], "чтение вразброс": [[1, V.UIA, 5.0, 9.0, 20.0, 1], [1, "DwarFS", 25.0, 40.0, 90.0, 1]], "место после чтений, байт": {V.UIA: 90}, "после чтений файлы те же": "совпало файлов: 3"}
with tempfile.TemporaryDirectory() as d:
    base = Path(d); put = lambda name, x: ((base / name).mkdir(), (base / name / "answer.json").write_text(json.dumps(x, ensure_ascii=False)))
    whole = {s: one(80, 90) for s in ("programs", "system", "sources", "weights", "weights8")}; whole["text"] = one(95, 90); own = one(80, 90); [own["место"].pop(k) for k in list(own["место"]) if "УИА, " in k and k != A.DEEP]; whole["releases"] = own; whole["silesia"] = one(1, 2)
    for s, x in whole.items(): put(f"uia_place_{s}", x)
    s = A.sets(base); assert s["всеядность"] == ["не всеядна", ["text"]] and s["догадки"] == {"вид": "оставляю", "соседи": "оставляю"} and "silesia" not in s["место, байт"] and "releases" not in s["догадки, доли"] and "programs" in s["догадки, доли"] and s["подряд, МБ/с"]["text"][V.UIA] == [100, 200] and s["вразброс, мс: середина и девять из десяти"]["text"][V.UIA] == [[5.0, 9.0]]
    # жизнь: одна программа каждый день, одна однажды; копия 1 МБ, подъём 50 мс без неё и 10 с нею
    plan = {"а": list(range(1, 91)), "б": [3], "в": []}; rows = [[d, n, k, 0.05 if k == V.PLAIN else 0.25 if d == ds[0] else 0.04, 1.0] for n, ds in plan.items() for d in ds for k in (V.PLAIN, V.UIA)]; lessons = [[d, n, 1, [0, 1_000_000], [50_000, 10_000]] for n, ds in plan.items() for d in ds]
    story = {"расписание": plan, "жизнь": rows, "уроки": lessons, "место по суткам": [[d, 100, 90, 1.0] for d in (*range(1, 91), 365)], "файлы те же": "совпало файлов: 6"}; x = A.life(story, 4)
    assert x["запусков"] == 91 and x["дольше диска, середина, с"] == {"в первый раз": 0.2, "каждый день": -0.010000000000000002} and x["дольше диска больше чем на 0,1 с, запусков"] == 2 and x["порядок наводился, с"] == 91 and x["порядки, с"]["правило среды"] <= 2 * x["порядки, с"]["всезнающий"]
    # в первый раз 0,2 с — с задержкой; без этих запусков дело решает место: до ночи 100 байт, после 90
    assert x["ответ"] == "нет" and x["ответ, из чего"]["с задержкой"] == ["в первый раз"] and x["ответ, из чего"]["наибольшее место"] == 100
    quick = {**story, "жизнь": [[*r[:3], 0.05 if r[2] == V.PLAIN else 0.06, 1.0] for r in rows]}; assert [A.life(quick, 4, rival)["ответ"] for rival in (None, 101, 100)] == ["да", "да", "нет"]
    late = {**quick, "место по суткам": [[d, 100, 90 if d < 91 else 500, 1.0] for d in (*range(1, 91), 365)]}; assert A.life(late, 4, 101)["ответ"] == "да", "смотрим только сутки, когда программы запускали"
    # правило: 40 мс на 4 мс в сутки — десять суток; «а»: 50 + 89 перерывов по (4 + 10) и ещё десять суток после последнего; «б»: 50 + десять суток
    assert abs(x["порядки, с"]["правило среды"] - (0.050 + 89 * 0.014 + 0.040 + 0.050 + 0.040)) < 1e-9 and abs(x["порядки, с"]["всезнающий"] - (0.050 + 89 * 0.014 + 0.050)) < 1e-9 and abs(x["порядки, с"]["копии никогда"] - 91 * 0.050) < 1e-9
    for l, r in zip("abc", three()): put(f"uia_launch_{l}", r)
    put("uia_life", story); A.main(base, base / "r.json"); r = json.loads((base / "r.json").read_text()); r["наборы"]["цена порядка: секунд процессора, пик памяти КБ"] = {s: {V.UIA: [10, 1000], A.DEEP: [20, 2000]} for s in whole if s != "silesia"}
    import sheets as T; shown = "\n\n".join(f(r) for f in (T.launch, T.answers, T.against, T.works, T.memory, T.places, T.shares, T.reading, T.order, T.life, T.policies)); assert "None" not in shown and "nan" not in shown, shown
    if "-v" in sys.argv: print(shown)
    # ожидания: исход каждого из двадцати считается, и там, где ответ известен, он тот
    import expected as E; got = E.outcomes(r); assert sorted(got) == list(range(1, E.N + 1)); fine = {n: f for n, (seen, f) in got.items()}; assert fine[1] and fine[12] is False and fine[13] and fine[16] and fine[17] and fine[20] and fine[10] and fine[9] and not fine[4], fine
    whole["text"]["после чтений файлы те же"] = "совпало файлов: 2"; (base / "uia_place_text/answer.json").write_text(json.dumps(whole["text"], ensure_ascii=False)); A.main(base, base / "r.json"); assert not E.outcomes(json.loads((base / "r.json").read_text()))[20][1]
    assert r["решение"] == "среда даёт больше готового" and r["жизнь"]["запусков"] == 91 and r["наборы"]["всеядность"][1] == ["text"]
print("разбор: выдуманные замеры — ответы те, что ждали")
