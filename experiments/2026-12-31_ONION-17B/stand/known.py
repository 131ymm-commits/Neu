"""Счёт на придуманных прогонах: что выйдет, известно заранее. Ни докера, ни моделей не нужно; код 1, если что-то не сошлось."""
from __future__ import annotations

import json
import random
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import lead  # noqa: E402
import tally  # noqa: E402
from purse import Purse  # noqa: E402

wrong = []


def must(good: bool, what: str) -> None:
    print("сошлось " if good else "НЕ СОШЛОСЬ", what, flush=True)
    if not good:
        wrong.append(what)


def made(prog: str, arm: str, path: list[list[float]], price: float, **more) -> tuple[dict, str, dict]:
    """Прогон и его плёнка: path — потрачено, доля открытых, доля закрытых; программа остаётся в последнем состоянии."""
    sides = ("открытые", "закрытые")
    row = {"программа": prog, "ветвь": arm, "повтор": 1, "конец": "предел цены прогона", "ошибка": None, "цена": price, "случаев": dict.fromkeys(sides, 1000), "верно": {side: 1000 * share for side, share in zip(sides, path[-1][1:])}, "куски": {"json": "своя копия"} if arm == tally.OURS else {}}
    records = [state for number, state in enumerate(path) if all(state[1] > one[1] for one in path[:number])]
    return row | more, f"{prog}-{arm}-1", {"состояния": [state[:2] for state in path], "рекорды": records}


def work(number: int, cheap: float = 1.0, better: float = 1.0, worse: float = 0.0, late: bool = False) -> tuple[list[list[float]], float]:
    """Работа над программой: через 5–13 центов всё собралось, потом пять правок по центу. cheap — во сколько раз дешевле каждый шаг, better — во сколько раз меньше промахов, worse — на сколько их больше, late — ещё один случай под самый конец."""
    first, share = (0.05 + 0.005 * number) * cheap, 0.5 + 0.02 * number
    missed = [(1 - share - 0.015 * step) * better + worse for step in range(6)]
    path = [[0.0, 0.0, 0.0]] + [[first + 0.01 * cheap * step, 1 - 0.8 * some, 1 - some] for step, some in enumerate(missed)]      # на закрытых случаях программа слабее, чем на открытых
    return path + ([[0.17, path[-1][1] + 0.001, path[-1][2] + 0.001]] if late else []), 0.175


def judged(ours, base: dict, spoil=lambda runs: None, digest: float = 1.28, count: int = 17) -> dict:
    """Семнадцать программ; ours — чем ветвь с базой отличается: одно на все программы или своё по номеру."""
    runs = [made(f"p{number:02}", arm, *work(number, **how)) for number in range(count) for arm, how in ((tally.OURS, ours(number) if callable(ours) else ours), (tally.BASE, base))]
    spoil(runs)
    return tally.test([row for row, _, _ in runs], digest, {who: film for _, who, film in runs})


def main() -> None:
    near = lambda one, other: abs(one - other) < 1e-9
    path = [[0.0, 0.1], [0.05, 0.4], [0.07, 0.3], [0.10, 0.6]]
    must(near(tally.road({"состояния": path}, 0.5), (0 * 0.1 + 0.05 * 0.3 + 0.10 * 0.1) / 0.5) and near(tally.road({"состояния": path}, 0.1), 0) and tally.road({"состояния": path}, 0.0) == 0, "деньги по дороге, посчитанные руками")

    half = judged({"cheap": 0.5}, {})
    must(half["вердикт"] == "да: дешевле на треть" and near(half["сравнение"]["денег по дороге во сколько раз"]["точка"], 0.5) and near(half["доля промахов"][tally.BASE], 0.265) and not half["провал: не вернее и не дешевле"], f"база удешевляет вдвое: {half['вердикт']}, {half['сравнение']['денег по дороге во сколько раз']['точка']:.3f}")
    late = judged({"cheap": 0.5, "late": True}, {})
    must(late["вердикт"] == "да: дешевле на треть" and late["сравнение"]["денег по дороге во сколько раз"]["точка"] < 0.51, f"то же, и один случай из тысячи прошёл под самый конец: {late['вердикт']}, {late['сравнение']['денег по дороге во сколько раз']['точка']:.3f}")
    back = judged({}, {"cheap": 0.5})
    must(back["вердикт"] == "нет" and near(back["сравнение"]["денег по дороге во сколько раз"]["точка"], 2) and back["провал: не вернее и не дешевле"], f"ветви переставлены: {back['вердикт']}, {back['сравнение']['денег по дороге во сколько раз']['точка']:.3f}")
    right = judged({"better": 0.5}, {})
    must(right["вердикт"] == "да: промахов вдвое меньше" and near(right["сравнение"]["промахов во сколько раз"]["точка"], 0.5), f"промахов вдвое меньше: {right['вердикт']}")
    same = judged({}, {})
    must(same["вердикт"] == "нет" and same["провал: не вернее и не дешевле"] and same["за те же деньги"]["база окупится через программ"] is None, f"ветви одинаковы: {same['вердикт']}, окупать нечего")
    worse = judged({"cheap": 0.5, "worse": 0.1}, {})
    one = worse["по программам"]["p00"]         # простая: 0,6 открытых к 5 центам и по 0,012 за правку; с базой — на 0,08 меньше и вдвое раньше. Общий счёт — последний счёт ветви с базой
    must(worse["вердикт"] == "нет" and worse["провал: не вернее и не дешевле"] and near(one["общий счёт"], 0.58) and near(one["по дороге"][tally.BASE], 0.05) and near(one["по дороге"][tally.OURS], (0.52 * 0.025 + 0.012 * (0.03 + 0.035 + 0.04 + 0.045 + 0.05)) / 0.58),
         f"вдвое дешевле, но промахов на 10 пунктов больше: {worse['вердикт']}, общий счёт первой программы {one['общий счёт']:.3f}")
    little = judged({"cheap": 0.8}, {})
    must(little["вердикт"] == "нет" and not little["провал: не вернее и не дешевле"], f"дешевле на пятую часть: {little['вердикт']}, но не провал")

    torn = judged(lambda number: {"better": 0.1, "cheap": 0.1} if number % 2 else {"worse": 0.25, "cheap": 1.9}, {})
    must(torn["вердикт"] == "не решено" and torn["сравнение"]["доля промахов, разница"]["точка"] > 0 and torn["сравнение"]["по дороге, разница"]["точка"] > 0 and not torn["провал: не вернее и не дешевле"], f"половине программ база помогает, половине мешает: {torn['вердикт']}, и это не провал")

    def ruin(runs: list) -> None:
        """Шесть программ с базой сломались под конец; лучшее их состояние осуждено по плёнке."""
        for at, (row, who, film) in enumerate(runs):
            if row["ветвь"] == tally.OURS and at < 12:
                runs[at] = row | {"верно": dict.fromkeys(row["верно"], 0)}, who, film | {"состояния": film["состояния"] + [[0.17, 0.0]], "приговор": {"верно": row["верно"], "случаев": row["случаев"], "промахи": {}, "кадр": 7}}

    ruined = judged({"cheap": 0.5}, {}, ruin)
    must(ruined["вердикт"] == half["вердикт"] and ruined["доля промахов"] == half["доля промахов"] and ruined["деньги по дороге"] == half["деньги по дороге"], f"сломались под конец, судят лучшее состояние: {ruined['вердикт']}")

    def apart(runs: list) -> None:
        """У трёх программ с базой плёнка пуста, а в прогоне всё собралось; у четвёртой разница — один пункт."""
        for at in (0, 2, 4):
            row, who, film = runs[at]
            runs[at] = row, who, {"состояния": [[0.0, 0.0]], "рекорды": [[0.0, 0.0, 0.0]], "расходится": [0.0, row["верно"]["открытые"] / 1000]}
        runs[6] = *runs[6][:2], runs[6][2] | {"расходится": [0.60, 0.61]}

    odd = judged({"cheap": 0.5}, {}, apart)
    must(odd["вердикт"] == half["вердикт"] and [line["по дороге"] is None for line in odd["по программам"].values()].count(True) == 3 and odd["доля промахов"] == half["доля промахов"], f"плёнка разошлась с прогоном: {odd['вердикт']}, деньги трёх программ не в счёт, промахи в счёт")

    def far(left: int):
        """Плёнка сошлась с прогоном только у стольких первых программ: у остальных денег по дороге нет."""
        def spoil(runs: list) -> None:
            for at in range(2 * left, len(runs), 2):
                row, who, film = runs[at]
                runs[at] = row, who, film | {"расходится": [0.0, row["верно"]["открытые"] / 1000]}
        return spoil

    nine, ten = (judged({"cheap": 0.5}, {}, far(count)) for count in (tally.LEAST - 1, tally.LEAST))
    must((nine["сравнение"]["программ с деньгами по дороге"], nine["вердикт"], ten["вердикт"]) == (9, "не решено", half["вердикт"]), f"денег по дороге меньше чем у десяти программ — «дешевле» не решается: {nine['вердикт']}")
    same, worse = (judged(how, {}, far(0)) for how in ({}, {"worse": 0.1}))
    must((same["сравнение"]["программ с деньгами по дороге"], same["деньги по дороге"][tally.OURS], same["вердикт"], worse["вердикт"], worse["провал: не вернее и не дешевле"]) == (0, None, "не решено", "нет", True), f"денег по дороге нет ни у кого: ветви одинаковы — {same['вердикт']}, с базой хуже — {worse['вердикт']}")

    few = judged({"cheap": 0.5}, {}, count=tally.LEAST - 1)
    must(few["вердикт"] == "не решено" and few["сравнение"]["по дороге, разница"]["до"] < 0 and judged({"cheap": 0.5}, {}, count=tally.LEAST)["вердикт"] == half["вердикт"], f"то же на {tally.LEAST - 1} программах: {few['вердикт']}")

    def lost(runs: list) -> None:
        """Плёнку первой программы с базой осудить не вышло."""
        runs[0] = *runs[0][:2], {"сбой": "RuntimeError"}

    gone = judged({"cheap": 0.5}, {}, lost)
    must(gone["вердикт"] == half["вердикт"] and gone["по программам"]["p00"]["по дороге"] is None and gone["доля промахов"] == half["доля промахов"], f"плёнку осудить не вышло: {gone['вердикт']}, деньги этой программы не в счёт, промахи в счёт")
    with tempfile.TemporaryDirectory() as held:
        paths = [Path(held, name) for name in ("a.json", "b.json", "c.json", "d.json")]
        for path, lines in zip(paths, ({"p": {"сбой": "первый"}, "q": {"состояния": 1}}, {"p": {"состояния": 2}}, {"p": {"сбой": "второй"}, "q": {"сбой": "третий"}}, {"p": {"состояния": 3}, "q": {"состояния": 4}})):
            path.write_text(json.dumps(lines))
        must(tally.films(paths) == {"p": {"состояния": 2}, "q": {"состояния": 1}}, "из нескольких судов по плёнке в счёт идёт первый удавшийся")

    def unused(left: int):
        """Куски в деле только у стольких первых программ; у первой из них — лишь в лучшем состоянии с плёнки."""
        def spoil(runs: list) -> None:
            for at, (row, who, film) in enumerate(runs):
                if row["ветвь"] == tally.OURS and at >= 2 * left:
                    runs[at] = row | {"куски": {}}, who, film
            row, who, film = runs[0]
            runs[0] = row | {"куски": {}}, who, film | {"приговор": {"верно": row["верно"], "случаев": row["случаев"], "куски": {"args": "позван из базы"}}}
        return spoil

    often, seldom = (judged({}, {}, unused(count), count=12) for count in (8, 7))
    must((often["куски в деле"]["программ"], often["куски в деле"]["где"]["p00"], often["линия закрывается"]) == (8, ["args"], True) and (seldom["куски в деле"]["программ"], seldom["линия закрывается"], seldom["провал: не вернее и не дешевле"]) == (7, False, True),
         f"линия закрывается, только если куски в деле у восьми программ: {often['куски в деле']['программ']} — да, {seldom['куски в деле']['программ']} — нет")
    must(not judged({}, {}, unused(7), count=10)["линия закрывается"], "и если целых пар только десять, семи мало")

    def stuck(left: int):
        """Ничего не заработало у обеих ветвей всех программ, кроме стольких первых."""
        def spoil(runs: list) -> None:
            for at in range(2 * left, len(runs)):
                row, who, film = runs[at]
                runs[at] = row | {"верно": {"открытые": 0, "закрытые": 0}}, who, film | {"состояния": [[0.0, 0.0]], "рекорды": [[0.0, 0.0, 0.0]]}
        return spoil

    nine, ten = (judged({"worse": 0.1}, {}, stuck(count), count=12) for count in (9, 10))
    must((nine["провал: не вернее и не дешевле"], nine["линия закрывается"], ten["провал: не вернее и не дешевле"], ten["линия закрывается"]) == (True, False, True, True) and "сдвинулись с места" in nine["что дальше"],
         f"у трёх программ из двенадцати за эти деньги не заработало ничего: {nine['что дальше']}")

    def still(runs: list) -> None:
        """У трёх программ ветвь с базой прошла только то, что проходит и пустая программа."""
        for at in (0, 2, 4):
            row, who, film = runs[at]
            runs[at] = row, who, film | {"состояния": [[0.0, 0.1]], "рекорды": [[0.0, 0.1, 0.0]]}

    for spoil, left in ((still, 12), (apart, 9)):
        seen = judged({"worse": 0.1}, {}, spoil, count=12)
        must((seen["провал: не вернее и не дешевле"], seen["линия закрывается"], seen["сравнение"]["программ с деньгами по дороге"], seen["сравнение"]["программ, где обе ветви сдвинулись с места"]) == (True, False, left, 9) and "сдвинулись с места" in seen["что дальше"],
             f"{spoil.__doc__.split(';')[0]} Сдвиг виден у девяти — линия не закрывается")
    must(not little["линия закрывается"], "«нет» без провала линию не закрывает")
    # что дальше: после данных этого не толкуют
    words = {(what, much): judged(how, {}, unused(much), count=12)["что дальше"] for what, how in (("да", {"cheap": 0.5}), ("провал", {}), ("нет", {"cheap": 0.8})) for much in (8, 7)}
    must([line.partition(";")[0].partition(":")[0] for line in words.values()] == ["помогает база вместе с просьбой строить из готового", "выигрыш есть, но базе его не приписываю", "линия закрывается", "линия не закрывается", "назначенного выигрыша за эти деньги не видно", "назначенного выигрыша за эти деньги не видно"]
         and words["нет", 7].endswith("их в программах мало") and "мало" not in words["нет", 8] and torn["что дальше"] == "без нового слова автора денег не трачу", f"что дальше: {words}")

    def broke(runs: list) -> None:
        runs[8] = runs[8][0] | {"конец": "кошелёк"}, *runs[8][1:]
        runs[11] = runs[11][0] | {"конец": "сбой стенда"}, *runs[11][1:]

    less = judged({"cheap": 0.5}, {}, broke)
    must(less["пар"] == 15 and less["вердикт"] == half["вердикт"], f"оборванный прогон уносит и свою пару: пар {less['пар']}")
    try:
        tally.test([made("p", arm, *work(0))[0] for arm in (tally.OURS, tally.BASE)], 1, {})
        told = False
    except SystemExit as error:
        told = "p-" in str(error)
    must(told, "без суда по плёнке вердикта нет")

    # остановка после первых четырёх: мало кусков и мало целых прогонов — разные исходы
    with tempfile.TemporaryDirectory() as held:
        first, said = tally.planned("первые"), []
        for number, ends in enumerate(("+---", "++--", "!!!!", "+!--", "-!--", "--!!", "+--!")):       # кусок в деле, без куска, сорвался
            for prog, end in zip(first, ends):
                folder = Path(held, str(number), f"{prog}-kit-1")
                folder.mkdir(parents=True)
                (folder / "run.json").write_text(json.dumps({"программа": prog, "ветвь": "kit", "повтор": 1, "конец": "сбой API" if end == "!" else "модель закончила", "куски": {"json": "x"} if end != "-" else {}}))
            done = subprocess.run([sys.executable, "-B", str(HERE / "tally.py"), "used", str(Path(held, str(number))), "--least", "2"], capture_output=True, text=True)
            said.append((done.returncode, (done.stdout.splitlines()[1:] or [""])[0].partition(":")[0], [prog for prog in first if prog in done.stdout.partition("без целого прогона остались")[2]] == [prog for prog, end in zip(first, ends) if end == "!"]))
        few, fell = (4, "ОСТАНОВКА"), (4, "ОСТАНОВКА ИЗ-ЗА СРЫВОВ")
        must([line[:2] for line in said] == [few, (0, ""), fell, fell, few, fell, fell] and all(line[2] for line in said if line[:2] == fell), f"остановка: мало кусков или мало целых прогонов: {[line[:2] for line in said]}")

    # очередь: предел 1,2 доллара и по 0,25 на прогон — кошелёк не обрывает никого, места тратится столько, сколько есть
    def queue(limit: float, count: int, price, until: float = float("inf")) -> tuple[list[str], list[str], float]:
        purse, done, skipped, draw = Purse(limit), [], [], random.Random(f"{limit}/{count}")
        turn, costs = lead.Turn(purse, 0.27, until), [price(draw) for _ in range(count)]

        def one(number: int) -> None:
            who = f"p{number}-kit-1"
            if turn.come(who):
                skipped.append(who)
                return
            try:
                for _ in range(5):
                    purse.hold(costs[number] / 5, who)
                    time.sleep(0.001)
                    purse.settle(costs[number] / 5, costs[number] / 5, who, "вызов")
                done.append(who)
            finally:
                turn.gone(who)
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(one, range(count)))
        return done, skipped, purse.spent
    full = [queue(limit, count, lambda draw: 0.266) for limit, count in ((1.2, 4), (1.0, 4), (5.2, 20), (5.6, 20), (0.2, 3))]
    must([(len(done), len(skipped)) for done, skipped, _ in full] == [(4, 0), (3, 1), (19, 1), (20, 0), (0, 3)], f"очередь: каждый начатый прогон доходит до своего предела: {[(len(done), len(skipped), round(spent, 3)) for done, skipped, spent in full]}")
    some = [queue(1.0 + number / 20, 12, lambda draw: draw.uniform(0.02, 0.266)) for number in range(20)]
    must(all(len(done) + len(skipped) == 12 and (not skipped or 1.0 + number / 20 - spent < 0.27) for number, (done, skipped, spent) in enumerate(some)), f"очередь: пропущено, только если денег не осталось и на один прогон: {[(len(done), len(skipped)) for done, skipped, _ in some]}")
    late = queue(9, 5, lambda draw: 0.1, until=0)
    must((late[0], len(late[1]), late[2]) == ([], 5, 0), "очередь: срок вышел — не начинается ни один")

    # что ставить после прежних папок
    with tempfile.TemporaryDirectory() as held:
        for name, end in {"one/a-kit-1": "модель закончила", "one/b-kit-1": "сбой API", "one/c-kit-1": "кошелёк", "two/c-kit-1": None, "one/d-kit-1": "сбой стенда", "two/d-kit-1": "отказ модели"}.items():
            folder = Path(held, name)
            folder.mkdir(parents=True)
            if end:                     # None — упал сам стенд, записи run.json нет
                (folder / "run.json").write_text(json.dumps({"конец": end}))
        every = [(prog, arm, 1) for prog in "abcde" for arm in ("kit", "crates")]
        left = lead.rest(every, [Path(held, name) for name in ("one", "two", "never")])
        must([prog + "-" + arm for prog, arm, _ in left] == ["a-crates", "b-kit", "b-crates", "d-crates", "e-kit", "e-crates"] and lead.rest(every, []) == every, f"удавшееся не повторяется, сорванное — один раз, дважды сорвавшаяся программа выбывает: {left}")

    # окупаемость: простая кончает с 0,6 и 0,8 верного за 15 центов, с базой то же готово к 10 центам — по пяти центов на программу
    rows = [made("a", "crates", [[0, 0, 0], [0.04, 0.1, 0.2], [0.12, 0.5, 0.6]], 0.15), made("b", "crates", [[0, 0, 0], [0.08, 0.9, 0.8]], 0.15), made("a", "kit", [[0, 0, 0], [0.05, 0.4, 0.5], [0.095, 0.7, 0.8]], 0.15), made("b", "kit", [[0, 0, 0], [0.045, 0.4, 0.7], [0.099, 0.9, 0.8]], 0.15)]
    for digest, times, left in ((0.4, 20, 1.0), (0.1, 5, 0.2)):
        seen = tally.test([row for row, _, _ in rows], digest, {who: film for _, who, film in rows})["за те же деньги"]
        must(seen["база окупится через программ"] == times and near(seen["промахи с базой, если её цену вычесть из денег программы"]["база на 2 программ"], left) and near(seen["промахи простой ветви в конце"], 0.3), f"база за {digest} доллара окупится через {seen['база окупится через программ']} программ")
    line = seen["промахи по мере трат"]
    must(near(line["0.04"]["crates"], 0.9) and near(line["0.04"]["kit"], 1) and near(line["0.05"]["kit"], 0.4) and near(line["0.10"]["kit"], 0.2) and near(line["0.12"]["crates"], 0.3), f"промахи по мере трат: {line['0.05']}, {line['0.10']}")
    # в папке стенда ONION-01 есть файлы с теми же именами: стенд обязан брать свои
    strange = {name: module.__file__ for name, module in sys.modules.items() if (HERE / f"{name}.py").exists() and Path(module.__file__).resolve() != HERE / f"{name}.py"}
    must("total" in sys.modules and not strange, f"модули стенда — из его папки; чужие: {strange}")
    # второе звено основного прогона — настоящий lead.py, как его зовёт main.sh: всё удалось с первого раза, повторять нечего, предел — без денег первого звена
    with tempfile.TemporaryDirectory() as folder:
        place = Path(folder)
        for prog in tally.planned()[:4]:
            (place / "first" / f"{prog}-kit-1").mkdir(parents=True)
            (place / "first" / f"{prog}-kit-1" / "run.json").write_text('{"конец": "модель закончила"}')
        (place / "first" / "purse.json").write_text('{"потрачено": 1.0, "строки": []}')
        (place / "programs.json").write_text("{}")
        done = subprocess.run([sys.executable, "-B", str(HERE / "lead.py"), "write", str(place / "first2"), "--on", "первые", "--arms", "kit", "--repeats", "1", "--limit", "1.8", "--kit", str(place), "--stub", "cat", "--done", str(place / "first")], capture_output=True, text=True)
        must(not done.returncode and "прогонов 0, предел 0.8000" in done.stdout, f"второе звено после удачного первого: {done.stdout.splitlines()[:1]} {done.stderr[-300:]}")
    sys.exit(bool(wrong))


if __name__ == "__main__":
    main()
