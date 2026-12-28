"""ONION-10: окончательный список вопросов — из черновика и из того, что ответила одна раздельная программа (judge.py КЛОН own). До первой сверки с химерой.
python3 -B agree.py ПАПКА_ОТВЕТОВ КЛОН… → ask/КЛОН.json
Убираются только просьбы, на которые программа промолчала: каждая стоит двадцати секунд ожидания и ничего не проверяет. Непостоянные ответы остаются в списке: годность каждый судья проверяет заново."""
import json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
def agree(plan, silent):
    dropped = 0
    for it in plan["разговоры"]:
        seen, left = {}, []
        for tool, args in it["просьбы"]:
            k = f"{tool} {json.dumps(args, ensure_ascii=False)}"; seen[k] = seen.get(k, 0) + 1; full = f'{it["имя"]}: {k}' + (f" · {seen[k]}" if seen[k] > 1 else "")
            if full in silent: dropped += 1
            else: left.append([tool, args])
        it["просьбы"] = left
    return plan, dropped
if __name__ == "__main__":
    base, *names = sys.argv[1:]; (HERE / "ask").mkdir(exist_ok=True)
    for n in names:
        d = Path(base) / f"onion10_ask_{n}"; own = json.loads((d / "judge_own.json").read_text()); plan, dropped = agree(json.loads((d / f"{n}.json").read_text()), set(own["вопросы"]["молчит"])); plan["убрано молчащих"] = dropped
        (HERE / "ask" / f"{n}.json").write_text(json.dumps(plan, ensure_ascii=False, indent=0) + "\n"); print(n, "вопросов", own["вопросы"]["вопросов"], "годных", own["вопросы"]["годных"], "молчит", len(own["вопросы"]["молчит"]), "убрано", dropped, "закончилась", len(own["вопросы"]["закончилась"]))
