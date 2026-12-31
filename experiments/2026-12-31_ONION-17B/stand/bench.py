"""Один прогон: папка с заданием, инструменты модели, приговор на закрытых случаях, запись."""
from __future__ import annotations

import base64
import json
import lzma
import re
import shutil
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "judge")]
import desk  # noqa: E402  (кладёт на путь стенд ONION-01)
import agent  # noqa: E402
import docs  # noqa: E402
import referee  # noqa: E402
import table  # noqa: E402
import texts  # noqa: E402

VENDORED = '[source.crates-io]\nreplace-with = "ready"\n[source.ready]\ndirectory = "/opt/crates"\n'
EMPTY = '[package]\nname = "{}"\nversion = "0.1.0"\nedition = "2024"\n\n[dependencies]\n'
USAGE = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens")


@dataclass
class Stand:
    """Всё, что приготовил image.sh, выбор утилит и настройки прогона."""
    kit: Path                      # папка image.sh
    choice: dict                   # choice.json: на ком проверяем и кто чей близнец
    kept: dict[str, list[str]]     # случаи, которые проходит сама GNU
    out: Path
    client: object
    purse: object
    model: str = "claude-haiku-5-5"
    effort: str = "medium"
    max_calls: int = 80
    max_cost: float = 0.10
    examples: int = 10
    pieces: Path | None = None     # база кусков
    notes: Path | None = None      # записка: те же карточки без кода

    def __post_init__(self) -> None:
        self.cases = table.load(self.kit / "cases.jsonl")
        self.box = desk.Writer()
        self.installed = {path.name for path in (self.kit / "gnu").iterdir()}

    def twins(self, prog: str) -> list[str]:
        return next((group for group in self.choice["близнецы"] if prog in group), [prog])

    def secret(self) -> set[str]:
        """Те, на ком проверяем, с близнецами: их исходников не видит никто, а живыми их не видит переваривающий."""
        return {name for prog in self.choice["проверка"] for name in self.twins(prog)} | {"checksum_common"}

    def hidden(self, progs) -> list[str]:
        return sorted(set(progs) & self.installed)

    def sides(self, prog: str) -> tuple[list[dict], list[dict]]:
        kept = set(self.kept[prog])
        return table.split(prog, [case for case in self.cases[prog] if case["family"] in kept], self.examples)


LEGEND = """Example runs of `{}`. In the texts below, control characters and bytes that are not UTF-8 are shown as \\xNN. The line "\\ no newline at the end"
is not a part of the text above it: it says that the text does not end with a newline.
"""


def shown(what: str, data: str, most: int = 2000) -> str:
    """Текст под заголовком. Есть ли в конце перевод строки, видно всегда: для этих утилит это другой вход и другой ответ."""
    if not data:
        return f"--- {what}: empty"
    text, ends = table.text(data, most), base64.b64decode(data).endswith(b"\n")
    return f"--- {what}:\n" + text.removesuffix("\n") + ("" if ends else "\n\\ no newline at the end")


def describe(case: dict, got: dict | None = None) -> str:
    """Случай словами — для модели."""
    parts = [f"$ {table.text(case['before'])}{case['prog']} {table.text(case['args'])}"]
    parts += [shown(f"file {name}", inside, 1500) for name, inside in case["files"].items()]
    parts += [f"--- environment {name}={value}" for name, value in case["env"].items() if name not in ("LC_ALL", "LANG", "LANGUAGE")]
    parts += [f"--- expected exit code: {case['exit']}", shown("expected standard output", case["out"])]
    if case["err"]:
        parts.append(shown("expected standard error", case["err"]))
    if got:
        parts += [f"--- got exit code: {'none, stopped as too slow' if got['late'] else got['code']}", shown("got standard output", got["out"])]
        if got["err"] or case["err"]:
            parts.append(shown("got standard error", got["err"], 700))
    return "\n".join(parts)


def show(cases: list[dict]) -> str:
    """Файл с примерами: один вид от каждого случая, остальные виды — словами."""
    seen, parts = set(), []
    for case in cases:
        if case["family"] not in seen:
            seen.add(case["family"])
            kinds = sum(other["family"] == case["family"] for other in cases)
            parts.append(f"===== EXAMPLE {len(parts) + 1}\n" + describe(case) + ("\n--- the same is checked with the file given on standard input and through a pipe" if kinds > 1 else ""))
    return "\n\n".join([LEGEND.format(cases[0]["prog"]), *parts]) + "\n"


def prepare(stand: Stand, prog: str, arm: str, work: Path) -> str:
    """Рабочая папка и текст задания."""
    opened, _ = stand.sides(prog)
    (work / "src").mkdir(parents=True)
    (work / "Cargo.toml").write_text(EMPTY.format(prog))
    (work / "src" / "main.rs").write_text("fn main() {}\n")
    (work / "manual.txt").write_text(docs.about(stand.kit / "coreutils.info", prog, stand.twins(prog)))
    (work / "examples.txt").write_text(show(opened))
    if arm == "crates":
        (work / ".cargo").mkdir()
        (work / ".cargo" / "config.toml").write_text(VENDORED)
    others = [name for name in stand.twins(prog) if name != prog]
    twins = f", and neither are its twins {', '.join(f'`{name}`' for name in others)}" if others else ""
    return texts.TASK.format(prog=prog, count=len({case["family"] for case in opened}), twins=twins, arm=texts.ARM[arm])


def reading(stand: Stand, prog: str, arm: str, place: Path) -> dict[str, Path]:
    """Что ветвь видит сверх задания, только для чтения."""
    if arm == "crates":
        return {"/opt/crates": stand.kit / "crates", "/opt/utils": sources(stand, place / "utils", {*stand.twins(prog)})}
    return {"kit": {"/kit": stand.pieces}, "notes": {"/notes": stand.notes}}.get(arm, {})


def sources(stand: Stand, folder: Path, hidden: set[str]) -> Path:
    """Исходники утилит uutils без тех, на ком проверяем, и без спрятанных."""
    hidden = hidden | stand.secret()
    shutil.copytree(stand.kit / "utils", folder, ignore=lambda at, names: [name for name in names if Path(at) == stand.kit / "utils" and name in hidden])
    return folder


def judge(stand: Stand, prog: str, build: Path, cases: list[dict]) -> dict[str, dict]:
    """Ответы программы. Опоздавшие случаи спрашиваем второй раз: заминка раннера — не ошибка программы."""
    got = referee.ask(build / "release", prog, cases)
    if late := [case for case in cases if got[case["key"]]["late"]]:
        got |= referee.ask(build / "release", prog, late)
    return got


def compile(stand: Stand, name: str) -> tuple[bool, str]:
    done = stand.box.sh(name, "cd /work && cargo build --release 2>&1", 600)  # без tail и head: в коробке их может не быть
    return done["code"] == 0, done["text"]


def checks(stand: Stand, prog: str, name: str, build: Path) -> str:
    """Ответ инструмента run_checks."""
    good, said = compile(stand, name)
    if not good or not (build / "release" / prog).is_file():
        return "The program does not build:\n" + said if not good else f"There is no binary called {prog}."
    opened, _ = stand.sides(prog)
    got = judge(stand, prog, build, opened)
    right = table.families(opened, got)
    bad = [case for case in opened if not table.compare(case, got[case["key"]])["full"]]
    head = f"{sum(mark['main'] for mark in right.values())} of {len(right)} examples pass; with error messages, {sum(mark['full'] for mark in right.values())} of {len(right)}."
    return "\n\n".join([head] + ["===== FAILED\n" + describe(case, got[case["key"]]) for case in bad[:3]])


def hands(stand: Stand, name: str, check) -> dict:
    """Инструменты модели."""
    def bash(asked: dict) -> tuple[str, bool]:
        if asked.get("restart"):
            return "The shell is restarted.", False
        done = stand.box.sh(name, asked["command"], desk.SECONDS)
        return done["text"] + (f"\n[stopped after {desk.SECONDS} seconds]" if done["late"] else f"\n[exit code {done['code']}]" if done["code"] else ""), False

    def edit(asked: dict) -> tuple[str, bool]:
        done = stand.box.edit(name, asked)
        return done["text"], not done["ok"]

    return {"bash": bash, "str_replace_based_edit_tool": edit, "run_checks": lambda asked: (check(), False)}


def verdict(stand: Stand, prog: str, work: Path, read: dict[str, Path], place: Path) -> dict:
    """Программа собирается заново из одних исходников и судится на всех случаях."""
    build = place / "clean"
    build.mkdir()
    name = stand.box.open(work, build, read, stand.hidden(stand.twins(prog)))
    try:
        good, said = compile(stand, name)
    finally:
        stand.box.stop(name)
    good = good and (build / "release" / prog).is_file()
    opened, closed = stand.sides(prog)
    found = {"собралась": good, "случаев": {}, "верно": {}, "верно со словами": {}, "промахи": []}
    if not good:
        found["сборка"] = said[-1500:]
    for side, cases in (("открытые", opened), ("закрытые", closed)):
        got = judge(stand, prog, build, cases) if good else {}
        right = table.families(cases, got) if good else {case["family"]: {"main": False, "full": False} for case in cases}
        found["случаев"][side] = len(right)
        found["верно"][side] = sum(mark["main"] for mark in right.values())
        found["верно со словами"][side] = sum(mark["full"] for mark in right.values())
        found["промахи"] += [{"случай": family, "сторона": side, "вывод": mark["main"]} for family, mark in right.items() if not mark["full"]]
        if good and side == "закрытые":
            found["вышло"] = {case["key"]: got[case["key"]] for case in cases if not table.compare(case, got[case["key"]])["main"]}
    code = "\n".join(path.read_text(errors="replace") for path in sorted(work.rglob("*.rs")))
    found["строк"] = len(code.splitlines())
    found["зовёт другие программы"] = bool(re.search(r"process::(Command|\{[^}]*\bCommand\b)", code))  # одно Command::new — это ещё и разбор ключей в clap
    return found


def brief(talk: list[dict]) -> list[dict]:
    """Переписка для записи: слова модели целиком, ответы инструментов — начало."""
    for message in talk:
        for part in message["content"] if isinstance(message["content"], list) else []:
            if part.get("type") == "tool_result" and len(part["content"]) > 2000:
                part["content"] = part["content"][:2000] + f" [ещё {len(part['content']) - 2000}]"
    return talk


def keep(stand: Stand, who: str, row: dict, record: dict, task: str, work: Path) -> None:
    folder = stand.out / who
    folder.mkdir(parents=True)
    (folder / "got.json.xz").write_bytes(lzma.compress(json.dumps(row.pop("вышло", {})).encode()))
    (folder / "run.json").write_text(json.dumps(row, ensure_ascii=False, indent=1) + "\n")
    talk = {"задание": task, "вызовы": record["вызовы"], "переписка": brief(record["переписка"])}
    (folder / "talk.json.xz").write_bytes(lzma.compress(json.dumps(talk, ensure_ascii=False).encode()))
    shutil.copytree(work, folder / "program", ignore=shutil.ignore_patterns("manual.txt", "examples.txt", "target", "Cargo.lock", ".cargo"))


def summary(record: dict) -> dict:
    row = {key: record.get(key) for key in ("модель", "конец", "ошибка", "отказ", "цена", "секунд", "счетов", "использовано вызовов инструментов", "инструменты")}
    return row | {"слов": {key: sum(call[key] for call in record["вызовы"]) for key in USAGE}}


def run(stand: Stand, prog: str, arm: str, repeat: int) -> dict:
    """Прогон целиком: программа пишется, собирается начисто и судится."""
    who = f"{prog}-{arm}-{repeat}"
    place = Path(tempfile.mkdtemp(prefix="onion17b-"))
    try:
        work, build = place / "work", place / "build"
        work.mkdir()
        build.mkdir()
        task = prepare(stand, prog, arm, work)
        read = reading(stand, prog, arm, place)
        name = stand.box.open(work, build, read, stand.hidden(stand.twins(prog)))
        try:
            record = agent.run(stand.client, stand.purse, stand.model, who, task, hands(stand, name, lambda: checks(stand, prog, name, build)),
                               max_calls=stand.max_calls, max_cost=stand.max_cost, effort=stand.effort)
        finally:
            stand.box.stop(name)
        row = {"утилита": prog, "ветвь": arm, "повтор": repeat} | summary(record) | verdict(stand, prog, work, read, place)
        keep(stand, who, row, record, task, work)
        return row
    finally:
        shutil.rmtree(place, ignore_errors=True)
