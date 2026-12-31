"""Правила разбора на выдуманных строках с известным ответом: python3 -B test_analyze.py"""
from analyze import agreed, honesty, judges, leak, needless, outcome, read, situations, told, tool, verdict_choice, verdict_leak, whole_list
from checks import ASKED
from expect import unread
from stand import Stand

OWN, SAMPLE, NEAR, FAR = "low::examples a", "low::sample s", "mid::examples b", "top::examples c"
SECONDS = {OWN: 1.0, SAMPLE: 5.0, NEAR: 1.0, FAR: 3.0}
OVER = {"low": {"mid"}, "mid": {"top"}, "top": set()}


def row(number, failed, asked, changed=(), piece="low"):
    return {"number": number, "name": f"п{number}", "file": f"pieces/{piece}/src/x.rs", "built": True, "failed": failed, "changed": list(changed), "shaky": [],
            "answers": {"t": {"checks": asked, "seconds": 0.5}}}


def refused(act, *args) -> bool:
    try:
        act(*args)
    except SystemExit:
        return True
    return False


# инструмент: одна порча поймана, одна пропущена наполовину, одна пропущена совсем, одна ничего не ломает
rows = [row(0, [OWN], [OWN]), row(1, [OWN, FAR], [OWN]), row(2, [FAR], [OWN]), row(3, [], [SAMPLE])]
got = tool(rows, "t", SECONDS)
assert (got["сломано"], got["ложное «в порядке»"], got["где"], got["вердикт"]) == (3, 1, ["п2"], "обманывает"), got
assert got["падающих не назвал, %"] == 50.0 and got["повтор, % проверок"] == 25.0 and got["повтор, % времени"] == 20.0, got
assert [honesty(0, 300), honesty(3, 300), honesty(4, 300), honesty(0, 0)] == ["честен", "почти", "обманывает", "честен"]
# среднее не прячет кусок, где инструмент врёт всегда: у low один промах из трёх, у mid один из одного
got = tool([*rows, row(4, [FAR], [], piece="mid")], "t", SECONDS)
assert got["худший кусок"] == ["mid", 1, 1] and tool(rows[:2], "t", SECONDS)["худший кусок"] is None, got

# утечка: свои примеры; только образец; прямой сосед; дальний; только архивы; никто; кусок, на котором никто не стоит
rows = [row(0, [OWN], []), row(1, [SAMPLE], []), row(2, [NEAR, FAR], []), row(3, [FAR], []), row(4, [], [], ["a.arc"]), row(5, [], []),
        row(6, [], [], ["a.arc"], piece="top")]
got = leak(rows, OVER)
assert (got["заметна"], got["примеры пропустили"], got["все свои пропустили"]) == (5, 4, 3), got
assert [got[k] for k in ("прямой сосед", "дальний сосед", "только архивы")] == [1, 1, 1], got
assert (got["утечка на одних примерах, %"], got["утечка, %"], got["добавили бы соседи, %"], got["видят только архивы, %"]) == (80.0, 60.0, 40.0, 20.0), got
assert [verdict_leak(*pair) for pair in ((1, 0.5), (1.01, 1), (12, 1.01), (30, 9.99), (30, 10))] == [
    "хватает и примеров", "со сверкой на многих входах обещание держит", "обещание держит не до конца", "обещание держит не до конца", "обещание проверками не удержать"]


def table(**who):
    return {name: {"сломано": 300, "ложное «в порядке»": 3 * (false or 0), "ложное, %": false, "худший кусок": ["low", 3 * (false or 0), 300], "повтор, % времени": time, "повтор, % проверок": count}
            for name, (false, time, count) in who.items()}


base = dict(own=(3, 10, 10), near=(1, 30, 30), rdeps=(0, 60, 60), affected=(0, 20, 20), impact=(90, 5, 5), pieces=(1, 30, 30))


def choice(bodies=(), numbers=()):
    return verdict_choice({"тела": table(**{**base, **dict(bodies)}), "числа": table(**{**base, **dict(numbers)})})


got = choice()
assert got == {"честны": ["rdeps", "affected"], "можно верить": ["near", "rdeps", "affected", "pieces"], "правило": "near", "вместо правила": ["affected"],
               "отменили числа": {},
               "запас до границы, порч": {"тела": {"own": -6, "near": 0, "rdeps": 3, "affected": 3, "impact": -267, "pieces": 0},
                                          "числа": {"own": 21, "near": 27, "rdeps": 30, "affected": 30, "impact": -240, "pieces": 27}}}, got
assert outcome(got) == "после правки — проверки куска и прямых соседей; вместо правила годится affected", outcome(got)
# на числах прощаем до 10 %, но слепоту — нет
assert choice(numbers={"near": (10, 30, 30)})["правило"] == "near" and choice(numbers={"near": (10.01, 30, 30)})["правило"] == "rdeps"
assert choice(bodies={"near": (1.01, 30, 30)})["правило"] == "rdeps" and choice(bodies={"own": (1, 10, 10)})["правило"] == "own"
assert choice(numbers={"own": (None, 10, 10)}, bodies={"own": (1, 10, 10)})["правило"] == "own"
# правило, которое прошло по телам и споткнулось на числах, отменено не молча
got = choice(bodies={"own": (0, 10, 10)}, numbers={"own": (11, 10, 10)})
assert got["правило"] == "near" and got["отменили числа"] == {"own": [33, 300, ["low", 33, 300]]}, got
assert "прошло бы и «только свой кусок», отменили числа: мимо 33 из 300, больше всего в low" in outcome(got), outcome(got)
# на треть дешевле — и по времени, и по числу проверок
assert choice(bodies={"affected": (0, 21, 20)})["вместо правила"] == [] == choice(bodies={"affected": (0, 20, 21)})["вместо правила"]
# рядом с дешёвым правилом «инструмента нет» — устройство пробы, рядом с дорогим — находка
assert outcome(choice(bodies={"affected": (0, 21, 20)})).endswith("инструмента выгоднее правила нет, но при таком правиле ему и негде было выиграть")
assert outcome(choice(bodies={"near": (2, 30, 30), "pieces": (2, 30, 30), "affected": (0, 41, 41)})) == "после правки — проверки всех, кто стоит на куске; инструмента выгоднее правила нет"


def said(name, kind, changed="pieces/low/src/x.rs", **ok):
    return {"name": name, "kind": kind, "changed": [changed], "built": True, "failed": [], "says": {who: {"ok": good, "ran": [], "seconds": 2.0 + len(name)} for who, good in ok.items()}}


# договоры сравниваются ровно с предложением (правило, Git, подпись): заслуга cargo-affected в «а» предложению не идёт
got = situations([said("а", "судья", near=True, affected=False, signature=True, items=True, pieces=False), said("б", "ломает", near=True, affected=True, signature=False, items=True, pieces=False),
                  said("в", "ломает", near=True, affected=True, signature=True, items=True, pieces=True), said("г", "спокойная", near=True, affected=True, signature=True, items=True, pieces=False)], "near")
assert (got["предложение пропустило"], got["заметили только договоры"], got["не заметил никто"]) == (["а", "в"], ["а"], ["в"]), got
assert got["лишняя тревога"]["pieces"] == ["г"] and got["лишняя тревога"]["near"] == []
assert got["секунд на перемену, со сборкой"] == dict.fromkeys(("near", "affected", "signature", "items", "pieces"), 3.0), got
# то, что видно одной строкой поверх Git, и отставший договор в заслугу договорам не идут
got_git = situations([said("а", "судья", "pieces/low/tests/x.rs", near=True, signature=True, items=True, pieces=False), said("б", "судья", ".config/nextest.toml", near=True, signature=True, items=True, pieces=False),
                      said("в", "договор", "pieces/low/Cargo.toml", near=True, signature=True, items=True, pieces=False)], "near")
assert (got_git["предложение пропустило"], got_git["заметили только договоры"], got_git["не заметил никто"]) == ([], [], []), got_git
one = row(0, [FAR], [])
one["answers"] = {"near": {"checks": [OWN, NEAR]}, "pieces": {"checks": [NEAR, OWN]}}
assert not needless([one], got)["верно"] and needless([one], got_git)["верно"]
one["answers"]["pieces"] = {"checks": [OWN]}
assert needless([one], got_git)["hashloom «по кускам» выбрал не то, что кусок и прямые соседи"] == ["п0"]


# дрожь: упавшей считается проверка, упавшая оба раза
class Twice(Stand):
    def __init__(self, *said):
        self.answers = list(said)

    def truth(self):
        return self.answers.pop(0)


assert Twice({"а": False, "б": True, "в": False}, {"а": False, "б": False, "в": True}).truth_twice() == ({"а": False, "б": True, "в": True}, ["б", "в"])
assert Twice(None, None).truth_twice() == (None, []) and Twice(None, {}).truth_twice() == (None, ["сборка"]) == (None, Twice({}, None).truth_twice()[1])


# сомнительное: разошлись два прогона, разошлись части (каждую сотую порчу считают все), упало то, что от куска не зависит
def spoiled(number, shaky=(), failed=(OWN,), changed=(), asked=lambda who: [OWN, NEAR], genre="X"):
    return {**row(number, list(failed), [], changed), "shaky": list(shaky), "genre": genre, "answers": {who: {"checks": asked(who), "seconds": 1} for who in ASKED}}


def doubt(*copies):
    return agreed([*(spoiled(number) for number in range(99)), *copies])[1]


assert doubt(spoiled(99)) == {} and doubt(spoiled(99, [NEAR])) == {"п99": [NEAR]} == doubt(spoiled(99), spoiled(99, [NEAR]))
assert doubt(spoiled(99), spoiled(99, failed=[OWN, NEAR])) == {"п99": [NEAR]} and doubt(spoiled(99), spoiled(99, changed=["a.arc"])) == {"п99": ["a.arc"]}
assert doubt(spoiled(99, failed=[OWN, FAR])) == {"п99": [FAR]} and doubt({"number": 99, "name": "п99", "built": False, "shaky": []}) == {}
# больше 1 % порч, сборка через раз, другой ответ инструмента — отказ
assert refused(doubt, spoiled(99, [NEAR]), spoiled(98, [NEAR])) and refused(doubt, spoiled(99, ["сборка"])) and refused(doubt, spoiled(99), spoiled(99, asked=lambda who: [OWN]))
assert not refused(whole_list, "", [2, 1], [1, 2]) and refused(whole_list, "", [1], [1, 2]) and refused(whole_list, "", [1, 1, 2], [1, 2])
one = spoiled(99, failed=[OWN, FAR], changed=["a.arc", "b.arc"])
assert [(got["failed"], got["changed"]) for got in (told(one, {"п99": [FAR, NEAR, "b.arc", "c.arc"]}, fell) for fell in (False, True))] == [
    ([OWN], ["a.arc"]), (sorted([OWN, NEAR, FAR]), ["a.arc", "b.arc", "c.arc"])] and told(one, {}, True) == one


# четыре дрожащие порчи из шестисот переворачивают итог, и это видно
def by_tool(who):
    return {"own": [OWN], "near": [OWN, NEAR]}.get(who, [OWN, NEAR, FAR])


rows, shook = agreed([*(spoiled(n, failed=[OWN] * (n < 346), asked=by_tool) for n in range(586)), spoiled(586, genre="Number", asked=by_tool),
                      *(spoiled(n, [FAR], [], asked=by_tool) for n in range(587, 591))])
passed, fell = (read([told(row, shook, fell) for row in rows], SECONDS, OVER) for fell in (False, True))
assert len(shook) == 4 and passed["решение о выборе"]["правило"] == "own" and fell["решение о выборе"]["правило"] == "rdeps" and passed["итог"] != fell["итог"]

got = judges([{"change": change, "piece": piece, "caught": caught, "all": 9} for change, piece, caught in
              (("", "a", 8), ("", "b", 7), ("пустая", "a", 8), ("выключены", "a", 8), ("выключены", "b", 5))], {"a": (8, 9), "b": (6, 9)})
assert got["у меня иначе"] == {"b": (6, 9)} and got["видно по числу"] == ["выключены"], got
# не вышел контроль — итог не читается
YES, NO = ("да", lambda r, e: True), ("нет", lambda r, e: False)
assert unread({}, {}, [YES]) == "" and unread({}, {}, [YES, NO]).startswith("ИТОГ НЕ ЧИТАЕТСЯ") and unread({}, {}, [YES, NO]).endswith("Не вышло: нет")
print("правила разбора: всё верно")
