"""Ведущий: какие программы, какими ветвями, в каком порядке и с каким пределом трат.

lead.py write  ИТОГ --kit ПАПКА --limit ДОЛЛАРЫ --on проба|проверка|имена… --arms crates,kit --repeats 1,2 [--pieces ПАПКА_БАЗЫ] [--cost ДОЛЛАРЫ --calls ЧИСЛО: пределы одного прогона]
               [--done ПРЕЖНИЕ_ПАПКИ: предел — вместе с их тратами; что удалось или дважды сорвалось, больше не ставится] [--until СЕКУНДЫ_ЭПОХИ: позже этого прогон не начинается]
lead.py digest ИТОГ --kit ПАПКА --limit ДОЛЛАРЫ --errors ПАПКА_ПРОБЫ [--from СОХРАНЁННАЯ_РАБОТА: переваривание уже оплачено, начать с приёмки]
С --stub СЦЕНАРИЙ вместо модели отвечает заглушка: бесплатно.
"""
from __future__ import annotations

import argparse
import json
import os
import random
import sys
import threading
import time
import traceback
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bench  # noqa: E402
import cases  # noqa: E402
import kit  # noqa: E402
import tally  # noqa: E402
import total  # noqa: E402
from purse import Purse  # noqa: E402

LAST = 0.02  # долларов сверх предела прогона: последний ответ оплачивается целиком


def queue(progs: list[str], arms: list[str], repeats: list[int]) -> list[tuple[str, str, int]]:
    """Повтор за повтором; внутри повтора программы и ветви вперемешку: кончатся деньги — сравнение не перекосится."""
    work = []
    for repeat in repeats:
        draw = random.Random(f"ONION-17B/порядок/{repeat}")
        for prog in draw.sample(progs, len(progs)):
            work += [(prog, arm, repeat) for arm in draw.sample(arms, len(arms))]
    return work


def rest(work: list[tuple[str, str, int]], folders: list[Path]) -> list[tuple[str, str, int]]:
    """Что ещё ставить после прежних папок. Прогон, оборванный не по вине модели, повторяется один раз. Сорвался дважды — пары у программы не будет, и вторая её ветвь ни к чему."""
    ends = defaultdict(list)
    for folder in folders:
        for place in folder.glob("*-*-*"):
            record = place / "run.json"
            ends[place.name].append(record.exists() and json.loads(record.read_text())["конец"] not in tally.SPOILED)
    lost = {who.partition("-")[0] for who, good in ends.items() if len(good) > 1 and not any(good)}
    return [item for item in work if item[0] not in lost and not any(ends["-".join(map(str, item))])]


class Turn:
    """Кому начинать. Прогон начинается, только если денег хватит и ему, и всем идущим до их предела: иначе кошелёк оборвал бы под конец не один прогон, а сразу все идущие."""

    def __init__(self, purse: Purse, most: float, until: float) -> None:
        self.purse, self.most, self.until, self.flying, self.gate = purse, most, until, set(), threading.Condition()

    def fits(self) -> bool:
        with self.purse.lock:
            paid = Counter()
            for row in self.purse.rows:
                paid[row["кто"]] += row["цена"]
            return self.purse.spent + sum(max(self.most - paid[who], 0.0) for who in self.flying) + self.most <= self.purse.limit

    def come(self, who: str) -> str:
        """Ждёт, пока денег не хватит на всех: идущие могут кончить и дешевле. Пустая строка — начинай, иначе — что кончается."""
        with self.gate:
            while self.flying and not self.fits():
                self.gate.wait()
            if why := "время" if time.time() > self.until else "" if self.fits() else "счёт":
                return why
            self.flying.add(who)
            return ""

    def gone(self, who: str) -> None:
        with self.gate:
            self.flying.discard(who)
            self.gate.notify_all()


def client(asked: argparse.Namespace, stand_of) -> object:
    if asked.stub:
        import stub17b
        return stub17b.Client(asked.stub, stand_of)
    import anthropic
    return anthropic.Anthropic(api_key=os.environ.pop("ANTHROPIC_API_KEY"), max_retries=0, timeout=600.0)  # из окружения ключ убран: дочерние процессы его не видят


def main() -> None:
    ask = argparse.ArgumentParser()
    ask.add_argument("what", choices=["write", "digest"])
    ask.add_argument("out", type=Path)
    ask.add_argument("--kit", type=Path, required=True)
    ask.add_argument("--limit", type=float, required=True)
    ask.add_argument("--on", default="проба")
    ask.add_argument("--arms", default="crates")
    ask.add_argument("--repeats", default="1")
    ask.add_argument("--pieces", type=Path)
    ask.add_argument("--done", type=Path, nargs="*", default=[])
    ask.add_argument("--until", type=float, default=float("inf"))
    ask.add_argument("--errors", type=Path)
    ask.add_argument("--from", dest="start", type=Path)
    ask.add_argument("--threads", type=int, default=4)
    ask.add_argument("--cost", type=float, default=bench.Stand.max_cost, help="предел цены одного прогона, долларов")
    ask.add_argument("--calls", type=int, default=bench.Stand.max_calls, help="предел вызовов инструментов в одном прогоне")
    ask.add_argument("--stub")
    asked = ask.parse_args()
    asked.out.mkdir(parents=True, exist_ok=True)
    (asked.out / "CANARY").write_text("\n".join(cases.CANARY) + "\n")
    plan = json.loads((HERE.parent / "plan.json").read_text())
    purse = Purse(asked.limit - sum(total.paid(folder / "purse.json") for folder in asked.done if (folder / "purse.json").exists()), str(asked.out / "purse.json"))
    stand = bench.Stand(kit=asked.kit, out=asked.out, client=None, purse=purse, pieces=asked.pieces, max_cost=asked.cost, max_calls=asked.calls)
    stand.client = client(asked, lambda: stand)
    if asked.what == "digest":
        print(json.dumps(kit.digest(stand, asked.errors, asked.start), ensure_ascii=False, indent=1))
        print("потрачено", round(purse.spent, 4))
        return
    progs = plan[asked.on] if asked.on in plan else asked.on.split(",")
    work, fell = rest(queue(progs, asked.arms.split(","), [int(number) for number in asked.repeats.split(",")]), asked.done), []
    print(f"прогонов {len(work)}, предел {purse.limit:.4f}, модель {'заглушка ' + asked.stub if asked.stub else stand.model}", flush=True)

    turn = Turn(purse, stand.max_cost + LAST, asked.until)

    def one(item: tuple[str, str, int]) -> None:
        who = "-".join(map(str, item))
        if why := turn.come(who):
            print(f"пропуск, кончается {why}:", *item, flush=True)
            return
        try:
            row = bench.run(stand, *item)
            if row["конец"] in tally.SPOILED:
                fell.append(who)
                print("СОРВАЛСЯ:", *item, row["конец"], row["ошибка"], flush=True)
            print(f"{time.strftime('%H:%M:%S', time.gmtime())} {item[0]:12} {item[1]:7} {item[2]} | {row['цена']:.4f} $ | "      # промахов здесь нет: их показывает только счёт в самом конце
                  f"вызовов {row['использовано вызовов инструментов']}, счетов {row['счетов']}, уговоров {row['уговоров']} | строк {row['строк']} | кадров {row['кадров']} | {row['конец']} | пакеты {' '.join(row['пакеты'])} | куски в деле {' '.join(row['куски']) or '—'}, без дела {' '.join(row['куски без дела']) or '—'}", flush=True)
        except Exception:  # сбой стенда не должен унести остальные прогоны; tally.py его покажет
            fell.append(who)
            (asked.out / who).mkdir(exist_ok=True)
            (asked.out / who / "fell.txt").write_text(traceback.format_exc())
            print("СБОЙ СТЕНДА", *item, traceback.format_exc()[-1500:], flush=True)
        finally:
            turn.gone(who)

    with ThreadPoolExecutor(asked.threads) as pool:
        list(pool.map(one, work))
    print("потрачено", round(purse.spent, 4), "| сорвалось", len(fell), *fell)
    sys.exit(3 if fell else 0)


if __name__ == "__main__":
    main()
