"""База кусков: сильная модель переваривает, машина принимает.

База — это куски, их судьи и зависимости (take). Проверка, приёмка и выдача видят только это: что лежит рядом, базе не принадлежит.
Принять — собрать базу из того, что уцелело. Кусок уцелел, если у него есть карточка и судья, он собирается без предупреждений, судья на нём не падает
и заметил достаточно порч. lib.rs и список кусков пишет машина, поэтому обещать выброшенное база не может.
"""
from __future__ import annotations

import json
import re
import shutil
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from queue import SimpleQueue

import bench
import agent
import cases
import loop
import texts

MODEL = "claude-sonnet-5-6"
FIRST, REPAIR = 1.7, 0.6                # доллары: на переваривание и на починку после приёмки
MEMORY = 100_000, 50_000                # слов в одном счёте на том и другом шаге: предупреждение о деньгах приходит на 70 %, а обрыв — когда не хватит на перечитывание счёта
CALLS, REPLY = 120, 16_000
CPUS, ROOM = 4, "12g"                   # база делается одна, раннер свободен: чем короче проверка, тем реже пропадает кеш модели, он живёт пять минут
LATEST = 3.5 * 3600                     # секунд от начала; позже починку не начинаем: задание живёт меньше шести часов
NOTICED = 0.75                          # какую долю порч обязан заметить судья куска
MOST = 40                               # порч на кусок, не больше
LANES = 4                               # столько кусков портится разом
JUDGE = 60                              # секунд судье куска; в задании обещано 5: четверо разом делят процессор и идут вчетверо дольше. В приёмке порчей — 100
HEADS = ("Take it when", "Call", "Promises", "Does not promise", "Example", "From", "Checked")
BANNED = ("mutants::skip", "include!", "include_str!", "include_bytes!", "#[path")      # так код прячется от порчи или читает файл, которого у пишущего не будет
CARGO = '[package]\nname = "kit"\nversion = "0.1.0"\nedition = "2024"\n\n'
NOISE = re.compile(r"^ +(?:Compiling|Checking|Finished|Running|Locking|Adding|Updating|Blocking|Doc-tests) .*\n", re.M)      # за шестью десятками «Compiling» не видно ошибки
CHECK = "Builds the kit, runs the judge of every piece and says which pieces are whole. Takes no input."


def pieces(work: Path) -> list[str]:
    return sorted(path.stem for path in (work / "src").glob("*.rs") if path.stem != "lib" and path.is_file())


def drop(work: Path, name: str) -> None:
    for folder in ("src", "tests"):
        (work / folder / f"{name}.rs").unlink(missing_ok=True)


def take(state: Path, copy: Path) -> None:
    """Что из рабочей папки идёт в базу: куски, судьи со всем, что лежит рядом с ними, и зависимости. Остальное в Cargo.toml пишет машина."""
    for name in ("src", "tests"):
        (copy / name).mkdir(parents=True)
        bench.keep(state / name, copy / name)
    (copy / ".cargo").mkdir()
    (copy / ".cargo" / "config.toml").write_text(bench.VENDORED)
    toml = state / "Cargo.toml"
    parts = re.split(r"^(?=[ \t]*\[)", toml.read_text(errors="replace") if toml.is_file() and not toml.is_symlink() else "", flags=re.M)
    (copy / "Cargo.toml").write_text(CARGO + "".join(part.rstrip() + "\n\n" for part in parts if re.match(r"[ \t]*\[(?:dev-)?dependencies\b", part)))


def card(piece: Path) -> dict[str, str]:
    """Карточка — строки `//!` в начале файла: заголовок и слова под ним. Решётки, звёздочки и кавычки вокруг заголовка прощаются."""
    found, now = {}, ""
    for line in piece.read_text(errors="replace").splitlines():
        if not line.startswith("//!"):
            break
        line = line[3:].strip()
        if head := re.fullmatch(rf"[#*`_\- ]*({'|'.join(HEADS)})[*`_ ]*(?::[*`_]*\s*(.*))?", line):
            now, line = head[1], head[2] or ""
        found[now] = f"{found.get(now, '')} {line}".strip()
    return found


def shelf(work: Path) -> str:
    """Список кусков: он целиком попадает в задание пишущего."""
    cards = {name: card(work / "src" / f"{name}.rs") for name in pieces(work)}
    return "".join(f"- `{name}`. Take it when: {cases.cut(about['Take it when'], 300)}\n  Call: {cases.cut(about['Call'], 400)}\n" for name, about in cards.items())


def flaws(work: Path) -> dict[str, list[str]]:
    """Чего не хватает по форме каждому куску; под пустым именем — базе целиком."""
    names, src = pieces(work), work / "src"
    lib = [line.strip() for line in (src / "lib.rs").read_text(errors="replace").splitlines()] if (src / "lib.rs").exists() else []
    found = {"": [] if names else ["there are no pieces in src/"]}
    found[""] += [f"src/lib.rs may hold only `pub mod <piece>;` lines, not `{line[:80]}`" for line in lib if line and not line.startswith("//") and not re.fullmatch(r"pub mod \w+;", line)]
    found[""] += [f"src/lib.rs does not declare {name}" for name in names if f"pub mod {name};" not in lib]
    found[""] += [f"{path.relative_to(work)}: src/ may not have subfolders" for path in sorted(src.rglob("*.rs")) if path.parent != src]
    for name in names:
        text, about = (src / f"{name}.rs").read_text(errors="replace"), card(src / f"{name}.rs")
        found[name] = [f"its card has no `{head}:`" for head in HEADS if not about.get(head)] + [f"`{word}` is not allowed" for word in BANNED if word in text]
        found[name] += [] if (work / "tests" / f"{name}.rs").exists() else [f"it has no judge tests/{name}.rs"]
    return {name: lines for name, lines in found.items() if lines}


def green(stand: bench.Stand, box: str, work: Path, inside: str = "/work") -> tuple[dict[str, str], str]:
    """Кто мешает базе быть целой: кусок и что с ним; рядом — слова компилятора. Под пустым именем — беда, виновного в которой не видно. inside — где эта папка в коробке."""
    def guilty(text: str, kinds: str) -> list[str]:
        named = re.findall(rf"^(?:{kinds})\b[^\n]*\n\s*--> (?:src|tests)/(\w+)\.rs", text, re.M) + re.findall(r"^---- src/(\w+)\.rs - ", text, re.M)
        named += re.findall(r'^error: could not compile `kit` \(test "(\w+)"\)', text, re.M)      # ошибка в общем помощнике судей: место чужое, а не собрался этот
        return [name for name in dict.fromkeys(named) if any((work / folder / f"{name}.rs").exists() for folder in ("src", "tests")) and name != "lib"]

    for command, seconds, kinds, why in (("touch src/lib.rs && cargo build", 600, "error|warning", "it does not build without warnings"),
                                         ("cargo build --tests --keep-going", 900, "error", "it or its judge does not build"),
                                         ("cargo test --doc", 300, "error", "the example in its card does not work")):
        done = stand.box.sh(box, f"(cd {inside} && {command}) 2>&1", seconds)      # в скобках: оболочка модели остаётся в своей папке
        said = NOISE.sub("", done["text"])
        named = guilty(said, kinds) if done["code"] or "warning" in kinds else []
        if done["code"] or named:
            return dict.fromkeys(named or [""], why), said

    def judge(name: str) -> str:
        done = stand.box.sh(box, f"(cd {inside} && mkdir -p /tmp/judge-{name} && TMPDIR=/tmp/judge-{name} timeout {JUDGE} cargo test --test {name}) 2>&1", JUDGE + 60)
        return "" if not done["code"] else f"its judge did not finish in {JUDGE} seconds" if done["code"] == 124 else "its judge fails:\n" + done["text"][-1500:]

    names = pieces(work)
    with ThreadPoolExecutor(LANES) as pool:
        return {name: why for name, why in zip(names, pool.map(judge, names)) if why}, ""


def checks(stand: bench.Stand, box: str, state: Path, build: Path, spare: Path) -> str:
    """Ответ инструмента run_checks. Целая база запоминается в spare: кончатся деньги посреди правки — принимать будут её."""
    work = build / "kit"
    shutil.rmtree(work, ignore_errors=True)
    take(state, work)
    names, form, (bad, said) = pieces(work), flaws(work), green(stand, box, work, "/build/kit")
    if not form and not bad:
        shutil.rmtree(spare, ignore_errors=True)
        bench.keep(work, spare)
    broken = {name: [*form.get(name, []), *([bad[name]] if name in bad else [])] for name in sorted(form | bad)}
    lines = ["The kit does not build cleanly, so no judge has run." if said else f"{len(set(names) - set(broken))} of {len(names)} pieces are whole."]
    lines += [f"{name or 'The kit'}: {'; '.join(why)}" for name, why in broken.items()]
    lines += ["Lines: " + ", ".join(f"{name} {len((work / 'src' / f'{name}.rs').read_text(errors='replace').splitlines())}" for name in names)] if names else []
    return "\n".join(lines) + ("\n\n" + said if said else "")


def failures(stand: bench.Stand, folder: Path) -> str:
    """Где ошиблись писавшие без базы на программах пробы. В проверку эти программы не входят."""
    parts = []
    for path in sorted(folder.glob("*-crates-*/run.json")):
        row = json.loads(path.read_text())
        got, (_, closed) = json.loads(bench.lzma.decompress(path.with_name("got.json.xz").read_bytes()))["вышло"], stand.sides(row["программа"])
        parts.append(f"===== {row['программа']}: {row['случаев']['закрытые'] - row['верно']['закрытые']} of {row['случаев']['закрытые']} hidden cases failed" + ("" if row["собралась"] else "; the program did not build"))
        parts += [cases.describe(case, got[case["id"]])[:1500] for case in closed if case["id"] in got][:6]
    return "\n\n".join(parts).replace("\0", "\\0") + "\n"


def about(said: str, name: str) -> str:
    """Слова компилятора об одном куске; если он в них не назван, — всё сказанное."""
    mine = [part for part in said.split("\n\n") if re.search(rf"\b(?:src|tests)/{name}\.rs\b", part)]
    return "\n\n".join(mine or [said])[:2000]


def whole(stand: bench.Stand, box: str, work: Path) -> tuple[dict[str, str], str]:
    """Выбросить всё, что мешает, и всё, что на нём стоит: кто стоит, скажет компилятор. Ответ: кусок и за что; слова, если спасти базу не вышло."""
    out = {}
    while True:
        for path in [path for path in (work / "src").rglob("*.rs") if path.parent != work / "src"]:
            path.unlink()
        (work / "src" / "lib.rs").write_text("".join(f"pub mod {name};\n" for name in pieces(work)))
        bad, said = green(stand, box, work)
        if not bad or "" in bad:
            return out, f"{bad['']}\n{said}" if bad else ""
        for name, why in bad.items():
            out[name] = why + (":\n" + about(said, name) if said else "")
            drop(work, name)


def spoiled(stand: bench.Stand, box: str, build: Path, names: list[str]) -> dict[str, dict]:
    """Каждый кусок портится по одному месту, каждая порча показывается его судье."""
    lanes = SimpleQueue()
    for number in range(LANES):
        lanes.put(number)

    def one(name: str) -> dict:
        lane = lanes.get()
        try:
            done = stand.box.sh(box, f"bash /opt/stand/spoil.sh {name} {MOST} {lane} 2>&1", 1200)
        finally:
            lanes.put(lane)
        listed = {kind: build / "spoils" / name / "mutants.out" / f"{kind}.txt" for kind in ("caught", "missed", "timeout", "unviable")}
        found = {kind: path.read_text().splitlines() if path.exists() else [] for kind, path in listed.items()}
        seen = len(found["caught"]) + len(found["timeout"])
        count = seen + len(found["missed"])
        return {"порч": count, "замечено": seen, "не собралось": len(found["unviable"]), "пропущены": found["missed"], "принят": count > 0 and seen >= NOTICED * count} | ({} if count else {"слова": done["text"][-1500:]})

    with ThreadPoolExecutor(LANES) as pool:
        return dict(zip(names, pool.map(one, names)))


def weak(piece: dict) -> str:
    """За что выброшен кусок, у которого слабый судья."""
    if not piece["порч"]:
        return "there was nothing to spoil in it, or its judge was too slow:\n" + piece["слова"]
    return f"its judge noticed only {piece['замечено']} of {piece['порч']} spoils. Not noticed:\n" + "\n".join(f"  {spoil}" for spoil in piece["пропущены"][:25])


def trial(stand: bench.Stand, state: Path, place: Path) -> dict:
    """Приёмка одного состояния. В place/kit остаётся база из уцелевших кусков."""
    copy, build = place / "kit", place / "build"
    build.mkdir(parents=True)
    take(state, copy)
    out = {name: "; ".join(lines) for name, lines in flaws(copy).items() if name}
    for name in out:
        drop(copy, name)
    box = stand.box.open(copy, build, stand.material() | {"/opt/stand": bench.desk.HERE}, bench.hidden("sed"), "mutants17m", CPUS, ROOM)
    try:
        lost, words = whole(stand, box, copy)
        out |= lost
        torn = bool(out or words)
        found = {} if words else spoiled(stand, box, build, pieces(copy))
        if bad := [name for name, piece in found.items() if not piece["принят"]]:
            for name in bad:
                out[name] = weak(found[name])
                drop(copy, name)
            lost, words = whole(stand, box, copy)
            out |= lost
    finally:
        stand.box.stop(box)
    free = shutil.disk_usage(place).free >> 30
    shutil.rmtree(build, ignore_errors=True)        # сборки четырёх дорожек: следующая приёмка рядом с ними могла бы не влезть на диск
    (copy / "README.md").write_text(shelf(copy))
    return {"порвано": torn, "свободно на диске, ГБ": free, "годна": not words and bool(pieces(copy)), "остались": pieces(copy), "куски": found, "выброшены": out, "слова": words[-3000:]}


def accept(stand: bench.Stand, work: Path, spare: Path, place: Path) -> dict:
    """Приёмка шага. Последнее состояние порвано посреди правки или не годится совсем — принимается и последнее целое; берётся то, где уцелело больше."""
    tried = {"последнее": trial(stand, work, place / "последнее")}
    if (tried["последнее"]["порвано"] or not tried["последнее"]["годна"]) and spare.exists():
        tried["последнее целое"] = trial(stand, spare, place / "последнее целое")
    best = max(tried, key=lambda state: (tried[state]["годна"], len(tried[state]["остались"])))     # поровну — последнее
    (place / best / "kit").rename(place / "kit")
    return {"состояние": best} | tried[best]


def tell(report: dict) -> str:
    """Отчёт приёмки словами — для починки."""
    parts = ["Nothing is accepted, the kit as a whole does not work: " + report["слова"]] if report["слова"] else ["Accepted: " + (", ".join(report["остались"]) or "nothing") + "."]
    parts += [f"{name} is thrown out: {why}" for name, why in report["выброшены"].items()]
    return "\n\n".join(parts)


def settle(stand: bench.Stand, place: Path, steps: dict) -> dict:
    """Лучшая из принятых баз — в итог. Кладётся после каждой приёмки: обрыв починки не унесёт готовое."""
    best = max(steps, key=lambda step: (steps[step]["приёмка"]["годна"], len(steps[step]["приёмка"]["остались"]), step == "починка"))
    report, made = steps[best]["приёмка"], place / best / "kit"
    for name in ("kit", "judges"):
        shutil.rmtree(stand.out / name, ignore_errors=True)
    if report["годна"]:
        bench.keep(made / "src", stand.out / "kit" / "src")
        bench.keep(made / "tests", stand.out / "judges")
        for name in ("Cargo.toml", "README.md"):
            shutil.copy(made / name, stand.out / "kit" / name)
    found = {"шаги": steps, "взято после": best, "куски": report["остались"], "выброшены": list(report["выброшены"]), "база готова": report["годна"], "потрачено": stand.purse.spent}
    (stand.out / "digest.json").write_text(json.dumps(found, ensure_ascii=False, indent=1) + "\n")
    return {name: found[name] for name in ("взято после", "куски", "выброшены", "база готова", "потрачено")}


def digest(stand: bench.Stand, errors: Path, start: Path | None = None) -> dict:
    """Переваривание, приёмка, одна починка, снова приёмка. Берётся то, где уцелело больше кусков. start — сохранённая работа, если переваривание уже оплачено."""
    agent.TOOLS = [tool | {"description": CHECK} if tool["name"] == "run_checks" else tool for tool in agent.TOOLS]
    began, place, steps, found = time.monotonic(), Path(tempfile.mkdtemp(prefix="onion17b-")), {}, {}
    work, build, spare = place / "work", place / "build", place / "spare"
    for folder in (work / "src", work / "tests", build):
        folder.mkdir(parents=True)
    (work / "Cargo.toml").write_text(CARGO + "[dependencies]\n")
    (work / "src" / "lib.rs").write_text("")
    if start:
        bench.keep(start, work)
    (work / ".cargo").mkdir()
    (work / ".cargo" / "config.toml").write_text(bench.VENDORED)
    (place / "errors.txt").write_text(failures(stand, errors))
    task = texts.DIGEST
    for step, limit, memory in zip(("переваривание", "починка"), (FIRST, REPAIR), MEMORY):
        row = {}
        if step == "починка" or not start:
            box = stand.box.open(work, build, stand.material() | {"/opt/errors.txt": place / "errors.txt"}, bench.hidden("sed"), "work17m", CPUS, ROOM)
            try:
                record = loop.run(stand.client, stand.purse, MODEL, step, task, bench.hands(stand, box, lambda: checks(stand, box, work, build, spare)), system=texts.DIGEST_SYSTEM, max_calls=CALLS, max_cost=limit, max_context=memory, reply=REPLY, effort=stand.effort,
                                  progress=loop.Half(limit) if step == "переваривание" else None)
                bench.pack(stand.out / f"{step}.json.xz", {"задание": task, "вызовы": record["вызовы"], "переписка": bench.brief(record["переписка"])})
                row = bench.summary(record)
            finally:                    # что бы ни случилось дальше, оплаченная работа уже лежит в итоге
                bench.keep(work, stand.out / f"work-{step}")
                stand.box.stop(box)
        report = accept(stand, work, spare, place / step)
        steps[step] = row | {"приёмка": report}
        print(step, "|", row.get("конец"), "| цена", round(row.get("цена", 0), 4), "| порчи", {name: f"{one['замечено']}/{one['порч']}, не собралось {one['не собралось']}" for name, one in report["куски"].items()},
              "| остались", len(report["остались"]), "| выброшены", list(report["выброшены"]), "| состояние", report["состояние"], "| годна", report["годна"], "| свободно, ГБ", report["свободно на диске, ГБ"], flush=True)
        found = settle(stand, place, steps)
        if report["годна"] and not report["выброшены"] or time.monotonic() - began > LATEST:
            break
        if report["состояние"] != "последнее":      # чинить — то, что принимали
            for folder in ("src", "tests"):
                shutil.rmtree(work / folder)
            bench.keep(spare, work)
        shutil.rmtree(spare, ignore_errors=True)    # у починки своё последнее целое: принятое до неё уже лежит в итоге
        task = texts.DIGEST + texts.REPAIR.format(report=tell(report))
    shutil.rmtree(place, ignore_errors=True)
    return found
