"""СЛОН-01R: анализ. Правду считает заново по зерну; суд над ответом, точная проверка пар и интервал — функции ELEPHANT-01.

  turn_analyze.py ЧАСТЬ_ПЛАНА ИТОГ.json ПАПКА_ОТВЕТОВ … [--конец]      часть плана — «пилот», «повтор» или «проверка» из plan.json
  turn_analyze.py --повтор ПАПКА_ОТВЕТОВ …                              ворота второй ступени: код 0 — повтор прошёл, 10 — нет; чисел не печатает

Итоги проверки показываются один раз: когда готовы все папки или когда прогон кончен и задан --конец. До этого — только сколько папок готово:
тот, кто запускает следующее задание, не должен знать, кто выигрывает.

Четыре проверки, каждая с двух сторон:
  повтор       со справкой Claude Code: сколько папок решила группа минус сколько одна голова, на всех папках, где готовы обе;
  без справки  то же без справки;
  справка      за папку, точных итогов из шести: выигрыш группы у одной головы со справкой минус такой же выигрыш без неё;
  цепочка      за папку, решено: цепочка минус группа, среднее по двум обёрткам. Это среднее: рядом печатается, в какой обёртке разница видна
               и сама по себе (точная проверка пар, тот же уровень). Не видна со справкой — о стенде ELEPHANT-01 сказать «помогает» нельзя.
Последние три — на папках, законченных всеми шестью ветвями; это вердикты, только если прошёл повтор, и вместе они ошибаются не чаще уровня
(поправка Холма). Остальное — описание с интервалами; в нём каждая проверка повторена другой мерой.
В пробе вердиктов нет; там две прежние ветви сверяются с архивом ELEPHANT-01 на тех же папках.
"""
from __future__ import annotations

import json
import re
import statistics as st
import sys
from functools import cache
from math import exp, lgamma, pi, sqrt
from pathlib import Path

import old  # noqa: F401
import elephant_analyze as A
import elephant_prompts as P
import elephant_world as W
import turn_prompts as T
from turn_run import EFFORT, FILL, SHARE, WORLD, read

SIX = ("one", "link", "turn", "bareone", "barelink", "bareturn")
NAMES = {"one": "одна голова", "link": "группа", "turn": "цепочка", "parts": "одна голова, папка разложена", "bareone": "одна голова, без справки", "barelink": "группа, без справки", "bareturn": "цепочка, без справки"}
SHOWN = (("link", "one"), ("barelink", "bareone"), ("turn", "link"), ("bareturn", "barelink"), ("turn", "one"), ("bareturn", "bareone"), ("one", "bareone"), ("link", "barelink"), ("turn", "bareturn"), ("parts", "one"), ("parts", "link"))


def load(folders: list[Path]) -> tuple[dict[str, dict], dict]:
    """Ответы из всех папок вместе: {ключ: строка ответа}. Расход ключа — сумма всех его попыток, в какой бы папке они ни лежали."""
    rows, spent, tries = {}, {}, {"попыток": 0, "остановлено защитой": {}, "сбоев": 0, "сдались": 0, "лишних ответов": 0}
    for row in sorted((row for folder in folders for row in read(folder)), key=lambda row: row["ts"]):
        key, arm = row["key"], row["key"].split("|")[2].split(":")[0]
        sums = spent.setdefault(key, {"out": 0, "inp": 0, "cost": 0.0})
        for name in sums:
            sums[name] += row.get(name) or 0
        tries["попыток"] += row.get("reason") != "четыре остановки защитой"
        if row["status"] == "ответ":
            if key in rows:                                                     # оплачен дважды: ответом остаётся первый
                tries["лишних ответов"] += 1
                continue
            rows[key] = row
            tries["сдались"] += row.get("reason") == "четыре остановки защитой"
        elif row["status"] == "остановлен защитой":
            tries["остановлено защитой"][arm] = tries["остановлено защитой"].get(arm, 0) + 1
        else:
            tries["сбоев"] += 1
    return {key: row | spent[key] for key, row in rows.items()}, tries


def table(part: dict[str, str], rows: dict[str, dict], share: float = SHARE) -> tuple[dict, list[str]]:
    """{ветвь: {зерно: исход}} и чего не хватает. share — какую долю обычной цены платили: цены приводятся к обычной."""
    out, lost = {arm: {} for arm in part}, []
    for seed in sorted({seed for span in part.values() for seed in W.parse_seeds(span)}):
        folder = W.make(seed, fill=FILL, **WORLD)
        for arm in [arm for arm, span in part.items() if seed in W.parse_seeds(span)]:
            calls = [rows.get(f"{seed}|{FILL}|{arm}:{EFFORT[arm]}|{role}") for role in T.roles(arm)]
            if None in calls:
                lost.append(f"{arm} {seed}")
                continue
            own = len(set(re.findall(r"</note_on_part_(\d)>", calls[-1]["result"])))        # сколько записок по частям соперник и правда написал
            answer, sizes, notes = P.parse_answer(calls[-1]["result"], folder["sites"]), [call["out"] for call in calls], [P.parse_note(call["result"]) for call in calls[:-1]]
            out[arm][seed] = A.judge(folder, answer) | {
                "назвала": (answer or {}).get("site"), "цена": sum(call["cost"] for call in calls) / share, "выход": sum(sizes), "вход": sum(call["inp"] for call in calls),
                "путь": max(sizes[:-1]) + sizes[-1] if T.base(arm) == "link" else sum(sizes),       # сколько токенов пишется друг за другом: от этого зависит ожидание
                "оборвано": sum(call["stop"] == "max_tokens" for call in calls), "записки": [len(text) for text, _ in notes], "без метки": sum(how != "метка" for _, how in notes),
                "нет своих записок": W.PARTS - own if arm == "parts" else 0, "защита": any(call.get("reason") == "четыре остановки защитой" for call in calls)}
    return out, lost


def brief(rows: dict[int, dict], known: float) -> dict:
    every = list(rows.values())
    solved, sure = st.mean(one["y"] for one in every), st.mean(one["p"] for one in every)
    return {"папок": len(every), "решено": sum(one["y"] for one in every), "доля": solved, "уверенность": sure, "самообман": sure - solved, "Брайер": st.mean((one["p"] - one["y"]) ** 2 for one in every),
            "Брайер одного числа из прошлого опыта": st.mean((known - one["y"]) ** 2 for one in every), "точных итогов из 6": st.mean(one["exact"] for one in every),
            "негодных ответов": sum(one["lost"] for one in every), "не сосчитала (уверенность не выше 0,2)": sum(one["p"] <= 0.2 for one in every),
            "короче 40 тысяч токенов": sum(one["выход"] < 40_000 for one in every), "оборвано": sum(one["оборвано"] for one in every), "записок без метки": sum(one["без метки"] for one in every),
            "написала не все записки": sum(one["нет своих записок"] > 0 for one in every), "остановлена защитой": sum(one["защита"] for one in every),
            **{name: st.mean(one[name] for one in every) for name in ("цена", "выход", "путь", "вход")}, "самая длинная записка": max((size for one in every for size in one["записки"]), default=0)}


def pair(first: dict, second: dict) -> dict:
    """Решено: первая ветвь минус вторая на общих папках; точная проверка пар."""
    seeds = first.keys() & second.keys()
    better, worse = (sum(a[seed]["y"] > b[seed]["y"] for seed in seeds) for a, b in ((first, second), (second, first)))
    return {"папок": len(seeds), "только первая": better, "только вторая": worse, "разность": (better - worse) / len(seeds), "интервал": A.paired_ci(better, worse, len(seeds)), "p": A.mcnemar(better, worse)}


@cache
def student(t: float, free: int) -> float:
    """Двусторонняя вероятность распределения Стьюдента: 1 − интеграл плотности от −t до t, правило Симпсона."""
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


# что с чем сравнивает каждая проверка: вес ветви в разности за папку
SIDES = {"повтор": {"link": 1, "one": -1}, "без справки": {"barelink": 1, "bareone": -1}, "справка": {"link": 1, "one": -1, "barelink": -1, "bareone": 1},
         "цепочка": {"turn": 0.5, "link": -0.5, "bareturn": 0.5, "barelink": -0.5}}


def gains(out: dict, check: str, what: str) -> list[float]:
    """Разность за папку: у повтора — на папках, где готовы обе его ветви, у остальных — где готовы все шесть. what — «решено» (y) или точных итогов (exact)."""
    arms = SIDES[check] if check == "повтор" else SIX
    return [sum(weight * out[arm][seed][what] for arm, weight in SIDES[check].items()) for seed in sorted(set.intersection(*(set(out.get(arm, ())) for arm in arms)))]


def checks(out: dict, alpha: float) -> dict:
    """Четыре проверки по словам плана. Нет второй ступени — есть только повтор."""
    found = {"повтор": pair(out["link"], out["one"]) | {"слова": ("да", "наоборот")}}
    full = sorted(set.intersection(*(set(out.get(arm, ())) for arm in SIX)))
    if len(full) > 2:
        some = lambda arm: {seed: out[arm][seed] for seed in full}
        found["без справки"] = pair(some("barelink"), some("bareone")) | {"слова": ("да", "наоборот")}
        found["справка"] = mean_test(gains(out, "справка", "exact")) | {"слова": ("усиливает", "ослабляет")}
        found["цепочка"] = mean_test(gains(out, "цепочка", "y")) | {"слова": ("помогает", "мешает")}
        below = 0.0                                                             # поправка Холма: меньшее p — втрое, следующее — вдвое, и каждое не меньше предыдущего
        for left, row in zip((3, 2, 1), sorted((found[name] for name in ("без справки", "справка", "цепочка")), key=lambda row: row["p"])):
            row["p по Холму"] = below = max(below, min(1.0, left * row["p"]))
        each = {where: pair(some(turn), some(link)) for where, turn, link in (("со справкой", "turn", "link"), ("без справки", "bareturn", "barelink"))}
        found["цепочка"]["видна отдельно"] = [where for where, row in each.items() if row["p"] < alpha and row["разность"] * found["цепочка"]["среднее"] > 0]
    for row in found.values():
        above, below = row.pop("слова")
        row["итог"] = "не решено" if row.get("p по Холму", row["p"]) >= alpha else above if row.get("разность", row.get("среднее")) > 0 else below
    for name, row in found.items():
        row["вердикт"] = name == "повтор" or found["повтор"]["итог"] == "да"
    return found


def agree(group: dict, other: dict) -> dict:
    """Второе чтение той же папки как судья группы: верна ли группа, когда другая голова назвала ту же площадку и когда другую.
    Годен ли такой судья, говорит Брайер. Вероятность папке даёт доля верных среди остальных папок с тем же знаком («совпали» или «разошлись»).
    Соперники судьи подогнаны так же: одно число — доля верных среди остальных папок; уверенность группы — доля верных среди остальных папок по ту же сторону от её середины.
    Сырая уверенность печатается, но победа над ней ничего не значит: её никто не подгонял."""
    seeds = sorted(group.keys() & other.keys())
    right = {seed: group[seed]["y"] for seed in seeds}
    same = {seed: group[seed]["назвала"] == other[seed]["назвала"] for seed in seeds}
    middle = st.median(group[seed]["p"] for seed in seeds)
    above = any(group[seed]["p"] > middle for seed in seeds)                       # у половины папок одна и та же высшая уверенность — тогда делим на «она» и «ниже»
    sure = {seed: group[seed]["p"] > middle if above else group[seed]["p"] == middle for seed in seeds}

    def rest(seed: int, peers: list[int]) -> float:
        return (sum(right[peer] for peer in peers if peer != seed) + 1) / (len(peers) - 1 + 2)

    def loss(guess) -> float:
        return st.mean((guess(seed) - right[seed]) ** 2 for seed in seeds)
    return {**{name: {"папок": len(rows), "группа верна": sum(rows)} for name, rows in (("совпали", [right[seed] for seed in seeds if same[seed]]), ("разошлись", [right[seed] for seed in seeds if not same[seed]]))},
            "Брайер судьи": loss(lambda seed: rest(seed, [peer for peer in seeds if same[peer] == same[seed]])), "Брайер подогнанной уверенности группы": loss(lambda seed: rest(seed, [peer for peer in seeds if sure[peer] == sure[seed]])), "Брайер сырой уверенности группы": loss(lambda seed: group[seed]["p"]),
            "Брайер одного числа": loss(lambda seed: rest(seed, seeds))}


def main() -> None:
    plan = json.loads((Path(__file__).parent / "plan.json").read_text())
    words, over = [word for word in sys.argv[1:] if not word.startswith("--")], "--конец" in sys.argv
    if "--повтор" in sys.argv:
        part = next(word.partition("=")[2] for word in [*sys.argv, "--часть=повтор"] if word.startswith("--часть="))
        out, lost = table(plan[part], load(list(map(Path, words)))[0])
        good = not lost and checks(out, plan["альфа"])["повтор"]["итог"] == "да"
        print("ворота: папки первой ступени готовы не все" if lost else "ворота: повтор прошёл" if good else "ворота: повтор не прошёл")
        sys.exit(0 if good else 10)
    what, place, folders = words[0], Path(words[1]), list(map(Path, words[2:]))
    rows, tries = load(folders)
    out, lost = table(plan[what], rows)
    full = sorted(set.intersection(*(set(part) for part in out.values())))
    count = len({seed for span in plan[what].values() for seed in W.parse_seeds(span)})
    print(f"папок закончено всеми ветвями {len(full)} из {count}" + (f"; НЕ ХВАТАЕТ {len(lost)}: {lost[:10]}" if lost else ""))
    if what != "пилот" and lost and not over:
        print("прогон не кончен: итогов не показываю. Остановок защитой по ветвям:", json.dumps(tries["остановлено защитой"], ensure_ascii=False), "сбоев:", tries["сбоев"])
        return
    out = {arm: part for arm, part in out.items() if len(part) > 2}
    if len(out) < 2:
        sys.exit("считать нечего")
    found = {"часть": what, "папок": len(full), "из": count, "не хватает": lost, "ветви": {arm: brief(part, plan["одно число"][arm]) for arm, part in out.items()}, "попытки": tries,
             "решила хотя бы одна ветвь": sum(any(part[seed]["y"] for part in out.values()) for seed in full), "проверки": checks(out, plan["альфа"]) if what != "пилот" else {},
             "описание": {f"{b} − {a}": pair(out[b], out[a]) for b, a in SHOWN if {a, b} <= out.keys()},
             "другой мерой": {name: mean_test(row) for name in SIDES if len(row := gains(out, name, "y" if name == "справка" else "exact")) > 2},
             "второе чтение как судья группы": {f"{group}, судья {arm}": agree(out[group], out[arm]) for group in ("link", "barelink") for arm in out if group in out and arm != group and T.request(arm, "")[1] == T.request(group, "")[1]},
             "по папкам": {arm: {str(seed): one for seed, one in part.items()} for arm, part in out.items()}}
    if what == "пилот":                                                         # те же папки, прежний стенд: одна голова и группа через Claude Code
        before, _ = A.load(str(old.OLD / "pilot"))
        archive = table({arm: plan[what][arm] for arm in ("one", "link")}, before, share=1.0)[0]
        found["архив на тех же папках"] = {arm: brief(part, plan["одно число"][arm]) for arm, part in archive.items()}
    place.write_text(json.dumps(found, ensure_ascii=False, indent=1))
    for arm, row in [*found["ветви"].items(), *((f"{arm}, архив", row) for arm, row in found.get("архив на тех же папках", {}).items())]:
        print(f"{NAMES.get(arm, arm):28} решено {row['решено']} из {row['папок']} | уверенность {row['уверенность']:.2f}, самообман {row['самообман']:+.2f} | Брайер {row['Брайер']:.3f}, одно число {row['Брайер одного числа из прошлого опыта']:.3f} | "
              f"точных {row['точных итогов из 6']:.1f} | {row['цена']:.3f} $ | вход {row['вход'] / 1000:.0f} тыс., выход {row['выход'] / 1000:.0f}, друг за другом {row['путь'] / 1000:.0f} | негодных {row['негодных ответов']}, "
              f"не сосчитала {row['не сосчитала (уверенность не выше 0,2)']}, коротких {row['короче 40 тысяч токенов']}, оборвано {row['оборвано']}, без метки {row['записок без метки']}, защита {row['остановлена защитой']}")
    print(f"решила хотя бы одна ветвь: {found['решила хотя бы одна ветвь']}")
    for name, row in found["проверки"].items():
        print(f"{name:11} {row.get('разность', row.get('среднее')):+.3f} [{row['интервал'][0]:+.3f}; {row['интервал'][1]:+.3f}], папок {row['папок']}, p {row['p']:.4f}" + (f", по Холму {row['p по Холму']:.4f}" if "p по Холму" in row else "") + f" → {row['итог']}{'' if row['вердикт'] else ' (описание: повтор не прошёл)'}" + (f"; сама по себе видна: {', '.join(row['видна отдельно']) or 'ни в одной обёртке'}" if "видна отдельно" in row else ""))
    for name, row in found["описание"].items():
        print(f"   {name}: {row['разность']:+.3f} [{row['интервал'][0]:+.3f}; {row['интервал'][1]:+.3f}], {row['только первая']} против {row['только вторая']}")
    for name, row in found["другой мерой"].items():
        print(f"   {name}, {'решено' if name == 'справка' else 'точных итогов из 6'}: {row['среднее']:+.3f} [{row['интервал'][0]:+.3f}; {row['интервал'][1]:+.3f}], папок {row['папок']}")
    for name, row in found["второе чтение как судья группы"].items():
        print(f"   {name}:", json.dumps(row, ensure_ascii=False))
    print("попытки:", json.dumps(tries, ensure_ascii=False))


if __name__ == "__main__":
    main()
