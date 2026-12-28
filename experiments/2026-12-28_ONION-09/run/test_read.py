"""Правила чтения на крайних случаях: python3 -B run/test_read.py"""
import json, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from read import changed, cost, failed, judged, one, read, shared, stands
assert (shared(20), shared(15), shared(14)) == ("один слой на всех возможен, если программы править",) * 2 + ("для группы",)
assert [cost(x) for x in (None, 0, 50, 51, 150, 151)] == ["цена не измерена", "мелкая", "мелкая", "заметная", "заметная", "крупная"]
assert (changed(1, 100), changed(2, 100), changed(0, 0)) == (False, True, None)
assert judged(0, 0) == "судья не измерен" and judged(1, 2) == "программа работает как прежде" and judged(2, 5) == "уцелело проверок"
assert failed(5, 0) and not failed(6, 3) and failed(6, 4) and failed(0, 0)
p = lambda a, r, f: {"добавлено": a, "убрано": r, "файлов": f}
turn = lambda code, tests, errors=0, only=0, bad=(), copies=None: {"код": {"код": code, "ошибок": errors, "ревизий craft-libs в сборке": 1, **({"свои копии кусков слоя": copies} if copies else {})}, "проверки": {"код": tests}, "ошибок только в проверках": only, "запрещённое": list(bad), "цена": {"код": p(3, 2, 1), "проверки": p(1, 1, 1), "зависимости": p(1, 0, 1)}}
assert stands(turn(0, 0)) and not stands(turn(0, 101)) and not stands(turn(101, 101)) and not stands(turn(0, 0, bad=["x"]))
row = one({1: turn(101, 101, 2, 1), 2: turn(0, 0, copies={"egui-wgpu": {"подтянуто": [10, 4]}})}, 5, None)
assert (row["стоит"], row["кругов"], row["ошибок по кругам"], row["ошибок всего"], row["строк"], row["из них в проверках"], row["строк в зависимостях"], row["строк слияния"]) == (True, 2, [5, 3, 0], 8, 7, 2, 1, 14), row
assert one({0: turn(101, 101, 4), 1: turn(0, 0)}, 99, None)["ошибок по кругам"] == [4, 0]                 # свой круг 0 главнее списка ONION-07
compare = {"проверок, проходящих на своей": 50, "сломались": 1, "исчезли": 0, "то так, то эдак": 0, "какие сломались": ["x"]}
with tempfile.TemporaryDirectory() as d:
    d = Path(d); put = lambda name, it: ((d / name).parent.mkdir(parents=True, exist_ok=True), (d / name).write_text(json.dumps(it)))
    assert read(d, {}, ["a"] * 8)["пункт 2"] == "цена не измерена" and read(d, {}, ["a"] * 8)["провал"] and read(d, {}, ["a"] * 8)["пункт 4"] == "судья не измерен"      # переведённых нет
    put("onion09_craft_anything/move1.json", turn(0, 0)); put("onion09_fontcraft/move1.json", turn(0, 0)); put("onion09_gridcraft/move1.json", turn(101, 101, 1))
    put("onion09_tests_craft_anything/tests.json", {"своя": {"доля": "1/1", "не прошли оба раза": 0}, "сравнение": compare, "судья": {"замечена": True, "проверок": 9, "покраснели и во второй раз": ["x"]}})
    put("onion09_tests_fontcraft/tests.json", {"своя": {"не собрались": {}}, "общая": {}, "судья": {"пакеты": ["p"], "не измерено": ["не собралась"]}})
    r = read(d, {"fontcraft": 1, "gridcraft": 1}, ["a"] * 8)
    assert (r["переведены"], r["стоят всего"], r["медиана строк"], r["сравнены"], r["сломалось"], r["проходило"], r["пункт 3, поведение изменилось"], r["судья"], r["провал"]) == (["fontcraft", "craft-anything"], 10, 7, ["craft-anything"], 1, 50, ["craft-anything"], {"craft-anything": True}, True), r
print("верно")
