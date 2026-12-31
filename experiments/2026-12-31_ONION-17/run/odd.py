"""Спорные архивы: записи собраны наугад из всего, что бывает в заголовках, и каждый ответ программы сверен с GNU tar.

odd.py ПРОГРАММА СКОЛЬКО [С КАКОГО] — или odd.py ПРОГРАММА ПАПКА, тогда сверяются готовые архивы из этой папки.
Нужна GNU tar 1.35: в 1.34 обычный файл с косой чертой в конце имени становился папкой, а его содержимое читалось как новый заголовок.
Правило: программа распаковала — GNU tar тоже, и на диске одно и то же, время до миллиардной доли секунды;
программа отказала — GNU tar тоже ругался, либо причина отказа объявлена в обещаниях. Причуды GNU tar, где права программа, — в своих графах:
папка, в которую дописали позже, получает сегодняшнюю дату вместо даты из архива, а если она закрыта от хозяина, обычный пользователь
в неё уже не допишет; ссылки наружу до самого конца заменены пустыми заготовками, и если имя тем временем заняли или папку закрыли,
на диске остаётся заготовка, прежняя ссылка или чужой файл; неверное общее значение ругают, даже когда запись его перекрыла.
"""
from __future__ import annotations

import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from corpus import NOW, clean, tree

NAMES = [b"a", b"b", b"d", b"d/a", b"d/e/f", b"./b", b"/c", b"d//a", b"e/", b"d/", b"\xd0\xb0"]
OUTSIDE = [b"../up", b"d/../x"]
LINKS = [b"a", b"b", b"d", b"d/a", b"/c", b"nope", b".."]
# чего программа нарочно не делает и о чём сказано в обещаниях
DECLARED = r"Unsupported|Outside|IsADirectory|AlreadyExists"


def number(roll: random.Random, value: int, size: int) -> bytes:
    """Одно и то же число, как его пишут разные программы."""
    if value < 0 or value >= 8 ** size or size == 12 and roll.random() < 0.1:
        return (value % 256**size | (0 if value < 0 else 0x80 << 8 * (size - 1))).to_bytes(size, "big")
    text = b"%o" % value
    ways = [text.rjust(size - 1, b"0") + b"\0", text.rjust(size - 1) + b"\0", text.rjust(size, b"0"), text.rjust(size - 2, b"0") + b" \0", text + b" " * (size - len(text)), text]
    fit = [way for way in ways if len(way) <= size]
    return roll.choice(fit + [b""] * (value == 0) + [b"\0" + text] * (len(text) < size))


def block(roll: random.Random, kind: bytes, name: bytes, size: int, link: bytes = b"") -> bytes:
    head = bytearray(512)
    magic = roll.choice([b"ustar\x0000"] * 4 + [b"ustar  \0"] * 2 + [bytes(8), b"ustar\0  "])
    prefix = roll.choice([b""] * 5 + [b"pp", b"p" * 60 + b"/" + b"q" * 94]) if magic[:6] == b"ustar\0" else b""
    if roll.random() < 0.1:
        name = name.rstrip(b"/") + b"n" * (100 - len(name.rstrip(b"/")))  # имя без нуля в конце
    for at, field in ((0, name), (100, number(roll, 0o600 | roll.randrange(0o1000), 8)), (108, b"0000000\0"), (116, b"0000000\0"), (124, number(roll, size, 12)),
                      (136, number(roll, roll.choice([0, 1, -5, 1_600_000_000, 2**33 + 7]), 12)), (156, kind), (157, link), (257, magic), (345, prefix)):
        head[at : at + len(field)] = field
    head[148:156] = b" " * 8
    head[148:156] = b"%06o\0 " % sum(head)
    return bytes(head)


def record(roll: random.Random, kind: bytes, name: bytes, data: bytes) -> bytes:
    return block(roll, kind, name, len(data)) + data + bytes(-len(data) % 512)


def pax(pairs: list[tuple[str, bytes]]) -> bytes:
    lines = []
    for key, value in pairs:
        rest = len(key) + len(value) + 3
        size = next(size for size in range(rest, rest + 9) if rest + len(str(size)) == size)
        lines.append(b"%d %s=%s\n" % (size, key.encode(), value))
    return b"".join(lines)


def said(roll: random.Random, size: int | None) -> list[tuple[str, bytes]]:
    """Свойства PAX; размер называем только верный: неверный сдвинет всё, что дальше."""
    pairs = [("path", roll.choice(NAMES)), ("linkpath", roll.choice(LINKS)), ("comment", b"x\ny"), ("SCHILY.xattr.user.a", b"b=c"),
             ("mtime", roll.choice([b"1500000000.25", b"0", b"-1.5", b"1400000000.", b"1400000000.1234567899", b"7"] * 4 + [b"abc", b"", b"+1"]))]
    if size is not None:
        pairs.append(("size", b"%d" % size))
    return roll.sample(pairs, roll.randrange(1, 4))


def member(roll: random.Random, name: bytes, placed: list[bytes]) -> bytes:
    kind = roll.choice([b"0"] * 6 + [b"\0", b"5", b"5", b"2", b"2", b"1", b"1", b"6", b"7", b"Z"] + [b"D", b"V", b"M", b"S"] * (roll.random() < 0.05))
    data = roll.choice([b"", b"text", b"t" * 512, b"u" * 700]) if kind in b"0\x007ZDM" else b""
    size = len(data) or (roll.choice([0, 0, 512]) if kind in b"1256" else 0)
    links = [name.rstrip(b"/") for name in placed] if kind == b"1" and placed and roll.random() < 0.9 else LINKS
    before = []
    if roll.random() < 0.15:
        before.append(record(roll, b"L", b"././@LongLink", roll.choice(NAMES) + roll.choice([b"\0", b"", b"\0\0", b"\0rest\0"])))
    if roll.random() < 0.1:
        before.append(record(roll, b"K", b"././@LongLink", roll.choice(LINKS) + b"\0"))
    if roll.random() < 0.3:
        before.append(record(roll, roll.choice(b"xxxxX").to_bytes(), b"pax", pax(said(roll, len(data) if kind in b"0\x007Z" else None))))
    if roll.random() < 0.15:
        before.append(record(roll, b"g", b"pax_global_header", pax(said(roll, None))))
    roll.shuffle(before)
    return b"".join(before) + block(roll, kind, name, size, roll.choice(links) if kind in b"12" else b"") + data + bytes(-len(data) % 512)


def archive(seed: int) -> bytes:
    roll = random.Random(seed)
    apart = roll.random() < 0.6  # имена не повторяются — у большинства архивов так и есть
    names = [b"%d/" % i + name.lstrip(b"/") if apart else name for i, name in enumerate(roll.choices(NAMES + OUTSIDE * (roll.random() < 0.2), k=roll.randrange(1, 8)))]
    body = b"".join(member(roll, name, names[:i]) for i, name in enumerate(names))
    end = roll.choice([bytes(1024)] * 5 + [bytes(512), b""])
    whole = body + end
    if roll.random() < 0.1:
        whole = whole[: roll.randrange(len(whole))]
    return whole


def build(folder: Path, count: int = 1500) -> None:
    """Те же архивы файлами — чтобы сравнить испорченную программу с исправной."""
    for seed in range(count):
        (folder / f"{seed:04}.arc").write_bytes(archive(seed))


def check(program: str, data: bytes) -> tuple[str, str]:
    """Что вышло и, если разошлись не по обещанию, чем именно."""
    place = Path(tempfile.mkdtemp())
    try:
        (place / "a.tar").write_bytes(data)
        (place / "gnu").mkdir()
        gnu = subprocess.run(["tar", "-xpf", place / "a.tar", "-C", place / "gnu"], capture_output=True)
        try:
            us = subprocess.run([program, "x", place / "a.tar", place / "us"], capture_output=True, timeout=20)
        except subprocess.TimeoutExpired:
            return "НЕ ЗАКОНЧИЛА", ""
        ours, theirs = tree(place / "us"), tree(place / "gnu")
        told, scolded = us.stderr.decode("utf-8", "replace"), gnu.stderr.decode("utf-8", "replace")
        if us.returncode not in (0, 1):
            return "УПАЛА", told
        if us.returncode:
            if gnu.returncode:
                return "отказали обе: " + re.sub(r"\W+", " ", told.partition("вышло: ")[2]).strip()[:60], ""
            why = re.search(DECLARED + r"|Archive\(Short\)", told)
            return (f"отказ по обещанию: {why[0]}", "") if why else ("ОТКАЗ БЕЗ ОБЕЩАНИЯ", told)
        if "пропущено" in us.stdout.decode():
            return "пропущен путь наружу", ""
        if gnu.returncode and "Cannot open: Not a directory" in scolded:
            return "причуда GNU tar: сквозь ссылку с «..» не идёт, даже если она внутри", ""
        if gnu.returncode and "Permission denied" in scolded:
            return "причуда GNU tar: в закрытую папку второй раз не попасть", ""
        if gnu.returncode and not re.search(r"\A(tar: Malformed extended header: invalid \S+=.*\n)+tar: Exiting with failure status due to previous errors\Z", plain(scolded)):
            return "GNU TAR РУГАЛСЯ, ПРОГРАММА НЕТ", scolded
        quirk = "одно и то же, GNU tar ругался на перекрытое значение" if gnu.returncode else "одно и то же"
        for path in ours.keys() | theirs.keys():
            one, two = ours.get(path), theirs.get(path)
            if two and two[0] not in "-dl":  # каналы и устройства кладутся файлами
                continue
            if one and two and one[0] == two[0] == "l":  # времени самих ссылок программа не ставит, `tree` его и не читает
                one, two = one[:2] + one[3:], two[:2] + two[3:]
            if one == two:
                continue
            if one and two and one[0] == "d" == two[0] and two[2] == NOW and one[:2] == two[:2]:
                quirk = "причуда GNU tar: дата папки"
            elif one and two and one[0] in "-l" and two[0] in "-l" and path in outward(place / "a.tar"):
                quirk = "причуда GNU tar: перепутала ссылки наружу"
            else:
                return "НА ДИСКЕ РАЗНОЕ", f"{path}: наша {one}, GNU tar {two}"
        return quirk, ""
    finally:
        clean(place)


def outward(archive: Path) -> set[str]:
    """Имена, которые в архиве хоть раз были ссылкой наружу или жёсткой ссылкой на неё."""
    listed = subprocess.run(["tar", "--quoting-style=literal", "-tvf", archive], capture_output=True).stdout.decode("utf-8", "surrogateescape")
    names = set()
    for line in listed.splitlines():
        if line[0] in "lh":
            name, _, to = line.split(None, 5)[5].partition(" -> " if line[0] == "l" else " link to ")
            if to.startswith(("/", "..")) if line[0] == "l" else os.path.normpath(to.lstrip("/")) in names:
                names.add(os.path.normpath(name.lstrip("/")))
    return names


def plain(scolded: str) -> str:
    """Слова GNU tar без предупреждений, которые на код выхода не влияют."""
    harmless = r"time stamp|lone zero block|Removing leading|Unknown file type|Extracting contiguous files"
    return "\n".join(line for line in scolded.splitlines() if not re.search(harmless, line))


def main() -> None:
    program, what, *start = sys.argv[1:]
    version = subprocess.run(["tar", "--version"], capture_output=True, text=True).stdout.splitlines()[0]
    if version != "tar (GNU tar) 1.35":
        raise SystemExit(f"обещания сверены с GNU tar 1.35, а здесь {version}")
    if what.isdigit():
        first = int(start[0]) if start else 0
        names, data = range(first, first + int(what)), archive
    else:
        names, data = sorted(path for path in Path(what).iterdir() if path.is_file()), Path.read_bytes
    with ThreadPoolExecutor(4) as pool:
        ends = list(pool.map(lambda name: check(program, data(name)), names))
    for end, times in Counter(end for end, _ in ends).most_common():
        print(f"{times:6} {end}")
    bad = [(name, end, why) for name, (end, why) in zip(names, ends) if end.isupper()]
    for name, end, why in bad[:12]:
        print(f"№ {name}: {end}: {why.strip()[:400]}")
    print("расхождений не по обещанию:", len(bad))
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
