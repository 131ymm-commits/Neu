"""УИА-01: разбор на выдуманных замерах с известным ответом. python3 -B test_analyse.py"""
import json, sys, tempfile
from pathlib import Path
import analyse as A, verdict as V
N = [f"п{i}" for i in range(6)]; KINDS = [V.PLAIN, *V.READY]; SOFT, BLOCK, SMALL, HARD, *REST, FIRM = V.READY; ROUNDS = A.ROUNDS = A.CROWDS = 3; DAYS = ["прошло суток: 7", "прошло суток: 4000"]

FINE = f"совпало файлов: {len(N)}"
def device(night=((400_000, 1_400_000), (50_000, 10_000))): return [f"{n}-cli: касаний 9, ступень 1, место {list(night[0])}, подъём {list(night[1])} мкс, упаковок 0" for n in "аб"] + ["в-cli: касаний 3, ступень 0, место [], подъём [] мкс, упаковок 0", "ещё как есть: 0"]
def raw(late=None, place=None, store=(100, 430, 380), skip=(), torn=None, seed=1, grown=None):
    """Замер одного раннера: с обычного диска программа отвечает за 0,1 с, из вида k — позже на late[k]; повторный запуск впятеро быстрее. skip — (состояние, вид, программа, круги), где ответа нет."""
    late, rows, works, crowd = {BLOCK: 0.2, FIRM: 0.3, **(late or {})}, [], [], []
    for turn in range(1, ROUNDS + 1):
        for s, arms in (("новая", [*KINDS, V.UIA]), ("знакомая", [*KINDS, *(k + V.RECORD for k in KINDS if k != SOFT), V.UIA]), ("остывшая", [V.PLAIN, V.UIA])):
            for k in arms:
                for i, n in enumerate(N):
                    t = 0.1 + i / 1000 + late.get((s, k), late.get(k.removesuffix(V.RECORD), 0)) + turn / 1e5; t = None if any(x[:3] == (s, k, n) and turn in x[3] for x in skip) else t
                    rows.append([turn, s, k, n, t, None, 5.0 + i, None if t is None else t / 5, 0.02])
        for p, by in (("новое дело, из глубины", [V.UIA]), ("новое дело", [*KINDS, V.UIA]), ("то же дело", [V.UIA])):
            for k in by:
                for n in N: d = 5 if torn == (p, k, n) else 12; works.append([turn, p, k, n, 0.1, {V.PLAIN: 0.2, V.UIA: 0.6}.get(k, 0.3), 9.0, d, 0.02])
        for k in (*KINDS, "DwarFS, чистит кеш", V.UIA): crowd.append({"круг": turn, "вид": k, "доли, КБ": 500 + turn, "служебный процесс, КБ": {"DwarFS": 550, V.UIA: 50}.get(k, 0), "убыло свободной, КБ": 520, "не ответили": []})
    images = {k: [v, 1.0, 2.0] for k, v in {SOFT: 650, BLOCK: 429, SMALL: 470, HARD: 472, **dict.fromkeys(REST, 471), FIRM: 437, **(place or {})}.items()}; images[V.UIA] = [store[0], 3.0, 9.0, 1000]
    return {"зерно": seed, "машина": ["м"], "среда собрана из": "x", "образы": images, "запуски": rows, "дела": works, "память": crowd, "место среды, байт": [{"до запусков": store[0], "новая": 610, "после ночи": 400, "знакомая": store[1] - turn, **({DAYS[0]: 400, DAYS[1]: store[2]} if turn == 0 else {}), "остывшая": 620, "новое дело, из глубины": 630, "новое дело": 405, "то же дело": 405, **(grown or {})} for turn in range(ROUNDS)],
            "сверки": [["показана папкой", FINE], ["уложено", FINE]] + [[f"круг {t}, {s}", FINE] for t in range(1, ROUNDS + 1) for s in ("остывшая", "знакомая")], "первая ночь: секунд, секунд процессора, пик памяти КБ": [[60.0, 200.0, 500_000]] * ROUNDS,
            "среда": [[1, s, n, {"процессор: до ответа и с уроком, с": [0.1, 0.3]}] for s in ("новая", "знакомая", "остывшая") for n in N] + [[1, "новое дело", N[0], {"урок": {}}]]}
three = lambda **kw: [raw(seed=s, **kw) for s in (1, 2, 3)]

out, ms = A.launches(three()); m = ms[0]
assert out["решение"] == "среда даёт больше готового" and m["store"] == {"новая": 100, "знакомая": 430, "остывшая": 380}, (out["решение"], m["store"])          # худшее за круги: 430 у знакомой — в нулевом круге; остывает среда один раз
assert abs(m["first"]["знакомая", "DwarFS"]["п0"] - 0.30002) < 1e-9 and abs(m["again"]["знакомая", V.PLAIN]["п1"] - 0.101 / 5 - 2e-5 / 5) < 1e-9 and m["place"][HARD] == 472
assert out["состояния"]["знакомая"]["лучший годный"] == SMALL and abs(out["состояния"]["знакомая"]["меньше его на"] - (1 - 430 / 470)) < 1e-9 and out["запуск"]["знакомая, DwarFS"]["по правилу"] == V.LATE
assert abs(out["запуск"]["знакомая, DwarFS"]["дольше диска, первый, с"][0] - 0.2) < 1e-9 and out["запуск"]["новая, УИА"]["прочитано с диска, МБ, сумма"] == [sum(5.0 + i for i in range(6))] * 3
a = out["против"]["DwarFS"]; assert a["новое дело знакомой программы"][0] == "хуже" and a["память, первый способ"][0] == "лучше" and a["первый запуск знакомой"][0] == "лучше" and a["сборка, секунд процессора"][0] == "хуже" and out["против"][V.PLAIN]["память, первый способ"][0] == "наравне" and "сборка, секунд процессора" not in out["против"][V.PLAIN]
assert set(out["против"]) == {V.PLAIN, BLOCK, SMALL}
assert a["первый запуск знакомой, у соперника — с записью"][0] == "лучше" and out["против"][V.PLAIN]["первый запуск знакомой, у соперника — с записью"][0] == "наравне" and out["служебный процесс, секунд процессора на запуск: до ответа и с уроком"]["новая"] == [[0.1, 0.3]] * 3
# место знакомой — наибольшее из всего после первой ночи; до ночи и после остывания выше, но это другие состояния
for when, want in (("после ночи", 640), ("новое дело", 640), ("то же дело", 640), ("новая", 430), ("остывшая", 430), ("новое дело, из глубины", 430)): assert A.machine(raw(grown={when: 640}))["store"]["знакомая"] == want, when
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
for torn_at in range(2 + 2 * ROUNDS): other = three(); other[2]["сверки"][torn_at][1] = "Error: разница: п3"; assert A.launches(other)[0]["решение"] == "не даёт, беру готовый вид", "чужие байты в любой из сверок — нет"
more = three(); more[0]["запуски"] += [[ROUNDS + 1, *r[1:]] for r in more[0]["запуски"] if r[0] == 1]
for wrong, why in ((more, "не целиком"), ([{**r, "сверки": r["сверки"][:-1]} for r in three()], "не целиком"), ([{**r, "дела": [x for x in r["дела"] if x[0] < ROUNDS]} for r in three()], "дело снято"), ([{**r, "память": [x for x in r["память"] if x["круг"] < ROUNDS]} for r in three()], "память снята"),
                   # пропал средний круг, пропал вид, лишний круг
                   ([{**r, "дела": [x for x in r["дела"] if x[0] != 2]} for r in three()], "дело снято"), ([{**r, "память": [x for x in r["память"] if x["круг"] != 2]} for r in three()], "память снята"), ([{**r, "дела": [x for x in r["дела"] if not (x[0] == 2 and x[3] == "п1" and x[2] == "DwarFS")]} for r in three()], "дело снято"),
                   ([{**r, "дела": [x for x in r["дела"] if not (x[3] == "п1" and x[2] == "DwarFS")]} for r in three()], "дело снято"), ([{**r, "память": r["память"] + r["память"][:1]} for r in three()], "память снята")):
    try: A.launches(wrong); raise SystemExit("не остановился: " + why)
    except AssertionError as e: assert why in str(e), e
# оборванное дело в середину не идёт и названо
w = A.works(raw(torn=("новое дело", V.UIA, "п2"))); assert w["новое дело", V.UIA][3] == 1 and w["новое дело", V.UIA][1] == 0.6 and w["новое дело", V.PLAIN] == [0.1, 0.2, 9.0, 0]
assert A.crowd(raw())["DwarFS"] == [1052, 520, 550, 0]
# в «памяти» молчала программа: занятое меньше не потому, что вид бережлив, — не сравниваю, и только с этим видом
hush = three(); [x["не ответили"].append("п1") for r in hush for x in r["память"] if x["вид"] == "DwarFS" and x["круг"] == 2]; a = A.launches(hush)[0]["против"]; assert a["DwarFS"]["память, первый способ"][0] == a["DwarFS"]["память, второй способ"][0] == "не сравниваю: молчали программы" and a[V.PLAIN]["память, первый способ"][0] == "наравне" and a["DwarFS"]["новое дело знакомой программы"][0] == "хуже"

# наборы
def one(ours, theirs, none=100, form=90, near=95): return {"зерно": 1, "среда собрана из": "x", "как есть, байт": 200, "файлов": 3, "сверки": [["", "совпало файлов: 3"]] * 8, "место": {V.UIA: [ours, 1], A.DEEP: [ours - 5, 2], f"{V.UIA}, без догадок": [none, 1], f"{V.UIA}, только вид": [form, 1], f"{V.UIA}, только соседи": [near, 1], "DwarFS": [theirs, 1], "телефон": [None, 1]},
    "чтение подряд": [[1, V.UIA, 200_000_000, 2.0, 1, None, None], [2, V.UIA, 200_000_000, 1.0, 1, None, None], [1, "DwarFS", 200_000_000, 0.5, 1, None, None], [2, "DwarFS", 200_000_000, 0.4, 1, None, None]], "чтение вразброс": [[1, V.UIA, 5.0, 9.0, 20.0, 1], [1, "DwarFS", 25.0, 40.0, 90.0, 1]], "место после чтений, байт": {V.UIA: 9_000_000, A.DEEP: 7_000_000}}
with tempfile.TemporaryDirectory() as d:
    base = Path(d); put = lambda name, x: ((base / name).mkdir(), (base / name / "answer.json").write_text(json.dumps(x, ensure_ascii=False)))
    whole = {s: one(80, 90) for s in ("programs", "system", "sources", "weights", "weights8")}; whole["text"] = one(95, 90); own = one(80, 90); [own["место"].pop(k) for k in list(own["место"]) if "УИА, " in k and k != A.DEEP]; own["сверки"] = own["сверки"][:5]; whole["releases"] = own; whole["silesia"] = one(1, 2)
    for s, x in whole.items(): put(f"uia_place_{s}", x)
    s = A.sets(base); assert s["всеядность"] == ["не всеядна", ["text"], []] and s["догадки"] == {"вид": "оставляю", "соседи": "оставляю"} and "silesia" not in s["место, байт"] and "releases" not in s["догадки, доли"] and "programs" in s["догадки, доли"] and s["подряд, МБ/с"]["text"][V.UIA] == [100, 200] and s["вразброс, мс: середина и девять из десяти"]["text"][V.UIA] == [[5.0, 9.0]]
    # жизнь: одна программа каждый день, одна однажды; копия 1 МБ, подъём 50 мс без неё и 10 с нею
    plan = {"а": list(range(1, 91)), "б": [3], "в": []}; rows = [[d, n, k, 0.05 if k == V.PLAIN else 0.25 if d == ds[0] else 0.04, 1.0] for n, ds in plan.items() for d in ds for k in (V.PLAIN, V.UIA)]; first_night = {"устройство": {"1": ["не та ночь"], "90": device()}, "сверки": [["", FINE]] * 3, "среда собрана из": "x"}
    story = {**first_night, "расписание": plan, "жизнь": rows, "место по суткам": [[d, 100, 90, *((2.0, 5.0) if d == 90 else (1.0, 3.0)), 9, 130 if d == 7 else 120] for d in (*range(1, 91), 365)]}; x = A.life(story, 4)
    assert x["запусков"] == 91 and x["дольше диска, середина, с"] == {"в первый раз": 0.2, "каждый день": -0.010000000000000002} and x["дольше диска больше чем на 0,1 с, запусков"] == 2 and x["порядок наводился, с"] == 92 and x["порядок наводился, секунд процессора"] == 275 and x["самая долгая ночь: сутки, с, секунд процессора, пик памяти КБ"] == [90, 2.0, 5.0, 9] and x["посреди ночи, самое большее: сутки, байт"] == [7, 130] and x["среда молчала, запусков"] == 0 and x["порядки, с"]["правило среды"] <= 2 * x["порядки, с"]["всезнающий"]
    # в первый раз 0,2 с — с задержкой; без этих запусков дело решает место: до ночи 100 байт, после 90
    assert x["ответ"] == "нет" and x["ответ, из чего"]["с задержкой"] == ["в первый раз"] and x["ответ, из чего"]["наибольшее место"] == 100
    quick = {**story, "жизнь": [[*r[:3], 0.05 if r[2] == V.PLAIN else 0.06, 1.0] for r in rows]}; assert [A.life(quick, 4, rival)["ответ"] for rival in (None, 101, 100)] == ["да", "да", "нет"]
    late = {**quick, "место по суткам": [[d, 100, 90 if d < 91 else 500, 1.0, 1.0, 9, 120] for d in (*range(1, 91), 365)]}; assert A.life(late, 4, 101)["ответ"] == "да", "смотрим только сутки, когда программы запускали"
    # молчание среды — бесконечная задержка: большинство запусков этого рода молчит — ответ «нет»; диск молчит — запуск не считается
    hush = lambda k, days: {**quick, "жизнь": [[*r[:3], None, 1.0] if r[1] == "а" and r[2] == k and r[0] in days else r for r in quick["жизнь"]]}; y = A.life(hush(V.UIA, range(2, 60)), 4); assert y["ответ"] == "нет" and y["ответ, из чего"]["с задержкой"] == ["каждый день"] and y["среда молчала, запусков"] == 58 and y["дольше диска, середина, с"]["каждый день"] is None
    y = A.life(hush(V.UIA, range(2, 30)), 4); assert y["ответ"] == "да" and y["среда молчала, запусков"] == 28; y = A.life(hush(V.PLAIN, range(2, 60)), 4); assert y["ответ"] == "да" and y["запусков этого рода"]["каждый день"] == 31 and y["среда молчала, запусков"] == 0
    # правило: быстрые упаковки больше плотных на 1 МБ, 40 мс на 4 мс в сутки — десять суток; «а»: 50 + 89 перерывов по (4 + 10) и ещё десять суток после последнего; «б»: 50 + десять суток
    assert abs(x["порядки, с"]["правило среды"] - (0.050 + 89 * 0.014 + 0.040 + 0.050 + 0.040)) < 1e-9 and abs(x["порядки, с"]["всезнающий"] - (0.050 + 89 * 0.014 + 0.050)) < 1e-9 and abs(x["порядки, с"]["быстрых никогда"] - 91 * 0.050) < 1e-9
    for l, r in zip("abc", three()): put(f"uia_launch_{l}", r)
    put("uia_life", story); same = lambda: "x"; A.main(base, base / "r.json", same); r = json.loads((base / "r.json").read_text()); r["наборы"]["цена порядка: секунд процессора, пик памяти КБ"] = {s: {V.UIA: [10, 1000], A.DEEP: [20, 2000]} for s in whole if s != "silesia"}
    import sheets as T; shown = "\n\n".join(f(r) for f in (T.launch, T.answers, T.chances, T.path, T.nights, T.against, T.works, T.memory, T.places, T.shares, T.reading, T.after, T.order, T.life, T.policies)); assert "None" not in shown and "nan" not in shown and "0 → 9" in T.after(r), shown
    if "-v" in sys.argv: print(shown)
    # отчёт и абзац решения собираются из этого же ответа без пустых мест
    import decision as D, make_report as P; page = D.decision(r) + "\n\n" + P.report(r, "итог", "дальше"); assert "None" not in page and "nan" not in page and "Решение по правилу" in page and "Среда подвела" not in page, page
    # ожидания: исход каждого из двадцати считается, и там, где ответ известен, он тот
    import expected as E; got = E.outcomes(r); assert sorted(got) == list(range(1, E.N + 1)); fine = {n: f for n, (seen, f) in got.items()}; assert not [n for n, (seen, f) in got.items() if seen == "числа нет"], got; assert fine[1] and fine[12] and fine[13] and fine[16] and fine[17] and fine[20] and fine[10] and fine[9] and not fine[4], fine
    assert set(r["все байты на месте"].values()) == {"да"} and r["заданий"] == [11, 11], r["все байты на месте"]
    def again(x, planned=same): (base / "uia_place_text/answer.json").write_text(json.dumps(x, ensure_ascii=False)); A.main(base, base / "r.json", planned); return json.loads((base / "r.json").read_text())
    text = whole["text"]; bad = again({**text, "сверки": text["сверки"][:7] + [["в глубине, после чтений", "Error"]]}); assert bad["все байты на месте"]["text"] == "нет" and not E.outcomes(bad)[20][1]
    assert bad["решение"] == V.NONE and {x["ответ"] for x in bad["состояния"].values()} == {"нет"} and bad["среда подвела"] == ["uia_place_text: Error"] and r["среда подвела"] == [], "чужой байт хоть где — «нет» всему опыту"
    page = D.decision(bad) + P.report(bad, "итог", "дальше"); assert "**Среда подвела:** uia_place_text: Error." in page and "Не сошлось: text — нет" in page, page
    system = json.loads((base / "uia_place_system/answer.json").read_text()); (base / "uia_place_system/answer.json").write_text(json.dumps({**system, "сверки": system["сверки"][:5] + [["показана папкой, после чтений", "из папки читается не то"]] + system["сверки"][6:]}, ensure_ascii=False)); bad = again(text); assert bad["наборы"]["всеядность"] == ["не всеядна", ["system", "text"], []] and bad["наборы"]["место, байт"]["system"][V.UIA] is None, "чужие байты после чтений — набор проигран"; (base / "uia_place_system/answer.json").write_text(json.dumps(system, ensure_ascii=False))
    (base / "uia_life/answer.json").write_text(json.dumps({**quick, "сверки": quick["сверки"][:2] + [["прожито", "разница: п3"]]}, ensure_ascii=False)); bad = again(text); assert bad["жизнь"]["ответ"] == "нет" and bad["жизнь"]["ответ, из чего"]["с задержкой"] == [] and "Не сошлись байты: разница: п3." in T.life(bad) and bad["все байты на месте"]["жизнь"] == "нет", "чужие байты в жизни — нет"
    (base / "uia_life/answer.json").write_text(json.dumps(story, ensure_ascii=False))
    # любое из пяти заданий с восемнадцатью программами не дошло до последней сверки, а среда ни в чём не отказала — ответа ещё нет
    for name in (*(f"uia_launch_{x}" for x in "abc"), "uia_life", "uia_place_programs"):
        was = (base / name / "answer.json").read_text(); one = json.loads(was)
        for cut in ({"среда собрана из": "x"}, {**one, "сверки": one["сверки"][:-1]}):
            (base / name / "answer.json").write_text(json.dumps(cut, ensure_ascii=False)); (base / "r.json").unlink(missing_ok=True)
            try: again(text); raise SystemExit("не остановился на задании, снятом не целиком: " + name)
            except AssertionError as e: assert "снято не целиком" in str(e) and name in str(e) and not (base / "r.json").exists(), e
        (base / name / "answer.json").write_text(was)
    bad = again({**text, "сверки": text["сверки"][:7]}); assert bad["все байты на месте"]["text"] == "не снято" and bad["не снято"] == ["text"] and not E.outcomes(bad)[20][1], "оборванное задание — не чужие байты"
    try: again({**text, "среда собрана из": "y"}); raise SystemExit("не остановился на другом коде")
    except AssertionError as e: assert "не тот код" in str(e), e
    try: again(text, lambda: "z"); raise SystemExit("не остановился: в плане другое дерево")
    except AssertionError as e: assert "не тот код" in str(e), e
    # отказала сама среда: в наборе — набор проигран, в жизни — «нет», в запуске — «нет» всему опыту; задание кончилось раньше, чем стенд измерил остальное
    bad = again({k: v for k, v in text.items() if k not in ("место", "чтение подряд", "чтение вразброс")} | {"сверки": [], "место": {}, "отказ среды": "pack: код 1"}); assert "text" in bad["наборы"]["всеядность"][1] and bad["наборы"]["всеядность"][0] == "не всеядна" and bad["все байты на месте"]["text"] == "нет" and bad["отказ среды"] == {"uia_place_text": "pack: код 1"} and not E.outcomes(bad)[20][1] and bad["решение"] == "среда даёт больше готового"
    for name, x in (("uia_life", {"среда собрана из": "x", "отказ среды": "упала, код 101", "жалобы среды": "ум: нет места"}), ("uia_place_programs", {**whole["programs"], "сверки": [], "место": {}, "чтение подряд": [], "чтение вразброс": [], "отказ среды": "сверка не кончилась в срок"}), ("uia_launch_b", {**raw(), "запуски": [], "отказ среды": "молчит"})):
        was = (base / name / "answer.json").read_text(); (base / name / "answer.json").write_text(json.dumps(x, ensure_ascii=False)); bad = again(text); (base / name / "answer.json").write_text(was)
        assert bad["жалобы среды"] == ({name: "ум: нет места"} if "life" in name else {}) and name in bad["отказ среды"] and (bad["решение"] == V.NONE and "состояния" not in bad if "launch" in name else bad["решение"] == V.NONE and bad["среда подвела"] == [f"{name}: {x['отказ среды']}"] and bad["все байты на месте"]["жизнь" if "life" in name else "programs"] == "нет"), bad
        assert "life" not in name or bad["жизнь"]["ответ"] == "нет" and "упала, код 101" in T.life(bad) and "среда отказала" in T.policies(bad)
        lost = {n for n, (seen, f) in E.outcomes(bad).items() if seen == "числа нет"}; assert lost == {"uia_life": {18, 19}, "uia_place_programs": {16, 17}}.get(name, set(range(2, E.N + 1))) and not E.outcomes(bad)[1 if "launch" in name else 20][1], lost
    # набор не скачался: задание ничего не измерило, и набор не снят — это не проигрыш среды и не чужие байты
    bad = again({"зерно": 1, "среда собрана из": "x", "жалобы среды": ""}); assert bad["наборы"]["всеядность"] == ["не решено", [], ["text"]] and bad["не снято"] == ["text"] and r["не снято"] == [] and bad["заданий"] == [10, 11] and bad["решение"] == r["решение"] and bad["среда подвела"] == [] and not E.outcomes(bad)[20][1]
    import shutil; shutil.rmtree(base / "uia_place_system"); bad = again(text); assert bad["наборы"]["всеядность"] == ["не всеядна", ["text"], ["system"]] and bad["заданий"] == [10, 11] and not E.outcomes(bad)[20][1]
    assert r["решение"] == "среда даёт больше готового" and r["жизнь"]["запусков"] == 91 and r["наборы"]["всеядность"][1] == ["text"]
print("разбор: выдуманные замеры — ответы те, что ждали")
