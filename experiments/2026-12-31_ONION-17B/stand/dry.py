"""Сухой прогон без денег: заглушка пишет программы с известным приговором, а стенд обязан его вынести.

dry.py ПАПКА_СТЕНДА ИТОГ — печатает, что сошлось; код 1, если что-то нет.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bench  # noqa: E402
import cases  # noqa: E402
import replay  # noqa: E402
import tally  # noqa: E402
import total  # noqa: E402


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
    # бросившую работу просят продолжить; переполненный счёт кончается сводкой, и работа идёт дальше
    for scenario, prog, how in (("quits", "gron", lambda row: row["уговоров"] == 1), ("long", "dirname", lambda row: row["счетов"] == 2 and row["сводок"] == 1 and not (out / "long" / "dirname-crates-1" / "program" / "early").exists())):
        row = write(scenario, [prog])[f"{prog}-crates-1"]
        must(row["верно"] == row["случаев"] and how(row), f"{scenario}: {prog}, верно {row['верно']} из {row['случаев']}, уговоров {row['уговоров']}, счетов {row['счетов']}")
    # выученные примеры: открытые проходят все, закрытые — почти никакие
    for who, row in write("learnt", ["choose", "uuidparse"]).items():
        must(row["верно"]["открытые"] == row["случаев"]["открытые"] and row["верно"]["закрытые"] <= 0.4 * row["случаев"]["закрытые"], f"{who}: выучены примеры, верно {row['верно']} из {row['случаев']} {row.get('сборка', '')[-600:]}")
    for who, row in write("broken", ["cal"]).items():
        must(not row["собралась"] and not row["верно"]["закрытые"], f"{who}: не собирается — промах во всём")
    # программа, которая печатает или ест память без конца: судья выстоял, верного нет
    rows = write("flood", ["choose", "nonogrid"])
    must(len(rows) == 2 and all(row["собралась"] and not row["верно"]["закрытые"] for row in rows.values()), f"поток без конца: {({who: row['верно'] for who, row in rows.items()})}")
    write("cat", plan["проба"])

    def launch(name: str, scenario: str) -> tuple[int, str]:
        """Основной прогон тем же порядком, что у платного задания: main.sh."""
        (out / name).mkdir()
        done = subprocess.run(["bash", "-c", 'set -euo pipefail; lead() { python3 -B "$E/stand/lead.py" "$@" --kit "$KIT" --stub "$STUB"; }; source "$E/stand/main.sh"'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                              env=os.environ | {"E": str(HERE.parent), "OUT": str(out / name), "KIT": str(kit), "PIECES": str(out / "digest" / "kit"), "STUB": scenario, "LIMIT": "7.2", "PAUSE": "0"})
        print(done.stdout, flush=True)
        return done.returncode, done.stdout

    def later(name: str, *more: str, of: tuple[str, ...] = ()) -> dict[str, dict]:
        subprocess.run([sys.executable, "-B", str(HERE / "steps.py"), str(kit), str(out / f"steps-{name}.json"), *(str(out / one) for one in of or (name,)), *more], check=True)
        return json.loads((out / f"steps-{name}.json").read_text())

    def spent(name: str, who: str) -> list[float]:
        """Сколько было потрачено к каждому вызову инструмента — по переписке, а не по плёнке."""
        return [round(money, 6) for money, _, _ in replay.calls(json.loads(bench.lzma.decompress((out / name / who / "talk.json.xz").read_bytes())))]

    def agreed(line: dict, row: dict) -> bool:
        """Суд по плёнке сошёлся с приговором прогона: последнее состояние — то же, лучшего на плёнке нет."""
        return "расходится" not in line and "приговор" not in line and line["рекорды"][-1][1:] == [row["верно"][side] / row["случаев"][side] for side in ("открытые", "закрытые")] and len(line["состояния"]) == row["кадров"]

    # плёнка: сломанное напоследок не мешает найти верное; найдено и то, что модель ни разу не просила проверить; выученное на плёнке — то же, что в прогоне
    row, line = write("ruins", ["rev"])["rev-crates-1"], later("ruins")["rev-crates-1"]
    must(not row["собралась"] and line.get("приговор", {}).get("верно") == row["случаев"] and line["рекорды"][-1][1:] == [1, 1] and 0 < line["рекорды"][-1][0] < row["цена"] and line["состояния"][-1][1] == 0, f"ruins: прогон верно {row['верно']}, по плёнке {line.get('приговор', {}).get('верно')}, рекорды {line['рекорды']}")
    row, line = write("mute", ["rev"])["rev-crates-1"], later("mute")["rev-crates-1"]
    paid = spent("mute", "rev-crates-1")
    must(not row["шаги"] and row["верно"] == row["случаев"] and agreed(line, row) and len(line["рекорды"]) > 1 and line["рекорды"][0][0] == 0, f"mute: проверок не просила, рекорды {line['рекорды']}")
    must(line["состояния"][1][0] == paid[0] and {money for money, _ in line["состояния"][1:]} <= set(paid), f"mute: у каждого состояния деньги того вызова, который его сделал: {line['состояния']}")
    # лучшее состояние выбирают открытые случаи, даже если на закрытых оно хуже последнего
    row, line = write("crams", ["dirname"])["dirname-crates-1"], later("crams")["dirname-crates-1"]
    done, best = row["случаев"]["закрытые"], line.get("приговор", {}).get("верно", {})
    must(row["верно"]["закрытые"] == done and best.get("открытые") == row["случаев"]["открытые"] > row["верно"]["открытые"] and best["закрытые"] <= 0.4 * done, f"crams: в прогоне верно {row['верно']}, по плёнке {best} из {row['случаев']} {row.get('сборка', '')[-600:]}")
    # запутанная папка: ссылка вместо main.rs, код в src/target, имя не в UTF-8, закрытая папка
    row, line = write("tangle", ["rev"])["rev-crates-1"], later("tangle")["rev-crates-1"]
    must(row["верно"] == row["случаев"] and agreed(line, row) and not row["кадров пропало"], f"tangle: прогон верно {row['верно']}, рекорды {line['рекорды']}, расходится {line.get('расходится')}, кадров пропало {row['кадров пропало']}")
    for who, line in later("learnt").items():
        row = json.loads((out / "learnt" / who / "run.json").read_text())
        must(agreed(line, row) and 0 < line["рекорды"][-1][0] <= row["цена"], f"learnt: {who}, рекорды {line['рекорды']}")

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
    for prog, how in (("choose", "позван из базы"), ("cal", "своя копия")):
        row = rows[f"{prog}-kit-1"]
        must(row["собралась"] and row["куски"].get("joined", "").startswith(how) and not row["куски без дела"], f"{prog}: кусок базы {row['куски']}, собралась {row['собралась']} {row.get('сборка', '')[-600:]}")
    line = later("reuse", *pieces)
    must(sorted(line) == sorted(rows) and not any("расходится" in one for one in line.values()) and all(len(one["состояния"]) == rows[who]["кадров"] for who, one in line.items()), f"состояния программ с базой: {({who: one['состояния'] for who, one in line.items()})}")
    write("spy", ["sed", "numfmt", "cprepro"], "--arms", "crates,kit", *pieces)
    # основной прогон: сначала четыре программы с базой, потом машина сама решает, идти ли дальше, и сама повторяет сорванное
    code, said = launch("stopped", "cat")
    must(not code and "ОСТАНОВКА: куски базы в деле у 0 программ из 4 целых" in said and sorted(path.name for path in (out / "stopped").iterdir()) == ["first", "first2"] and len(list((out / "stopped").glob("*/*/run.json"))) == 4, "кусков нет ни у одной из четырёх программ: остановка, остальное не начато")
    code, said = launch("main", "rough")
    parts, names = [out / "main" / name for name in ("first", "first2", "rest", "rest2")], plan["проверка"]
    runs = [{row["программа"] + "-" + row["ветвь"]: row["конец"] for row in tally.load([str(part)])} for part in parts]
    broken = [sorted(who for who, end in part.items() if end in tally.SPOILED) for part in runs]
    must(not code and [len(part) for part in runs] == [4, 2, 2 * len(names) - 5, 1] and broken == [["hexyl-kit", "tssql-kit"], ["hexyl-kit"], ["gron-crates"], []] and "ОСТАНОВКА" not in said,
         f"сорванное повторено один раз, у сорвавшегося дважды вторая ветвь не ставится: прогонов {[len(part) for part in runs]}, сорвалось {broken}")
    must("закрыт" not in said, "промахов в журнале нет")
    paid = [total.paid(part / "purse.json") for part in parts]
    limits = [json.loads((part / "purse.json").read_text())["предел"] for part in parts]
    must(all(abs(limit - (most - sum(paid[:number]))) < 1e-6 for number, (limit, most) in enumerate(zip(limits, (1.2, 1.8, 7.2, 7.2)))), f"предел каждой папки — вместе с тратами прежних: {[round(limit, 4) for limit in limits]}, потрачено {[round(money, 4) for money in paid]}")
    rows = {f"{row['программа']}-{row['ветвь']}-1": row for row in tally.load(list(map(str, parts))) if row["конец"] not in tally.SPOILED}
    line = later("main", *pieces, "--threads", "4", of=tuple(f"main/{part.name}" for part in parts))
    must(sorted(line) == sorted(rows) and len(rows) == 2 * len(names) - 2, f"суд по плёнке основного прогона: {len(line)} из {len(rows)}")
    must(not any("расходится" in one for one in line.values()), f"расходятся с прогоном: {({who: one['расходится'] for who, one in line.items() if 'расходится' in one})}")
    # обе ветви делают одно и то же, только одна держит в деле кусок базы: выигрыша нет, разницы в промахах — ни в одной программе. «Не решено» здесь тоже верно: почти везде лучше всего пустая программа, деньги по дороге у обеих ноль, судить о них не по чему
    done = subprocess.run([sys.executable, "-B", str(HERE / "tally.py"), "test", *map(str, parts), "--digest", "2", "--steps", str(out / "steps-main.json"), "--out", str(out / "test.json")], capture_output=True, text=True)
    found = json.loads((out / "test.json").read_text()) if not done.returncode else {"вердикт": done.stderr[-1500:]}
    must(found["вердикт"] in ("нет", "не решено") and found["пар"] == len(names) - 1 and found["программы без пары"] == ["hexyl"] and all(one["промахи"]["kit"] == one["промахи"]["crates"] for one in found["по программам"].values()), f"одинаковые ветви: {found['вердикт']}, деньги по дороге {found.get('деньги по дороге')}, без пары {found.get('программы без пары')}")
    held = {prog for prog in names if "приговор" not in line.get(f"{prog}-kit-1", {"приговор": None})}          # где лучше всего пустая программа, судят её, а в ней куска нет
    must(held and {prog for prog, what in found.get("куски в деле", {}).get("где", {}).items() if what} == held and found["куски в деле"]["достаточно"] == (len(held) >= tally.USED), f"куски в деле: {found.get('куски в деле')}, что дальше: {found.get('что дальше')}")
    must(not subprocess.run([sys.executable, "-B", str(HERE / "tables.py"), str(out / "test.json"), *map(str, parts)]).returncode, "таблицы отчёта")
    must(not subprocess.run([sys.executable, "-B", str(HERE / "known.py")]).returncode, "счёт на придуманных прогонах с известным ответом")
    must(not subprocess.run([sys.executable, "-B", str(HERE / "pieces_check.py")]).returncode, "счётчик кусков на случаях с известным ответом")
    must(not subprocess.run([sys.executable, "-B", str(HERE / "film_check.py")]).returncode, "плёнка на трудной папке: закрытое, ссылки, странные имена, исчезающие файлы")
    sys.exit(bool(wrong))


if __name__ == "__main__":
    main()
