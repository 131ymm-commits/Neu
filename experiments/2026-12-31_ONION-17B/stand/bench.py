"""Один прогон: папка с заданием, инструменты модели, приговор на закрытых случаях, запись."""
from __future__ import annotations

import hashlib
import json
import lzma
import os
import re
import shutil
import stat
import subprocess
import tarfile
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

import desk  # кладёт на путь стенд ONION-01
import agent
import cases
import loop
import texts

VENDORED = '[source.crates-io]\nreplace-with = "ready"\n[source.ready]\ndirectory = "/opt/crates"\n'
EMPTY = '[package]\nname = "{}"\nversion = "0.1.0"\nedition = "2024"\n\n[dependencies]\n'
USAGE = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens")
SAMPLE = 120                              # секунд на открытые случаи, когда их просит пишущий
LARGE = 1 << 20                           # файл больше мегабайта в записи не нужен
WHOLE = 10                                # у стольких промахов ответ хранится целиком: по ним переваривающему показывают ошибки


@dataclass
class Stand:
    """Всё, что приготовил image.sh, и настройки прогона."""
    kit: Path                      # папка image.sh
    out: Path
    client: object
    purse: object
    pieces: Path | None = None     # база кусков
    model: str = "claude-haiku-5-5"
    effort: str = "medium"
    max_calls: int = 120
    max_cost: float = 0.15
    max_context: int = 64_000      # вместе с длинным ответом и сводкой — меньше 100 тысяч: дальше запрос впятеро дороже
    reply: int = 32_000
    rows: dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.box = desk.Writer()
        self.about = json.loads((self.kit / "programs.json").read_text())
        if self.pieces:                 # база вместе с судьями кусков: тому, кто её делал, сказано, что программисты их видят
            self.shelf = tempfile.TemporaryDirectory(prefix="onion17b-kit-")
            shutil.copytree(self.pieces, Path(self.shelf.name) / "kit")
            shutil.copytree(self.pieces.with_name("judges"), Path(self.shelf.name) / "kit" / "tests")

    def sides(self, prog: str) -> tuple[list[dict], list[dict]]:
        if prog not in self.rows:
            self.rows[prog] = cases.sides(cases.load(self.kit / "mirror", prog), prog)
        return self.rows[prog]

    def material(self) -> dict[str, Path]:
        """Сырьё, одинаковое для всех: пишущих с базой, без базы и для того, кто базу делает."""
        return {"/opt/crates": self.kit / "crates", "/opt/PACKAGES.txt": self.kit / "PACKAGES.txt", "/opt/utils": self.kit / "utils"}

    def needs(self, arm: str) -> dict[str, Path]:
        """Что нужно для чистой сборки программы."""
        return self.material() | ({"/kit": Path(self.shelf.name) / "kit"} if arm == "kit" else {})


def hidden(prog: str) -> list[str]:
    """Кто из программ набора есть в образе живым: у того, кто её пишет, её нет. У cprepro это препроцессор gcc; собирать Rust он не нужен."""
    gcc = "/usr/lib/gcc/x86_64-linux-gnu/12"
    return {"sed": ["/usr/bin/sed"], "numfmt": ["/usr/bin/numfmt"], "cprepro": [f"{gcc}/cc1", f"{gcc}/cc1plus"]}.get(prog, [])


def vendor(work: Path) -> None:
    """Пакеты cargo берёт из папки, а не из сети."""
    (work / ".cargo").mkdir(exist_ok=True)
    (work / ".cargo" / "config.toml").write_text(VENDORED)


def prepare(stand: Stand, prog: str, arm: str, place: Path) -> tuple[str, dict[str, Path]]:
    """Рабочая папка. Ответ: задание и что видит пишущий."""
    opened, _ = stand.sides(prog)
    work, shown = place / "work", place / "cases"
    (work / "src").mkdir(parents=True)
    (work / "Cargo.toml").write_text(EMPTY.format(prog))
    vendor(work)
    (work / "src" / "main.rs").write_text("fn main() {}\n")
    cases.lay(opened, shown, f"/build/release/{prog}")
    kit = texts.KIT.format(shelf=(stand.pieces / "README.md").read_text()) if arm == "kit" else ""
    about = stand.about[prog]["about"].strip()
    task = texts.TASK.format(name=prog, count=len(opened), about=about + "\n" if about else "", packages=(stand.kit / "packages.md").read_text().strip(), kit=kit)
    return task, stand.needs(arm) | {"/docs": stand.kit / "mirror" / "mc" / prog / "docs", "/cases": shown}


def compile(stand: Stand, box: str) -> tuple[bool, str]:
    done = stand.box.sh(box, "(cd /work && cargo build --release) 2>&1", 600)
    return done["code"] == 0, done["text"]


def checks(stand: Stand, prog: str, box: str, build: Path) -> tuple[float, str]:
    """Ответ инструмента run_checks и доля открытых случаев, которые прошли."""
    good, said = compile(stand, box)
    if not good or not (build / "release" / prog).is_file():
        return 0.0, "The program does not build:\n" + said if not good else f"There is no binary called {prog}."
    opened, _ = stand.sides(prog)
    try:
        got = cases.ask(build / "release", [f"/prog/{prog}"], opened, whole=SAMPLE)
        return sum(cases.right(row, got[row["id"]]) for row in opened) / len(opened), cases.told(opened, got)
    except (subprocess.SubprocessError, OSError):
        return 0.0, "The program builds, but running it on the example cases brought the judge down: it probably prints or allocates without end."


def hands(stand: Stand, box: str, check) -> dict:
    """Инструменты модели. Отказ коробки — ответ словами; пять отказов подряд — сбой стенда."""
    fell = []

    def safe(tool):
        def call(asked: dict) -> tuple[str, bool]:
            try:
                said = tool(asked)
                fell.clear()
                return said
            except (RuntimeError, OSError, subprocess.SubprocessError) as error:
                fell.append(error)
                if len(fell) == 5:      # loop.run закончит прогон и отдаст переписку: оплаченное не пропадёт
                    raise agent.Fatal(f"коробка отказала пять раз подряд: {type(error).__name__} {str(error)[:300]}") from error
                return f"The tool failed ({type(error).__name__}). Try something lighter.", True
        return call

    def bash(asked: dict) -> tuple[str, bool]:
        if asked.get("restart"):
            return "The shell is restarted.", False
        done = stand.box.sh(box, asked["command"], desk.SECONDS)
        return done["text"] + (f"\n[stopped after {desk.SECONDS} seconds]" if done["late"] else f"\n[exit code {done['code']}]" if done["code"] else ""), False

    def edit(asked: dict) -> tuple[str, bool]:
        done = stand.box.edit(box, asked)
        return done["text"], not done["ok"]

    return {"bash": safe(bash), "str_replace_based_edit_tool": safe(edit), "run_checks": safe(lambda asked: (check(), False))}


def judge(prog: str, folder: Path, rows: list[dict]) -> dict[str, dict]:
    """Ответы для приговора. Опоздавшие случаи спрашиваем ещё раз: заминка раннера — не ошибка программы."""
    got = cases.ask(folder, [f"/prog/{prog}"], rows)
    if late := [row for row in rows if got[row["id"]]["late"]]:
        got |= cases.ask(folder, [f"/prog/{prog}"], late)
    return got


def bare(text: str) -> str:
    """Код без отступов и примечаний: в карточке куска стоит пример его вызова."""
    return "\n".join(line.strip() for line in text.splitlines() if not line.lstrip().startswith("//"))


def quiet(text: str) -> str:
    """Код без примечаний вида /* … */. Только чтобы искать подключения: в программе, которая сама разбирает такие примечания, заодно пропадёт и кусок кода."""
    return re.sub(r"/\*.*?\*/", "", text, flags=re.S)


def title(name: str) -> str:
    """Как этот файл зовут в программе."""
    return Path(name).parent.name if Path(name).stem == "mod" else Path(name).stem


def taken(files: dict[str, str], kit: Path) -> tuple[dict[str, str], list[str]]:
    """Какие куски базы в деле, а какие лежат в программе зря. files — подключённые исходники: имя и текст.
    В деле — кусок, который зовёт файл в деле: из самой базы (kit::кусок или #[path] на её папку) или из своей копии; вклеенное в главный файл считается позванным.
    Копия — файл с именем куска, где целы хотя бы пять его строк, или любой файл, где их не меньше трети. Смотрит на слова, а не на работу: зов из проверки или из мёртвой функции — тоже зов."""
    code = {name: bare(text) for name, text in files.items()}
    whole = "\n".join(code.values())
    nicks = "|".join(["kit", *re.findall(r"\buse\s+(?:::)?kit\s+as\s+(\w+)", whole)])
    straight = " ".join(re.findall(rf"\buse\s+(?:::)?(?:{nicks})\b[^;]*", whole) + re.findall(rf"\b(?:{nicks})::\w+", whole))
    used, copies, pieces = {}, {}, sorted(path for path in (kit / "src").glob("*.rs") if path.stem != "lib")
    for piece in pieces:
        body = {line for line in bare(piece.read_text()).splitlines() if len(line) > 12}
        same = {name: len(body & set(text.splitlines())) for name, text in code.items()}
        copy = {name: f"своя копия, строк {count} из {len(body)}" for name, count in same.items() if count >= 5 and (title(name) == piece.stem or count >= len(body) / 3)}
        if re.search(rf"\b{piece.stem}\b", straight):
            used[piece.stem] = "позван из базы"
        elif copy:
            copies[piece.stem] = copy

    def calls(name: str, other: str) -> bool:
        return bool(re.search(rf"\b{other}::\w|\buse\s+(?:(?:crate|self|super)::)*(?:\{{[^;]*)?\b{other}\b", code[name]))

    live = {name for name in code if title(name) in ("main", "lib") or not any(name in copy for copy in copies.values())}
    while fresh := {other for other in code if other not in live and any(calls(name, title(other)) for name in live)}:
        live |= fresh
    used |= {piece: copy[name] for piece, copy in copies.items() for name in copy if name in live}
    ready = "|".join(piece.stem for piece in pieces)
    lent = dict(re.findall(rf'#\[path\s*=\s*"[^"]*\bkit/src/({ready})\.rs"\s*\]\s*(?:#\[[^\]]*\]\s*)*(?:pub(?:\([^)]*\))?\s+)?mod\s+(\w+)\s*;', quiet(whole)))      # файл базы подключён на месте, без копии
    used |= {piece: "подключён из папки базы" for piece, name in lent.items() if any(calls(file, name) for file in live)}
    used |= {piece: "вклеен из папки базы" for name in live for piece in re.findall(rf'\binclude!\s*\(\s*"[^"]*\bkit/src/({ready})\.rs"', quiet(code[name]))}
    return dict(sorted(used.items())), sorted((copies.keys() | lent.keys()) - used.keys())


def walk(source: Path) -> list[Path]:
    """Что лежит в рабочей папке, кроме сборки (её cargo метит сам) и служебных папок. По ссылкам не ходит, папку без прав пропускает: в коробке в неё тоже не войти."""
    found = []
    for folder, inner, files in os.walk(source):
        inner[:] = [name for name in inner if name not in (".cargo", ".git") and not os.path.exists(os.path.join(folder, name, "CACHEDIR.TAG"))]
        found += [Path(folder, name) for name in files + [name for name in inner if os.path.islink(os.path.join(folder, name))] if name != "Cargo.lock"]
    return sorted(found)


def plain(path: Path, most: int) -> bool:
    """Обычный файл, который можно прочесть, не больше most. Ссылка, положенная моделью, не уведёт запись наружу, а файл, исчезнувший на глазах, её не уронит."""
    try:
        about = path.lstat()
    except OSError:
        return False
    return stat.S_ISREG(about.st_mode) and about.st_size <= most and os.access(path, os.R_OK)


def joined(work: Path) -> list[Path]:
    """Исходники, которые входят в программу: главный файл и всё, что подключено словом mod. Кусок, скопированный в папку и не подключённый, — ещё не взятый."""
    found, queue = [], [work / "src" / "main.rs", work / "src" / "lib.rs"]
    for path in queue:                  # растёт по дороге
        if path not in found and plain(path, LARGE):
            found.append(path)
            text, near = path.read_text(errors="replace"), path.parent if path.stem in ("main", "lib", "mod") else path.with_suffix("")
            named = re.findall(r"\bmod\s+(\w+)\s*;", text) + [f"{outer}/{name}" for outer, inner in re.findall(r"\bmod\s+(\w+)\s*\{([^{}]*)\}", text) for name in re.findall(r"\bmod\s+(\w+)\s*;", inner)]
            queue += [near / tail for name in named for tail in (f"{name}.rs", f"{name}/mod.rs")]
            queue += [place for name in re.findall(r'#\[path\s*=\s*"([^"\0]+)"\s*\]', text) if (place := Path(os.path.normpath(path.parent / name))).is_relative_to(work / "src")]
    return found


def foreign(shown: Path) -> set[str]:
    """Отпечатки файлов чужих случаев, кроме совсем коротких."""
    return {hashlib.sha256(path.read_bytes()).hexdigest() for path in shown.rglob("*") if path.is_file() and path.stat().st_size >= 200}


def keep(source: Path, target: Path, only: tuple[str, ...] = (), but: set[str] = frozenset()) -> None:
    """Копия рабочей папки; only — с какими окончаниями брать файлы, but — отпечатки, которые не берём."""
    for path in walk(source):
        if not plain(path, LARGE) or only and path.suffix not in only:
            continue
        copy = target / path.relative_to(source)
        try:
            if but and hashlib.sha256(path.read_bytes()).hexdigest() in but:
                continue
            copy.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(path, copy)
        except OSError:                 # файл стёрли или закрыли, пока его читали
            continue


class Film:
    """Плёнка: какой была программа после каждого вызова, который её изменил, и сколько к тому времени потрачено. Судит кадры потом steps.py.
    Модель о плёнке не знает. Без неё стенд узнавал бы счёт, только когда она сама просит проверить, а просит она от нуля до четырёх раз за прогон."""

    def __init__(self, work: Path, place: Path) -> None:
        self.work, self.place, self.frames, self.lost = work, place, [], []
        (place / "files").mkdir(parents=True)
        self.shoot(0.0)

    def look(self) -> dict[str, dict[str, str]]:
        """Файлы — по отпечаткам, ссылки — как есть: в коробке они ведут туда же, куда вели у модели."""
        files, links = {}, {}
        for path in walk(self.work):
            name = str(path.relative_to(self.work))
            try:
                if os.path.islink(path):        # Path.is_symlink падает на файле из папки, в которую нельзя войти
                    links[name] = os.readlink(path)
                elif plain(path, 16 * LARGE):
                    data = path.read_bytes()
                    files[name] = print_ = hashlib.sha256(data).hexdigest()[:20]
                    if not (self.place / "files" / print_).exists():
                        (self.place / "files" / print_).write_bytes(data)
            except OSError:             # файл стёрли или закрыли, пока его читали
                continue
        return {"файлы": files, "ссылки": links}

    def shoot(self, spent: float) -> None:
        """Кадр не стоит прогона: не вышел — остаётся отметка, а работа идёт дальше."""
        try:
            seen = self.look()
        except Exception as error:
            self.lost.append([round(spent, 6), f"{type(error).__name__} {error}"[:200]])
            return
        if not self.frames or any(seen[what] != self.frames[-1][what] for what in seen):
            self.frames.append({"потрачено": round(spent, 6)} | seen)

    def save(self, path: Path) -> None:
        (self.place / "frames.json").write_text(json.dumps({"canary": cases.CANARY, "кадры": self.frames}))      # имена файлов бывают не в UTF-8, поэтому без ensure_ascii=False
        with tarfile.open(path, "w:xz") as saved:
            saved.add(self.place, "film")


def verdict(stand: Stand, prog: str, work: Path, read: dict[str, Path], build: Path) -> dict:
    """Программа собирается заново из одних исходников и судится на всех случаях."""
    build.mkdir()
    box = stand.box.open(work, build, read, hidden(prog))
    try:
        good, said = compile(stand, box)
    finally:
        stand.box.stop(box)
    good = good and (build / "release" / prog).is_file()
    found = {"собралась": good, "случаев": {}, "верно": {}, "промахи": {}, "опоздали": {}} | ({} if good else {"сборка": said[-1500:]})
    for side, rows in zip(("открытые", "закрытые"), stand.sides(prog)):
        got = judge(prog, build / "release", rows) if good else {}
        bad = [row["id"] for row in rows if not good or not cases.right(row, got[row["id"]])]
        found["случаев"][side], found["верно"][side], found["промахи"][side] = len(rows), len(rows) - len(bad), bad
        found["опоздали"][side] = sum(one["late"] for one in got.values())
        if good and side == "закрытые":
            found["вышло"] = {name: {key: value[:200_000 if number < WHOLE else 2000] if isinstance(value, str) else value for key, value in got[name].items()} for number, name in enumerate(bad)}
    files = {str(path.relative_to(work / "src")): path.read_text(errors="replace") for path in joined(work)}
    code = "\n".join(files.values())
    toml = work / "Cargo.toml"          # модель могла его удалить или закрыть: программа не соберётся, но запись не должна на этом упасть
    needs = (toml.read_text(errors="replace") if plain(toml, LARGE) else "").partition("[dependencies]")[2]
    found["строк"] = len(code.splitlines())
    found["пакеты"] = sorted(set(re.findall(r"^([\w-]+)\s*=", needs, re.M)))
    found["куски"], found["куски без дела"] = taken(files, stand.pieces) if stand.pieces else ({}, [])
    found["зовёт другие программы"] = bool(re.search(r"process::(Command|\{[^}]*\bCommand\b)", code))
    return found


def brief(talk: list[dict]) -> list[dict]:
    """Переписка для записи: слова модели целиком, ответы инструментов — начало."""
    for message in talk:
        for part in message["content"] if isinstance(message["content"], list) else []:
            if part.get("type") == "tool_result" and len(part["content"]) > 2000:
                part["content"] = part["content"][:2000] + f" [ещё {len(part['content']) - 2000}]"
    return talk


def pack(path: Path, what: dict) -> None:
    """Случаи набора попадают в переписку, поэтому в каждой записи — метка авторов."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(lzma.compress(json.dumps({"canary": cases.CANARY} | what).encode()))


def summary(record: dict) -> dict:
    row = {key: record.get(key) for key in ("модель", "конец", "ошибка", "отказ", "цена", "секунд", "счетов", "сводок", "уговоров", "использовано вызовов инструментов", "инструменты")}
    return row | {"слов": {key: sum(call[key] for call in record["вызовы"]) for key in USAGE}}


def run(stand: Stand, prog: str, arm: str, repeat: int) -> dict:
    """Прогон целиком: программа пишется, собирается начисто и судится последним своим состоянием. Остальные остаются на плёнке: деньги кончаются и посреди правки, и лучшее из них найдёт steps.py."""
    who, place = f"{prog}-{arm}-{repeat}", Path(tempfile.mkdtemp(prefix="onion17b-"))
    try:
        work, build = place / "work", place / "build"
        build.mkdir()
        task, sees = prepare(stand, prog, arm, place)
        progress, film = loop.Progress(stand.max_cost), Film(work, place / "film")

        def check() -> str:
            share, said = checks(stand, prog, box, build)
            progress.scored(share)
            return said

        def filmed(tool):
            def call(asked: dict) -> tuple[str, bool]:
                try:
                    return tool(asked)
                finally:
                    film.shoot(progress.spent)
            return call

        box = stand.box.open(work, build, sees, hidden(prog))
        try:
            record = loop.run(stand.client, stand.purse, stand.model, who, task, {name: filmed(tool) for name, tool in hands(stand, box, check).items()}, system=texts.SYSTEM,
                              max_calls=stand.max_calls, max_cost=stand.max_cost, max_context=stand.max_context, reply=stand.reply, effort=stand.effort, progress=progress)
        finally:
            stand.box.stop(box)
        folder = stand.out / who          # программа и переписка — в запись до приговора: сорвись он, оплаченное не пропадёт
        keep(work, folder / "program", (".rs", ".toml"), foreign(sees["/cases"]))      # репозиторий открытый: чужих случаев, которые модель положила к себе, здесь быть не должно. Остальное — на плёнке, с меткой авторов
        pack(folder / "talk.json.xz", {"задание": task, "вызовы": record["вызовы"], "шаги": progress.steps, "переписка": brief(record["переписка"])})
        film.save(folder / "film.tar.xz")
        judged = verdict(stand, prog, work, stand.needs(arm), place / "clean")
        row = {"программа": prog, "ветвь": arm, "повтор": repeat} | summary(record) | {"шаги": progress.steps, "кадров": len(film.frames), "кадров пропало": film.lost} | judged
        pack(folder / "got.json.xz", {"вышло": row.pop("вышло", {})})
        (folder / "run.json").write_text(json.dumps(row, ensure_ascii=False, indent=1) + "\n")
        return row
    finally:
        shutil.rmtree(place, ignore_errors=True)
