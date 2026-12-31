"""Цикл агента для работы, которая не влезает в один счёт. Вызов модели и кошелёк — из стенда ONION-01 (agent.py); отличия от его цикла — уроки второй пробы.

Память не пропадает: счёт полон — модель пишет сводку и продолжает с заданием и сводкой. Так делают авторы MirrorCode (CompactionSummary).
Бросить работу раньше времени нельзя: решает Progress. Это их же правило сдачи (gated_submit = 0,3).
Длина ответа задаётся: на 16 тысячах слов обрывались размышления, за них уплачено, а в папке ничего не прибавилось.
"""
from __future__ import annotations

import json
import math
import time

import desk  # noqa: F401  (кладёт на путь стенд ONION-01)
import agent
import texts
from judge import visible
from purse import PRICE, Broke, worst

IDLE = 3                # столько раз подряд модель отвечает без единого действия — и мы ей верим
SUMMARY = 12_000        # слов на сводку вместе с размышлениями
SPARE = 2_000           # на столько слов запрос на сводку обязан не дотягивать до порога, за которым он впятеро дороже
STUCK = 0.3             # такая доля денег прошла с лучшего счёта, а лучше не стало
OVER = 0.9              # такая доля денег потрачена — работа кончается сама


class Progress:
    """Лучший счёт на открытых случаях и право закончить: сошлись все, или давно не становится лучше, или деньги и так вышли."""

    def __init__(self, money: float, keep) -> None:
        self.money, self.keep = money, keep             # keep() запоминает состояние программы
        self.spent = self.paid = self.asked = 0.0       # потрачено сейчас; к лучшему счёту; к последней проверке
        self.best: float | None = None

    def scored(self, share: float) -> None:
        self.asked = self.spent
        if self.best is None or share > self.best:
            self.best, self.paid = share, self.spent
            self.keep()

    def enough(self) -> bool:
        return self.best == 1 or self.asked - self.paid >= STUCK * self.money or self.spent >= OVER * self.money

    def told(self) -> str:
        seen = "you have not called run_checks yet" if self.best is None else f"your best result so far is {100 * self.best:.0f} % of the example cases"
        return texts.GO_ON.format(seen=seen, left=100 - round(100 * self.spent / self.money))


def shorter(content: list[dict]) -> list[dict]:
    return [part | {"content": part["content"][:1000] + " [cut]"} if len(part.get("content", "")) > 1000 else part for part in content]


def run(client, purse, model: str, who: str, task: str, tools: dict, *, system: str, max_calls: int, max_cost: float, max_context: int, reply: int, effort: str = "medium", progress: Progress | None = None, sleep=time.sleep) -> dict:
    """tools: имя -> функция(вход) -> (текст, ошибка ли). Ответ — запись прогона, поля как у agent.run. progress нет — модель вправе закончить, когда решит."""
    system = system.format(calls=max_calls, reply=reply, context=max_context)
    frame, edge = len((system + json.dumps(agent.TOOLS)).encode()) + 2500, PRICE[model]["порог"] or math.inf
    row = {"кто": who, "модель": model, "вызовы": [], "инструменты": {}, "цена": 0.0, "конец": None, "секунд": None, "счетов": 0, "сводок": 0, "уговоров": 0}
    began, used, idle, warned, past = time.monotonic(), 0, 0, set(), [{"role": "system", "content": system}]

    def start(text: str) -> tuple[list[dict], int, int]:
        """Новый счёт. Второе — вход с запасом, байт на слово, для кошелька; третье — ожидаемый, два байта на слово, для пределов прогона."""
        row["счетов"] += 1
        size = frame + len(text.encode())
        return [{"role": "user", "content": text}], size, size // 2

    def broke() -> bool:
        """Не хватит даже на то, чтобы модель перечитала счёт."""
        return row["цена"] + worst(model, guess, 0) > max_cost

    def ask(most: int):
        answer, usage, price = agent.call(client, purse, model, who, {"system": system, "messages": messages, "tools": agent.TOOLS, "max_tokens": most, "thinking": {"type": "adaptive"}, "output_config": {"effort": effort}, "cache_control": {"type": "ephemeral"}}, upper, sleep)
        row["цена"] += price
        row["вызовы"].append({**usage, "цена": price, "стоп": answer.stop_reason, "с": round(time.monotonic() - began, 1), "счёт": row["счетов"], "модель ответа": getattr(answer, "model", None), "id ответа": getattr(answer, "id", None)})
        if progress:
            progress.spent = row["цена"]
        if answer.content:
            messages.append({"role": "assistant", "content": answer.content})
        return answer, sum(usage.values())

    def act(part, cut: bool) -> dict:
        """Один вызов инструмента."""
        nonlocal used
        if cut:
            said, bad = "This call was cut off at the output limit and was not run. Send smaller pieces.", True
        elif used >= max_calls:
            said, bad = "The limit of tool calls is reached.", True
        else:
            used += 1
            row["инструменты"][part.name] = row["инструменты"].get(part.name, 0) + 1
            tool = tools.get(part.name)
            try:
                said, bad = tool(part.input if isinstance(part.input, dict) else {}) if tool else (f"unknown tool {part.name}", True)
            except (KeyError, TypeError, ValueError) as error:
                said, bad = f"bad input: {type(error).__name__} {error}", True
        return {"type": "tool_result", "tool_use_id": part.id, "content": visible(said) or "(no output)"} | ({"is_error": True} if bad else {})

    messages, upper, guess = start(task)
    try:
        while True:
            if broke():
                row["конец"] = "предел цены прогона"
                break
            answer, context = ask(reply)
            cut = answer.stop_reason == "max_tokens"
            if answer.stop_reason == "refusal":
                row["конец"], row["отказ"] = "отказ модели", str(getattr(answer, "stop_details", None))
                break
            if answer.stop_reason in ("end_turn", "stop_sequence"):
                idle += 1
                if progress is None or progress.enough() or idle == IDLE:
                    row["конец"] = "модель закончила"
                    break
                row["уговоров"] += 1
                content = [{"type": "text", "text": progress.told()}]
            elif answer.stop_reason == "tool_use" or cut and answer.content:
                content = [act(part, cut and part is answer.content[-1]) for part in answer.content if part.type == "tool_use"]      # обрезан может быть только последний
                idle = 0 if content else idle
                content = content or [{"type": "text", "text": "Your last message was cut off at the output limit. Go on."}]
            else:
                row["конец"] = f"остановка {answer.stop_reason}"
                break
            if used >= max_calls:
                row["конец"] = "предел вызовов инструментов"
                break
            size = len(json.dumps(content, ensure_ascii=False).encode()) + 500
            upper, guess = context + size, context + size // 2
            if guess > max_context:                     # счёт полон: сводка — и дальше с ней
                if guess > edge - SPARE:
                    content = shorter(content)
                    size = len(json.dumps(content, ensure_ascii=False).encode()) + 500
                    upper, guess = context + size, context + size // 2
                messages.append({"role": "user", "content": content + [{"type": "text", "text": texts.SUMMARY}]})
                upper += len(texts.SUMMARY)
                if broke():
                    row["конец"] = "предел цены прогона"
                    break
                answer, _ = ask(SUMMARY)
                summary = "\n".join(part.text for part in answer.content if part.type == "text").strip()
                row["сводок"] += bool(summary)
                past += agent.clean(messages) + [{"role": "счёт полон", "content": f"сводка: {len(summary)} знаков"}]
                messages, upper, guess = start(task + texts.AGAIN.format(left=max_calls - used, summary=summary or texts.NONE))
                warned -= {("context", 70), ("context", 90)}
                continue
            content[-1]["content" if "content" in content[-1] else "text"] += agent.near(warned, {
                "calls": (used / max_calls, f"{max_calls - used} of your {max_calls} tool calls are left"),
                "context": (guess / max_context, f"your context is {100 * guess // max_context} % full; when it is full, you write a summary and go on with it"),
                "cost": (row["цена"] / max_cost, f"{int(100 * row['цена'] / max_cost)} % of the money for this work is spent")})
            messages.append({"role": "user", "content": content})
    except Broke as error:
        row["конец"], row["ошибка"] = "кошелёк", str(error)
    except agent.Fatal as error:
        row["конец"], row["ошибка"] = "сбой API", str(error)
    row["секунд"], row["использовано вызовов инструментов"], row["переписка"] = round(time.monotonic() - began, 1), used, past + agent.clean(messages)
    return row
