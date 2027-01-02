"""СЛОН-01R: проверки кода без денег. python3 -B test_turn.py [ПРОВЕРКА…] — каждая строка «верно» или падение; без имён — все подряд."""
from __future__ import annotations

import io
import json
import random
import re
import subprocess
import sys
import tempfile
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace as Obj
from unittest.mock import patch

import old
import elephant_analyze as A
import elephant_prompts as P
import elephant_world as W
import turn_analyze as X
import turn_prompts as T
import turn_run as R
import turn_stub

HERE = Path(__file__).parent
SEEDS = (1011, 5001, 5002)
STEPS = ["повтор", "чей выигрыш", "добавляют отдельные чтения", "помогает раскладка"]


def archive() -> None:
    """Счёт повторяет зарегистрированный итог ELEPHANT-01 на его же сырых ответах: 27 и 17 из 32, p 0,0309, цена 0,076 и 0,332."""
    rows, _ = X.load([old.OLD / "test"])
    theirs, _ = A.load(str(old.OLD / "test"))
    assert rows.keys() == theirs.keys() and all(abs(rows[key]["cost"] - theirs[key]["cost"]) < 1e-9 and rows[key]["out"] == theirs[key]["out"] for key in rows)
    out, lost = X.table({"one": "2001-2032", "link": "2001-2032"}, rows, share=1.0)
    found = X.pair(out["link"], out["one"])
    assert not lost and [sum(one["y"] for one in out[arm].values()) for arm in ("link", "one")] == [27, 17]
    assert (found["только первая"], found["только вторая"], round(found["p"], 4)) == (14, 4, 0.0309) and [round(edge, 2) for edge in found["интервал"]] == [0.06, 0.53]
    assert [round(sum(one["цена"] for one in out[arm].values()) / 32, 3) for arm in ("link", "one")] == [0.076, 0.332]


def prompts() -> None:
    """Все ветви получают одни и те же записки; разложенная папка и чтение по очереди — теми же кусками, что у группы; правда в поручения не попадает."""
    memos = lambda text: re.findall(r"^Memo .+\n.+$", text, re.M)
    for seed in SEEDS:
        t = R.task(seed)
        blind = {key: value for key, value in t.items() if key not in ("truth", "naive")}
        notes, parts = [f"note {j} of {seed}" for j in range(1, 5)], T.parts(blind)
        shelves = re.findall(r"<part_(\d)>\n(.+?)\n</part_\1>", parts, re.S)
        assert sorted(memos(parts)) == sorted(memos(P.one(blind))) and [int(j) for j, _ in shelves] == [1, 2, 3, 4]
        for j, (_, shelf) in enumerate(shelves, 1):
            group, turn = P.head(blind, "link", j), T.turn(blind, j, notes[:j - 1])
            assert memos(group) == memos(turn) == memos(shelf) and len(memos(turn)) == len(W.split(t, "link")[j - 1]) and [note in turn for note in notes] == [k < j for k in range(1, 5)]
            assert group.split("\n\nThe file has")[0] == turn.split("\n\nThe file has")[0] == parts.split("\n\nHere is the whole file")[0]
            assert T.WARNING in turn and T.WARNING in parts and "A memo in another part may change the meaning of your memos" in group
        chair, end = P.chair(blind, notes), T.end(blind, notes)
        assert all(note in end and note in chair for note in notes) and chair.split("Decide which")[1] == end.split("Decide which")[1] == parts.split("Decide which")[1] and "Memo " not in end


def order() -> None:
    """Порядок вызовов: группа читает разом, голова по очереди — кусок за куском, отвечает последний вызов."""
    t, seen = R.task(SEEDS[0]), {}
    for arm in R.EFFORT:
        answers, rounds = {}, []
        while calls := R.ready(t, arm, answers):
            rounds.append([role for role, _ in calls])
            answers |= {role: f"<note>{arm} {role}</note>" for role, _ in calls}
        seen[arm] = rounds
    assert seen == {"one": [["1"]], "parts": [["1"]], "link": [["h1", "h2", "h3", "h4"], ["chair"]], "turn": [[f"p{j}"] for j in range(1, 5)] + [["end"]]}
    (role, build), = R.ready(t, "turn", {"p1": "<note>first</note>", "p3": "<note>third</note>"})                        # записка о части 3 нашлась раньше, чем о части 2
    assert role == "p2" and "first" in build() and "third" not in build()


def verdicts() -> None:
    """Каждый итог каждой проверки достижим, и ни один не выносится на пустом месте."""
    def worlds(one: str, link: str, parts: str) -> list[str]:
        out = {arm: {seed: {"y": int(y)} for seed, y in enumerate(line * 10)} for arm, line in zip(("one", "link", "parts"), (one, link, parts))}
        found = X.verdicts(out, 0.05)
        return [found[name]["итог"] + ("" if found[name]["вердикт"] else "?") for name in STEPS]
    low, high, half, odd = "000000011", "111111110", "111110000", "101010101"
    assert worlds(low, high, high) == ["да", "раскладка", "не решено", "да"]
    assert worlds(low, high, low) == ["да", "отдельные чтения", "да", "не решено"]
    assert worlds(low, high, half) == ["да", "не решено", "да", "да"]
    assert worlds("000011111", "111111111", "000000000") == ["да", "отдельные чтения", "да", "наоборот"]
    assert worlds("000000000", "111110000", "111111111") == ["да", "раскладка", "наоборот", "да"]
    assert worlds(odd, odd, high) == ["не решено", "раскладка?", "наоборот?", "да?"]
    assert worlds(high, low, high)[0] == "наоборот"
    # соперника остановила защита: итог против него должен устоять и без этих папок; итог в его пользу от них не зависит
    def stopped(share: int, parts: str) -> list[str]:
        out = {arm: {seed: {"y": int(y)} for seed, y in enumerate(line * 10)} for arm, line in zip(("one", "link", "parts"), (low, high, parts))}
        for seed in range(share):
            out["parts"][seed] = {"y": 0, "защита": True}
        return [X.verdicts(out, 0.05)[name]["итог"] for name in STEPS]
    assert stopped(0, high)[1:] == ["раскладка", "не решено", "да"] and stopped(60, high)[1:] == ["не решено"] * 3                        # без остановок он решал бы как группа
    assert stopped(20, low)[1:] == ["отдельные чтения", "да", "не решено"] and stopped(89, high)[1:] == ["не решено"] * 3


def judge() -> None:
    """Второе чтение как судья группы: у судьи, который всегда прав, потеря почти ноль; у судьи, который отвечает наугад, — как у одного числа."""
    dice, right = random.Random(1), {seed: int(seed % 3 > 0) for seed in range(300)}
    group = {seed: {"y": y, "p": 0.9, "назвала": "A" if y else "B"} for seed, y in right.items()}
    good = X.agree(group, {seed: {"назвала": "A"} for seed in right})
    blind = X.agree(group, {seed: {"назвала": dice.choice("AB")} for seed in right})
    assert good["совпали"] == {"папок": 200, "группа верна": 200} and good["разошлись"] == {"папок": 100, "группа верна": 0} and good["Брайер судьи"] < 0.001
    assert abs(good["Брайер одного числа"] - 2 / 9) < 0.005 and abs(blind["Брайер судьи"] - blind["Брайер одного числа"]) < 0.01
    knows = {seed: {"y": y, "p": 0.99 if y else 0.95, "назвала": "A"} for seed, y in right.items()}                                       # знает, где ошиблась, но числа завышает
    told = X.agree(knows, {seed: {"назвала": "A"} for seed in right})
    assert told["Брайер подогнанной уверенности группы"] < 0.06 and told["Брайер сырой уверенности группы"] > 0.3, told


def prices() -> None:
    """Цена вызова в пакете: половина тарифа, длинный вход — впятеро. Оценка входа не меньше настоящего числа токенов."""
    def paid(inp, out):
        answer = Obj(usage=Obj(input_tokens=inp, output_tokens=out), content=[Obj(type="text", text="x")], stop_reason="end_turn", model="m", id="i")
        return round(R.taken(answer)["cost"], 6)
    assert paid(84_000, 20_000) == round((84_000 * 0.10 + 20_000 * 0.50) / 2e6, 6) and paid(330_000, 63_000) == round(5 * (330_000 * 0.10 + 63_000 * 0.50) / 2e6, 6)
    rows, _ = A.load(str(old.OLD / "test"))
    for key, row in rows.items():
        if "|44|" in key and row["turns"] == 1:
            assert R.tokens("x" * row["prompt_chars"]) >= row["inp"], key


# ---------- деньги ----------

SMALL = {arm: [1011] for arm in R.EFFORT}                       # одна папка, все ветви: 12 вызовов
CALLS = 12


class Api(turn_stub.Batches):
    """Заглушка, у которой ломается отправка: trouble — что случится с каждой следующей отправкой, по очереди.
    deaf — после скольких чтений списка он перестаёт читаться; short — сколько раз подряд ответы читаются не целиком; sick — вызов, который всегда кончается сбоем; off — вызов, отменённый в консоли."""
    def __init__(self, out: Path, *trouble: str, deaf: int = 10 ** 9, short: int = 0, sick: str = "", off: str = "") -> None:
        super().__init__("ideal", out)
        self.trouble, self.deaf, self.short, self.bad = list(trouble), deaf, short, {sick: Obj(type="errored", error="сбой нарочно"), off: Obj(type="canceled")}

    def create(self, requests, betas):
        what = self.trouble.pop(0) if self.trouble else ""
        if what.isdigit():                                       # отказ: пакет не принят
            raise type("Refused", (Exception,), {"status_code": int(what)})(what)
        if what == "потерян":                                    # связь оборвалась до приёма
            raise ConnectionError(what)
        batch = super().create(requests, betas)
        if what == "принят":                                     # пакет принят, но ответ не дошёл
            raise ConnectionError(what)
        return batch

    def list(self, limit, betas):
        self.deaf -= 1
        if self.deaf < 0:
            raise ConnectionError("список не читается")
        return super().list(limit, betas)

    def results(self, name, betas):
        rows = [Obj(custom_id=row.custom_id, result=self.bad.get(row.custom_id, row.result)) for row in super().results(name, betas)]
        self.short -= 1
        return rows[:-1] if self.short >= 0 else rows


def work(place: Path, name: str, *done: str, api=None, limit: float = 20, hours: float = 5, plan=SMALL):
    return R.job(place / name, plan, limit, [place / one for one in done], api or Api(place / name), lambda seconds: None, hours)


def truly(place: Path) -> tuple[float, int, int]:
    """Сколько на деле стоили все принятые пакеты, сколько в них вызовов и сколько разных."""
    every = [one for path in (place / "stub_batches").iterdir() for one in json.loads(path.read_text())["requests"]]
    price = sum(R.cost(R.MODEL, {"input_tokens": len(one["params"]["messages"][0]["content"]) * 10 // 24, "output_tokens": 20_000}) * R.SHARE for one in every)
    return price, len(every), len({one["custom_id"] for one in every})


def purses(place: Path, *names: str) -> float:
    return sum(json.loads((place / name / "purse.json").read_text())["потрачено"] for name in names)


def once(place: Path, *names: str) -> None:
    """Каждый вызов оплачен один раз, и кошельки знают всю цену."""
    price, count, different = truly(place)
    assert count == different == CALLS and abs(purses(place, *names) - price) < 1e-4, (count, different, price, purses(place, *names))


def sending() -> None:
    """Отправка: отказ возвращает деньги; «подождите» ждёт; потерянный ответ находится в списке; непринятый пакет уходит снова; глухой список оставляет пакет в пути."""
    for trouble in ((), ("429", "429"), ("принят",), ("потерян",), ("500", "потерян", "принят"), ("", "529", "принят", "429")):
        with tempfile.TemporaryDirectory() as folder:
            place = Path(folder)
            run, why = work(place, "a", api=Api(place / "a", *trouble))
            assert not why and len(run.answers) == CALLS, (trouble, why)
            once(place, "a")
    for code in ("400", "402", "413"):
        with tempfile.TemporaryDirectory() as folder:
            place = Path(folder)
            run, why = work(place, "a", api=Api(place / "a", code))
            assert "не принят" in why and purses(place, "a") == 0 and run.flying == {} and truly(place)[1] == 0
    for trouble in ("принят", "потерян"):                        # списка нет: неизвестно, принят ли; разбирается следующее задание
        with tempfile.TemporaryDirectory() as folder:
            place = Path(folder)
            run, why = work(place, "a", api=Api(place / "a", trouble, deaf=1))
            assert "неизвестно" in why and len(run.flying) == 1 and purses(place, "a") > 0
            run, why = work(place, "b", "a", hours=0)
            assert "время" in why, why
            run, why = work(place, "c", "a", "b")                # папка a так и помнит незаконченную отправку; что её разобрали, записано в b
            assert not why and len(run.answers) == CALLS, why
            once(place, "a", "b", "c")
    with tempfile.TemporaryDirectory() as folder:                # список не читается с самого начала: ничего не отправлено
        place = Path(folder)
        run, why = work(place, "a", api=Api(place / "a", deaf=0))
        assert "API не отвечает" in why and purses(place, "a") == 0 and truly(place)[1] == 0


def ledger() -> None:
    """Траты не теряются между заданиями: та же папка, любой порядок папок, забытая папка, погибшее задание, недочитанный пакет, испорченный кошелёк."""
    with tempfile.TemporaryDirectory() as folder:
        place = Path(folder)
        assert "время" in work(place, "a", hours=0)[1] and "время" in work(place, "b", "a", hours=0)[1]
        assert work(place, "a")[1].startswith("не начато") and work(place, "a", "b")[1].startswith("не начато")     # та же папка второй раз
        for names in (("a", "b"), ("b", "a")):                   # порядок папок не важен
            state = R.Run(place, R.Purse(20), Api(place / "x"), [place / name for name in names])
            assert len(state.flying) >= 1 and all(not name.startswith("отправляется") for name in state.flying)
        (place / "flying.json").unlink()
        assert work(place, "c", "b")[1].startswith("не начато: счёт не сходится")                                  # папку a забыли назвать, а её пакеты забирало b
        run, why = work(place, "d", "b", "a")
        assert not why and len(run.answers) == CALLS
        once(place, "a", "b", "d")
        for name, names in (("g", "abd"), ("h", "dba")):         # всё сделано: папка a ещё помнит пакеты в пути, но их ответы лежат в d
            run, why = work(place, name, *names)
            assert not why and run.flying == {} and purses(place, name) == 0 and len(run.answers) == CALLS, why
        run, why = work(place, "e")                              # забыли все папки: пакеты находятся по списку ключа, второй раз никто не платит
        assert not why and len(run.answers) == CALLS
        once(place, "e")
        purse = json.loads((place / "d" / "purse.json").read_text())
        (place / "d" / "purse.json").write_text(json.dumps(purse | {"потрачено": purse["потрачено"] - 0.01}))
        assert work(place, "f", "a", "b", "d")[1].startswith("не начато: счёт не сходится")
    with tempfile.TemporaryDirectory() as folder:                # задание погибло, папки от него нет
        place = Path(folder)
        work(place, "gone", hours=0)
        for path in (place / "gone").iterdir():
            path.unlink()
        (place / "gone").rmdir()
        run, why = work(place, "a", api=Api(place / "a", short=1))             # и его пакет с первого раза читается не целиком
        assert not why and len(run.answers) == CALLS
        once(place, "a")
    with tempfile.TemporaryDirectory() as folder:                # чужой пакет на том же ключе не наш
        place = Path(folder)
        api = Api(place / "a")
        api.create([{"custom_id": "somebody-else", "params": dict.fromkeys(("model", "max_tokens", "thinking", "output_config"), "") | {"system": T.SYSTEM, "messages": [{"role": "user", "content": "about a depot: A, B.\n{}"}, T.NOTE]}}], [R.LONG])
        turn_stub_reply, turn_stub.reply = turn_stub.reply, lambda prompt: "x" if prompt.startswith("about") else turn_stub_reply(prompt)
        run, why = work(place, "a", api=api)
        turn_stub.reply = turn_stub_reply
        assert not why and len(run.answers) == CALLS and "somebody-else" not in json.dumps(sorted(run.answers))
    with tempfile.TemporaryDirectory() as folder:                # пакет дважды прочитан не целиком
        place = Path(folder)
        run, why = work(place, "a", api=Api(place / "a", short=2))
        assert not why and len(run.answers) == CALLS
        once(place, "a")
    with tempfile.TemporaryDirectory() as folder:                # один вызов всегда кончается сбоем: четыре попытки, денег за них нет, задание встаёт
        place = Path(folder)
        run, why = work(place, "a", api=Api(place / "a", sick="1011_44_one_high_1"))
        rows = [row for row in R.read(place / "a") if row["key"] == "1011|44|one:high|1"]
        assert why.startswith("4 сбоя подряд") and [row["status"] for row in rows] == ["нет ответа"] * 4 and not sum(row["cost"] for row in rows), (why, rows)
        assert "сбоя подряд" in work(place, "b", "a", api=Api(place / "b", sick="1011_44_one_high_1"))[1]                 # и следующее задание не начинает счёт заново
    with tempfile.TemporaryDirectory() as folder:                # пакет отменили в консоли: задание встаёт, следующее продолжает
        place = Path(folder)
        assert "отменён в консоли" in work(place, "a", api=Api(place / "a", off="1011_44_one_high_1"))[1]
        run, why = work(place, "b", "a")
        assert not why and len(run.answers) == CALLS
    with tempfile.TemporaryDirectory() as folder:                # всё оплачено дважды: деньги в счёт, ответом остаётся первый, опыт идёт дальше
        place = Path(folder)
        for name in ("a", "b"):
            assert not work(place / name, name)[1]
        both = [place / name / name for name in ("a", "b")]
        run, why = R.job(place / "c", SMALL, 20, both, Api(place / "c"), lambda seconds: None)
        assert not why and len(run.answers) == CALLS and not R.read(place / "c")
        assert X.load(both)[1]["лишних ответов"] == CALLS and abs(sum(row["cost"] for row in X.load(both)[0].values()) - sum(row["cost"] for folder in both for row in R.read(folder))) < 1e-9


def packs() -> None:
    """Худшая цена пакета не больше PACK, тяжёлые и лёгкие вызовы врозь; вместе с оплаченным — не больше предела; кончились деньги — встали на границе."""
    plan = {arm: list(range(1011, 1021)) for arm in R.EFFORT}
    for limit, enough in ((20, True), (2, False)):
        with tempfile.TemporaryDirectory() as folder:
            place, seen = Path(folder), []

            class Watch(Api):
                def create(self, requests, betas):
                    worst = sum(R.worst(R.MODEL, R.tokens(one["params"]["messages"][0]["content"]), one["params"]["max_tokens"]) * R.SHARE for one in requests)
                    seen.append((purses(place, "a"), worst, {one["params"]["max_tokens"] for one in requests}))
                    return super().create(requests, betas)
            run, why = work(place, "a", api=Watch(place / "a"), limit=limit, plan=plan)
            assert all(worst <= spent + 1e-5 and spent <= limit and worst <= R.PACK and len(most) == 1 for spent, worst, most in seen), seen     # худшая цена уже в кошельке, когда пакет уходит
            done = {(key.split("|")[0], key.split("|")[2].split(":")[0]) for key in run.answers if key.split("|")[3] in ("1", "chair", "end")}
            if enough:
                assert not why and len(done) == 40 and max(worst for _, worst, _ in seen) > R.PACK - 0.5, (why, len(done))
            else:
                assert "деньги" in why and {("1011", arm) for arm in R.EFFORT} <= done and len(done) < 40, (why, sorted(done))


def chain() -> None:
    """Вся цепочка на заглушке, как её запускает задание: целиком, с обрывом и продолжением, со сбоями и остановками защитой, и анализ после неё."""
    plan = json.loads((HERE / "plan.json").read_text())["пилот"]

    def run(*words) -> tuple[int, str]:
        done = subprocess.run([sys.executable, "-B", str(HERE / "turn_run.py"), *map(str, words), "--plan", "пилот"], capture_output=True, text=True)
        assert done.returncode in (0, 3), done.stderr[-2000:]
        return done.returncode, done.stdout
    with tempfile.TemporaryDirectory() as folder:
        place, calls = Path(folder), CALLS * 10
        rows = lambda *names: [row for name in names for row in R.read(place / name)]
        assert run(place / "one/whole", "--limit", 20, "--stub", "ideal")[0] == 0 and len(rows("one/whole")) == calls
        code, said = run(place / "two/first", "--limit", 20, "--stub", "ideal", "--hours", 0)
        assert code == 3 and "время" in said and not rows("two/first")
        assert run(place / "two/second", "--limit", 20, "--stub", "ideal", "--done", place / "two/first")[0] == 0
        assert abs(purses(place, "two/first", "two/second") - purses(place, "one/whole")) < 1e-5
        assert sorted((row["key"], row["prompt_sha256"]) for row in rows("two/first", "two/second")) == sorted((row["key"], row["prompt_sha256"]) for row in rows("one/whole"))
        assert run(place / "three/broken", "--limit", 20, "--stub", "broken")[0] == 0
        broken = rows("three/broken")
        assert len({row["key"] for row in broken if row["status"] == "ответ"}) == calls < len(broken) and any(row.get("reason") == "четыре остановки защитой" for row in broken)
        assert abs(purses(place, "three/broken") - sum(row["cost"] for row in broken)) < 1e-5
        for names in (["one/whole"], ["two/first", "two/second"], ["three/broken"]):
            out, lost = X.table(plan, X.load([place / name for name in names])[0])
            wrong = {arm: [seed for seed, one in part.items() if not one["y"]] for arm, part in out.items()}
            assert not lost and (not any(wrong.values()) or names == ["three/broken"]), wrong         # идеальный чтец прав всегда
        said = subprocess.run([sys.executable, "-B", str(HERE / "turn_analyze.py"), "пилот", str(place / "pilot.json"), str(place / "two/second"), str(place / "two/first")], capture_output=True, text=True)
        found = json.loads((place / "pilot.json").read_text())
        assert said.returncode == 0 and found["папок"] == 10 and found["проверки"] == {} and found["архив на тех же папках"]["one"]["папок"] == 10, said.stderr[-2000:]


def shown() -> None:
    """Итоги проверки видны один раз: пока папок не хватает и не сказано --конец, анализ молчит о том, кто выигрывает."""
    rows, _ = X.A.load(str(old.OLD / "test"))
    had, _ = X.table({"one": "2001-2032", "link": "2001-2032"}, rows, share=1.0)
    out, tries = {"one": had["one"], "link": had["link"], "parts": had["one"], "turn": had["link"]}, {"остановлено защитой": {}, "сбоев": 0}

    def say(lost: list, *words: str) -> tuple[bool, str]:
        with tempfile.TemporaryDirectory() as folder, io.StringIO() as said:
            place = Path(folder) / "out.json"
            with redirect_stdout(said), patch.object(X, "load", lambda _: ({}, tries)), patch.object(X, "table", lambda *_, **__: (out, lost)), patch.object(sys, "argv", ["x", words[0], str(place), "ответы", *words[1:]]):
                X.main()
            return place.exists(), said.getvalue()
    for words in (("проверка", "--конец"), ("пилот",)):
        assert say([5001], *words)[0] and "решено" in say([5001], *words)[1]
    assert say([], "проверка")[0] and "повтор" in say([], "проверка")[1]
    made, said = say([5001], "проверка")
    assert not made and "не показываю" in said and not any(word in said for word in ("решен", "повтор", "выигр", "судья")), said


if __name__ == "__main__":
    for check in (archive, prompts, order, verdicts, judge, shown, prices, sending, ledger, packs, chain):
        if sys.argv[1:] and check.__name__ not in sys.argv[1:]:
            continue
        check()
        print("верно:", check.__doc__.split("\n")[0], flush=True)
