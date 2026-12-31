"""Вопрос 3: во что обходятся обещания — строки переходника и сколько текста читать вместо исходников.

price.py ПРОГРАММА ПОДПИСИ.json ИТОГ.json   (подписи снял cargo-public-api, situations.py)
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from rust_pieces import Program

ADAPTER = ("checks.py", "rust_source.py", "rust_pieces.py", "rust_adapter.py")


def size(text: str) -> int:
    return len(text.encode())


def lines(path: Path) -> int:
    return sum(bool(line.strip()) for line in path.read_text().splitlines())


def measure(program: Program, signatures: dict[str, str]) -> dict:
    """Байты по кускам: обещание, исходник, готовая подпись вместе с пояснениями `///` из исходника."""
    table = {}
    for piece in program.cargo:
        source = "".join(path.read_text() for path in sorted((program.root / "pieces" / piece / "src").glob("*.rs")))
        remarks = "".join(re.findall(r"^\s*//[/!].*\n", source, re.M))
        table[piece] = {"обещание": size((program.root / "contracts" / f"{piece}.yaml").read_text()), "исходник": size(source),
                        "подпись и пояснения": size(signatures[piece] + remarks)}
    # чтобы править кусок, надо знать, что умеют его прямые опоры
    needs = {piece: program.stands_on(piece) for piece in program.cargo if program.stands_on(piece)}
    kinds = ("обещание", "исходник", "подпись и пояснения")
    return {
        "по кускам": table, "всего": {kind: sum(row[kind] for row in table.values()) for kind in kinds},
        "опоры одного куска, в среднем": {kind: round(sum(table[low][kind] for lows in needs.values() for low in lows) / len(needs)) for kind in kinds},
        "строк переходника": {name: lines(Path(__file__).with_name(name)) for name in ADAPTER},
    }


if __name__ == "__main__":
    program, signatures, out = map(Path, sys.argv[1:])
    result = measure(Program(program), json.loads(signatures.read_text()))
    out.write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n")
    print(json.dumps({key: value for key, value in result.items() if key != "по кускам"}, ensure_ascii=False))
