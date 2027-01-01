"""Куда уходят деньги прогона: чтение, размышления, команды, письмо кода. Только по сохранённым разговорам проб, бесплатно.

where.py ПАПКИ_ПРОГОНОВ… > таблица. Сколько слов модель подумала, в записи нет: это ответ без того, что в нём видно. Видимое переводится в слова двумя мерками, 3,3 и 2,5 знака на слово; вторая завышает письмо кода нарочно.
"""
from __future__ import annotations

import json
import lzma
import re
import sys
from collections import Counter
from pathlib import Path

PRICE = {"input_tokens": 0.1, "cache_creation_input_tokens": 0.125, "cache_read_input_tokens": 0.01, "output_tokens": 0.5}      # Haiku 5.5, долларов за миллион слов
WRITES = re.compile(r"/work|src/|main\.rs|Cargo\.toml")
EDITS = re.compile(r"<<\s*[-'\"]*\w+|sed -i|\bcp\b|\bmv\b|\btee\b|\.write\(")
KINDS = ("новое прочитано", "перечитано из памяти", "размышления", "письмо кода", "прочие команды", "слова и сводки")


def shares(talk: dict, signs: float) -> Counter:
    """Доллары одного прогона по видам."""
    found, answers = Counter(), [message["content"] for message in talk["переписка"] if message["role"] == "assistant"]
    assert len(answers) == len(talk["вызовы"]), "ответов и вызовов не поровну"
    for call, parts in zip(talk["вызовы"], answers):
        found[KINDS[0]] += call["input_tokens"] * PRICE["input_tokens"] + call["cache_creation_input_tokens"] * PRICE["cache_creation_input_tokens"]
        found[KINDS[1]] += call["cache_read_input_tokens"] * PRICE["cache_read_input_tokens"]
        seen = Counter()
        for part in [{"type": "text", "text": parts}] if isinstance(parts, str) else parts:
            if part["type"] == "text":
                seen[KINDS[5]] += len(part["text"])
            elif part["type"] == "tool_use":
                said = "\n".join(str(value) for value in part["input"].values())
                seen[KINDS[3] if WRITES.search(said) and EDITS.search(said) else KINDS[4]] += len(said)
        whole = sum(seen.values()) / signs
        fit = min(1.0, call["output_tokens"] / whole) if whole else 0.0
        for kind, size in seen.items():
            found[kind] += size / signs * fit * PRICE["output_tokens"]
        found[KINDS[2]] += (call["output_tokens"] - whole * fit) * PRICE["output_tokens"]
    return Counter({kind: value / 1e6 for kind, value in found.items()})


def main() -> None:
    paths = sorted(path for folder in sys.argv[1:] for path in Path(folder).glob("*/talk.json.xz"))
    for signs in (3.3, 2.5):
        rows = {f"{path.parts[-4]}/{path.parts[-2]}": shares(json.loads(lzma.decompress(path.read_bytes())), signs) for path in paths}
        whole = sum(rows.values(), Counter())
        print(f"знаков на слово {signs}, прогонов {len(rows)}, вместе {100 * whole.total():.1f} цента")
        for name, row in [*rows.items(), ("вместе", whole)]:
            print(f"  {name:42} {100 * row.total():6.2f} ц | " + " | ".join(f"{kind} {100 * row[kind] / row.total():.0f} %" for kind in KINDS))


if __name__ == "__main__":
    main()
