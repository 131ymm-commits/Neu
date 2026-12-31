"""Описание одной утилиты из руководства GNU: её глава со всеми вложенными и общая глава об опциях, кодах выхода и числах.

docs.py coreutils.info УТИЛИТА [БЛИЗНЕЦЫ] — печатает описание.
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


def about(info: Path, prog: str, twins: list[str] = ()) -> str:
    """Глава утилиты, узлы, на которые она ссылается, и общие главы. Чужие главы не входят, главы близнецов — входят."""
    book = nodes(info.read_text(encoding="utf-8"))
    own = manual(book, [f"{prog} invocation"])
    seen = [re.sub(r"\s+", " ", name) for name in re.findall(r"\*[Nn]ote\s+([^:]+)::", own)]
    more = [name for name in book if name in seen and name not in COMMON and (not name.endswith(" invocation") or name.split()[0] in twins)]
    parts = [own] + ["SEE ALSO: " + name + "\n\n" + manual(book, [name]) for name in more if book[name]["text"] not in own]
    parts += ["PARTS OF THE MANUAL COMMON TO ALL UTILITIES"] + [book[name]["text"] for name in COMMON]
    return "\n\n\n".join(parts) + "\n"


if __name__ == "__main__":
    print(about(Path(sys.argv[1]), sys.argv[2], sys.argv[3:]), end="")
