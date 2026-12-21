#!/usr/bin/env python3
"""Слепой поиск дыр в тексте обычной LLM, без формализации (база для сравнения с переводчиком).

Модели дают только текст и общий вопрос; о спорных местах ничего не говорится.
    python translator/blind_review.py ИСХОДНИК.txt -o out/blind.json --max-usd 0.5
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import anthropic

from rattle_translate import Budget, ask, last_text

PROMPT = (
    "Ниже текст нормы (закона или технологической инструкции). Найди в нём все неоднозначности, пробелы "
    "и противоречия: места, которые разные люди могут прочесть по-разному, случаи, которые текст не решает, "
    "и способы выполнить букву текста, нарушив его цель. Для каждой находки дай цитату, суть и почему это "
    "важно. Пиши по-русски.\n\n<текст>\n{text}\n</текст>"
)

SCHEMA = {
    "type": "object",
    "properties": {
        "issues": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "quote": {"type": "string"},
                    "issue": {"type": "string"},
                    "why": {"type": "string"},
                },
                "required": ["quote", "issue", "why"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["issues"],
    "additionalProperties": False,
}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("source", type=Path)
    ap.add_argument("-o", "--out", type=Path, required=True)
    ap.add_argument("--max-usd", type=float, default=0.5)
    args = ap.parse_args()
    budget = Budget(args.max_usd)
    client = anthropic.Anthropic()
    text = args.source.read_text(encoding="utf-8")
    msg = ask(client, "Ты внимательный юрист и инженер-технолог.",
              [{"role": "user", "content": PROMPT.format(text=text)}], SCHEMA, budget)
    result = json.loads(last_text(msg))
    result["usd"] = round(budget.spent, 4)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Находок: {len(result['issues'])}, потрачено ${budget.spent:.3f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
