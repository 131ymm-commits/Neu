"""Прочесть исходник на Rust ровно настолько, чтобы найти в нём определение и снять с него отпечаток.

Разбор — по словам, без полного синтаксиса: пробелы и пояснения выбрасываются, строки и знаки в кавычках берутся целиком.
Поэтому правка пояснений и разметки отпечаток не меняет, а любая другая меняет.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass

WORD = re.compile(
    r"""(?P<space>\s+|//[^\n]*)
      | (?P<remark>/\*)
      | (?P<text>[bc]?r(?P<fence>\#*)".*?"(?P=fence) | [bc]?"(?:\\.|[^"\\])*"
               | b?'(?:\\(?:x[0-9a-fA-F]{2}|u\{[^}]*\}|.)|[^\\'])')
      | (?P<life>'[^\W\d]\w*)
      | (?P<word>\w+)
      | (?P<sign>.)""",
    re.X | re.S,
)
KINDS = {"fn", "struct", "enum", "union", "trait", "type", "const", "static", "mod", "impl", "use", "macro_rules", "extern"}


def words(source: str) -> list[str]:
    """Слова исходника без пробелов и пояснений."""
    return [word for word, _ in places(source)]


def places(source: str) -> list[tuple[str, int]]:
    """Те же слова и где каждое начинается."""
    found, at = [], 0
    while at < len(source):
        match = WORD.match(source, at)
        at = match.end()
        if match.lastgroup == "remark":
            depth = 1
            while depth and (edge := re.compile(r"/\*|\*/").search(source, at)):
                depth += 1 if edge[0] == "/*" else -1
                at = edge.end()
            if depth:
                break
        elif match.lastgroup != "space":
            found.append((match[0], match.start()))
    return found


@dataclass
class Item:
    kind: str
    name: str
    words: list[str]


def items(source: str) -> list[Item]:
    """Определения верхнего уровня по порядку."""
    found, current, depth = [], [], 0
    source_words = words(source)
    for i, word in enumerate(source_words):
        current.append(word)
        if word in "([{" and len(word) == 1:
            depth += 1
        elif word in ")]}" and len(word) == 1:
            depth -= 1
        ends = word == ";" or word == "}" and source_words[i + 1 : i + 2] != [";"]
        if depth == 0 and ends:
            found.append(_named(current))
            current = []
    return found


def _named(item: list[str]) -> Item:
    depth, at = 0, 0
    # пропустить свойства #[…], pub(…), unsafe, async, const перед fn
    while at < len(item):
        word = item[at]
        if word in "([{" and len(word) == 1:
            depth += 1
        elif word in ")]}" and len(word) == 1:
            depth -= 1
        elif depth == 0 and word in KINDS and not (word in ("const", "extern") and "fn" in item[at + 1 : at + 5]):
            break
        at += 1
    if at == len(item):
        return Item("", "", item)
    kind, rest = item[at], item[at + 1 :]
    if kind == "impl":
        return Item(kind, _implemented(rest), item)
    if kind in ("const", "static") and rest[:1] == ["mut"]:
        rest = rest[1:]
    return Item(kind, rest[0] if rest else "", item)


def _implemented(rest: list[str]) -> str:
    """Имя типа, для которого написан impl: последнее слово пути вне угловых скобок, после `for`, если он есть."""
    depth, name = 0, ""
    for i, word in enumerate(rest):
        if word == "<":
            depth += 1
        elif word == ">" and rest[i - 1] not in ("-", "="):
            depth -= 1
        elif depth == 0 and word in ("{", "where"):
            break
        elif depth == 0 and word == "for":
            name = ""
        elif depth == 0 and re.fullmatch(r"\w+", word):
            name = word
    return name


def digest(parts: list[str]) -> str:
    return hashlib.sha256("\0".join(parts).encode()).hexdigest()


def definition(source: str, name: str) -> list[str] | None:
    """Слова определения `name`; у типа — вместе со всеми его impl в этом файле. `None` — такого нет."""
    found = [item for item in items(source) if item.name == name and item.kind not in ("use", "")]
    if not any(item.kind != "impl" for item in found):
        return None
    return [word for item in found for word in item.words]
