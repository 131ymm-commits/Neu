"""СЛОН-01R: заглушка вместо пакетов API — сухой прогон той же цепочки без денег. Читает только поручение, как настоящая голова.

ideal  — читает без ошибок и применяет связи, которые видит в своём тексте; в конце складывает записки. Папка целиком и куски по отделам —
         верно всегда; куски по номерам — верно ровно там, где ответ не меняют разрезанные связи;
broken — то же, но каждый пятый вызов сначала не удаётся, каждый седьмой сначала останавливает защита, а голову с первым куском папки,
         где первая площадка в списке — Alder, она останавливает всегда.
Пакеты лежат на диске рядом с итогом: следующее задание может забрать пакет прежнего.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from types import SimpleNamespace as Obj

import old  # noqa: F401
import elephant_check as C
import elephant_world as W

ENDS = ("\n\nWrite a note for the chair.", "\n\nYour notes on the earlier parts:", "\n\nThis is the first part,", "\n\nDecide which site is the best.")


def reply(prompt: str) -> str:
    sites = re.search(r"choose one of six sites for a new depot: (.+)\.", prompt).group(1).split(", ")
    if "\n\nMemo " in prompt:
        text = prompt[prompt.index("\n\nMemo ") + 2:]
        text = text[:min(text.index(end) for end in ENDS if end in text)]
        totals = C.totals_from_text(text, sites, partial=True)
    else:
        totals = dict.fromkeys(sites, 0)
        for note in re.findall(r"\{[^{}]*\}", prompt.split("Decide which site is the best.")[0]):
            for site, value in json.loads(note).items():
                totals[site] += value
    if "between <note> and </note>" in prompt:
        return f"<note>{json.dumps(totals)}</note>"
    return "Work done.\n" + json.dumps({"totals": totals, "site": W.best(totals), "p_best": 0.9})


class Batches:
    def __init__(self, kind: str, out: Path) -> None:
        assert kind in ("ideal", "broken"), kind
        self.kind, self.place, self.polls, self.seen = kind, out.parent / "stub_batches", {}, {}
        self.place.mkdir(exist_ok=True)

    def create(self, requests: list[dict], betas: list[str]):
        marks = [one["custom_id"] for one in requests]
        assert betas == ["output-300k-2026-03-24"] and len(set(marks)) == len(marks) and all(re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", mark) for mark in marks)
        for one in requests:
            assert set(one["params"]) == {"model", "max_tokens", "system", "messages", "thinking", "output_config"}
        name = f"msgbatch_{len(list(self.place.iterdir()))}"
        (self.place / name).write_text(json.dumps(requests))
        return Obj(id=name, processing_status="in_progress")

    def retrieve(self, name: str, betas: list[str]):
        self.polls[name] = self.polls.get(name, 0) + 1
        return Obj(id=name, processing_status="ended" if self.polls[name] > 2 else "in_progress")

    def results(self, name: str, betas: list[str]):
        for one in reversed(json.loads((self.place / name).read_text())):       # порядок ответов в пакете не обещан
            prompt = one["params"]["messages"][0]["content"]
            mark = int(hashlib.sha256(prompt.encode()).hexdigest(), 16)
            times = self.seen[mark] = self.seen.get(mark, 0) + 1
            broken = self.kind == "broken"
            if broken and mark % 5 == 0 and times == 1:
                yield Obj(custom_id=one["custom_id"], result=Obj(type="errored", error="заглушка: сбой"))
                continue
            refused = broken and (mark % 7 == 0 and times == 1 or "depot: Alder" in prompt and ("this is part 1." in prompt or "you are analyst 1." in prompt))
            usage = Obj(input_tokens=len(prompt) * 10 // 24, cache_creation_input_tokens=0, cache_read_input_tokens=0, output_tokens=20_000, output_tokens_details=Obj(thinking_tokens=18_000))
            message = Obj(content=[Obj(type="thinking", thinking=""), Obj(type="text", text="" if refused else reply(prompt))], stop_reason="refusal" if refused else "end_turn",
                          model=one["params"]["model"], id=f"msg_{mark % 10**9}_{times}", usage=usage)
            yield Obj(custom_id=one["custom_id"], result=Obj(type="succeeded", message=message))
