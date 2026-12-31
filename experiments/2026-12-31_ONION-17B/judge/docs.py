"""Описание одной утилиты из руководства GNU: её глава со всеми вложенными и общая глава об опциях, кодах выхода и числах.

docs.py coreutils.info УТИЛИТА — печатает описание.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

COMMON = ["Common options", "Exit status", "Floating point", "Block size"]


def nodes(info: str) -> dict[str, dict]:
    """Узлы руководства: имя, имя старшего узла и текст."""
    found = {}
    for part in info.split("\x1f\n")[1:]:
        head, _, body = part.partition("\n")
        name, up = re.search(r"Node: ([^,\t]+)", head), re.search(r"Up: ([^,\t]+)", head)
        if name:
            body = body.split("\x1f")[0]
            body = re.sub(r"\n\* Menu:\n.*", "\n", body, flags=re.S)
            found[name[1].strip()] = {"up": up and up[1].strip(), "text": body.strip("\n")}
    return found


def manual(book: dict[str, dict], names: list[str]) -> str:
    """Узлы с этими именами и всё, что в них вложено, в порядке руководства."""
    inside = set(names)
    while more := {name for name, node in book.items() if node["up"] in inside} - inside:
        inside |= more
    return "\n\n\n".join(node["text"] for name, node in book.items() if name in inside) + "\n"


def about(info: Path, prog: str) -> str:
    book = nodes(info.read_text(encoding="utf-8"))
    common = "\n\n\n".join(book[name]["text"] for name in COMMON)
    return manual(book, [f"{prog} invocation"]) + "\n\n\nPARTS OF THE MANUAL COMMON TO ALL UTILITIES\n\n\n" + common + "\n"


if __name__ == "__main__":
    print(about(Path(sys.argv[1]), sys.argv[2]), end="")
