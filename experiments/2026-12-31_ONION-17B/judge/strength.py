"""Годен ли судья: числа для плана и отчёта из готовых прогонов. strength.py [gha_out] — печатает строки."""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main() -> None:
    root = Path(sys.argv[1] if len(sys.argv) > 1 else "gha_out")
    test = json.loads((HERE.parent / "choice.json").read_text())["проверка"]
    seen = {row["утилита"]: row for row in json.loads((root / "onion17b_judge/controls.json").read_text())}
    print("случаев, на которых живая GNU дважды дала ожидаемый ответ:", sum(row["прошла GNU"] for row in seen.values()), "из", sum(row["случаев"] for row in seen.values()))
    parts = {who: {name: int(row[who].split("/")[0]) / row["прошла GNU"] for name, row in seen.items() if name in test} for who in ("true", "false", "cat", "uutils")}
    for who, shares in parts.items():
        worst = sorted(shares, key=shares.get, reverse=who != "uutils")[:3]
        print(f"{who}: на двадцати проверяемых от {min(shares.values()):.3f} до {max(shares.values()):.3f}, крайние — " + ", ".join(f"{name} {shares[name]:.3f}" for name in worst))
    spoils = {}
    for path in sorted((root / "onion17b_spoils").glob("spoils_*.json")):
        spoils |= json.loads(path.read_text())
    made, shut, only = (sum(row[key] for row in spoils.values()) for key in ("порч", "заметили закрытые", "только открытые"))
    print(f"порч в чужих утилитах {made}, закрытые случаи заметили {shut} ({shut / made:.3f}); видны только открытым — {only}: {only / made:.3f} всех и {only / (shut + only):.3f} замеченных")
    print("по утилитам:", ", ".join(f"{name} {spoils[name]['заметили закрытые']}/{spoils[name]['порч']}" for name in test if name in spoils))


if __name__ == "__main__":
    main()
