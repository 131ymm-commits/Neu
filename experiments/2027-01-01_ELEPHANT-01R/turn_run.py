"""СЛОН-01R: вызовы голов через API, все пакетами — вдвое дешевле обычных вызовов и для всех ветвей одинаково. Инструментов у голов нет.
Правда сюда не попадает и нигде не хранится: её считает анализ по зерну.

  turn_run.py ИТОГ --plan повтор [--then проверка] --limit USD [--done ПАПКА …] [--hours 5]

ИТОГ — новая папка задания. calls.jsonl — строка на попытку: ключ «зерно|44|ветвь:усилие|роль», полный ответ, расход, цена.
flying.json — пакеты, за которые ответов ещё нет; пакет записан туда до отправки. purse.json — траты; пока пакет в пути, за ним худшая цена.
--done — папки всех прежних заданий, порядок не важен. Их ответы не спрашиваются снова, их пакеты в пути забирает это задание, их траты
входят в --limit. Если кошельки не сходятся с ответами и пакетами в пути, задание не начинается.
Пакеты погибшего задания, от которого не осталось папки, находятся по списку пакетов ключа: наши узнаём по меткам в ответах.

--then — вторая ступень: идёт, только если по ответам первой прошёл повтор. Решает это отдельный процесс, turn_analyze.py --повтор; сюда доходит
одно слово, «прошёл» или «не прошёл».

Ответ окончателен, даже негодный. Заново спрашиваем там, где ответа нет: до четырёх остановок защитой модели, как в ELEPHANT-01, — дальше
пустой ответ, и папка идёт дальше; до четырёх сбоев — дальше задание встаёт.
"""
from __future__ import annotations

import argparse
import functools
import gzip
import json
import os
import re
import subprocess
import sys
import time
from collections import Counter, defaultdict
from collections.abc import Iterator
from datetime import datetime, timedelta, timezone
from pathlib import Path

import old  # noqa: F401
import elephant_prompts as P
import elephant_world as W
import turn_prompts as T
from purse import FIELDS, Purse, cost, worst

MODEL = "claude-haiku-5-5"
FILL, WORLD = 44, {"per_site": 20, "margin": [5, 40]}       # очень длинная папка теста ELEPHANT-01
EFFORT = {"one": "high", "link": "medium", "parts": "high", "turn": "medium", "bareone": "high", "barelink": "medium", "bareturn": "medium"}
MOST = {"one": 200_000, "bareone": 200_000, "parts": 200_000}                   # предел выхода; у остальных ветвей 128 тысяч, в ELEPHANT-01 самый длинный ответ — 132 тысячи
LONG = "output-300k-2026-03-24"                             # без этой метки потолок пакета — 128 тысяч
SHARE = 0.5                                                 # цена пакета — половина обычной
PACK = 4.0                                                  # худшая цена одного пакета, долларов: больше не повиснет, что бы ни случилось с отправкой
TRIES = 4
SINCE = datetime(2027, 1, 1, tzinfo=timezone.utc)           # старше наших пакетов на этом ключе быть не может
MARK = re.compile(r"(\d+)_(\d+)_((?:bare)?(?:one|link|parts|turn))_(high|medium)_(\w+)")


class Stop(Exception):
    pass


def now() -> datetime:
    return datetime.now(timezone.utc)


def say(*words) -> None:
    print(f"{now():%H:%M:%S}", *words, flush=True)


def tokens(text: str) -> int:
    """Вход в токенах с запасом: в ELEPHANT-01 на токен приходилось не меньше 2,35 знака в кусках и 1,99 в записках; 432 токена — строка и справка Claude Code."""
    return int(len(text) / (2.3 if len(text) > 100_000 else 1.5)) + 750


def ready(t: dict, arm: str, answers: dict[str, str]) -> list[tuple[str, functools.partial]]:
    """Вызовы ветви, для которых уже всё есть: [(роль, чем построить поручение)]. answers — {роль: текст ответа}."""
    *parts, last = T.roles(arm)
    arm = T.base(arm)
    notes = [P.parse_note(answers[role])[0] for role in parts if role in answers]
    if last in answers:
        return []
    if arm in ("one", "parts"):
        return [(last, functools.partial(P.one if arm == "one" else T.parts, t))]
    if arm == "link":
        if len(notes) < len(parts):
            return [(role, functools.partial(P.head, t, "link", j)) for j, role in enumerate(parts, 1) if role not in answers]
        return [(last, functools.partial(P.chair, t, notes))]
    if len(notes) < len(parts):                             # следующая — первая, которой нет: ответ на часть 3 мог найтись раньше ответа на часть 2
        j = next(j for j, role in enumerate(parts) if role not in answers)
        return [(parts[j], functools.partial(T.turn, t, j + 1, [P.parse_note(answers[role])[0] for role in parts[:j]]))]
    return [(last, functools.partial(T.end, t, notes))]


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
        self.answers, self.tries, self.flying, self.known = {}, defaultdict(Counter), {}, set()     # ключ → текст; ключ → {исход: сколько}; пакеты в пути; пакеты, чьи ответы есть
        self.closed = set()                                                                         # черновики, с которыми разобрались; в flying.json — {черновик: null}
        paid = was = 0.0
        for row in sorted((row for folder in done for row in read(folder)), key=lambda row: row["ts"]):
            self.count(row)
            paid += row["cost"]
        for folder in done:
            self.flying |= (left := json.loads((folder / "flying.json").read_text()))
            self.closed |= {name for name, batch in left.items() if batch is None}
            was += json.loads((folder / "purse.json").read_text())["потрачено"]
        self.flying = {name: batch for name, batch in self.flying.items() if name not in self.known | self.closed}
        owed = paid + sum(batch["худшая цена"] for batch in self.flying.values())
        if abs(owed - was) > 1e-3:
            raise Stop(f"счёт не сходится: по кошелькам {was:.4f}, по ответам и пакетам в пути {owed:.4f}. Не названа чья-то папка или пропал пакет")
        self.save()

    def count(self, row: dict) -> None:
        self.tries[row["key"]][row["status"]] += 1
        self.known.add(row["batch"])
        if row["status"] == "ответ":
            if row["key"] in self.answers:
                say("ОПЛАЧЕНО ДВАЖДЫ, ответом остаётся первый:", row["key"])
            self.answers.setdefault(row["key"], row["result"])

    def save(self) -> None:
        place = self.out / "flying.json"
        place.with_suffix(".tmp").write_text(json.dumps(self.flying | dict.fromkeys(self.closed), ensure_ascii=False, indent=0))
        os.replace(place.with_suffix(".tmp"), place)

    def write(self, rows: list[dict]) -> None:
        with open(self.out / "calls.jsonl", "a", encoding="utf-8") as file:
            file.write("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows))
        for row in rows:
            self.count(row)

    # ---------- отправка ----------

    def wanted(self, plan: dict[str, list[int]]) -> Iterator[tuple[str, str, int]]:
        """Вызовы, которые можно отправить сейчас, по порядку папок: (ключ, поручение, предел выхода). Поручения строятся по одному: вместе они заняли бы полгигабайта."""
        busy = {call["key"] for batch in self.flying.values() for call in batch["вызовы"].values()}
        for seed in sorted({seed for seeds in plan.values() for seed in seeds}):
            for arm, seeds in plan.items():
                start = f"{seed}|{FILL}|{arm}:{EFFORT[arm]}|"
                if seed in seeds and start + T.roles(arm)[-1] not in self.answers:
                    have = {role: self.answers[start + role] for role in T.roles(arm) if start + role in self.answers}
                    for role, build in ready(task(seed), arm, have):
                        if start + role not in busy:
                            yield start + role, build(), MOST.get(arm, 128_000)

    def send(self, plan: dict[str, list[int]]) -> tuple[int, bool]:
        """Отправить по порядку столько, сколько влезает в остаток денег при худшей цене. Папка целиком считается дольше, поэтому едет отдельно.
        Ответ: сколько пакетов ушло и осталось ли что-то ждать денег."""
        packs, sent, short = {True: [], False: []}, 0, False
        room = self.purse.limit - self.purse.spent
        for key, prompt, most in self.wanted(plan):
            price, pack = worst(MODEL, tokens(prompt), most) * SHARE, packs[most > 128_000]
            if price > room:
                short = True
                break
            if pack and sum(row[-1] for row in pack) + price > PACK:
                self.post(pack[:])
                pack.clear()
                sent += 1
            pack.append((key, prompt, most, price))
            room -= price
        for pack in filter(None, packs.values()):
            self.post(pack)
            sent += 1
        return sent, short

    def post(self, rows: list[tuple[str, str, int, float]]) -> None:
        calls, requests, held = {}, [], sum(price for *_, price in rows)
        for key, prompt, most, _ in rows:
            mark = key.replace("|", "_").replace(":", "_")
            words, bench = T.request(key.split("|")[2].split(":")[0], prompt)
            calls[mark] = {"key": key, "sha": P.sha(prompt), "chars": len(prompt), "bench": bench}
            requests.append({"custom_id": mark, "params": words | {
                "model": MODEL, "max_tokens": most,
                "thinking": {"type": "adaptive"}, "output_config": {"effort": key.split("|")[2].split(":")[1]}}})
        draft = f"отправляется {now().isoformat()}"
        self.flying[draft] = {"вызовы": calls, "худшая цена": held, "отправлен": now().isoformat()}
        self.purse.hold(held, "пакет")
        self.purse.settle(held, held, "пакет отправляется", "худшая цена")
        self.save()
        for _ in range(30):
            try:
                name = self.api.create(requests=requests, betas=[LONG]).id
            except Exception as error:
                code, name = getattr(error, "status_code", None), None
                say("пакет не отправлен:", code, type(error).__name__, str(error)[:300])
                if code and 400 <= code < 500 and code not in (408, 409, 429):      # отказ до приёма: повторять нечего
                    self.forget(draft)
                    raise Stop(f"пакет не принят: {code}") from error
                if code != 429:                                                     # дошёл ли пакет, неизвестно
                    name = self.look(self.flying[draft])
            if name:
                self.named(draft, name)
                say(f"отправлен пакет {name}: вызовов {len(rows)}, худшая цена {held:.3f}")
                return
            self.sleep(60)
        self.forget(draft)
        raise Stop("пакет не приняли тридцать раз подряд")

    def forget(self, draft: str) -> None:
        """Пакет не принят: платы за него нет."""
        self.purse.settle(0.0, -self.flying.pop(draft)["худшая цена"], "пакет не принят", "поправка к худшей цене")
        self.closed.add(draft)
        self.save()

    def named(self, draft: str, name: str) -> None:
        """Пакет принят под именем name."""
        self.flying[name] = self.flying.pop(draft)
        self.closed.add(draft)
        self.save()

    def strangers(self, since: datetime) -> list:
        """Пакеты ключа, которых нет ни в одной папке; новые первыми."""
        found = []
        for batch in self.api.list(limit=100, betas=[LONG]):
            if batch.created_at < since:
                break
            if batch.id not in self.known and batch.id not in self.flying:
                found.append(batch)
        return found

    def look(self, batch: dict) -> str | None:
        """Связь оборвалась при отправке. Десять минут ищем такой пакет в списке: нашёлся — он наш, нет — его не приняли. Список не читается — пакет остаётся в пути."""
        since, looked = datetime.fromisoformat(batch["отправлен"]) - timedelta(minutes=2), 0
        for _ in range(20):
            try:
                for other in self.strangers(since):
                    if sum(vars(other.request_counts).values()) == len(batch["вызовы"]):
                        return other.id
                looked += 1
            except Exception as error:
                say("список пакетов не прочитан:", type(error).__name__, str(error)[:200])
            self.sleep(30)
        if looked < 10:
            raise Stop("дошёл ли пакет, неизвестно: список пакетов не читается. Разберётся следующее задание")
        return None

    def ask(self, question):
        """Вопрос, который можно повторять без вреда: до двадцати раз через полминуты."""
        for left in range(19, -1, -1):
            try:
                return question()
            except Exception as error:
                say("не ответили:", type(error).__name__, str(error)[:200])
                if not left:
                    raise Stop(f"API не отвечает: {type(error).__name__}") from error
                self.sleep(30)

    def whole(self, name: str, count: int) -> dict:
        """Все ответы пакета. Прочитались не все — это сбой чтения: пакет цел, его читают ещё раз."""
        results = {item.custom_id: item.result for item in self.api.results(name, betas=[LONG])}
        if len(results) != count:
            raise RuntimeError(f"пакет прочитан не целиком: {len(results)} из {count}")
        return results

    def start(self, until: float) -> None:
        """Разобраться с пакетами, о которых папки знают не всё, — до первой новой траты."""
        drafts = {name: batch for name, batch in self.flying.items() if name.startswith("отправляется")}
        for batch in self.ask(lambda: self.strangers(SINCE)):
            say(f"незнакомый пакет {batch.id}: жду его ответов, чтобы узнать, чей он")
            while self.ask(lambda: self.api.retrieve(batch.id, betas=[LONG])).processing_status != "ended":
                if time.monotonic() > until:
                    raise Stop(f"время: пакет {batch.id} ещё считается, и чей он, неизвестно")
                self.sleep(30)
            results = self.ask(lambda: self.whole(batch.id, sum(vars(batch.request_counts).values())))
            if draft := next((name for name, one in drafts.items() if one["вызовы"].keys() == results.keys()), None):
                say(f"пакет {batch.id} — тот, чья отправка оборвалась")
                self.named(draft, batch.id)
                self.receive(batch.id, drafts.pop(draft), results)
            elif all(map(MARK.fullmatch, results)):
                say(f"пакет {batch.id} остался от погибшего задания: ответов {len(results)}")
                keys = {mark: "{}|{}|{}:{}|{}".format(*MARK.fullmatch(mark).groups()) for mark in results}
                self.receive(batch.id, {"вызовы": {mark: {"key": key, "sha": None, "chars": None, "bench": T.request(key.split("|")[2].split(":")[0], "")[1]} for mark, key in keys.items()}, "худшая цена": 0.0}, results)
        for draft, batch in drafts.items():
            if name := self.look(batch):
                self.named(draft, name)
            else:
                self.forget(draft)

    # ---------- получение ----------

    def collect(self) -> bool:
        """Забрать готовые пакеты. Недочитанный пакет не записывается: он цел, придём ещё раз."""
        got = False
        for name, batch in list(self.flying.items()):
            if self.api.retrieve(name, betas=[LONG]).processing_status != "ended":
                continue
            self.receive(name, batch, self.whole(name, len(batch["вызовы"])))
            got = True
        return got

    def receive(self, name: str, batch: dict, results: dict) -> None:
        rows, dead = [], []
        for mark, call in batch["вызовы"].items():
            key, result = call["key"], results[mark]
            row = taken(result.message) if result.type == "succeeded" else {"status": "нет ответа", "reason": f"{result.type} {getattr(result, 'error', '')}"[:300], "cost": 0.0}
            common = {"key": key, "effort": key.split("|")[2].split(":")[1], "model": MODEL, "batch": name, "bench": call["bench"], "ts": now().isoformat(timespec="seconds"), "prompt_sha256": call["sha"], "prompt_chars": call["chars"]}
            times = self.tries[key][row["status"]] + 1
            rows.append(common | {"attempt": self.tries[key].total() + 1} | row)
            if row["status"] == "остановлен защитой" and times >= TRIES:
                rows.append(common | {"attempt": self.tries[key].total() + 2, "status": "ответ", "result": "", "inp": 0, "out": 0, "cost": 0.0, "stop": "refusal", "reason": "четыре остановки защитой"})
            if row["status"] == "нет ответа" and times >= TRIES:
                dead.append(key)
        paid = sum(row["cost"] for row in rows)
        self.write(rows)
        self.purse.settle(0.0, paid - batch["худшая цена"], "пакет получен", "поправка к худшей цене")
        self.flying.pop(name, None)
        self.save()
        say(f"получен пакет {name}: {paid:.4f} $, всего потрачено {self.purse.spent:.4f}")
        if any(result.type == "canceled" for result in results.values()):
            raise Stop(f"пакет {name} отменён в консоли")
        if dead:
            raise Stop(f"{TRIES} сбоя подряд: {dead[:3]}")

    def go(self, plan: dict[str, list[int]], until: float) -> None:
        troubles = 0
        self.start(until)
        while True:
            try:
                got, troubles = self.collect(), 0
            except (Stop, AssertionError):
                raise
            except Exception as error:                      # забрать не вышло: пакет цел, придём ещё раз
                got, troubles = False, troubles + 1
                say("не забрал:", type(error).__name__, str(error)[:200])
                if troubles > 20:
                    raise Stop(f"пакеты не забираются: {error}") from error
            sent, short = self.send(plan)
            if not self.flying:
                if short:
                    raise Stop(f"деньги: осталось {self.purse.limit - self.purse.spent:.4f}, не хватает на худшую цену следующего вызова")
                return
            if time.monotonic() > until:
                raise Stop(f"время: в пути пакетов {len(self.flying)}, их дождётся следующее задание")
            if not got and not sent:
                self.sleep(30)


@functools.lru_cache(maxsize=100)
def task(seed: int) -> dict:
    return W.make(seed, fill=FILL, **WORLD)


def passed(part: str, folders: list[Path]) -> bool:
    """Прошёл ли повтор: отдельный процесс, от которого сюда доходит только код 0 или 10."""
    done = subprocess.run([sys.executable, "-B", str(Path(__file__).parent / "turn_analyze.py"), "--повтор", f"--часть={part}", *map(str, folders)], capture_output=True, text=True, encoding="utf-8")
    say(done.stdout.strip())
    if done.returncode not in (0, 10):
        raise Stop(f"ворота сломались: {done.stderr[-500:]}")
    return done.returncode == 0


def job(out: Path, plan: dict[str, list[int]], limit: float, done: list[Path], api, sleep=time.sleep, hours: float = 5.0, then: dict[str, list[int]] | None = None, part: str = "") -> tuple[Run | None, str]:
    """Одно задание: прогон и почему встало; пустая строка — дошло до конца. Не начато — прогона нет. then — вторая ступень, part — имя первой."""
    out.mkdir(parents=True, exist_ok=True)
    if any((out / name).exists() for name in ("calls.jsonl", "flying.json", "purse.json")):
        return None, "не начато: в папке итога уже есть прогон. Новое задание — новая папка, прежнюю назвать в --done"
    before = sum(json.loads((folder / "purse.json").read_text())["потрачено"] for folder in done)
    purse = Purse(limit - before, str(out / "purse.json"))
    try:
        run = Run(out, purse, api, done, sleep)
    except Stop as stop:
        return None, f"не начато: {stop}"
    purse.settle(0, 0.0, "начало", "запись")
    try:
        until = time.monotonic() + hours * 3600
        run.go(plan, until)
        if then and passed(part, [*done, out]):
            run.go(then, until)
        return run, ""
    except Stop as stop:
        return run, str(stop)
    finally:
        print(f"ответов {len(run.answers)}, потрачено {purse.spent:.4f}, вместе с прежними {before + purse.spent:.4f} из {limit}, в пути пакетов {len(run.flying)}", flush=True)


def main() -> None:
    ask = argparse.ArgumentParser()
    ask.add_argument("out", type=Path)
    ask.add_argument("--plan", required=True)
    ask.add_argument("--then", default="")
    ask.add_argument("--limit", type=float, required=True)
    ask.add_argument("--hours", type=float, default=5.0)
    ask.add_argument("--done", type=Path, nargs="*", default=[])
    ask.add_argument("--stub", default="")
    opts = ask.parse_args()
    parts = json.loads((Path(__file__).parent / "plan.json").read_text())
    plan, then = ({arm: W.parse_seeds(span) for arm, span in parts[name].items()} if name else None for name in (opts.plan, opts.then))
    if opts.stub:
        import turn_stub
        api, sleep = turn_stub.Batches(opts.stub, opts.out), lambda seconds: None
    else:
        import anthropic
        # повторы самой библиотеки выключены: повтор отправки мог бы заплатить за пакет дважды
        api, sleep = anthropic.Anthropic(api_key=os.environ.pop("ANTHROPIC_API_KEY"), timeout=600.0, max_retries=0).beta.messages.batches, time.sleep
    run, why = job(opts.out, plan, opts.limit, opts.done, api, sleep, opts.hours, then, opts.plan)
    if why:
        print("ОСТАНОВКА:", why)
    sys.exit(3 if why else 0)


if __name__ == "__main__":
    main()
