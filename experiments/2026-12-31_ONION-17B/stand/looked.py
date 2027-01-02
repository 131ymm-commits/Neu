"""Что модель делала с базой: какие куски открывала, какие скопировала, сколько строк из них осталось в программе и что она сама о них сказала.

looked.py ПАПКА_БАЗЫ ПАПКА_ПРОГОНОВ ИТОГ.json. Только по сохранённым разговорам и программам, бесплатно. Открытым считается кусок, чей файл назван в команде,
где есть путь базы; слова модели — строки её ответов, где названы база или кусок. Пакеты берутся из Cargo.toml: в run.json к ним попадают и настройки сборки.
"""
from __future__ import annotations

import json
import lzma
import re
import sys
import tomllib
from pathlib import Path


def said(parts) -> list[dict]:
    return [{"type": "text", "text": parts}] if isinstance(parts, str) else parts


def main() -> None:
    kit, runs, out = map(Path, sys.argv[1:4])
    pieces = sorted(path.stem for path in (kit / "src").glob("*.rs") if path.stem != "lib")
    named = re.compile(rf"\b({'|'.join(pieces)})\.rs\b")
    found = {}
    for path in sorted(runs.glob("*/run.json")):
        row = json.loads(path.read_text())
        talk = json.loads(lzma.decompress((path.parent / "talk.json.xz").read_bytes()))
        opened, copied, words, touched = set(), set(), [], 0
        for message in talk["переписка"]:
            if message["role"] != "assistant":
                continue
            for part in said(message["content"]):
                if part["type"] == "tool_use":
                    command = "\n".join(map(str, part["input"].values()))
                    if "/kit" in command:
                        touched += 1
                        opened |= set(named.findall(command))
                        copied |= set(re.findall(rf"cp [^\n;&|]*?/kit/src/({'|'.join(pieces)})\.rs", command))
                elif part["type"] == "text":
                    words += [line.strip() for line in part["text"].splitlines() if re.search(r"/kit\b|\bkit\b|\bpieces?\b", line) and "/kit holds" not in line]
        kept = sum(int(re.search(r"строк (\d+)", how).group(1)) for how in row["куски"].values() if "строк" in how)
        found[path.parent.name] = {"команд с базой": touched, "открыты": sorted(opened), "скопированы": sorted(copied), "в деле": row["куски"], "без дела": row["куски без дела"],
                                   "строк в программе": row["строк"], "строк из базы в деле": kept, "пакеты": sorted(tomllib.loads((path.parent / "program" / "Cargo.toml").read_text()).get("dependencies", {})), "слова": words}
    out.write_text(json.dumps(found, ensure_ascii=False, indent=1) + "\n")
    for name, line in found.items():
        print(name, "| команд с базой", line["команд с базой"], "| открыты", *line["открыты"] or "—", "| скопированы", *line["скопированы"] or "—", "| в деле", *line["в деле"] or "—",
              f"| строк {line['строк из базы в деле']} из {line['строк в программе']} | пакеты", *line["пакеты"] or "—")
        for word in line["слова"]:
            print("    «" + word[:400] + "»")
    print("строк из базы в деле:", sum(line["строк из базы в деле"] for line in found.values()), "из", sum(line["строк в программе"] for line in found.values()))


if __name__ == "__main__":
    main()
