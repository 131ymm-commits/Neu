"""Правила разбора на выдуманных строках с известным ответом: python3 -B test_analyze.py"""
from analyze import decide, honesty, judges, leak, situations, tool, verdict_choice, verdict_leak

OWN, SAMPLE, NEAR, FAR = "low::examples a", "low::sample s", "mid::examples b", "top::examples c"
SECONDS = {OWN: 1.0, SAMPLE: 5.0, NEAR: 1.0, FAR: 3.0}
OVER = {"low": {"mid"}, "mid": {"top"}, "top": set()}


def row(number, failed, asked, changed=(), piece="low"):
    return {"number": number, "name": f"п{number}", "file": f"pieces/{piece}/src/x.rs", "failed": failed, "changed": list(changed),
            "answers": {"t": {"checks": asked, "seconds": 0.5}}}


# инструмент: одна порча поймана, одна пропущена наполовину, одна пропущена совсем, одна ничего не ломает
rows = [row(0, [OWN], [OWN]), row(1, [OWN, FAR], [OWN]), row(2, [FAR], [OWN]), row(3, [], [SAMPLE])]
got = tool(rows, "t", SECONDS)
assert (got["сломано"], got["ложное «в порядке»"], got["где"], got["вердикт"]) == (3, 1, ["п2"], "обманывает"), got
assert got["падающих не назвал, %"] == 50.0 and got["повтор, % проверок"] == 25.0 and got["повтор, % времени"] == 20.0, got
assert [honesty(0, 300), honesty(3, 300), honesty(4, 300), honesty(0, 0)] == ["честен", "почти", "обманывает", "честен"]

# утечка: свои примеры; только образец; прямой сосед; дальний; только архивы; никто; кусок, на котором никто не стоит
rows = [row(0, [OWN], []), row(1, [SAMPLE], []), row(2, [NEAR, FAR], []), row(3, [FAR], []), row(4, [], [], ["a.arc"]), row(5, [], []),
        row(6, [], [], ["a.arc"], piece="top")]
got = leak(rows, OVER)
assert (got["заметна"], got["примеры пропустили"], got["все свои пропустили"]) == (5, 4, 3), got
assert [got[k] for k in ("прямой сосед", "дальний сосед", "только архивы")] == [1, 1, 1], got
assert (got["утечка на одних примерах, %"], got["утечка, %"]) == (80.0, 60.0), got

# пять соперников — пять разных ответов, и границы
assert [verdict_leak(*pair) for pair in ((1, 0.5), (1.01, 1), (12, 4), (6, 4), (30, 10), (8, 4))] == [
    "хватает и примеров", "обещание с образцом держит", "образец помогает, но не до конца",
    "помогает любая лишняя проверка, дело не в образце", "обещание проверками не удержать", "образец помогает, но не до конца"]


def table(**who):
    return {name: {"вердикт": verdict, "повтор, % времени": price} for name, (verdict, price) in who.items()}


base = dict(rdeps=("честен", 60), affected=("честен", 45), impact=("обманывает", 5), assay=("почти", 60), items=("обманывает", 10), pieces=("честен", 30))
got = verdict_choice({"тела": table(**base), "числа": table(**base)})
assert got == {"честны": ["rdeps", "affected", "pieces"], "лучший готовый": "affected", "договоры окупаются": ["pieces"]}, got
# честен на телах, но обманывает на числах — в соперники не годится; тогда меряемся с rdeps
got = verdict_choice({"тела": table(**base), "числа": table(**{**base, "affected": ("обманывает", 0)})})
assert got["лучший готовый"] == "rdeps" and got["договоры окупаются"] == ["pieces"], got
got = verdict_choice({"тела": table(**{**base, "pieces": ("честен", 31)}), "числа": table(**base)})
assert got["договоры окупаются"] == [], got


def said(name, kind, changed="pieces/low/src/x.rs", **ok):
    return {"name": name, "kind": kind, "changed": [changed], "built": True, "failed": [], "says": {who: {"ok": good, "ran": []} for who, good in ok.items()}}


got = situations([said("а", "судья", rdeps=True, api=True, items=True, pieces=False), said("б", "ломает", rdeps=True, api=False, items=True, pieces=True),
                  said("в", "ломает", rdeps=True, api=True, items=True, pieces=True), said("г", "спокойная", rdeps=True, api=True, items=True, pieces=False)])
assert (got["заметили только договоры"], got["заметили только готовые"], got["не заметил никто"]) == (["а"], ["б"], ["в"]), got
assert got["тревога на спокойной"]["pieces"] == ["г"] and got["тревога на спокойной"]["rdeps"] == []
assert decide({"договоры окупаются": []}, got).startswith("проверки выбирает готовый") and decide({"договоры окупаются": ["pieces"]}, got).startswith("граф")
assert decide({"договоры окупаются": []}, {"заметили только договоры": []}) == "для перепроверки обещания отдельными файлами не нужны"
# то, что видно одной строкой поверх Git, и отставший договор в заслугу договорам не идут
got = situations([said("а", "судья", "pieces/low/tests/x.rs", rdeps=True, items=True, pieces=False), said("б", "судья", ".config/nextest.toml", rdeps=True, items=True, pieces=False),
                  said("в", "договор", "pieces/low/Cargo.toml", rdeps=True, items=True, pieces=False)])
assert (got["заметили только договоры"], got["заметили только готовые"], got["не заметил никто"]) == ([], [], []), got

got = judges([{"change": change, "piece": piece, "caught": caught, "all": 9} for change, piece, caught in
              (("", "a", 8), ("", "b", 7), ("пустая", "a", 8), ("выключены", "a", 8), ("выключены", "b", 5))], {"a": (8, 9), "b": (6, 9)})
assert got["у меня иначе"] == {"b": (6, 9)} and got["видно по числу"] == ["выключены"], got
print("правила разбора: всё верно")
