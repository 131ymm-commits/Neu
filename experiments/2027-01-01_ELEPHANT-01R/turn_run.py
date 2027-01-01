"""СЛОН-01R: вызовы голов через API, все пакетами — вдвое дешевле обычных вызовов и для всех ветвей одинаково. Инструментов у голов нет.
Правда сюда не попадает и нигде не хранится: её считает анализ по зерну.

  turn_run.py ИТОГ --plan пилот --limit USD [--done ПАПКА …] [--hours 5]

ИТОГ/calls.jsonl — строка на попытку: ключ «зерно|44|ветвь:усилие|роль», полный ответ, расход, цена. ИТОГ/flying.json — отправленные и ещё
не полученные пакеты. ИТОГ/purse.json — счётчик трат: пока пакет в пути, на диске за ним записана худшая цена.
--done: готовые ответы прежних заданий не спрашиваются снова, их пакеты в пути это задание дожидается, их траты входят в --limit.

Ответ окончателен, даже негодный. Заново спрашиваем только там, где ответа нет: сбой или остановка защитой модели — до четырёх попыток,
как в ELEPHANT-01; четыре остановки защитой — пустой ответ, папка идёт дальше; четыре сбоя — задание останавливается.
"""
from __future__ import annotations

import argparse
import functools
import gzip
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import old  # noqa: F401
import elephant_prompts as P
import elephant_world as W
import turn_prompts as T
from purse import FIELDS, Purse, cost, worst

MODEL = "claude-haiku-5-5"
FILL, WORLD = 44, {"per_site": 20, "margin": [5, 40]}       # очень длинная папка теста ELEPHANT-01
EFFORT = {"one": "high", "link": "medium", "turn-link": "medium", "turn-order": "medium"}
MOST = {"one": 200_000}                                     # предел выхода; у остальных ветвей 128 тысяч, в ELEPHANT-01 самый длинный ответ — 132 тысячи
LONG = "output-300k-2026-03-24"                             # без этой метки потолок пакета — 128 тысяч
SHARE = 0.5                                                 # цена пакета — половина обычной
TRIES = 4


class Stop(Exception):
    pass


def tokens(text: str) -> int:
    """Вход в токенах с запасом: в ELEPHANT-01 на токен приходилось не меньше 2,35 знака в кусках и 1,99 в записках."""
    return int(len(text) / (2.3 if len(text) > 100_000 else 1.5)) + 300


def ready(t: dict, arm: str, answers: dict[str, str]) -> list[tuple[str, str]]:
    """Вызовы ветви, для которых уже всё есть: [(роль, поручение)]. answers — {роль: текст ответа}."""
    *parts, last = T.roles(arm)
    notes = [P.parse_note(answers[role])[0] for role in parts if role in answers]
    if last in answers:
        return []
    if arm == "one":
        return [(last, P.one(t))]
    if arm == "link":
        if len(notes) < len(parts):
            return [(role, P.head(t, "link", j)) for j, role in enumerate(parts, 1) if role not in answers]
        return [(last, P.chair(t, notes))]
    if len(notes) < len(parts):
        return [(parts[len(notes)], T.turn(t, T.cut_of(arm), len(notes) + 1, notes))]
    return [(last, T.end(t, notes))]


def read(folder: Path) -> list[dict]:
    rows = []
    for name in ("calls.jsonl", "calls.jsonl.gz"):
        if (folder / name).exists():
            with (gzip.open if name.endswith("gz") else open)(folder / name, "rt", encoding="utf-8") as lines:
                rows += map(json.loads, lines)
    return rows


def taken(answer) -> dict:
    """Строка об ответе: текст, расход, цена."""
    usage = {name: int(getattr(answer.usage, name, None) or 0) for name in FIELDS}
    more = getattr(answer.usage, "output_tokens_details", None)
    row = {"result": "".join(part.text for part in answer.content if part.type == "text"), "stop": answer.stop_reason, "models": [answer.model], "id": answer.id,
           "inp": usage["input_tokens"] + usage["cache_creation_input_tokens"] + usage["cache_read_input_tokens"], "out": usage["output_tokens"],
           "thinking": getattr(more, "thinking_tokens", None), "cost": cost(MODEL, usage) * SHARE}
    return row | {"status": "остановлен защитой" if answer.stop_reason == "refusal" else "ответ"}


class Run:
    def __init__(self, out: Path, purse: Purse, api, done: list[Path], sleep=time.sleep) -> None:
        self.out, self.purse, self.api, self.sleep = out, purse, api, sleep
        self.answers, self.tries, self.flying = {}, {}, {}      # ключ → текст; ключ → число попыток; номер пакета → {метка вызова: …}
        for folder in (*done, out):
            for row in read(folder):
                self.tries[row["key"]] = max(self.tries.get(row["key"], 0), row["attempt"])
                if row["status"] == "ответ":
                    self.answers.setdefault(row["key"], row["result"])
            if (folder / "flying.json").exists():
                self.flying = json.loads((folder / "flying.json").read_text())      # последнее задание знает всё, что в пути
        self.save()

    def save(self) -> None:
        place = self.out / "flying.json"
        place.with_suffix(".tmp").write_text(json.dumps(self.flying, ensure_ascii=False, indent=0))
        os.replace(place.with_suffix(".tmp"), place)

    def write(self, key: str, call: dict, row: dict) -> None:
        row = {"key": key, "effort": key.split("|")[2].split(":")[1], "model": MODEL, "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
               "attempt": call["attempt"], "prompt_sha256": call["sha"], "prompt_chars": call["chars"], **row}
        with open(self.out / "calls.jsonl", "a", encoding="utf-8") as file:
            file.write(json.dumps(row, ensure_ascii=False) + "\n")
        self.tries[key] = call["attempt"]
        if row["status"] == "ответ":
            self.answers[key] = row["result"]

    def wanted(self, plan: dict[str, list[int]]) -> list[tuple[str, str, int]]:
        """Вызовы, которые можно отправить сейчас, по порядку папок: [(ключ, поручение, предел выхода)]."""
        busy, calls = {call["key"] for batch in self.flying.values() for call in batch.values()}, []
        for seed in sorted({seed for seeds in plan.values() for seed in seeds}):
            for arm, seeds in plan.items():
                start = f"{seed}|{FILL}|{arm}:{EFFORT[arm]}|"
                if seed in seeds and start + T.roles(arm)[-1] not in self.answers:
                    have = {role: self.answers[start + role] for role in T.roles(arm) if start + role in self.answers}
                    calls += [(start + role, prompt, MOST.get(arm, 128_000)) for role, prompt in ready(task(seed), arm, have) if start + role not in busy]
        return calls

    def send(self, calls: list[tuple[str, str, int]]) -> bool:
        """Отправить по порядку столько, сколько влезает в остаток денег при худшей цене: папка целиком — отдельным пакетом, она считается дольше."""
        room, chosen = self.purse.limit - self.purse.spent, {True: [], False: []}
        for key, prompt, most in calls:
            price = worst(MODEL, tokens(prompt), most) * SHARE
            if price > room:
                break
            room -= price
            chosen["|one:" in key].append((key, prompt, most, price))
        for rows in chosen.values():
            if rows:
                self.post(rows)
        return any(chosen.values())

    def post(self, rows: list[tuple[str, str, int, float]]) -> None:
        batch, requests = {}, []
        for key, prompt, most, price in rows:
            mark = key.replace("|", "_").replace(":", "_")
            batch[mark] = {"key": key, "attempt": self.tries.get(key, 0) + 1, "sha": P.sha(prompt), "chars": len(prompt), "худшая цена": price}
            requests.append({"custom_id": mark, "params": {
                "model": MODEL, "max_tokens": most, "system": P.SYSTEM, "messages": [{"role": "user", "content": prompt}],
                "thinking": {"type": "adaptive"}, "output_config": {"effort": key.split("|")[2].split(":")[1]}}})
        held = sum(price for *_, price in rows)
        self.purse.hold(held, "пакет")
        self.purse.settle(held, held, "пакет отправляется", "худшая цена")     # до отправки: оборвись связь, на диске останется худшее
        try:
            name = self.api.create(requests=requests, betas=[LONG]).id
        except Exception as error:
            code = getattr(error, "status_code", None)
            if code and 400 <= code < 500:                                      # отказ до приёма пакета: платы нет
                self.purse.settle(0.0, -held, "пакет не принят", "поправка к худшей цене")
                raise Stop(f"пакет не принят: {code} {str(error)[:300]}") from error
            raise Stop(f"неизвестно, принят ли пакет ({type(error).__name__} {str(error)[:200]}): до нового задания посмотреть список пакетов") from error
        self.flying[name] = batch
        self.save()
        print(f"{datetime.now(timezone.utc):%H:%M:%S} отправлен пакет {name}: вызовов {len(rows)}, худшая цена {held:.3f}", flush=True)

    def collect(self) -> bool:
        """Забрать готовые пакеты; строки пишутся, когда пакет прочитан целиком."""
        got = False
        for name, batch in list(self.flying.items()):
            if self.api.retrieve(name, betas=[LONG]).processing_status != "ended":
                continue
            results = {item.custom_id: item.result for item in self.api.results(name, betas=[LONG])}
            paid, failed = 0.0, []
            for mark, call in batch.items():
                result = results.get(mark)
                if getattr(result, "type", "") == "succeeded":
                    row = taken(result.message)
                else:
                    row = {"status": "нет ответа", "reason": f"{getattr(result, 'type', 'нет в пакете')} {getattr(result, 'error', '')}"[:300], "cost": 0.0}
                paid += row["cost"]
                self.write(call["key"], call, row | {"batch": name})
                if row["status"] != "ответ" and call["attempt"] >= TRIES:
                    failed.append((call, row["status"]))
            self.purse.settle(0.0, paid - sum(call["худшая цена"] for call in batch.values()), "пакет получен", "поправка к худшей цене")
            del self.flying[name]
            self.save()
            print(f"{datetime.now(timezone.utc):%H:%M:%S} получен пакет {name}: {paid:.4f} $, всего потрачено {self.purse.spent:.4f}", flush=True)
            for call, status in failed:
                if status == "остановлен защитой":
                    self.write(call["key"], call | {"attempt": TRIES + 1}, {"status": "ответ", "result": "", "inp": 0, "out": 0, "cost": 0.0, "stop": "refusal", "reason": "четыре остановки защитой"})
            if any(status == "нет ответа" for _, status in failed):
                raise Stop(f"{TRIES} попытки, последняя — сбой: {[call['key'] for call, status in failed if status == 'нет ответа'][:3]}")
            got = True
        return got

    def go(self, plan: dict[str, list[int]], hours: float) -> None:
        until, troubles = time.monotonic() + hours * 3600, 0
        while True:
            try:
                got = self.collect()
                troubles = 0
            except (Stop, KeyboardInterrupt):
                raise
            except Exception as error:                      # забрать не вышло: пакет цел, придём ещё раз
                got, troubles = False, troubles + 1
                print("не забрал:", type(error).__name__, str(error)[:200], flush=True)
                if troubles > 20:
                    raise Stop(f"пакеты не забираются: {error}") from error
            calls = self.wanted(plan)
            if not calls and not self.flying:
                return
            sent = self.send(calls)
            if not sent and not self.flying:
                raise Stop(f"деньги: осталось {self.purse.limit - self.purse.spent:.4f}, не хватает на худшую цену следующего вызова; ждут {len(calls)}")
            if time.monotonic() > until:
                raise Stop(f"время: в пути пакетов {len(self.flying)}, их дождётся следующее задание")
            if not got and not sent:
                self.sleep(30)


@functools.lru_cache(maxsize=40)
def task(seed: int) -> dict:
    return W.make(seed, fill=FILL, **WORLD)


def main() -> None:
    ask = argparse.ArgumentParser()
    ask.add_argument("out", type=Path)
    ask.add_argument("--plan", required=True)
    ask.add_argument("--limit", type=float, required=True)
    ask.add_argument("--hours", type=float, default=5.0)
    ask.add_argument("--done", type=Path, nargs="*", default=[])
    ask.add_argument("--stub", default="")
    opts = ask.parse_args()
    plan = {arm: W.parse_seeds(span) for arm, span in json.loads((Path(__file__).parent / "plan.json").read_text())[opts.plan].items()}
    opts.out.mkdir(parents=True, exist_ok=True)
    if opts.stub:
        import turn_stub
        api, sleep = turn_stub.Batches(opts.stub, opts.out), lambda seconds: None
    else:
        import anthropic
        # повторы самой библиотеки выключены: повтор отправки мог бы заплатить за пакет дважды
        api, sleep = anthropic.Anthropic(api_key=os.environ.pop("ANTHROPIC_API_KEY"), timeout=600.0, max_retries=0).beta.messages.batches, time.sleep
    before = sum(json.loads((folder / "purse.json").read_text())["потрачено"] for folder in opts.done)
    purse = Purse(opts.limit - before, str(opts.out / "purse.json"))
    purse.settle(0, 0.0, "начало", "запись")
    run, why = Run(opts.out, purse, api, opts.done, sleep), ""
    try:
        run.go(plan, opts.hours)
    except Stop as stop:
        why = str(stop)
        print("ОСТАНОВКА:", why)
    print(f"ответов {len(run.answers)}, потрачено {purse.spent:.4f} из {purse.limit}, в пути пакетов {len(run.flying)}")
    sys.exit(3 if why else 0)


if __name__ == "__main__":
    main()
