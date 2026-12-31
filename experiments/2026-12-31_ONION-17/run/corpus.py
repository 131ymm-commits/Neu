"""Архивы, на которых видно, изменилось ли поведение всей программы, и сверка самой программы с GNU tar.

corpus.py ПРОГРАММА ПАПКА — построить архивы и сравнить ответы targz с ответами GNU tar.
"""
from __future__ import annotations

import hashlib
import io
import os
import random
import shutil
import stat
import subprocess
import sys
import tarfile
import time
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

COUNT = 400
REAL = Path("/opt/vendor")  # настоящие папки: исходники чужих пакетов
START = time.time()
NOW = -1  # времени в архиве не было, это время самой распаковки


class Corpus:
    """Ответы исправной программы на всех архивах; испорченная сравнивается с ними."""

    def __init__(self, folder: Path, program: Path, make=None):
        self.folder = folder
        folder.mkdir()
        (make or build)(folder)
        self.archives = sorted(path.name for path in folder.glob("*.arc"))
        with ThreadPoolExecutor(4) as pool:
            self.want = dict(zip(self.archives, pool.map(lambda name: self.answer(program, name), self.archives)))

    def answer(self, program: Path, name: str) -> tuple:
        """Что программа напечатала, чем кончила и что оставила на диске."""
        listed = run(program, "t", self.folder / name)
        out = self.folder / name.removesuffix(".arc")
        out.mkdir()
        unpacked = run(program, "x", self.folder / name, out / "in")
        left = digest(tree(out))
        clean(out)
        return listed, unpacked, left

    def twice(self, program: Path) -> tuple[list[str], list[str]]:
        """Архивы, на которых ответ другой оба раза, и те, на которых второй раз ответ прежний."""
        first = self.differs(program)
        again = [name for name in first if self.answer(program, name) != self.want[name]]
        return again, [name for name in first if name not in again]

    def differs(self, program: Path, enough: int = 3) -> list[str]:
        """Первые архивы, на которых ответ другой. Дальше не ищем: испорченная программа может зависать на каждом."""
        found: list[str] = []
        pool = ThreadPoolExecutor(4)
        for name, answer in zip(self.archives, pool.map(lambda name: self.answer(program, name), self.archives)):
            if answer != self.want[name]:
                found.append(name)
                if len(found) == enough:
                    break
        pool.shutdown(cancel_futures=True)
        return found


def run(program: Path, *args) -> tuple:
    try:
        done = subprocess.run([program, *args], capture_output=True, timeout=5)
    except subprocess.TimeoutExpired:
        return ("не закончила",)
    return done.returncode, hashlib.sha256(done.stdout).hexdigest(), done.stderr


def tree(root: Path) -> dict[str, tuple]:
    """Всё, что лежит в папке: вид, права, время, содержимое или адрес ссылки, первое из общих имён."""
    found, first = {}, {}
    for folder, dirs, files in os.walk(root):
        dirs.sort()
        for name in sorted(dirs + files):
            path = os.path.join(folder, name)
            short = os.path.relpath(path, root)
            about = os.lstat(path)
            mtime, inside = about.st_mtime_ns, ""
            if stat.S_ISDIR(about.st_mode) and about.st_mode & 0o700 != 0o700:
                os.chmod(path, 0o700)  # права записаны, а закрытую папку иначе не прочесть
            elif stat.S_ISLNK(about.st_mode):
                mtime, inside = 0, os.readlink(path)
            elif stat.S_ISREG(about.st_mode):
                first.setdefault(about.st_ino, short)
                inside = digest(Path(path).read_bytes()) if os.access(path, os.R_OK) else f"закрыт, {about.st_size}"
            if START - 60 < mtime / 1e9 < START + 1e6:
                mtime = NOW
            found[short] = (stat.filemode(about.st_mode)[0], stat.S_IMODE(about.st_mode), mtime, inside, first.get(about.st_ino))
    return found


def digest(what) -> str:
    return hashlib.sha256(what if isinstance(what, bytes) else repr(what).encode("utf-8", "surrogateescape")).hexdigest()


def clean(root: Path) -> None:
    """Убрать папку, даже если внутри есть закрытые."""
    for folder, dirs, _ in os.walk(root):
        for name in dirs:
            path = os.path.join(folder, name)
            if not os.path.islink(path):
                os.chmod(path, 0o700)
    shutil.rmtree(root)


# ---- постройка архивов


def build(folder: Path) -> None:
    roll = random.Random(17)
    for number in range(COUNT):
        maker = [members, members, members, evil, native][number % 5]
        whole = plain = maker(roll, folder)
        if roll.random() < 0.15:
            plain = spoil(roll, plain, near=512 * 6)
        data = squeeze(roll, plain)
        spoiled = plain is not whole
        if roll.random() < 0.15:
            data, spoiled = spoil(roll, data, near=200), True
        (folder / f"{number:03}-{maker.__name__}{'-spoiled' * spoiled}.arc").write_bytes(data)
    for place in sorted(REAL.glob("*")):
        made = subprocess.run(["tar", "-czf", "-", "-C", REAL, place.name], capture_output=True, check=True)
        (folder / f"real-{place.name}.arc").write_bytes(made.stdout)


def text(roll: random.Random, longest: int = 40_000) -> bytes:
    """Содержимое файла: от пустого до далёких повторов и шума."""
    size = roll.choice([0, 1, 511, 512, 513, roll.randrange(2000), roll.randrange(longest)])
    kind = roll.randrange(4)
    if kind == 0:
        return roll.randbytes(size)
    if kind == 1:
        return bytes(roll.choice(b"ab \n") for _ in range(size))
    if kind == 2:
        return (b"0123456789abcdef" * (size // 16 + 1))[:size]
    words = [roll.randbytes(roll.randrange(1, 300)) for _ in range(20)]
    found = b""
    while len(found) < size:
        found += roll.choice(words)
    return found[:size]


def path(roll: random.Random) -> str:
    """Имя: короткое, на границе 100 байт, с приставкой, длинное, не латиницей."""
    length = roll.choice([1, 8, 20, 98, 99, 100, 101, 150, 255, 300])
    letters = roll.choice(["abcdef", "привет", "a b-_."])
    name = ""
    while len(name.encode()) < length:
        name += roll.choice(letters) if len(name) % 60 != 40 else "/"
    return name.strip("/. ") or "x"


def members(roll: random.Random, _: Path) -> bytes:
    """Обычный архив, записанный модулем tarfile в одном из трёх видов."""
    out = io.BytesIO()
    kinds = [tarfile.USTAR_FORMAT, tarfile.GNU_FORMAT, tarfile.PAX_FORMAT]
    with tarfile.open(fileobj=out, mode="w", format=roll.choice(kinds), errors="surrogateescape") as archive:
        placed: list[str] = []
        for _ in range(roll.randrange(1, 8)):
            about = tarfile.TarInfo(f"{len(placed)}/{path(roll)}")
            about.mode = roll.choice([0o644, 0o755, 0o600, 0o4755, 0o700])
            about.mtime = roll.choice([0, 1, 1_700_000_000, 1_700_000_000.5, 2**33 + 7])
            data = b""
            kind = roll.randrange(8)
            if kind == 0:
                about.type, about.mode = tarfile.DIRTYPE, 0o755
            elif kind == 1:
                about.type, about.linkname = tarfile.SYMTYPE, roll.choice(["нет/такого", path(roll), *placed])
            elif kind == 2 and placed:
                about.type, about.linkname = tarfile.LNKTYPE, roll.choice(placed)
            elif kind == 3:
                about.type = roll.choice([tarfile.FIFOTYPE, tarfile.CHRTYPE, tarfile.CONTTYPE])
            else:
                data = text(roll)
                about.size = len(data)
                if roll.random() < 0.2:
                    about.pax_headers = {"comment": "две\nстроки", "SCHILY.xattr.user.a": "b=c"}
            try:
                archive.addfile(about, io.BytesIO(data))
            except ValueError:
                continue  # такое имя в этом виде архива не записать
            if about.type in (tarfile.REGTYPE, tarfile.LNKTYPE):
                placed.append(about.name)
    return out.getvalue()


def evil(roll: random.Random, _: Path) -> bytes:
    """Архив со странностями: пути наружу, ссылки наружу, повторы имён, старые заголовки."""
    out = io.BytesIO()
    names = ["a", "b", "d", "d/a", "d/e/f", "./b", "/c", "../up", "d/../x", "up/x", ".", "d/", "d//a"]
    links = ["a", "d", "d/a", "..", "../..", "b", ".", ""]
    with tarfile.open(fileobj=out, mode="w", format=tarfile.USTAR_FORMAT) as archive:
        for _ in range(roll.randrange(1, 9)):
            about = tarfile.TarInfo(roll.choice(names))
            about.type = roll.choice([tarfile.REGTYPE] * 5 + [tarfile.AREGTYPE, tarfile.DIRTYPE, tarfile.SYMTYPE, tarfile.LNKTYPE, b"Z"])
            about.mode = 0o700 | roll.randrange(0o10000)
            about.mtime = roll.randrange(3) * 1_000_000_007
            about.linkname = roll.choice(links) if about.type in (tarfile.SYMTYPE, tarfile.LNKTYPE) else ""
            data = text(roll, 3000) if about.type in (tarfile.REGTYPE, tarfile.AREGTYPE, b"Z") else b""
            about.size = len(data)
            block = bytearray(about.tobuf(tarfile.USTAR_FORMAT))
            block[:100] = about.name.encode().ljust(100, b"\0")  # tarfile сам убирает косую черту в конце
            if roll.random() < 0.3:
                block[257:265] = roll.choice([bytes(8), b"ustar  \0"])
            sign(block, roll.random() < 0.1)
            out.write(block + data + bytes(-len(data) % 512))
    return out.getvalue()


def sign(block: bytearray, signed: bool) -> None:
    block[148:156] = b" " * 8
    total = sum(b - 256 if signed and b > 127 else b for b in block[:512])
    block[148:156] = b"%06o\0 " % max(total, 0)


def native(roll: random.Random, folder: Path) -> bytes:
    """Архив, который сделала сама программа GNU tar."""
    root = folder / "tree"
    root.mkdir()
    placed = []
    for number in range(roll.randrange(1, 7)):
        file = root / str(number) / path(roll)
        file.parent.mkdir(parents=True)
        file.write_bytes(text(roll))
        os.utime(file, ns=(0, roll.choice([1, 1_600_000_000_123_456_789, 1_000_000_000])))
        file.chmod(roll.choice([0o644, 0o755, 0o400]))
        placed.append(file)
    (root / "soft").symlink_to(placed[0].relative_to(root))
    os.link(placed[-1], root / "hard")
    os.utime(root / "soft", (0, 1_650_000_000), follow_symlinks=False)
    for place, _, _ in os.walk(root, topdown=False):
        os.utime(place, (0, 1_650_000_000))
    kind = roll.choice(["v7", "oldgnu", "gnu", "ustar", "pax"])
    plain = ["--pax-option=exthdr.name=%d/PaxHeaders/%f,delete=atime,delete=ctime"] if kind == "pax" else []  # иначе в архив попадут часы
    made = subprocess.run(["tar", "--sort=name", "--owner=0", "--group=0", "--numeric-owner", f"--format={kind}", *plain, "-cf", "-", "."], cwd=root, capture_output=True)
    clean(root)
    return made.stdout  # слишком длинные имена в v7 и ustar tar пропускает с предупреждением


def squeeze(roll: random.Random, plain: bytes) -> bytes:
    """Сжать: разные уровни и способы, одна часть или несколько, лишние поля заголовка — или не сжимать вовсе."""
    if roll.random() < 0.05:
        return plain
    cuts = sorted(roll.randrange(len(plain) + 1) for _ in range(roll.choice([0, 0, 0, 1, 2])))
    parts = []
    for begin, end in zip([0, *cuts], [*cuts, len(plain)]):
        way = roll.choice([zlib.Z_DEFAULT_STRATEGY, zlib.Z_FIXED, zlib.Z_HUFFMAN_ONLY, zlib.Z_RLE, zlib.Z_FILTERED])
        deflate = zlib.compressobj(roll.choice([0, 1, 6, 9]), zlib.DEFLATED, -15, roll.randrange(1, 10), way)
        body = deflate.compress(plain[begin:end]) + deflate.flush()
        head, flags = b"\0\0\0\0\0\3", 0
        extra = b""
        if roll.random() < 0.2:
            flags |= 4
            extra += b"\3\0abc"
        if roll.random() < 0.4:
            flags |= 8
            extra += "архив.tar\0".encode()
        if roll.random() < 0.2:
            flags |= 16
            extra += "примечание\0".encode()
        start = b"\x1f\x8b\x08" + bytes([flags | (2 if (summed := roll.random() < 0.2) else 0)]) + head + extra
        if summed:
            start += (zlib.crc32(start) & 0xFFFF).to_bytes(2, "little")
        tail = zlib.crc32(plain[begin:end]).to_bytes(4, "little") + ((end - begin) % 2**32).to_bytes(4, "little")
        parts.append(start + body + tail)
    return b"".join(parts)


def spoil(roll: random.Random, data: bytes, near: int) -> bytes:
    """Оборвать, испортить бит (чаще в начале, где заголовки) или дописать лишнее."""
    if not data:
        return data
    kind = roll.randrange(4)
    if kind == 0:
        return data[: roll.randrange(len(data))]
    if kind == 1:
        return data + roll.choice([b"\0" * 10, b"tail", data[:15]])
    spoiled = bytearray(data)
    spoiled[roll.randrange(min(len(data), near))] ^= 1 << roll.randrange(8)
    return bytes(spoiled)


# ---- сверка самой программы


def compare(corpus: Corpus, program: Path, name: str) -> list[str]:
    """Чем ответы targz отличаются от ответов GNU tar: коды, имена, содержимое, ссылки, девять бит прав, время."""
    archive, out = corpus.folder / name, corpus.folder / "both"
    (out / "gnu").mkdir(parents=True)
    ours, theirs = tool(program, "t", archive), tool("tar", "--quoting-style=literal", "-tf", archive)
    found = [] if ours == theirs else ["имена"]
    codes = tool(program, "x", archive, out / "ours")[0], tool("tar", "-xpf", archive, "-C", out / "gnu")[0]
    ours, theirs = tree(out / "ours"), tree(out / "gnu")
    clean(out)
    if codes != (True, True):
        return found + ([] if codes == (False, False) else [f"вышло {codes}"])  # отказали обе: GNU tar кладёт остальное, targz останавливается
    for path in sorted(ours.keys() | theirs.keys()):
        pair = [side.get(path) for side in (ours, theirs)]
        if pair[1] and pair[1][0] not in "-dl":
            continue  # устройства и каналы targz кладёт файлами, это сказано в договоре
        kind, mode, mtime, inside, first = zip(*(about or [None] * 5 for about in pair))
        if kind[0] != kind[1] or inside[0] != inside[1] or first[0] != first[1] or mode[0] & 0o777 != mode[1] & 0o777:
            found.append(f"{path}: {pair}")
        elif mtime[0] != mtime[1]:
            found.append("время")
    return sorted(set(found))


def tool(*args) -> tuple[bool, list[bytes]]:
    done = subprocess.run(args, capture_output=True)
    return done.returncode == 0, [line.rstrip(b"/") for line in done.stdout.splitlines()]


if __name__ == "__main__":
    program = Path(sys.argv[1]).resolve()
    corpus = Corpus(Path(sys.argv[2]), program)
    began = time.time()
    print("второй раз иначе ответила:", corpus.differs(program), f"— {time.time() - began:.1f} с на {len(corpus.archives)} архивов")
    for spoiled in (False, True):
        names = [name for name in corpus.archives if ("spoiled" in name) is spoiled]
        refused = sum(corpus.want[name][0][0] != 0 for name in names)
        print("испорченные:" if spoiled else "целые:", len(names), "отказов", refused)
    good = [name for name in corpus.archives if "spoiled" not in name and "evil" not in name]
    other: dict[str, list[str]] = {}
    for name in good:
        for what in compare(corpus, program, name):
            other.setdefault(what if len(what) < 40 else "другое " + what[:300], []).append(name)
    print(f"сверено с GNU tar: {len(good)}")
    for what, names in other.items():
        print("  ", what, len(names), names[:2])
