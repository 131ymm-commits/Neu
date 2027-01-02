"""СЛОН-01R: бесплатная сверка входа. В архиве головы шли через Claude Code, и вход был ровно на 432 токена длиннее, чем в пробе.
Считает, сколько токенов добавляет каждая часть того, что дописывал Claude Code. Денег не тратит: только count_tokens, ответов модель не пишет.

  turn_tokens.py ПАПКА_ПРОБЫ
  turn_tokens.py --папки ПУТЬ …      сколько добавят строка и справка, если папка вызова названа иначе
"""
import json
import os
import sys
from pathlib import Path

import old  # noqa: F401
import anthropic
import elephant_prompts as P
import elephant_world as W
import turn_run as R

HERE = Path(__file__).parent
AGENT = "You are a Claude agent, built on Anthropic's Claude Agent SDK."
NOTE = (HERE / "claude_code_note.txt").read_text(encoding="utf-8")
EFFORT = "mid-conversation-output-config-2026-07-01"
api = anthropic.Anthropic(api_key=os.environ.pop("ANTHROPIC_API_KEY"), timeout=120.0, max_retries=4).beta.messages


def count(prompt: str, agent: bool = False, note: str = "", effort: str = "") -> int | str:
    lines = [{"type": "text", "text": text} for text in ([AGENT] if agent else []) + [P.SYSTEM]]
    last = {"role": "system", "content": note} | ({"output_config": {"effort": effort}} if effort else {})
    try:
        return api.count_tokens(model=R.MODEL, system=lines if agent else P.SYSTEM, messages=[{"role": "user", "content": prompt}] + ([last] if note else []),
                                thinking={"type": "adaptive"}, output_config={"effort": "medium"}, betas=[EFFORT] if effort else []).input_tokens
    except anthropic.APIStatusError as error:
        return f"{error.status_code} {str(error.message)[:200]}"


def more(one, two):
    return one - two if isinstance(one, int) and isinstance(two, int) else one


KINDS = {"строка «You are a Claude agent»": {"agent": True}, "справка": {"note": NOTE}, "строка и справка": {"agent": True, "note": NOTE},
         "строка, справка и усилие в ней": {"agent": True, "note": NOTE, "effort": "medium"}}
if sys.argv[1] == "--папки":                                # имя папки вызова: нейтральное, но той же длины в токенах, что в архиве
    short, own = "Reply with the word ok.", next(line for line in NOTE.split("\n") if "working directory" in line)
    plain = count(short)
    for path in sys.argv[2:]:
        print(more(count(short, agent=True, note=NOTE.replace(own, " - Primary working directory: " + path)), plain), path)
    sys.exit()
paid = {row["key"]: row for row in R.read(Path(sys.argv[1])) if row["status"] == "ответ"}
print("| поручение | знаков | вход в пробе | count_tokens без добавок |", *(f" +{kind} |" for kind in KINDS), sep="")
for seed in (1011, 1012):
    task = R.task(seed)
    prompts = {"link:medium|h1": P.head(task, "link", 1), "link:medium|h3": P.head(task, "link", 3), "one:high|1": P.one(task)}
    for name, prompt in prompts.items():
        row = paid[f"{seed}|44|{name}"]
        assert row["prompt_sha256"] == P.sha(prompt), name
        plain = count(prompt)
        print(f"| {seed} {name} | {len(prompt)} | {row['inp']} | {plain} |", *(f" {more(count(prompt, **kind), plain)} |" for kind in KINDS.values()), sep="")
short = "Reply with the word ok."
plain = count(short)
print("\nкороткое поручение:", plain, {kind: more(count(short, **more_), plain) for kind, more_ in KINDS.items()})
print("\nсправка по строкам, нарастающим итогом:")
lines = NOTE.split("\n")
for n in range(1, len(lines) + 1):
    if lines[n - 1].strip():
        print(f"{more(count(short, note=chr(10).join(lines[:n])), plain):>5}  {lines[n - 1][:110]}")
