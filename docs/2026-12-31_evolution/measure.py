"""Мы сами в числах: как растёт свод правил, сколько текста и кода мы убираем и на каких моделях стоят наши выводы. Всё считается по истории git.

Запуск из корня репозитория: python3 -B docs/2026-12-31_evolution/measure.py КУДА.json

Правило — пункт списка в CLAUDE.md: строка, которая начинается с «- » или с номера. Пункт исчез, если сейчас в своде нет пункта, где осталась хотя бы половина его слов: правка слов исчезновением не считается.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from collections import Counter, defaultdict


def git(*args: str) -> str:
    return subprocess.run(["git", *args], capture_output=True, text=True, check=True).stdout


def points(text: str) -> list[str]:
    return [line.strip() for line in text.splitlines() if re.match(r"\s*(- |\d+\. )", line)]


def words(point: str) -> set[str]:
    return set(re.findall(r"\w{4,}", point.lower()))


def alive(point: str, now: list[set[str]]) -> bool:
    mine = words(point)
    return bool(mine) and max((len(mine & other) / len(mine) for other in now), default=0) >= 0.5


def rules() -> dict:
    days, born = {}, {}
    for commit in git("log", "--first-parent", "--reverse", "--format=%h", "--", "CLAUDE.md").split():
        day, text = git("show", "-s", "--format=%as", commit).strip(), git("show", f"{commit}:CLAUDE.md")
        days[day] = {"байт": len(text.encode()), "знаков": len(text), "правил": len(points(text))}
        for point in points(text):
            born.setdefault(point, day)
    text = open("CLAUDE.md").read()
    today = points(text)
    now = [words(point) for point in today]
    gone = [f"{day}: {point[:200]}" for point, day in born.items() if not alive(point, now)]
    quotes = [point for point in today if re.match(r"(- )?\*?.{0,90}?\*\*Слова автора", point)]
    return {
        "по дням": days,
        "разных текстов пункта за всё время": len(born),
        "стоят сейчас слово в слово": sum(point in today for point in born),
        "прежние редакции живых пунктов": len(born) - len(gone) - sum(point in today for point in born),
        "исчезли": len(gone),
        "какие исчезли": gone,
        "сейчас пунктов": len(today),
        "строк в файле": len(text.splitlines()),
        "знаков в самой длинной строке": max(map(len, text.splitlines())),
        "пунктов, которые начинаются словами автора с датой": len(quotes),
        "их доля в знаках файла": round(sum(map(len, quotes)) / len(text), 3),
        "пунктов, где назван скрипт или устройство заданий": sum(bool(re.search(r"\.(py|js|sh|yml|json)\b", point)) for point in today),
    }


def cleaning() -> dict:
    kinds = {
        "журналы": lambda path: path.startswith("journal/"),
        "документы": lambda path: path.startswith("docs/") and path.endswith(".md"),
        "планы и отчёты опытов": lambda path: path.startswith("experiments/") and path.endswith(".md"),
        "код": lambda path: re.search(r"\.(py|rs|sh|js|lean|yml)$", path) and not path.startswith("gha_out/"),
    }
    total = defaultdict(lambda: [0, 0])
    for line in git("log", "--no-merges", "--numstat", "--format=").splitlines():
        found = re.match(r"(\d+)\t(\d+)\t(.*)", line)
        kind = found and next((name for name, fits in kinds.items() if fits(found[3])), None)
        if kind:
            total[kind][0] += int(found[1])
            total[kind][1] += int(found[2])
    return {kind: {"строк добавлено": plus, "убрано": minus, "убрано на сто добавленных": round(100 * minus / plus, 1)} for kind, (plus, minus) in sorted(total.items())}


def claims() -> dict:
    now: dict[str, dict] = {}
    for line in open("claims.jsonl"):
        row = json.loads(line)
        now.setdefault(row["id"], {}).update({key: value for key, value in row.items() if value and not (key == "ts" and row["op"] == "set")})
    models = Counter()
    bound = []
    for name, row in now.items():
        found = {match.lower() for match in re.findall(r"(?i)\b(?:opus|haiku|sonnet) \d(?:\.\d)?", row.get("text", ""))}
        models.update(found)
        if found:
            bound.append(name)
    return {
        "утверждений": len(now),
        "в тексте названа модель Claude": len(bound),
        "из них подтверждено": sum(now[name].get("status") == "подтверждено" for name in bound),
        "какая модель в скольких": dict(models.most_common()),
        "названо поколение 5.6": sum("5.6" in row.get("text", "") for row in now.values()),
        "система Neu против одной головы (C-014)": {"статус": now["C-014"]["status"], "записано": now["C-014"]["ts"][:10]},
    }


def errors() -> dict:
    text = open("journal/ERRORS.md").read()
    parts = re.split(r"(?m)^(?=#{2,4} .*?№\s*\d+)", text)
    records = [part for part in parts if re.match(r"#{2,4} .*?№\s*\d+", part)]
    named = [set(re.findall(r"\b(?=[0-9a-f]*\d)(?=[0-9a-f]*[a-f])[0-9a-f]{7,40}\b", part)) for part in records]
    asked = "\n".join(sorted(set().union(*named)))
    answer = subprocess.run(["git", "cat-file", "--batch-check"], input=asked, capture_output=True, text=True, check=True).stdout
    real = {line.split()[0][:7] for line in answer.splitlines() if " commit " in line}
    return {"записей об ошибках": len(records), "из них со ссылкой на настоящий коммит": sum(any(name[:7] in real for name in names) for names in named)}


def main() -> None:
    result = {"коммит": git("rev-parse", "--short", "HEAD").strip(), "свод правил": rules(), "уборка": cleaning(), "реестр утверждений": claims(), "журнал ошибок": errors()}
    with open(sys.argv[1], "w") as out:
        json.dump(result, out, ensure_ascii=False, indent=1)
        out.write("\n")
    print(json.dumps(result, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
