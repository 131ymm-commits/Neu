"""СЛОН-01R: проверки кода без денег. python3 -B test_turn.py — каждая строка «верно» или падение."""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace as Obj

import old
import elephant_analyze as A
import elephant_prompts as P
import elephant_world as W
import turn_analyze as X
import turn_prompts as T
import turn_run as R
from purse import Purse

HERE = Path(__file__).parent
SEEDS = (1011, 5001, 5002)


def archive() -> None:
    """Счёт повторяет зарегистрированный итог ELEPHANT-01 на его же сырых ответах: 27 и 17 из 32, p 0,0309, цена 0,076 и 0,332."""
    rows, _ = A.load(str(old.OLD / "test"))
    out = {"one": {}, "link": {}}
    for seed in W.parse_seeds("2001-2032"):
        t = W.make(seed, fill=R.FILL, **R.WORLD)
        for arm in out:
            calls = [rows[f"{seed}|44|{arm}:{R.EFFORT[arm]}|{role}"] for role in T.roles(arm)]
            out[arm][seed] = A.judge(t, P.parse_answer(calls[-1]["result"], t["sites"])) | {"цена": sum(call["cost"] for call in calls)}
    found = X.pair(out["link"], out["one"])
    assert [sum(one["y"] for one in out[arm].values()) for arm in ("link", "one")] == [27, 17]
    assert (found["только первая"], found["только вторая"], round(found["p"], 4)) == (14, 4, 0.0309) and [round(edge, 2) for edge in found["интервал"]] == [0.06, 0.53]
    assert [round(sum(one["цена"] for one in out[arm].values()) / 32, 3) for arm in ("link", "one")] == [0.076, 0.332]


def prompts() -> None:
    """Голова по очереди получает те же куски, что группа; видит все прежние записки и только их; правда в поручения не попадает."""
    for seed in SEEDS:
        t = R.task(seed)
        blind = {key: value for key, value in t.items() if key != "truth"}
        notes = [f"note {j} of {seed}" for j in range(1, 5)]
        for j in range(1, 5):
            group, turn = P.head(blind, "link", j), T.turn(blind, "link", j, notes[:j - 1])
            memos = lambda text: re.findall(r"^Memo .+\n.+$", text, re.M)
            assert memos(group) == memos(turn) and len(memos(turn)) == len(W.split(t, "link")[j - 1]) and [note in turn for note in notes] == [k < j for k in range(1, 5)]
            tail = [text[text.rindex("Memo "):].split("\n\n", 1)[1] for text in (group, turn)]
            assert group.split("\n\nThe file has")[0] == turn.split("\n\nThe file has")[0] and tail[0] != tail[1]
        together = sorted(int(x) for j in range(1, 5) for x in re.findall(r"^Memo (\d+) ", T.turn(blind, "order", j, notes[:j - 1]), re.M))
        assert together == list(range(1, len(t["memos"]) + 1))
        chair, end = P.chair(blind, notes), T.end(blind, notes)
        assert all(note in end and note in chair for note in notes) and chair.split("Decide which")[1] == end.split("Decide which")[1] and "Memo " not in end


def order() -> None:
    """Порядок вызовов: группа читает разом, голова по очереди — кусок за куском, отвечает последний вызов."""
    t, seen = R.task(SEEDS[0]), {}
    for arm in R.EFFORT:
        answers, rounds = {}, []
        while calls := R.ready(t, arm, answers):
            rounds.append([role for role, _ in calls])
            answers |= {role: f"<note>{arm} {role}</note>" for role, _ in calls}
        seen[arm] = rounds
    steps = [[f"p{j}"] for j in range(1, 5)] + [["end"]]
    assert seen == {"one": [["1"]], "link": [["h1", "h2", "h3", "h4"], ["chair"]], "turn-link": steps, "turn-order": steps}


def verdicts() -> None:
    """Каждый итог каждой проверки достижим, и ни один не выносится на пустом месте."""
    def worlds(one: str, link: str, turn: str, blind: str) -> dict[str, str]:
        out = {arm: {seed: {"y": int(y)} for seed, y in enumerate(line * 10)} for arm, line in zip(("one", "link", "turn-link", "turn-order"), (one, link, turn, blind))}
        return {name: row["итог"] + ("" if row["вердикт"] else "?") for name, row in X.verdicts(out, 0.05).items()}
    low, high, half, odd = "000000011", "111111110", "111110000", "101010101"
    assert worlds(low, high, high, low) == {"повтор": "да", "чей выигрыш": "разрез", "добавляет группа": "не решено", "без связей": "не решено"}
    assert worlds(low, high, low, "000000000") == {"повтор": "да", "чей выигрыш": "группа", "добавляет группа": "да", "без связей": "хуже одной головы"}
    assert worlds(low, high, half, high) == {"повтор": "да", "чей выигрыш": "не решено", "добавляет группа": "да", "без связей": "лучше одной головы"}
    assert worlds("000000000", "111110000", "111111111", low)["добавляет группа"] == "наоборот"
    assert worlds(odd, odd, odd, odd) == {"повтор": "не решено", "чей выигрыш": "не решено?", "добавляет группа": "не решено?", "без связей": "не решено"}
    assert worlds(high, low, high, high)["повтор"] == "наоборот"


def prices() -> None:
    """Цена вызова в пакете: половина тарифа, длинный вход — впятеро."""
    def paid(inp, out):
        answer = Obj(usage=Obj(input_tokens=inp, output_tokens=out), content=[Obj(type="text", text="x")], stop_reason="end_turn", model="m", id="i")
        return round(R.taken(answer)["cost"], 6)
    assert paid(84_000, 20_000) == round((84_000 * 0.10 + 20_000 * 0.50) / 2e6, 6) and paid(330_000, 63_000) == round(5 * (330_000 * 0.10 + 63_000 * 0.50) / 2e6, 6)
    rows, _ = A.load(str(old.OLD / "test"))
    for key, row in rows.items():                                               # запас на вход: оценка не меньше настоящего числа токенов
        if "|44|" in key and row["turns"] == 1:
            assert R.tokens("x" * row["prompt_chars"]) >= row["inp"], key


def sending() -> None:
    """Отказ до приёма возвращает деньги, обрыв связи — нет; в обоих случаях задание встаёт."""
    for error, spent in ((type("Bad", (Exception,), {"status_code": 400})("нет"), 0.0), (ConnectionError("обрыв"), 1.0)):
        with tempfile.TemporaryDirectory() as place:
            def create(**_):
                raise error
            run = R.Run(Path(place), Purse(1.5), Obj(create=create), [])
            try:
                run.post([("1|44|link:medium|h1", "text", 1000, 1.0)])
                raise AssertionError("не встало")
            except R.Stop:
                assert abs(run.purse.spent - spent) < 1e-9 and run.purse.held == 0 and run.flying == {}


def chain() -> None:
    """Вся цепочка на заглушке: целиком, с обрывом и продолжением, с нехваткой денег, со сбоями и остановками защитой."""
    plan = json.loads((HERE / "plan.json").read_text())["пилот"]
    def run(*words) -> tuple[int, str]:
        done = subprocess.run([sys.executable, "-B", str(HERE / "turn_run.py"), *map(str, words), "--plan", "пилот"], capture_output=True, text=True)
        assert done.returncode in (0, 3), done.stderr[-2000:]
        return done.returncode, done.stdout
    with tempfile.TemporaryDirectory() as place:
        place = Path(place)
        money = lambda name: json.loads((place / name / "purse.json").read_text())
        rows = lambda *names: [row for name in names for row in R.read(place / name)]
        calls = 16 * 10                                                         # 1 + 5 + 5 + 5 вызовов на папку
        assert run(place / "whole", "--limit", 20, "--stub", "ideal")[0] == 0
        assert len(rows("whole")) == calls and abs(money("whole")["потрачено"] - sum(row["cost"] for row in rows("whole"))) < 1e-5
        code, said = run(place / "first", "--limit", 20, "--stub", "ideal", "--hours", 0)
        assert code == 3 and "время" in said and not rows("first")
        assert run(place / "second", "--limit", 20, "--stub", "ideal", "--done", place / "first")[0] == 0
        assert abs(money("first")["потрачено"] + money("second")["потрачено"] - money("whole")["потрачено"]) < 1e-5
        assert sorted((row["key"], row["prompt_sha256"]) for row in rows("first", "second")) == sorted((row["key"], row["prompt_sha256"]) for row in rows("whole"))
        code, said = run(place / "poor", "--limit", 1.5, "--stub", "ideal")
        assert code == 3 and "деньги" in said and money("poor")["потрачено"] <= 1.5 and 0 < len(rows("poor")) < calls
        assert run(place / "broken", "--limit", 20, "--stub", "broken")[0] == 0
        final = {row["key"] for row in rows("broken") if row["status"] == "ответ"}
        assert len(final) == calls and len(rows("broken")) > calls and any(row.get("reason") == "четыре остановки защитой" for row in rows("broken"))
        for name, folders in (("whole", ["whole"]), ("second", ["first", "second"]), ("broken", ["broken"])):
            out, _, lost = X.table(plan, [place / folder for folder in folders])
            assert not lost and all(one["y"] == 1 for arm in ("one", "link", "turn-link") for one in out[arm].values()), name
            for seed, one in out["turn-order"].items():                         # вслепую идеальный чтец верен там, где ответ не меняют разрезанные связи
                t = R.task(seed)
                own = {site: sum(part[site] for part in W.part_totals(t, "order")) for site in t["sites"]}
                assert name == "broken" or one["y"] == (W.best(own) == W.best(t["truth"])), (name, seed)
        assert len(X.table(plan, [place / "poor"])[2]) > 0


if __name__ == "__main__":
    for check in (archive, prompts, order, verdicts, prices, sending, chain):
        check()
        print("верно:", check.__doc__.split("\n")[0], flush=True)
