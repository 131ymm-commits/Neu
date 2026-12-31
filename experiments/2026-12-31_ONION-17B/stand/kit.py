"""База кусков: сильная модель переваривает, машина принимает, непринятое выбрасывается."""
from __future__ import annotations

import json
import re
import shutil
import tempfile
from pathlib import Path

import bench
import agent
import cases
import texts

MODEL = "claude-sonnet-5-6"
FIRST, REPAIR = 2.0, 0.5                # доллары: на переваривание и на починку после приёмки
CALLS = 120
NOTICED = 0.75                          # какую долю порч обязан заметить судья куска
MOST = 40                               # порч на кусок, не больше
LINES = 80                              # строк в README, не больше: он целиком попадает в задание
HEADS = ("Promises:", "Does not promise:", "Example:", "From:", "Checked:")
CARGO = '[package]\nname = "kit"\nversion = "0.1.0"\nedition = "2024"\n\n[dependencies]\n'
CHECK = "Builds the kit, runs all its tests and reports what is missing in the kit. Takes no input."


def card(piece: Path) -> str:
    """Карточка — строки `//!` в начале файла."""
    lines = []
    for line in piece.read_text(errors="replace").splitlines():
        if not line.startswith("//!"):
            break
        lines.append(line[3:].removeprefix(" "))
    return "\n".join(lines)


def pieces(work: Path) -> list[str]:
    return sorted(path.stem for path in (work / "src").glob("*.rs") if path.stem != "lib")


def flaws(work: Path) -> list[str]:
    """Чего не хватает базе по форме."""
    found, readme = [], work / "README.md"
    text = readme.read_text(errors="replace") if readme.exists() else ""
    if not text:
        found.append("README.md is missing")
    elif len(text.splitlines()) > LINES:
        found.append(f"README.md has {len(text.splitlines())} lines, no more than {LINES} are allowed")
    if not pieces(work):
        found.append("there are no pieces in src/")
    for name in pieces(work):
        head = card(work / "src" / f"{name}.rs")
        found += [f"src/{name}.rs: the card has no heading `{part}`" for part in HEADS if part not in head]
        if not (work / "tests" / f"{name}.rs").exists():
            found.append(f"src/{name}.rs has no judge tests/{name}.rs")
        if not re.search(rf"\b{name}\b", text):
            found.append(f"README.md does not mention {name}")
    return found


def tested(stand: bench.Stand, box: str) -> tuple[bool, str]:
    """Собирается без предупреждений, и все проверки проходят."""
    built = stand.box.sh(box, "cd /work && touch src/lib.rs && cargo build 2>&1", 600)
    if built["code"] or any("warning" in line and "future version of Rust" not in line for line in built["text"].splitlines()):  # о чужих пакетах cargo предупреждает только так
        return False, built["text"]
    done = stand.box.sh(box, "cd /work && cargo test 2>&1", 900)
    return done["code"] == 0, done["text"]


def checks(stand: bench.Stand, box: str, work: Path) -> str:
    good, said = tested(stand, box)
    sizes = ", ".join(f"{name} {len((work / 'src' / f'{name}.rs').read_text(errors='replace').splitlines())}" for name in pieces(work))
    wrong = "\n".join(flaws(work)) or "nothing"
    return f"The kit {'builds without warnings and its tests pass' if good else 'FAILS'}.\nMissing in the kit: {wrong}\nLines in the pieces: {sizes or 'none'}\n\n{said}"


def failures(stand: bench.Stand, folder: Path) -> str:
    """Где ошиблись писавшие без базы на программах пробы. В проверку эти программы не входят."""
    parts = []
    for path in sorted(folder.glob("*-crates-*/run.json")):
        row = json.loads(path.read_text())
        got, (_, closed) = json.loads(bench.lzma.decompress(path.with_name("got.json.xz").read_bytes()))["вышло"], stand.sides(row["программа"])
        parts.append(f"===== {row['программа']}: {row['случаев']['закрытые'] - row['верно']['закрытые']} of {row['случаев']['закрытые']} hidden cases failed" + ("" if row["собралась"] else "; the program did not build"))
        parts += [cases.describe(case, got[case["id"]])[:1500] for case in closed if case["id"] in got][:6]
    return "\n\n".join(parts).replace("\0", "\\0") + "\n"


def accept(stand: bench.Stand, work: Path, place: Path) -> dict:
    """Приёмка: форма цела, сборка чистая, проверки проходят, каждая порча куска показана его судье."""
    copy, out = place / "accept", place / "accepted"
    shutil.rmtree(copy, ignore_errors=True)
    shutil.rmtree(out, ignore_errors=True)
    shutil.copytree(work, copy, ignore=shutil.ignore_patterns("target"))
    out.mkdir()
    box = stand.box.open(copy, out, stand.material() | {"/opt/stand": bench.desk.HERE}, bench.hidden("sed"), "mutants17m", 4)
    report = {"форма": flaws(work), "куски": {}}
    try:
        report["проверки проходят"], said = tested(stand, box)
        if not report["проверки проходят"]:
            return report | {"слова": said[-3000:]}
        for name in pieces(work):
            done = stand.box.sh(box, f"bash /opt/stand/spoil.sh {name} {MOST}", 1800)
            found = out / name / "mutants.out"
            kinds = {kind: (found / f"{kind}.txt").read_text().splitlines() if (found / f"{kind}.txt").exists() else [] for kind in ("caught", "missed", "timeout", "unviable")}
            seen = len(kinds["caught"]) + len(kinds["timeout"])
            built = seen + len(kinds["missed"])
            report["куски"][name] = {"порч": built, "замечено": seen, "пропущены": kinds["missed"], "принят": built > 0 and seen >= NOTICED * built}
            if not built:
                report["куски"][name]["слова"] = done["text"][-1500:]
    finally:
        stand.box.stop(box)
    return report


def tell(report: dict) -> str:
    """Отчёт приёмки словами — для починки."""
    parts = [f"Missing in the kit: {'; '.join(report['форма']) or 'nothing'}"]
    if not report["проверки проходят"]:
        return "\n\n".join(parts + ["It does not build without warnings, or its tests fail:\n" + report["слова"]])
    for name, piece in report["куски"].items():
        missed = "\n".join(f"  not noticed: {spoil}" for spoil in piece["пропущены"][:25])
        parts.append(f"{name}: the judge noticed {piece['замечено']} of {piece['порч']} spoils, {'accepted' if piece['принят'] else 'NOT accepted'}\n{missed}")
    return "\n\n".join(parts)


def trim(work: Path, report: dict) -> list[str]:
    """Выбросить непринятое, неоформленное и всё, что на них стоит. Из README уходит то, что начинается с имени куска: строка с продолжением или раздел; лишние строки в конце — тоже."""
    formless = {name for name in pieces(work) for flaw in flaws(work) if flaw.startswith(f"src/{name}.rs") or flaw == f"README.md does not mention {name}"}
    out = [name for name in pieces(work) if name in formless or not report["куски"].get(name, {}).get("принят")]
    while more := [name for name in pieces(work) if name not in out and any(re.search(rf"\b(crate|super|kit)::(\{{[^}}]*\b)?{lost}\b", (work / "src" / f"{name}.rs").read_text(errors="replace")) for lost in out)]:
        out += more
    for name in out:
        (work / "src" / f"{name}.rs").unlink()
        (work / "tests" / f"{name}.rs").unlink(missing_ok=True)
        lib, readme = work / "src" / "lib.rs", work / "README.md"
        lib.write_text("".join(line for line in lib.read_text().splitlines(True) if not re.match(rf"\s*(pub )?(mod|use) (crate::)?{name}\b", line)))
        if not readme.exists():
            continue
        kept, skip = [], ""
        for line in readme.read_text(errors="replace").splitlines(True):
            if re.match(rf"\W*(src/|kit::)?{name}\b", line):
                skip = "до заголовка" if line.startswith("#") else "продолжение"
            elif line.startswith("#") or skip == "продолжение" and not re.match(r"\s+\S", line):
                skip = ""
            if not skip:
                kept.append(line)
        readme.write_text("".join(kept))
    if (readme := work / "README.md").exists():
        readme.write_text("".join(readme.read_text(errors="replace").splitlines(True)[:LINES]))
    return out


def settle(stand: bench.Stand, work: Path, report: dict, copy: Path) -> dict:
    """Что от базы осталось бы, прими мы её сейчас. Копия, а не сама папка: неудачная починка не должна испортить годное."""
    shutil.copytree(work, copy, ignore=shutil.ignore_patterns("target", "Cargo.lock"))
    if not report["проверки проходят"]:
        return {"годна": False, "куски": [], "выброшены": [], "форма": report["форма"]}
    out, build = trim(copy, report), copy.with_name(copy.name + "-build")
    build.mkdir()
    box = stand.box.open(copy, build, stand.material(), bench.hidden("sed"))
    try:
        good, said = tested(stand, box)
    finally:
        stand.box.stop(box)
    return {"годна": good and bool(pieces(copy)) and not flaws(copy), "куски": pieces(copy), "выброшены": out, "форма": flaws(copy), "слова": "" if good else said[-1500:]}


def digest(stand: bench.Stand, errors: Path) -> dict:
    """Переваривание, приёмка, одна починка, снова приёмка. Берётся то, где принятых кусков больше."""
    agent.SYSTEM = texts.DIGEST_SYSTEM
    agent.TOOLS = [tool | {"description": CHECK} if tool["name"] == "run_checks" else tool for tool in agent.TOOLS]
    place, steps = Path(tempfile.mkdtemp(prefix="onion17b-")), {}
    work, build = place / "work", place / "build"
    for folder in (work / "src", work / "tests", work / ".cargo", build):
        folder.mkdir(parents=True)
    (work / "Cargo.toml").write_text(CARGO)
    (work / ".cargo" / "config.toml").write_text(bench.VENDORED)
    (work / "src" / "lib.rs").write_text("")
    (place / "errors.txt").write_text(failures(stand, errors))
    task = texts.DIGEST
    box = stand.box.open(work, build, stand.material() | {"/opt/errors.txt": place / "errors.txt"}, bench.hidden("sed"))
    try:
        for step, limit in (("переваривание", FIRST), ("починка", REPAIR)):
            tools = bench.hands(stand, box, lambda: checks(stand, box, work))
            record = agent.run(stand.client, stand.purse, MODEL, step, task, tools, max_calls=CALLS, max_cost=limit, max_context=150_000, effort=stand.effort)
            report = accept(stand, work, place)
            steps[step] = bench.summary(record) | {"приёмка": report, "итог": settle(stand, work, report, place / f"after-{len(steps)}")}
            bench.pack(stand.out / f"{step}.json.xz", {"задание": task, "вызовы": record["вызовы"], "переписка": bench.brief(record["переписка"])})
            print(step, "|", record["конец"], "| цена", round(record["цена"], 4), "| куски", {name: f"{one['замечено']}/{one['порч']}" for name, one in report["куски"].items()}, "| форма", report["форма"],
                  "| годна", steps[step]["итог"]["годна"], len(steps[step]["итог"]["куски"]), flush=True)
            if steps[step]["итог"]["годна"] and not steps[step]["итог"]["выброшены"]:
                break
            task += texts.REPAIR.format(report=tell(report))
    finally:
        stand.box.stop(box)
    best = max(steps, key=lambda step: (steps[step]["итог"]["годна"], len(steps[step]["итог"]["куски"]), step == "починка"))
    chosen, ready = place / f"after-{list(steps).index(best)}", steps[best]["итог"]["годна"]
    shutil.copytree(chosen, stand.out / "work", ignore=shutil.ignore_patterns(".cargo"))
    if ready:
        (stand.out / "kit").mkdir()
        shutil.copytree(chosen / "src", stand.out / "kit" / "src")
        for name in ("Cargo.toml", "README.md"):
            shutil.copy(chosen / name, stand.out / "kit" / name)
    found = {"шаги": steps, "взято после": best, "куски": steps[best]["итог"]["куски"], "выброшены": steps[best]["итог"]["выброшены"], "база готова": ready, "потрачено": stand.purse.spent}
    (stand.out / "digest.json").write_text(json.dumps(found, ensure_ascii=False, indent=1) + "\n")
    shutil.rmtree(place, ignore_errors=True)
    return {name: found[name] for name in ("взято после", "куски", "выброшены", "база готова", "потрачено")}
