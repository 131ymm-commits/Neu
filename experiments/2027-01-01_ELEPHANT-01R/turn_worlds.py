"""СЛОН-01R: два кода на придуманных исходах. Моделей нет.

  turn_worlds.py [МИРОВ] [ПАПКА_ДЛЯ_РАБОТЫ] [ТАБЛИЦ]

Миры: заглушка проходит весь опыт на двадцати папках, дальше часть её ответов портится наугад, по-своему в каждой ветви; у части миров не хватает
папок или второй ступени целиком. Каждый мир считают turn_analyze.py и turn_recheck.py, как в настоящем прогоне.
Таблицы: случайные «решено» и «точных итогов» без ответов, от 8 до 76 папок; на них сравниваются только правила проверок — p, поправка Холма,
интервалы, слова, вердикты, в какой обёртке видна цепочка. Таблиц тысячи, поэтому среди них есть и стоящие у самого порога.
Потом в первый код вносится по одной порче: второй обязан заметить каждую, на мирах или на таблицах.
"""
from __future__ import annotations

import importlib.util
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
COUNT = 20
LAST = {"one": "1", "link": "chair", "turn": "end"}
SIX = ("one", "link", "turn", "bareone", "barelink", "bareturn")
# доли верных ответов по ветвям; скольким последним папкам не хватает ветви bareone; 20 — нет всей второй ступени
KINDS = [((.1, .95, .95, .1, .95, .95), 0), ((.1, .95, .95, .9, .2, .9), 0), ((.5, .95, .9, .05, .95, .9), 0), ((.9, .2, .5, .5, .5, .5), 0), ((.2, .7, .95, .2, .6, .95), 0), ((.5, .6, .6, .9, .3, .9), 0),
         ((.1, .95, .95, .7, .4, .9), 6), ((.2, .9, .3, .2, .9, .3), 3), ((.2, .9, .9, .5, .5, .5), 20), ((.3, .8, .8, .6, .5, .8), 0)]
SPOILS = {
    "разность пар перевёрнута": ('better, worse = (sum(a[seed]["y"] > b[seed]["y"]', 'better, worse = (sum(a[seed]["y"] < b[seed]["y"]'),
    "в «справке» знак у слагаемых без справки": ('"barelink": -1, "bareone": 1}', '"barelink": 1, "bareone": -1}'),
    "«цепочка» без деления пополам": ('{"turn": 0.5, "link": -0.5, "bareturn": 0.5, "barelink": -0.5}', '{"turn": 1, "link": -1, "bareturn": 1, "barelink": -1}'),
    "«цепочка» только со справкой": ('{"turn": 0.5, "link": -0.5, "bareturn": 0.5, "barelink": -0.5}', '{"turn": 1, "link": -1}'),
    "«справка» по решённым папкам": ('gains(out, "справка", "exact")', 'gains(out, "справка", "y")'),
    "«цепочка» по точным итогам": ('gains(out, "цепочка", "y")', 'gains(out, "цепочка", "exact")'),
    "«без справки» меряет группу со справкой": ('pair(some("barelink"), some("bareone"))', 'pair(some("link"), some("bareone"))'),
    "без поправки Холма": ('row.get("p по Холму", row["p"]) >= alpha', 'row["p"] >= alpha'),
    "поправка на две проверки вместо трёх": ('zip((3, 2, 1)', 'zip((2, 2, 1)'),
    "Холм без «не меньше предыдущего»": ('max(below, min(1.0, left * row["p"]))', 'min(1.0, left * row["p"])'),
    "вердикты и без повтора": ('name == "повтор" or found["повтор"]["итог"] == "да"', 'True'),
    "уровень вдвое": ('row["p"]) >= alpha else above', 'row["p"]) >= 2 * alpha else above'),
    "порог включён в вердикт": ('row["p"]) >= alpha else above', 'row["p"]) > alpha * 1.05 else above'),
    "повтор только на полных папках": ('pair(out["link"], out["one"]) | {', 'pair({s: v for s, v in out["link"].items() if all(s in out.get(a, ()) for a in SIX)}, out["one"]) | {'),
    "Стьюдент с лишней степенью": ("student(mean / wide, count - 1)", "student(mean / wide, count)"),
    "цена без приведения": ('sum(call["cost"] for call in calls) / share', 'sum(call["cost"] for call in calls)'),
    "другой мерой — та же мера": ('"y" if name == "справка" else "exact"', '"exact" if name == "справка" else "y"'),
    "интервал пар без добавленных единиц": ("A.paired_ci(better, worse, len(seeds))", "A.paired_ci(better - 1, worse - 1, len(seeds))"),
    "интервал среднего по нормальному закону": ("mean - high * wide, mean + high * wide", "mean - 1.96 * wide, mean + 1.96 * wide"),
    "«видна сама по себе» и в обратную сторону": ('row["p"] < alpha and row["разность"] * found["цепочка"]["среднее"] > 0', 'row["p"] < alpha'),
    "«видна сама по себе» не в той обёртке": ('(("со справкой", "turn", "link"), ("без справки", "bareturn", "barelink"))', '(("без справки", "turn", "link"), ("со справкой", "bareturn", "barelink"))'),
    "пары ветвей задом наперёд": ("pair(out[b], out[a])", "pair(out[a], out[b])"),
    "решили все ветви вместо хотя бы одной": ('sum(any(part[seed]["y"]', 'sum(all(part[seed]["y"]'),
    "Брайер без квадрата": ('st.mean((one["p"] - one["y"]) ** 2 for one in every)', 'st.mean(abs(one["p"] - one["y"]) for one in every)'),
    "судит по первой площадке": ("A.judge(folder, answer)", 'A.judge(folder, answer and answer | {"site": folder["sites"][0]})'),
}


def world(rows: list[dict], rng: random.Random, shares: tuple, gone: int) -> list[dict]:
    """Последний ответ ветви верен с её долей вероятности, уверенность — наугад."""
    right, out = dict(zip(SIX, shares)), []
    for row in rows:
        seed, _, arm, role = row["key"].split("|")
        arm = arm.split(":")[0]
        if gone == COUNT and arm not in ("one", "link") or arm == "bareone" and int(seed) > 5000 + COUNT - gone:
            continue
        if role == LAST[arm.removeprefix("bare")]:
            text = row["result"]
            said = json.loads(text[text.index("{"):])
            if rng.random() > right[arm]:
                said["site"] = rng.choice([name for name in said["totals"] if name != said["site"]])
            row = row | {"result": text[:text.index("{")] + json.dumps(said | {"p_best": round(rng.random(), 2)})}
        out.append(row)
    return out


def both(code: Path, script: str, place: Path, part: str) -> tuple[bool, str, dict]:
    """(сошлось ли, что сказал второй код, итоги первого)."""
    check = place / f"{script}.json"
    one = subprocess.run([sys.executable, "-B", str(code / script), part, str(check), str(place), "--конец"], capture_output=True, text=True)
    if one.returncode:
        return False, "первый код упал: " + one.stderr[-300:], {}
    two = subprocess.run([sys.executable, "-B", str(code / "turn_recheck.py"), part, str(check), str(place)], capture_output=True, text=True)
    return not two.returncode, (two.stdout + two.stderr)[-500:], json.loads(check.read_text())["проверки"]


def load(path: Path):
    spec = importlib.util.spec_from_file_location(path.stem + "_" + str(abs(hash(path))), path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def tables(first, second, count: int) -> int:
    """На скольких случайных таблицах из count правила двух кодов разошлись."""
    wrong = 0
    for number in range(count):
        rng = random.Random(number)
        size, right, every = rng.randint(8, 76), {arm: rng.random() for arm in SIX}, rng.random() < 0.9
        near = rng.random()                                  # половина таблиц — ветви почти равны, остальные — как придётся
        right = {arm: near + (share - 0.5) * rng.choice((0.3, 1.0)) for arm, share in right.items()}
        rows = {seed: {arm: (int(rng.random() < right[arm]), rng.choice((0, 0, 3, 4, 5, 6)) if rng.random() < right[arm] else rng.randint(0, 2)) for arm in SIX} for seed in range(size)}
        if not every:                                        # кончились деньги: у последних папок второй ступени нет
            rows = {seed: row if seed < size - 3 else {arm: row[arm] for arm in ("one", "link")} for seed, row in rows.items()}
        out = {arm: {seed: {"y": row[arm][0], "exact": row[arm][1]} for seed, row in rows.items() if arm in row} for arm in SIX}
        try:
            one, other = first.checks(out, 0.05), second.four(list(rows.values()), [row for row in rows.values() if len(row) == 6], 0.05)
            same = one.keys() == other.keys() and all(second.same(here, there, 1e-5) for name, row in one.items() for _, here, there in second.beside(row, other[name], name == "повтор" or other["повтор"][3] == "да"))
        except Exception:
            same = False
        wrong += not same
    return wrong


def main() -> None:
    worlds, count = int(sys.argv[1]) if len(sys.argv) > 1 else 40, int(sys.argv[3]) if len(sys.argv) > 3 else 4000
    root = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(tempfile.mkdtemp())
    code = root / "experiments" / HERE.name
    shutil.copytree(HERE, code, ignore=shutil.ignore_patterns("__pycache__", "review"))
    for name in ("2026-12-25_ELEPHANT-01", "2026-12-25_ONION-01"):
        (code.parent / name).symlink_to(HERE.parent / name)
    plan = json.loads((code / "plan.json").read_text())
    plan["проверка"] = {arm: f"5001-{5000 + COUNT}" for arm in SIX}
    plan["повтор"] = {arm: plan["проверка"][arm] for arm in ("one", "link")}
    (code / "plan.json").write_text(json.dumps(plan, ensure_ascii=False))
    done = subprocess.run([sys.executable, "-B", str(code / "turn_run.py"), str(root / "base" / "a"), "--plan", "проверка", "--limit", "60", "--stub", "ideal"], capture_output=True, text=True)
    assert done.returncode == 0, done.stdout[-500:] + done.stderr[-500:]
    rows = [json.loads(line) for line in (root / "base" / "a" / "calls.jsonl").read_text().splitlines()]
    part = lambda number: "повтор" if KINDS[number % len(KINDS)][1] == COUNT else "проверка"
    for number in range(worlds):
        (root / f"w{number}").mkdir()
        (root / f"w{number}" / "calls.jsonl").write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in world(rows, random.Random(number), *KINDS[number % len(KINDS)])))
    sys.path.insert(0, str(code))
    second = load(code / "turn_recheck.py")
    with ThreadPoolExecutor(os.cpu_count()) as pool:
        seen = Counter()
        for number, (same, said, found) in enumerate(pool.map(lambda number: both(code, "turn_analyze.py", root / f"w{number}", part(number)), range(worlds))):
            assert same, (number, said)
            seen.update((name, row["итог"] + ("" if row["вердикт"] else ", описание")) for name, row in found.items())
        print(f"придуманных миров {worlds}, в каждом {COUNT} папок: два кода сошлись во всех")
        for (name, word), times in sorted(seen.items()):
            print(f"   {name}: {word} — {times}")
        wrong = tables(load(code / "turn_analyze.py"), second, count)
        print(f"случайных таблиц {count}: правила двух кодов разошлись на {wrong}", flush=True)
        assert not wrong
        text, tried, missed = (code / "turn_analyze.py").read_text(), range(min(worlds, len(KINDS))), []
        for order, (name, (was, now)) in enumerate(SPOILS.items()):
            assert text.count(was) == 1, (name, text.count(was))
            (code / f"spoiled{order}.py").write_text(text.replace(was, now))
            wrong = tables(load(code / f"spoiled{order}.py"), second, count)
            caught = 0 if wrong else sum(not same for same, *_ in pool.map(lambda number: both(code, f"spoiled{order}.py", root / f"w{number}", part(number)), tried))
            print(f"порча «{name}»: " + (f"замечена на таблицах: {wrong} из {count}" if wrong else f"замечена в мирах: {caught} из {len(tried)}" if caught else "НЕ ЗАМЕЧЕНА"), flush=True)
            if not wrong and not caught:
                missed.append(name)
    sys.exit(bool(missed))


if __name__ == "__main__":
    main()
