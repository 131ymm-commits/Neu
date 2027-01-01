"""Плёнка и запись программы на трудной папке: закрытые папки, ссылки, имена не в UTF-8, файлы, которые исчезают на глазах. Без докера и моделей.
Запускать обычным пользователем: root входит и в закрытые папки, и проверка ничего бы не значила."""
from __future__ import annotations

import json
import os
import shutil
import socket
import sys
import tarfile
import tempfile
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.dont_write_bytecode = True
import bench  # noqa: E402

assert os.getuid() != 0, "нужен обычный пользователь"
bad = 0


def must(fact: bool, said: str) -> None:
    global bad
    bad += not fact
    print("сошлось   " if fact else "НЕ СОШЛОСЬ", said, flush=True)


def lay(work: Path, files: dict[str, str]) -> None:
    for name, text in files.items():
        (work / name).parent.mkdir(parents=True, exist_ok=True)
        (work / name).write_text(text)


top = Path(tempfile.mkdtemp(prefix="film-"))
work = top / "work"
lay(work, {"src/main.rs": "fn main() {}\n", "Cargo.toml": '[package]\n[dependencies]\nregex = "1"\n', "Cargo.lock": "x"})
film = bench.Film(work, top / "film")
must(len(film.frames) == 1 and sorted(film.frames[0]["файлы"]) == ["Cargo.toml", "src/main.rs"], "первый кадр — без Cargo.lock")
film.shoot(0.01)
must(len(film.frames) == 1, "ничего не изменилось — кадра нет")
lay(work, {"src/target/mod.rs": "// мой модуль\n", "target/CACHEDIR.TAG": "sig", "target/junk.rs": "мусор", ".git/x.rs": "x", ".cargo/config.toml": "x", "shut/a.rs": "x", "halfshut/b.rs": "x", "closed.rs": "x"})
for name, rights in (("shut", 0), ("halfshut", 0o444), ("closed.rs", 0)):
    (work / name).chmod(rights)
LINKS = {"away": "/etc", "nowhere.rs": "/нет/такого", "round": "round", "src/joined.rs": "../Cargo.toml"}
for name, place in LINKS.items():
    (work / name).symlink_to(place)
os.mkfifo(work / "pipe")
sock = socket.socket(socket.AF_UNIX)
sock.bind(str(work / "sock"))
with open(os.fsencode(work) + b"/\xffname.rs", "w") as odd:
    odd.write("fn odd() {}\n")
(work / "big.rs").write_bytes(b"x" * (17 << 20))
(work / "middle.rs").write_bytes(b"y" * (2 << 20))
begin = time.monotonic()
film.shoot(0.02)
took = time.monotonic() - begin
last = film.frames[-1]
must(len(film.frames) == 2 and not film.lost, f"кадр снят, потерь нет: {film.lost}, {took:.2f} с")
must(sorted(last["файлы"]) == sorted(["Cargo.toml", "src/main.rs", "src/target/mod.rs", "middle.rs", os.fsdecode(b"\xffname.rs")]), f"файлы {sorted(last['файлы'])!a}")
must(last["ссылки"] == LINKS, f"ссылки {last['ссылки']}")
(work / "shut").chmod(0o755)
film.shoot(0.03)
must(len(film.frames) == 3 and "shut/a.rs" in film.frames[-1]["файлы"], "папку открыли — файл появился")
(work / "src/joined.rs").unlink()
(work / "src/joined.rs").symlink_to("../closed.rs")
film.shoot(0.04)
must(len(film.frames) == 4, "сменилась только ссылка — кадр есть")

# файлы появляются и исчезают, пока снимают
stop = threading.Event()


def churn() -> None:
    turn = 0
    while not stop.is_set():
        turn += 1
        (work / "src" / f"t{turn % 50}.rs").write_text(f"// {turn}\n")
        inner = work / "src" / f"d{turn % 7}"
        inner.mkdir(exist_ok=True)
        (inner / "x.rs").write_text(str(turn))
        (work / "src" / f"t{(turn + 25) % 50}.rs").unlink(missing_ok=True)
        (inner / "x.rs").unlink()
        inner.rmdir()


worker, begin, shots = threading.Thread(target=churn), time.monotonic(), 0
worker.start()
while time.monotonic() - begin < 6:
    film.shoot(0.05)
    shots += 1
stop.set()
worker.join()
must(not film.lost, f"снимков на бегу {shots}, потеряно {len(film.lost)} {film.lost[:2]}")
film.save(top / "film.tar.xz")
with tarfile.open(top / "film.tar.xz") as saved:
    saved.extractall(top / "out", filter="data")
back = json.loads((top / "out/film/frames.json").read_text())["кадры"]
must(back == film.frames and all((top / "out/film/files" / one).is_file() for frame in back for one in frame["файлы"].values()), f"плёнка записана и прочитана, кадров {len(back)}")

# запись программы: чужих случаев в ней быть не должно
shown = top / "cases"
lay(shown, {"0001/stdout": "z" * 300, "0001/code": "0\n"})
lay(work, {"stolen.rs": "z" * 300, "zero.toml": "0\n"})
bench.keep(work, top / "program", (".rs", ".toml"), bench.foreign(shown))
kept = sorted(str(path.relative_to(top / "program")) for path in (top / "program").rglob("*") if path.is_file())
must(not {"stolen.rs", "middle.rs", "big.rs", "closed.rs", "Cargo.lock", "src/joined.rs", "target/junk.rs", ".git/x.rs"} & set(kept) and {"src/main.rs", "src/target/mod.rs", "Cargo.toml", "zero.toml", "shut/a.rs"} <= set(kept), f"в записи {kept!a}")

# снимок сорвался совсем: остаётся отметка, работа идёт дальше
def broken(source: Path) -> list[Path]:
    raise MemoryError("нарочно")


real, before = bench.walk, len(film.frames)
bench.walk = broken
film.shoot(0.06)
bench.walk = real
must(film.lost == [[0.06, "MemoryError нарочно"]] and len(film.frames) == before, f"сорванный снимок отмечен: {film.lost}")
sock.close()
for closed in ("halfshut", "shut"):
    (work / closed).chmod(0o755)
shutil.rmtree(top)
sys.exit(bool(bad))
