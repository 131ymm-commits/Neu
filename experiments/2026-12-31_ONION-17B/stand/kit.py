"""База кусков: сильная модель переваривает, машина принимает, из карточек без кода выходит записка."""
from __future__ import annotations

import json
import lzma
import re
import shutil
import tempfile
from pathlib import Path

import bench
import agent
import desk
import docs
import table
import texts

MODEL = "claude-sonnet-5-6"
FIRST, REPAIR = 2.2, 0.8                # доллары: на переваривание и на починку после приёмки
NOTICED = 0.75                          # какую долю порч обязан заметить судья куска
MOST = 40                               # порч на кусок, не больше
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
    elif len(text.splitlines()) > 80:
        found.append(f"README.md has {len(text.splitlines())} lines, no more than 80 are allowed")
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
    done = stand.box.sh(box, "cd /work && cargo test 2>&1 | tail -n 70; exit ${PIPESTATUS[0]}", 600)
    return done["code"] == 0, done["text"]


def checks(stand: bench.Stand, box: str, work: Path) -> str:
    good, said = tested(stand, box)
    sizes = ", ".join(f"{name} {len((work / 'src' / f'{name}.rs').read_text(errors='replace').splitlines())}" for name in pieces(work))
    wrong = "\n".join(flaws(work)) or "nothing"
    return f"The tests {'pass' if good else 'FAIL'}.\nMissing in the kit: {wrong}\nLines in the pieces: {sizes or 'none'}\n\n{said}"


def failures(stand: bench.Stand, folder: Path) -> str:
    """Где ошиблись писавшие с нуля на утилитах, на которых учимся. Эти утилиты в проверку не входят."""
    parts = []
    for path in sorted(folder.glob("*-scratch-*/run.json")):
        row, got = json.loads(path.read_text()), json.loads(lzma.decompress(path.with_name("got.json.xz").read_bytes()))
        assert row["утилита"] in stand.choice["учимся"], row["утилита"]
        parts.append(f"===== {row['утилита']}: {row['случаев']['закрытые'] - row['верно']['закрытые']} of {row['случаев']['закрытые']} cases failed")
        parts += [bench.describe(case, got[case["key"]])[:1500] for case in stand.cases[row["утилита"]] if case["key"] in got][:5]
    return "\n\n".join(parts) + "\n"


def reading(stand: bench.Stand, place: Path, errors: Path) -> dict[str, Path]:
    """Что видит переваривающий: те же исходники, что и ветвь с пакетами, руководство к живым утилитам и чужие ошибки."""
    manual, secret = place / "manual", stand.secret()
    manual.mkdir()
    for name in live(stand):
        (manual / f"{name}.txt").write_text(docs.about(stand.kit / "coreutils.info", name, stand.twins(name)))
    (place / "errors.txt").write_text(failures(stand, errors))
    assert not secret & set(live(stand))
    return {"/opt/crates": stand.kit / "crates", "/opt/utils": bench.sources(stand, place / "utils", set()), "/opt/manual": manual, "/opt/errors.txt": place / "errors.txt"}


def live(stand: bench.Stand) -> list[str]:
    """Утилиты той же семьи, которых нет в проверке."""
    book = docs.nodes((stand.kit / "coreutils.info").read_text(encoding="utf-8"))
    return sorted(name for name in set(stand.choice["той же семьи"]) & stand.installed - stand.secret() if f"{name} invocation" in book)


def accept(stand: bench.Stand, work: Path, place: Path) -> dict:
    """Приёмка: проверки базы проходят, форма цела, каждая порча куска показана его судье."""
    copy, out = place / "accept", place / "accepted"
    shutil.rmtree(copy, ignore_errors=True)
    shutil.rmtree(out, ignore_errors=True)
    shutil.copytree(work, copy, ignore=shutil.ignore_patterns("target"))
    out.mkdir()
    box = stand.box.open(copy, out, {"/opt/stand": bench.HERE}, stand.hidden(stand.secret()), stand.kit / "busybox", "mutants17b", 4)
    report = {"форма": flaws(work), "куски": {}}
    try:
        report["проверки проходят"], said = tested(stand, box)
        if not report["проверки проходят"]:
            return report | {"слова": said[-3000:]}
        for name in pieces(work):
            done = stand.box.sh(box, f"bash /opt/stand/spoil.sh {name} {MOST}", 1500)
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
        return "\n\n".join(parts + ["The tests fail:\n" + report["слова"]])
    for name, piece in report["куски"].items():
        missed = "\n".join(f"  not noticed: {spoil}" for spoil in piece["пропущены"][:25])
        parts.append(f"{name}: the judge noticed {piece['замечено']} of {piece['порч']} spoils, {'accepted' if piece['принят'] else 'NOT accepted'}\n{missed}")
    return "\n\n".join(parts)


def trim(work: Path, report: dict) -> list[str]:
    """Выбросить непринятое и всё, что на нём стоит."""
    out = [name for name in pieces(work) if not report["куски"].get(name, {}).get("принят")]
    while more := [name for name in pieces(work) if name not in out and re.search(rf"\b(crate|super)::(\{{[^}}]*\b)?({'|'.join(out) or '-'})\b", (work / "src" / f"{name}.rs").read_text(errors="replace"))]:
        out += more
    for name in out:
        (work / "src" / f"{name}.rs").unlink()
        (work / "tests" / f"{name}.rs").unlink(missing_ok=True)
        for path in (work / "src" / "lib.rs", work / "README.md"):
            if path.exists():
                path.write_text("".join(line for line in path.read_text().splitlines(True) if not re.search(rf"\b{name}\b", line)))
    return out


def shelf(stand: bench.Stand, work: Path, out: Path) -> None:
    """Готовая база для пишущих и записка: те же карточки без кода."""
    kit, notes = out / "kit", out / "notes"
    (kit / "src").mkdir(parents=True)
    notes.mkdir(parents=True)
    readme = (work / "README.md").read_text(errors="replace")
    (kit / "README.md").write_text(readme)
    (kit / "ORIGIN.md").write_text("The pieces were rebuilt from the sources of the uutils project (coreutils 0.8.0), given out under this license:\n\n" + (stand.kit / "crates/uucore/LICENSE").read_text())
    (notes / "README.md").write_text(re.sub(r"(?:src/)?\b(\w+)\.rs\b", r"\1.md", readme))
    for name in pieces(work):
        shutil.copy(work / "src" / f"{name}.rs", kit / "src" / f"{name}.rs")
        (notes / f"{name}.md").write_text(card(work / "src" / f"{name}.rs") + "\n")
    shutil.copytree(work, out / "work", ignore=shutil.ignore_patterns("target", "Cargo.lock"))


def digest(stand: bench.Stand, errors: Path) -> dict:
    """Переваривание, приёмка, одна починка, снова приёмка; непринятое выбрасывается."""
    agent.SYSTEM = texts.DIGEST_SYSTEM
    agent.TOOLS = [tool | {"description": CHECK} if tool["name"] == "run_checks" else tool for tool in agent.TOOLS]
    place, told = Path(tempfile.mkdtemp(prefix="onion17b-")), {}
    work, build = place / "work", place / "build"
    for folder in (work / "src", work / "tests", build):
        folder.mkdir(parents=True)
    (work / "Cargo.toml").write_text(CARGO)
    (work / "src" / "lib.rs").write_text("")
    task, read = texts.DIGEST.format(live=", ".join(live(stand))), reading(stand, place, errors)
    box = stand.box.open(work, build, read, stand.hidden(stand.secret()), stand.kit / "busybox")
    try:
        for step, limit in (("переваривание", FIRST), ("починка", REPAIR)):
            tools = bench.hands(stand, box, lambda: checks(stand, box, work))
            record = agent.run(stand.client, stand.purse, MODEL, step, task, tools, max_calls=90, max_cost=limit, max_context=150_000, effort=stand.effort)
            report = accept(stand, work, place)
            told[step] = bench.summary(record) | {"приёмка": report}
            talk = {"задание": task, "вызовы": record["вызовы"], "переписка": bench.brief(record["переписка"])}
            (stand.out / f"{step}.json.xz").write_bytes(lzma.compress(json.dumps(talk, ensure_ascii=False).encode()))
            print(step, "|", record["конец"], "| цена", round(record["цена"], 4), "| куски", {name: f"{one['замечено']}/{one['порч']}" for name, one in report["куски"].items()}, "| форма", report["форма"], flush=True)
            if report["проверки проходят"] and not report["форма"] and report["куски"] and all(one["принят"] for one in report["куски"].values()):
                break
            task += texts.REPAIR.format(report=tell(report))
        out = trim(work, report) if report["проверки проходят"] else pieces(work)
        good, said = tested(stand, box) if out and report["проверки проходят"] else (report["проверки проходят"], "")
        if good and pieces(work):
            shelf(stand, work, stand.out)
        else:
            shutil.copytree(work, stand.out / "work", ignore=shutil.ignore_patterns("target"))
    finally:
        stand.box.stop(box)
    found = {"шаги": told, "выброшены": out, "остались": pieces(work), "база готова": bool(good and pieces(work)), "слова": said[-1500:], "потрачено": stand.purse.spent}
    (stand.out / "digest.json").write_text(json.dumps(found, ensure_ascii=False, indent=1) + "\n")
    shutil.rmtree(place, ignore_errors=True)
    return {name: found[name] for name in ("выброшены", "остались", "база готова", "потрачено")}
