#!/usr/bin/env python3
"""Переводчик текстов на естественном языке в теории AnTT (язык утверждений Rattle).

Пример:
    python translator/rattle_translate.py examples/stolitsa/ИСХОДНИК.txt -o out/stolitsa \
        --rattle-repo vendor/anthropic-rattle

Шаги: перевод (Claude) -> `antt check` -> исправление по ошибкам (до --rounds раз)
-> независимый обратный перевод. Без собранного `antt` шаг проверки пропускается, и файл
помечается как НЕПРОВЕРЕННЫЙ.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import anthropic

MODEL = "claude-opus-5-5"
# Цены claude-opus-5-5, $ за 1 млн токенов: вход, запись в кэш (5 мин), чтение кэша, выход.
PRICE = {"input": 4.00, "cache_write": 5.00, "cache_read": 0.20, "output": 20.00}


class Budget:
    """Счётчик трат: останавливает работу, когда потрачено больше лимита."""

    def __init__(self, max_usd: float):
        self.max_usd = max_usd
        self.spent = 0.0

    def add(self, usage) -> None:
        u = lambda name: getattr(usage, name, 0) or 0
        self.spent += (u("input_tokens") * PRICE["input"] + u("cache_creation_input_tokens") * PRICE["cache_write"]
                       + u("cache_read_input_tokens") * PRICE["cache_read"] + u("output_tokens") * PRICE["output"]) / 1e6
        print(f"[траты] ${self.spent:.3f} из ${self.max_usd:.2f}")
        if self.spent > self.max_usd:
            raise RuntimeError(f"Лимит трат превышен: ${self.spent:.3f} > ${self.max_usd:.2f}")
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent

SCHEMA = {
    "type": "object",
    "properties": {
        "antt": {"type": "string"},
        "ambiguities": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "fragment": {"type": "string"},
                    "readings": {"type": "array", "items": {"type": "string"}},
                    "chosen": {"type": "string"},
                    "why": {"type": "string"},
                },
                "required": ["fragment", "readings", "chosen", "why"],
                "additionalProperties": False,
            },
        },
        "untranslatable": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"fragment": {"type": "string"}, "why": {"type": "string"}},
                "required": ["fragment", "why"],
                "additionalProperties": False,
            },
        },
        "notes": {"type": "string"},
    },
    "required": ["antt", "ambiguities", "untranslatable", "notes"],
    "additionalProperties": False,
}


def system_prompt(rattle_repo: Path, vocab: Path | None = None, disputes: Path | None = None) -> str:
    parts = [
        (HERE / "prompts" / "system.md").read_text(encoding="utf-8"),
        "# Канон\n\n" + (ROOT / "docs" / "КАНОН.md").read_text(encoding="utf-8"),
        "# Образец перевода\n\n```antt\n"
        + (ROOT / "examples" / "stolitsa" / "src" / "Lib.antt").read_text(encoding="utf-8")
        + "```",
        "# Справка по AnTT (skills/antt/SKILL.md из anthropics/rattle, Apache-2.0)\n\n"
        + (rattle_repo / "skills" / "antt" / "SKILL.md").read_text(encoding="utf-8"),
    ]
    if vocab is not None:
        parts.append(
            "# Режим закона\n\nЭто статья закона. Действует канон для законов ниже, он важнее общего канона "
            "там, где они расходятся. Файл `src/Vocab.antt` с общим словарём уже лежит в проекте; не повторяй его. "
            "Тип словаря — первая запись `pub record` в нём (ниже он назван ТИП). Твой `src/Lib.antt` начинается строками "
            "`pub mod Vocab` и `from text.Vocab use ТИП`, затем `pub record Статья (с : ТИП) : Type 0`. "
            "Записи `Мир` и модели не нужно.\n\n"
            + (ROOT / "docs" / "КАНОН_ЗАКОНЫ.md").read_text(encoding="utf-8")
            + "\n\n## Словарь (src/Vocab.antt)\n\n```antt\n" + vocab.read_text(encoding="utf-8") + "```"
        )
    if disputes is not None:
        parts.append(
            "# Спорные места этой статьи\n\nПо правилу 7 канона для законов переведи статью отдельной записью "
            "`Статья_<метка>` для каждого прочтения ниже (вместо одной записи `Статья`).\n\n"
            + disputes.read_text(encoding="utf-8")
        )
    return "\n\n".join(parts)


def last_text(message) -> str:
    texts = [b.text for b in message.content if b.type == "text"]
    if not texts:
        raise RuntimeError(f"Ответ без текста, stop_reason={message.stop_reason}")
    return texts[-1]


def ask(client, system: str, messages: list, schema: dict | None, budget: Budget):
    kwargs = dict(
        model=MODEL,
        max_tokens=64000,
        system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
        messages=messages,
        thinking={"type": "adaptive"},
        output_config={"effort": "high"},
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
    )
    if schema is not None:
        kwargs["output_config"]["format"] = {"type": "json_schema", "schema": schema}
    with client.beta.messages.stream(**kwargs) as stream:
        message = stream.get_final_message()
    budget.add(message.usage)
    if message.stop_reason == "refusal":
        raise RuntimeError(f"Модель отказалась: {message.stop_details}")
    if message.stop_reason == "max_tokens":
        raise RuntimeError("Ответ обрезан по max_tokens")
    return message


def write_project(out: Path, rattle_repo: Path, result: dict, checked: str, vocab: Path | None = None) -> None:
    (out / "src").mkdir(parents=True, exist_ok=True)
    if vocab is not None:
        shutil.copyfile(vocab, out / "src" / "Vocab.antt")
    lib = os.path.relpath(rattle_repo / "antt" / "lib", out)
    (out / "antt-project.json").write_text(
        json.dumps(
            {"name": "text", "mounts": {"std": lib, "native": lib + "/native"}, "native-extensions": ["nat"]},
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    (out / "src" / "Lib.antt").write_text(f"-- Статус проверки: {checked}\n" + result["antt"], encoding="utf-8")
    rows = ["# Неоднозначности и принятые прочтения", "", "| Фрагмент | Прочтения | Выбрано | Почему |", "|---|---|---|---|"]
    for a in result["ambiguities"]:
        rows.append(f"| {a['fragment']} | {' / '.join(a['readings'])} | {a['chosen']} | {a['why']} |")
    if result["untranslatable"]:
        rows += ["", "## Не переведено", ""] + [f"- «{u['fragment']}»: {u['why']}" for u in result["untranslatable"]]
    if result["notes"]:
        rows += ["", "## Заметки переводчика", "", result["notes"]]
    (out / "НЕОДНОЗНАЧНОСТИ.md").write_text("\n".join(rows) + "\n", encoding="utf-8")


def antt_check(antt: str, out: Path) -> tuple[int, str]:
    proc = subprocess.run([antt, "check", "src"], cwd=out, capture_output=True, text=True, timeout=1800)
    return proc.returncode, (proc.stdout + proc.stderr)[-20000:]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input", type=Path, help="файл с текстом")
    ap.add_argument("-o", "--out", type=Path, required=True, help="папка для результата")
    ap.add_argument("--rattle-repo", type=Path, default=ROOT / "vendor" / "anthropic-rattle",
                    help="клон github.com/anthropics/rattle")
    ap.add_argument("--antt", default=None, help="путь к собранному antt (по умолчанию ищется в репо и PATH)")
    ap.add_argument("--rounds", type=int, default=4, help="сколько раз исправлять по ошибкам проверки")
    ap.add_argument("--vocab", type=Path, default=None, help="словарь закона (Vocab.antt): включает режим закона")
    ap.add_argument("--disputes", type=Path, default=None, help="файл спорных мест: переводить вариантами")
    ap.add_argument("--max-usd", type=float, default=3.0, help="остановиться, если потрачено больше (долларов)")
    args = ap.parse_args()

    rattle_repo = args.rattle_repo.resolve()
    if not (rattle_repo / "skills" / "antt" / "SKILL.md").exists():
        print(f"Нет клона anthropics/rattle в {rattle_repo}. Сделайте:\n"
              f"  git clone --depth 1 https://github.com/anthropics/rattle {rattle_repo}", file=sys.stderr)
        return 2
    antt = args.antt or next(
        (str(p) for p in [rattle_repo / "antt" / "target" / "release" / "antt"] if p.exists()),
        shutil.which("antt"),
    )

    text = args.input.read_text(encoding="utf-8")
    out = args.out.resolve()
    client = anthropic.Anthropic()
    budget = Budget(args.max_usd)
    system = system_prompt(rattle_repo, args.vocab, args.disputes)
    messages = [{"role": "user", "content": f"Переведи этот текст по канону.\n\n<текст>\n{text}\n</текст>"}]

    status = "НЕ ПРОВЕРЕНО (antt не найден)"
    for round_no in range(args.rounds + 1):
        message = ask(client, system, messages, SCHEMA, budget)
        result = json.loads(last_text(message))
        write_project(out, rattle_repo, result, status, args.vocab)
        if antt is None:
            break
        code, log = antt_check(antt, out)
        print(f"[раунд {round_no}] antt check: код {code}")
        if code == 0:
            status = "ПРИНЯТО antt check"
            write_project(out, rattle_repo, result, status, args.vocab)
            break
        status = f"ОТВЕРГНУТО antt check (код {code})"
        write_project(out, rattle_repo, result, status, args.vocab)
        (out / "antt-check.log").write_text(log, encoding="utf-8")
        messages += [
            {"role": "assistant", "content": message.content},
            {"role": "user", "content": f"`antt check src` вернул код {code}. Вывод:\n\n```\n{log}\n```\n\nИсправь файл."},
        ]

    back = ask(client, (HERE / "prompts" / "back.md").read_text(encoding="utf-8"),
               [{"role": "user", "content": "```antt\n" + result["antt"] + "\n```"}], None, budget)
    (out / "ОБРАТНЫЙ_ПЕРЕВОД.md").write_text("# Обратный перевод\n\n" + last_text(back) + "\n", encoding="utf-8")
    shutil.copyfile(args.input, out / "ИСХОДНИК.txt")
    print(f"Готово: {out}\nСтатус: {status}\nПотрачено: ${budget.spent:.3f}\nСравните ИСХОДНИК.txt и ОБРАТНЫЙ_ПЕРЕВОД.md.")
    return 0 if status.startswith("ПРИНЯТО") else 1


if __name__ == "__main__":
    sys.exit(main())
