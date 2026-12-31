"""Куски рабочей папки Cargo: на чём каждый стоит, из чего состоит, чем заперты его проверки.

rust_pieces.py ПАПКА — записать замки в договоры этой программы (после того, как изменение проверок признано).
"""
from __future__ import annotations

import json
import re
import sys
import tomllib
from pathlib import Path

from rust_source import digest, words


class Program:
    def __init__(self, root: Path):
        self.root = root
        self.cargo = {path.parent.name: tomllib.loads(path.read_text()) for path in sorted((root / "pieces").glob("*/Cargo.toml"))}

    def stands_on(self, piece: str) -> list[str]:
        return sorted(set(self.cargo[piece].get("dependencies", {})) & set(self.cargo))

    def features(self, piece: str) -> list[str]:
        """Что просят включить в куске его соседи: Cargo складывает их просьбы вместе."""
        asked = [toml.get(kind, {}).get(piece) for toml in self.cargo.values() for kind in ("dependencies", "dev-dependencies")]
        return sorted({feature for need in asked if isinstance(need, dict) for feature in need.get("features", [])})

    def files(self, piece: str, checks: bool) -> list[str]:
        """Отпечатки файлов куска: либо только проверок, либо всего остального."""
        folder, parts = self.root / "pieces" / piece, []
        for path in sorted(folder.rglob("*")):
            name = path.relative_to(folder)
            if path.is_file() and (name.parts[0] == "tests") == checks:
                parts.append(f"{name}={fingerprint(path)}")
        return parts

    def sample_locks(self, piece: str) -> list[tuple[str, str]]:
        """Образец — часть обещания: замок на нём стоит среди примеров договора."""
        paths = (self.root / "pieces" / piece / "tests").glob("sample.rs")
        return [(str(path.relative_to(self.root)), "sha256:" + fingerprint(path)[:16]) for path in paths]

    def judge_lock(self, piece: str) -> str:
        """Замок на всех проверках куска — на судье."""
        return "проверки sha256:" + digest(self.files(piece, checks=True))[:16]


def fingerprint(path: Path) -> str:
    if path.suffix == ".rs":
        return digest(words(path.read_text()))
    if path.suffix == ".toml":
        return digest([json.dumps(tomllib.loads(path.read_text()), sort_keys=True)])
    return digest([path.read_bytes().hex()])


def write_locks(root: Path) -> None:
    program = Program(root)
    for piece in program.cargo:
        path = root / "contracts" / f"{piece}.yaml"
        text = path.read_text()
        for name, lock in program.sample_locks(piece):
            text = re.sub(rf'(in: "{re.escape(name)}", out: ")[^"]*', rf"\g<1>{lock}", text)
        text = re.sub(r"проверки sha256:\w*", program.judge_lock(piece), text)
        path.write_text(text)


if __name__ == "__main__":
    write_locks(Path(sys.argv[1]))
