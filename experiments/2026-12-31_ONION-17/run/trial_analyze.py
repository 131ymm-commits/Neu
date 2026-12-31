"""Основной прогон порч и разбор целиком на игрушке. Все ответы выведены на бумаге из её кода, до прогона.

В телах 27 порч, ломают программу 26: «>» вместо «>=» в clamp равносильна. Мимо своих проверок проходят две:
«+» вместо «*» в double (2 + 2 тоже 4, видит прямой сосед) и «==» вместо «>» в clamp (предел проверяет только дальний сосед).
Чисел собирается одно, предел 101, и видит его тоже только дальний сосед.
"""
import json
import sys
from pathlib import Path

from analyze import agreed, leak, percent, seen, stands_over, steady, tool, whole_list
from rust_pieces import Program
from stand import RUN

# кто выбирает: (пропустил порч в телах, велел повторить проверок на 27 порчах по семь, пропустил порчу числа)
KNOWN = {"own": (2, 90, 1), "near": (1, 134, 1), "rdeps": (0, 153, 0), "affected": (0, 71, 0), "unhinted": (0, 71, 1), "impact": (18, 8, 1),
         "assay": (0, 153, 0), "items": (2, 35, 1), "pieces": (1, 134, 1)}
wrong = 0


def same(what: str, got, want) -> None:
    global wrong
    if got != want:
        wrong += 1
        print(f"НЕ ТАК  {what}: {got}, ждали {want}")


lines = [[json.loads(line) for line in Path(path).read_text().splitlines()] for path in sys.argv[1:]]
rows, shaky = agreed([row for part in lines for row in part if "number" in row])
whole_list("порчи", [row["number"] for row in rows], list(range(lines[0][0]["mutants"])))
same("части разошлись", shaky, [])
same("дрожали", ([part[-1]["shaky"] for part in lines], steady(rows)), ([[], []], {}))
built = [{**row, "changed": []} for row in rows if row["built"]]
bodies, numbers = ([row for row in built if (row["genre"] == "Number") == kind] for kind in (False, True))
same("порч", (len(rows), len(bodies), len(numbers)), (29, 27, 1))
for who, (missed, asked, number) in KNOWN.items():
    got = tool(bodies, who, lines[0][0]["checks"])
    same(who, (got["сломано"], got["ложное «в порядке»"], got["повтор, % проверок"]), (26, missed, percent(asked, 7 * 27)))
    same(who + ", число", tool(numbers, who, lines[0][0]["checks"])["ложное «в порядке»"], number)
same("худший кусок у своего", tool(bodies, "own", lines[0][0]["checks"])["худший кусок"], ["low", 2, 18])
got = leak(bodies, stands_over(Program(RUN / "toy")))
same("утечка", {key: got.get(key) for key in ("заметна", "примеры пропустили", "все свои пропустили", "прямой сосед", "дальний сосед", "утечка, %")},
     {"заметна": 24, "примеры пропустили": 2, "все свои пропустили": 2, "прямой сосед": 1, "дальний сосед": 1, "утечка, %": 8.33})
same("никто не видит", [name.partition(": ")[2] for name in seen(bodies)["никто"]], ["replace > with >= in clamp"])
print("РАСХОЖДЕНИЙ:", wrong)
