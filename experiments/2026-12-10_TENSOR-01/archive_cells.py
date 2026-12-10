#!/usr/bin/env python3
"""ТЕНЗОР-01: внешняя клетка теста из Archive mathlib — инволюция Загира (клетка плана T3).

Доказательство написано не нами: `Archive/ZagierTwoSquares.lean` (Jeremy Tan, Thomas Browning; Apache 2.0) из того же
коммита mathlib, что и сама библиотека на раннере (`.lake/packages/mathlib`, тег v4.36.0). В репозиторий Neu код не
копируется: файл берётся на раннере. Как и `formalbook_cells.py`, скрипт делает из модуля обычный файл Lean (без
`module`, `public import`, `public section`), заворачивает его в пространство имён клетки и дописывает обёртку — вывод
формулировки строки `Tensor.Rows.TwoSquares` из теоремы файла `Nat.Prime.sq_add_sq'`.

Запуск: archive_cells.py ZagierTwoSquares.lean ФАЙЛ_КЛЕТКИ КОММИТ_MATHLIB
"""
import re
import sys
from pathlib import Path

HEAD = """import Tensor

/-! TENSOR
row: TwoSquares
domain: comb
ns: Tensor.External.Zagier
thm: Tensor.External.Zagier.cell
plan: T3
idea: two.zagier
source: mathlib Archive/ZagierTwoSquares.lean (коммит {commit}, Apache 2.0, авторы Jeremy Tan, Thomas Browning); обёртка — Neu
expect: accept
role: внешняя клетка теста: доказательство написано не нами
-/

namespace Tensor.External.Zagier

"""

WRAP = """
theorem cell : Tensor.Rows.TwoSquares := by
  intro p hp h4
  haveI : Fact p.Prime := ⟨hp⟩
  exact Nat.Prime.sq_add_sq' h4

end Tensor.External.Zagier
"""


def transform(src: str) -> str:
    out, stack = [], []
    for line in src.splitlines():
        s = line.strip()
        if s == "module" or s.startswith("public import ") or s.startswith("import "):
            continue
        if re.fullmatch(r"(@\[expose\]\s*)?public section", s):
            continue
        m = re.match(r"(namespace|section|noncomputable section)\b\s*(\S*)", s)
        if m:
            stack.append(m.group(2) if m.group(1) == "namespace" else (m.group(2) or ""))
        elif re.match(r"end\b", s) and stack:
            stack.pop()
        out.append(line)
    for name in reversed(stack):
        out.append(f"end {name}".rstrip())
    return "\n".join(out) + "\n"


def main() -> int:
    src, dst, commit = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
    body = transform(src.read_text(encoding="utf-8"))
    if "theorem Nat.Prime.sq_add_sq'" not in body:
        raise SystemExit("в файле нет теоремы Nat.Prime.sq_add_sq'")
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(HEAD.format(commit=commit) + body + WRAP, encoding="utf-8")
    print(f"внешняя клетка T3 → {dst}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
