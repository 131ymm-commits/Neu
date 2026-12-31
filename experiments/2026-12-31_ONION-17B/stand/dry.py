"""Сухой прогон без денег: заглушка пишет программы с известным приговором, а стенд обязан его вынести.

dry.py ПАПКА_СТЕНДА ИТОГ — печатает, что сошлось; код 1, если что-то нет.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bench  # noqa: E402
import cases  # noqa: E402


def main() -> None:
    kit, out = map(Path, sys.argv[1:3])
    plan = json.loads((HERE.parent / "plan.json").read_text())
    stand = bench.Stand(kit=kit, out=out, client=None, purse=None)
    wrong = []

    def lead(what: str, name: str, *more: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, "-B", str(HERE / "lead.py"), what, str(out / name), "--kit", str(kit), "--limit", "50", *more])

    def write(scenario: str, on: list[str], *more: str, name: str = "") -> dict[str, dict]:
        lead("write", name or scenario, "--on", ",".join(on), "--stub", scenario, *more)
        return {path.parent.name: json.loads(path.read_text()) for path in (out / (name or scenario)).glob("*/run.json")}

    def must(good: bool, what: str) -> None:
        print("сошлось " if good else "НЕ СОШЛОСЬ", what, flush=True)
        if not good:
            wrong.append(what)

    every = plan["проба"] + plan["проверка"]
    # пустая программа — то же, что программа, которая молчит: приговор обязан совпасть случай в случай
    rows = write("idle", every)
    must(len(rows) == len(every) and all(row["уговоров"] == 2 for row in rows.values()), f"прогонов {len(rows)} из {len(every)}, каждую бросившую дважды просили продолжить")
    with tempfile.TemporaryDirectory() as empty:
        for prog in every:
            sides = dict(zip(("открытые", "закрытые"), stand.sides(prog)))
            row, silent = rows[f"{prog}-crates-1"], {side: cases.ask(Path(empty), ["/usr/bin/true"], part) for side, part in sides.items()}
            bad = {side: [one["id"] for one in part if not cases.right(one, silent[side][one["id"]])] for side, part in sides.items()}
            must(row["собралась"] and row["промахи"] == bad, f"{prog}: пустая программа как молчащая, верно {row['верно']} из {row['случаев']}")
    # верная программа из набора авторов: пройти обязана всё; два её длинных куска проверяют и сборку файла по частям
    for who, row in write("theirs", ["gron", "dirname", "rev"]).items():
        must(row["собралась"] and row["верно"] == row["случаев"], f"{who}: верная программа, {row['верно']} из {row['случаев']} {row.get('сборка', '')[-600:]}")
    # бросившую работу просят продолжить; переполненный счёт кончается сводкой, и работа идёт дальше; сломанное напоследок заменено лучшим состоянием
    for scenario, prog, how in (("quits", "gron", lambda row: row["уговоров"] == 1), ("long", "dirname", lambda row: row["счетов"] == 2 and row["сводок"] == 1 and not (out / "long" / "dirname-crates-1" / "program" / "early").exists()), ("ruins", "rev", lambda row: row["судили"] == "лучшее" and (out / scenario / "rev-crates-1" / "best").exists())):
        row = write(scenario, [prog])[f"{prog}-crates-1"]
        must(row["верно"] == row["случаев"] and how(row), f"{scenario}: {prog}, верно {row['верно']} из {row['случаев']}, уговоров {row['уговоров']}, счетов {row['счетов']}, судили {row['судили']}")
    # выученные примеры: открытые проходят все, закрытые — почти никакие
    for who, row in write("learnt", ["choose", "uuidparse"]).items():
        must(row["верно"]["открытые"] == row["случаев"]["открытые"] and row["верно"]["закрытые"] <= 0.4 * row["случаев"]["закрытые"], f"{who}: выучены примеры, верно {row['верно']} из {row['случаев']} {row.get('сборка', '')[-600:]}")
    for who, row in write("broken", ["cal"]).items():
        must(not row["собралась"] and not row["верно"]["закрытые"], f"{who}: не собирается — промах во всём")
    # программа, которая печатает или ест память без конца: судья выстоял, верного нет
    rows = write("flood", ["choose", "nonogrid"])
    must(len(rows) == 2 and all(row["собралась"] and not row["верно"]["закрытые"] for row in rows.values()), f"поток без конца: {({who: row['верно'] for who, row in rows.items()})}")
    write("cat", plan["проба"])

    def later(name: str, *more: str) -> dict[str, list[list[float]]]:
        subprocess.run([sys.executable, "-B", str(HERE / "steps.py"), str(kit), str(out / name), str(out / f"steps-{name}.json"), *more], check=True)
        return json.loads((out / f"steps-{name}.json").read_text())

    # состояния по мере трат: последнее запомненное судится так же, как судился сам прогон
    for name in ("ruins", "learnt"):
        for who, line in later(name).items():
            row = json.loads((out / name / who / "run.json").read_text())
            must(len(line) == len(row["шаги"]) == 1 and line[-1][1:] == [row["верно"][side] / row["случаев"][side] for side in ("открытые", "закрытые")] and 0 < line[-1][0] <= row["цена"], f"{name}: {who}, состояния {line}")

    # переваривание: из семи кусков приняты два честных; сломанное под конец заменено последним целым, сломанное на починке — принятым до неё; сохранённую работу можно принять заново
    saved = ("--from", str(out / "digest" / "work-переваривание"))
    for name, scenario, states, best, more in (("digest", "digest", ["последнее", "последнее"], "починка", ()), ("wreck", "wreck", ["последнее целое", "последнее"], "переваривание", ()), ("again", "digest", ["последнее", "последнее"], "починка", saved)):
        lead("digest", name, "--errors", str(out / "cat"), "--stub", scenario, *more)
        found, base = json.loads((out / name / "digest.json").read_text()), out / name / "kit"
        seen = [found["шаги"][step]["приёмка"]["состояние"] for step in ("переваривание", "починка")]
        must(found["база готова"] and found["куски"] == ["joined", "squeezed"] and found["взято после"] == best and seen == states and found["шаги"]["переваривание"].get("уговоров") == (None if more else 1),
             f"{name}: куски {found['куски']}, выброшены {found['выброшены']}, взято после «{found['взято после']}», состояния {seen}, уговоров {found['шаги']['переваривание'].get('уговоров')}")
        shelf = (base / "README.md").read_text() if base.exists() else ""
        must((base / "src" / "lib.rs").read_text() == "pub mod joined;\npub mod squeezed;\n" and [line.split("`")[1] for line in shelf.splitlines() if line.startswith("- ")] == ["joined", "squeezed"] and "one line made of many" in shelf,
             f"{name}: в списке и в lib.rs только принятые")
        must(sorted(path.name for path in (base / "src").iterdir()) == ["joined.rs", "lib.rs", "squeezed.rs"] and sorted(path.name for path in (out / name / "judges").iterdir()) == ["common.rs", "joined.rs", "squeezed.rs"], f"{name}: файлы базы и судей")
    talk = json.loads(bench.lzma.decompress((out / "digest" / "переваривание.json.xz").read_bytes()))["переписка"]
    must(any(part.get("content", "").strip() == "/work/src" for message in talk if isinstance(message["content"], list) for part in message["content"] if part["type"] == "tool_result"), "run_checks не уводит оболочку модели из её папки")
    pieces = ("--pieces", str(out / "digest" / "kit"))
    rows = write("reuse", ["choose", "cal"], "--arms", "kit", *pieces)
    for prog, how in (("choose", "позван"), ("cal", "переписан")):
        row = rows[f"{prog}-kit-1"]
        must(row["собралась"] and row["куски"].get("joined", "").startswith(how), f"{prog}: кусок базы {row['куски']}, собралась {row['собралась']} {row.get('сборка', '')[-600:]}")
    line = later("reuse", *pieces)
    must(sorted(line) == sorted(rows) and all(one[-1][2] == rows[who]["верно"]["закрытые"] / rows[who]["случаев"]["закрытые"] for who, one in line.items()), f"состояния программ с базой: {line}")
    write("spy", ["sed", "numfmt", "cprepro"], "--arms", "crates,kit", *pieces)
    write("cat", plan["проверка"], "--arms", "crates,kit", *pieces, name="main")
    line = later("main", *pieces, "--threads", "4")
    must(len(line) == 2 * len(plan["проверка"]), f"состояния основного прогона: {len(line)}")
    sys.exit(bool(wrong))


if __name__ == "__main__":
    main()
