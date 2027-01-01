"""СЛОН-01R: анализ. Правду считает заново по зерну; суд над ответом, точная проверка пар и интервал — функции ELEPHANT-01.

  turn_analyze.py ЧАСТЬ_ПЛАНА ИТОГ.json ПАПКА_ОТВЕТОВ …      часть плана — «пилот» или «проверка» из plan.json

Четыре проверки, каждая с двух сторон на уровне «альфа»:
  повтор            решено: группа минус одна голова со всей папкой;
  чей выигрыш       за папку: решила ли голова по очереди минус среднее группы и одной головы. Выше нуля — больше половины выигрыша даёт
                    сам разрез, ниже — больше половины даёт группа;
  добавляет группа  решено: группа минус одна голова по очереди, куски те же;
  без связей        решено: одна голова по очереди с кусками по номерам минус одна голова со всей папкой.
Вторая и третья — вердикты, только если прошёл повтор: тогда выигрыш есть, и верной из их нулевых гипотез может быть одна, так что первые три
вместе ошибаются не чаще уровня. Четвёртая — отдельный вопрос со своим уровнем.
"""
from __future__ import annotations

import json
import statistics as st
import sys
from functools import cache
from math import sqrt
from pathlib import Path

import old  # noqa: F401
import elephant_analyze as A
import elephant_prompts as P
import elephant_world as W
import turn_prompts as T
from turn_run import EFFORT, FILL, SHARE, WORLD

NAMES = {"one": "одна голова, вся папка", "link": "группа, куски по отделам", "turn-link": "одна голова по очереди, куски по отделам", "turn-order": "одна голова по очереди, куски по номерам"}


def table(part: dict[str, str], folders: list[Path]) -> tuple[dict, dict, list[str]]:
    """{ветвь: {зерно: исход}}, сводка по попыткам и чего не хватает."""
    rows, tries = {}, {"попыток": 0, "остановлено защитой": {}, "сбоев": 0, "сдались": 0}
    for folder in folders:
        found, info = A.load(str(folder))
        twice = rows.keys() & found.keys()
        assert not twice, f"один ответ в двух папках: {sorted(twice)[:3]}"
        rows |= found
        tries["попыток"] += info["lines"]
        tries["сбоев"] += info["failed"]
        tries["сдались"] += info["gave_up"]
        for arm, count in info["blocked"].items():
            tries["остановлено защитой"][arm] = tries["остановлено защитой"].get(arm, 0) + count
    tasks = {seed: W.make(seed, fill=FILL, **WORLD) for seed in sorted({seed for span in part.values() for seed in W.parse_seeds(span)})}
    out, lost = {}, []
    for arm, span in part.items():
        out[arm] = {}
        for seed in W.parse_seeds(span):
            calls = [rows.get(f"{seed}|{FILL}|{arm}:{EFFORT[arm]}|{role}") for role in T.roles(arm)]
            if None in calls:
                lost.append(f"{arm} {seed}")
                continue
            answer, sizes, notes = P.parse_answer(calls[-1]["result"], tasks[seed]["sites"]), [call["out"] for call in calls], [P.parse_note(call["result"]) for call in calls[:-1]]
            out[arm][seed] = A.judge(tasks[seed], answer) | {
                "назвала": (answer or {}).get("site"), "цена": sum(call["cost"] for call in calls) / SHARE, "выход": sum(sizes), "вход": sum(call["inp"] for call in calls),
                "путь": max(sizes[:-1]) + sizes[-1] if arm == "link" else sum(sizes),       # сколько токенов пишется друг за другом: от этого зависит ожидание
                "оборвано": sum(call["stop"] == "max_tokens" for call in calls), "записки": [len(text) for text, _ in notes], "без метки": sum(how != "метка" for _, how in notes)}
    return out, tries, lost


def brief(rows: dict[int, dict], known: float) -> dict:
    every = list(rows.values())
    solved, sure = st.mean(one["y"] for one in every), st.mean(one["p"] for one in every)
    return {"папок": len(every), "решено": sum(one["y"] for one in every), "доля": solved, "уверенность": sure, "самообман": sure - solved, "Брайер": st.mean((one["p"] - one["y"]) ** 2 for one in every),
            "Брайер одного числа из прошлого опыта": st.mean((known - one["y"]) ** 2 for one in every), "точных итогов из 6": st.mean(one["exact"] for one in every),
            "негодных ответов": sum(one["lost"] for one in every), "не сосчитала (уверенность не выше 0,2)": sum(one["p"] <= 0.2 for one in every),
            "оборвано": sum(one["оборвано"] for one in every), "записок без метки": sum(one["без метки"] for one in every),
            **{name: st.mean(one[name] for one in every) for name in ("цена", "выход", "путь", "вход")}, "самая длинная записка": max((size for one in every for size in one["записки"]), default=0)}


def pair(first: dict, second: dict) -> dict:
    """Решено: первая ветвь минус вторая на общих папках; точная проверка пар."""
    seeds = first.keys() & second.keys()
    better, worse = (sum(a[seed]["y"] > b[seed]["y"] for seed in seeds) for a, b in ((first, second), (second, first)))
    return {"папок": len(seeds), "только первая": better, "только вторая": worse, "разность": (better - worse) / len(seeds), "интервал": A.paired_ci(better, worse, len(seeds)), "p": A.mcnemar(better, worse)}


@cache
def student(t: float, free: int) -> float:
    """Двусторонняя вероятность распределения Стьюдента: 1 − интеграл плотности от −t до t, правило Симпсона."""
    from math import exp, lgamma, pi
    top = exp(lgamma((free + 1) / 2) - lgamma(free / 2)) / sqrt(free * pi)
    steps, t = 2000, min(abs(t), 50.0)
    return max(0.0, 1 - 2 * t / steps / 3 * sum((1 if i in (0, steps) else 4 if i % 2 else 2) * top * (1 + (i * t / steps) ** 2 / free) ** (-(free + 1) / 2) for i in range(steps + 1)))


def mean_test(values: list[float]) -> dict:
    """Среднее, интервал 95 % и p по Стьюденту."""
    count, mean, wide = len(values), st.mean(values), st.stdev(values) / sqrt(len(values))
    low, high = 1.9, 13.0                                                       # такое t, что p = 0,05
    while high - low > 1e-6:
        low, high = ((low + high) / 2, high) if student((low + high) / 2, count - 1) > 0.05 else (low, (low + high) / 2)
    return {"папок": count, "среднее": mean, "интервал": (mean - high * wide, mean + high * wide), "p": student(mean / wide, count - 1) if wide else float(mean == 0)}


def verdicts(out: dict, alpha: float) -> dict:
    group, whole, turn, blind = (out[arm] for arm in ("link", "one", "turn-link", "turn-order"))
    whose = mean_test([turn[seed]["y"] - (group[seed]["y"] + whole[seed]["y"]) / 2 for seed in sorted(group.keys() & whole.keys() & turn.keys())])
    found = {"повтор": (pair(group, whole), "да", "наоборот"), "чей выигрыш": (whose, "разрез", "группа"), "добавляет группа": (pair(group, turn), "да", "наоборот"),
             "без связей": (pair(blind, whole), "лучше одной головы", "хуже одной головы")}
    done = {name: row | {"итог": (above if row.get("разность", row.get("среднее")) > 0 else below) if row["p"] < alpha else "не решено"} for name, (row, above, below) in found.items()}
    for name, row in done.items():
        row["вердикт"] = name in ("повтор", "без связей") or done["повтор"]["итог"] == "да"
    return done


def agree(first: dict, second: dict) -> dict:
    """Второе чтение той же папки как судья группы: как часто группа верна, когда голова по очереди назвала ту же площадку и когда другую."""
    sides = {"совпали": [], "разошлись": []}
    for seed in first.keys() & second.keys():
        sides["совпали" if first[seed]["назвала"] == second[seed]["назвала"] else "разошлись"].append(first[seed]["y"])
    return {name: {"папок": len(rows), "группа верна": sum(rows)} for name, rows in sides.items()}


def main() -> None:
    plan = json.loads((Path(__file__).parent / "plan.json").read_text())
    what, place, folders = sys.argv[1], Path(sys.argv[2]), list(map(Path, sys.argv[3:]))
    out, tries, lost = table(plan[what], folders)
    if lost:
        print("НЕ ХВАТАЕТ:", len(lost), lost[:10])
    both = [(a, b) for i, a in enumerate(out) for b in list(out)[i + 1:] if out[a].keys() & out[b].keys()]
    found = {"часть": what, "ветви": {arm: brief(rows, plan["одно число"][arm]) for arm, rows in out.items() if rows}, "попытки": tries, "не хватает": lost,
             "проверки": verdicts(out, plan["альфа"]) if all(len(rows) > 2 for rows in out.values()) else {}, "описание": {f"{b} − {a}": pair(out[b], out[a]) for a, b in both},
             "второе чтение как судья группы": agree(out["link"], out["turn-link"]), "по папкам": {arm: {str(seed): one for seed, one in rows.items()} for arm, rows in out.items()}}
    place.write_text(json.dumps(found, ensure_ascii=False, indent=1))
    for arm, row in found["ветви"].items():
        print(f"{NAMES[arm]:41} решено {row['решено']} из {row['папок']} | уверенность {row['уверенность']:.2f}, самообман {row['самообман']:+.2f} | Брайер {row['Брайер']:.3f}, одного числа {row['Брайер одного числа из прошлого опыта']:.3f} | "
              f"точных {row['точных итогов из 6']:.1f} | {row['цена']:.3f} $ | выход {row['выход'] / 1000:.0f} тыс., друг за другом {row['путь'] / 1000:.0f} | негодных {row['негодных ответов']}, не сосчитала {row['не сосчитала (уверенность не выше 0,2)']}, "
              f"оборвано {row['оборвано']}, без метки {row['записок без метки']}")
    for name, row in found["проверки"].items():
        print(f"{name:16} {row.get('разность', row.get('среднее')):+.3f} [{row['интервал'][0]:+.3f}; {row['интервал'][1]:+.3f}], p {row['p']:.4f} → {row['итог']}{'' if row['вердикт'] else ' (описание: повтор не прошёл)'}")
    for name, row in found["описание"].items():
        print(f"   {name}: {row['разность']:+.3f} [{row['интервал'][0]:+.3f}; {row['интервал'][1]:+.3f}], {row['только первая']} против {row['только вторая']}, p {row['p']:.4f}")
    print("второе чтение как судья группы:", json.dumps(found["второе чтение как судья группы"], ensure_ascii=False), "| попытки:", json.dumps(tries, ensure_ascii=False))


if __name__ == "__main__":
    main()
