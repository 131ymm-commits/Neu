"""Порчи, которых не заметил никто: на каком входе каждая видна. Задним числом, на правила чтения не влияет.

blind.py ПРОГРАММА ИТОГ.json ОТВЕТ.json ПОРЧИ.jsonl… — ответ исправной и испорченной программы на составленном для порчи входе,
а рядом ответ GNU tar: чья правда, если исправная с ним расходится
"""
from __future__ import annotations

import gzip
import json
import shutil
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

from corpus import clean, tree
from mutants import spoil
from stand import must, sh

OLD, POSIX, GNU = bytes(8), b"ustar\x0000", b"ustar  \0"  # каким образцом написан заголовок
END = bytes(1024)


def entry(name: bytes, data: bytes = b"", kind: bytes = b"0", magic: bytes = POSIX, mode: bytes = b"0000644\0", uid: bytes = b"0000000\0", prefix: bytes = b"") -> bytes:
    block = bytearray(512)
    for at, field in ((0, name), (100, mode), (108, uid), (116, b"0000000\0"), (124, b"%011o\0" % len(data)), (136, b"14524616400\0"),
                      (148, b" " * 8), (156, kind), (257, magic), (345, prefix)):
        block[at : at + len(field)] = field
    block[148:156] = b"%06o\0 " % sum(block)
    return bytes(block) + data + bytes(-len(data) % 512)


def gz(flags: int, text: bytes, body: bytes) -> bytes:
    return bytes([0x1F, 0x8B, 8, flags, 0, 0, 0, 0, 0, 3]) + text + body


def packed(data: bytes) -> bytes:
    """Сжатый DEFLATE с суммой и длиной в конце, без заголовка gzip."""
    return gzip.compress(data, mtime=0)[10:]


def many_codes() -> bytes:
    """Блок, где объявлено 287 кодов вместо 286; лишний ни разу не нужен. Внутри — буква «a»."""
    bits: list[int] = []

    def put(value: int, count: int) -> None:
        bits.extend(value >> i & 1 for i in range(count))

    def code(text: str) -> None:
        bits.extend(map(int, text))

    put(1, 1), put(2, 2), put(287 - 257, 5), put(0, 5), put(14, 4)
    lengths = {18: 1, 0: 2, 1: 2}  # длины кодов для самих длин
    for place in [16, 17, 18, 0, 8, 7, 9, 6, 10, 5, 11, 4, 12, 3, 13, 2, 14, 1]:
        put(lengths.get(place, 0), 3)
    zeros, zero, one = "0", "10", "11"
    code(zeros), put(97 - 11, 7), code(one)  # 97 — «a»
    code(zeros), put(127, 7), code(zeros), put(158 - 138 - 11, 7), code(one)  # 256 — конец блока
    code(zeros), put(30 - 11, 7), code(zero)  # знаки 257…286, потом единственный код расстояния
    code("0"), code("1")
    body = bytes(sum(bit << i for i, bit in enumerate(bits[at : at + 8])) for at in range(0, len(bits), 8))
    return body + zlib.crc32(b"a").to_bytes(4, "little") + (1).to_bytes(4, "little")


FILE = entry(b"file", b"text")
GLOBAL = entry(b"pax_global_header", b"52 comment=" + b"0" * 40 + b"\n", b"g")  # с такой записи начинается то, что пишет git archive
LONG = {kind: entry(b"././@LongLink", b"other\0", kind, GNU) for kind in (b"L", b"K")}
ORDINARY = packed(FILE + END)


def by_git() -> bytes:
    """Настоящий архив: один файл, записанный командой git archive."""
    with tempfile.TemporaryDirectory() as place:
        Path(place, "file").write_text("text")
        git = ("git", "-c", "user.name=neu", "-c", "user.email=neu@localhost")
        for words in (("init", "-q"), ("add", "file"), ("commit", "-q", "-m", "файл")):
            must(sh(*git, *words, cwd=Path(place)))
        return subprocess.run(["git", "archive", "--format=tar.gz", "HEAD"], cwd=place, capture_output=True, check=True).stdout


# вход для порчи: начало её имени — архив
SEEN_ON = {
    "gzip/src/header.rs:36:": ("заголовок gzip, после которого ничего нет", lambda: gz(0, b"", b"")),
    "gzip/src/header.rs:51:": ("имя в заголовке gzip длиной 65536", lambda: gz(8, b"a" * 65536 + b"\0", ORDINARY)),
    "gzip/src/header.rs:11:": ("имя в заголовке gzip длиной 65536", lambda: gz(8, b"a" * 65536 + b"\0", ORDINARY)),
    "gzip/src/header.rs:52:": ("имя в заголовке gzip без конца, 70000 букв", lambda: gz(8, b"a" * 70000, b"")),
    "inflate/src/block.rs:92:": ("объявлено 287 кодов вместо 286", lambda: gz(0, b"", many_codes())),
    "tarwalk/src/walk.rs:77:": ("настоящий архив, записанный командой git archive", by_git),
    "tarwalk/src/walk.rs:74:36: replace match guard long_name.is_some() || long_link.is_some() || extra.is_some() with true": ("настоящий архив, записанный командой git archive", by_git),
    "tarwalk/src/walk.rs:74:36: replace match guard long_name.is_some() || long_link.is_some() || extra.is_some() with false": ("общая запись PAX после длинного имени", lambda: LONG[b"L"] + GLOBAL + FILE + END),
    "tarwalk/src/walk.rs:74:56:": ("общая запись PAX после длинного имени", lambda: LONG[b"L"] + GLOBAL + FILE + END),
    "tarwalk/src/walk.rs:74:79:": ("общая запись PAX после длинной ссылки", lambda: LONG[b"K"] + GLOBAL + FILE + END),
    "tarwalk/src/walk.rs:88:": ("длинная ссылка, а самой записи нет", lambda: FILE + LONG[b"K"] + END),
    "tarwalk/src/walk.rs:71:": ("длинное имя в заголовке старого образца", lambda: entry(b"x", b"other\0", b"L", OLD) + FILE + END),
    "tarwalk/src/walk.rs:72:": ("длинная ссылка в заголовке старого образца", lambda: entry(b"x", b"other\0", b"K", OLD) + FILE + END),
    "tarwalk/src/walk.rs:73:": ("запись PAX в заголовке старого образца", lambda: entry(b"x", b"14 path=other\n", b"x", OLD) + FILE + END),
    "unpack/src/disk.rs:86:": ("длинное имя в заголовке старого образца", lambda: entry(b"x", b"other\0", b"L", OLD) + FILE + END),
    "targz/src/cli.rs:48:": ("ответ некуда записать: диск полон", None),
    "targz/src/cli.rs:11:": ("распаковывается на байт больше разрешённого", lambda: gz(0, b"", packed(bytes((1 << 30) + 1)))),
    "tarhead/src/block.rs:8:": ("права из восьми цифр, без нуля в конце", lambda: entry(b"file", b"text", mode=b"00000644", uid=b"7000000\0") + END),
    "tarhead/src/block.rs:15:": ("приставка во все 155 байт, а за ней мусор", lambda: entry(b"file", b"text", prefix=b"p" * 155 + b"q") + END),
}


def answer(program: Path, archive: Path | None, out: Path) -> list:
    """Что программа напечатала, чем кончила и что оставила на диске."""
    if archive is None:
        with open("/dev/full", "w") as full:
            done = subprocess.run([program, "--help"], stdout=full, stderr=subprocess.PIPE, text=True)
        return [done.returncode, done.stderr]
    said = []
    for words in (["t", archive], ["x", archive, out / "in"]):
        out.mkdir(exist_ok=True)
        done = subprocess.run([program, *words], capture_output=True, text=True, timeout=60)
        said += [done.returncode, done.stdout[:300], done.stderr[:300].replace(str(archive), "АРХИВ")]
    left = [[name, about[0], oct(about[1])] for name, about in sorted(tree(out).items())]
    clean(out)
    return [*said, left]


def gnu(archive: Path | None, out: Path) -> list | None:
    """Ответ GNU tar на тот же архив: список и что осталось на диске; отказ — None вместо них."""
    if archive is None:
        return None
    (out / "in").mkdir(parents=True)
    listed = subprocess.run(["tar", "--quoting-style=literal", "-tf", archive], capture_output=True, text=True)
    unpacked = subprocess.run(["tar", "-xpf", archive, "-C", out / "in"], capture_output=True, text=True)
    left = [[name, about[0], oct(about[1])] for name, about in sorted(tree(out).items())]
    clean(out)
    return [None if listed.returncode else listed.stdout[:300], None if unpacked.returncode else left]


def like(said: list, theirs: list | None) -> bool:
    """Так ли ответила программа, как GNU tar; слова отказа не сравниваются."""
    return theirs is not None and [None if said[0] else said[1], None if said[3] else said[6]] == theirs


def main() -> None:
    program, result, told, *parts = map(Path, sys.argv[1:])
    rows = {row["name"]: row for part in parts for row in map(json.loads, part.read_text().splitlines()) if "number" in row}
    unseen = [name for kind in json.loads(result.read_text())["кто видит"].values() for name in kind["никто"]]
    place = Path(tempfile.mkdtemp())
    home, healthy, out = place / "program", place / "targz", place / "out"
    shutil.copytree(program, home, ignore=shutil.ignore_patterns("target"))
    must(sh("cargo", "build", "-q", cwd=home))
    shutil.copy(home / "target/debug/targz", healthy)
    found = []
    for name in unseen:
        [(title, make)] = [seen for start, seen in SEEN_ON.items() if name.removeprefix("pieces/").startswith(start)]
        archive = place / "archive" if make else None
        if make:
            archive.write_bytes(make())
        source = home / rows[name]["file"]
        saved = source.read_text()
        spoil(type("", (), {"home": home}), rows[name])
        must(sh("cargo", "build", "-q", cwd=home))
        said, theirs = [answer(who, archive, out) for who in (healthy, home / "target/debug/targz")], gnu(archive, out)
        source.write_text(saved)
        same = [like(one, theirs) for one in said]
        found.append({"name": name, "вход": title, "видна": said[0] != said[1], "исправная": said[0], "испорченная": said[1], "GNU tar": theirs, "как GNU tar": same})
        print("видна   " if said[0] != said[1] else "НЕ ВИДНА", "| как GNU tar отвечает только испорченная |" if same == [False, True] else "|", name, "|", title, flush=True)
    told.write_text(json.dumps(found, ensure_ascii=False, indent=1))
    print(f"порч {len(found)}, видны на своём входе {sum(row['видна'] for row in found)}")


if __name__ == "__main__":
    main()
