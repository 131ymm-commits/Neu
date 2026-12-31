"""Имена и итоги проверок. Имя везде одно — как у nextest: «bits::examples low_bit_first»."""
from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

RULES = ("own", "near", "rdeps")  # правила по одному графу Cargo: сам кусок; он и прямые соседи; он и все, кто на нём стоит
ASKED = (*RULES, "affected", "unhinted", "impact", "assay", "items", "pieces")  # у кого спрашиваем, что повторить


def check_name(node: str) -> str:
    """pieces/bits/tests/examples.rs::low_bit_first → bits::examples low_bit_first"""
    path, _, name = node.partition("::")
    _, piece, _, file = Path(path).with_suffix("").parts
    return f"{piece}::{file} {name}"


def piece_of(check: str) -> str:
    return check.partition("::")[0]


def report(program: Path) -> Path:
    return program / "target/nextest/default/junit.xml"


def ended(program: Path) -> dict[str, tuple[bool, float]] | None:
    """Чем кончилась каждая проверка последнего прогона и сколько она шла; None — до проверок не дошло."""
    if not report(program).exists():
        return None
    return {f"{suite.get('name')} {case.get('name')}": (case.find("failure") is None and case.find("error") is None, float(case.get("time") or 0))
            for suite in ET.parse(report(program)).getroot().iter("testsuite") for case in suite.iter("testcase")}
