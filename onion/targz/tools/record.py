"""Ответ программы GNU tar на архивы из проверок: распаковать каждый и записать рядом, что легло на диск.

record.py АРХИВ… — для каждого пишет «архив.txt»: вид и права, время, длина, отпечаток содержимого, имя, адрес ссылки.
То же самое печатает проверка `real_archives_as_gnu_tar_unpacks_them`.
"""
import os
import stat
import subprocess
import sys
import tempfile
import time


def fnv(data: bytes) -> int:
    """Отпечаток FNV-1a: в проверке он занимает три строки и не зависит от кусков самой программы."""
    total = 0xCBF29CE484222325
    for byte in data:
        total = (total ^ byte) * 0x100000001B3 % 2**64
    return total


def listing(root: str, start: float) -> str:
    rows = []
    for folder, dirs, files in os.walk(root):
        for name in dirs + files:
            path = os.path.join(folder, name)
            about = os.lstat(path)
            inside = b""
            if stat.S_ISREG(about.st_mode):
                with open(path, "rb") as file:
                    inside = file.read()
            link = " -> " + os.readlink(path) if stat.S_ISLNK(about.st_mode) else ""
            # у папки, которой в архиве нет, права и время свои; у ссылок их программа не обещает
            own = bool(link) or about.st_mtime > start - 1
            when = "-" if own else f"{about.st_mtime_ns // 10**9}.{about.st_mtime_ns % 10**9:09}"
            mode = stat.S_IFMT(about.st_mode) | (0 if own else about.st_mode & 0o777)
            rows.append(f"{mode:06o} {when} {len(inside)} {fnv(inside):016x} {os.path.relpath(path, root)}{link}\n")
    return "".join(sorted(rows, key=lambda row: row.split(" ", 4)[4]))


for archive in sys.argv[1:]:
    with tempfile.TemporaryDirectory() as root:
        start = time.time()
        subprocess.run(["tar", "-xpf", archive, "-C", root], check=True)
        with open(archive + ".txt", "w") as file:
            file.write(listing(root, start))
