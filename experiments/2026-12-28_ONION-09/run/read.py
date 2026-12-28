"""ONION-09: чтение ответов по правилам PLAN.md. python3 -B run/read.py — сводка на экран; report.py берёт отсюда read()."""
import json, re, statistics, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[2]
FIRST, HEAVY = ["lightcraft", "cadcraft", "gridcraft", "texturecraft", "fontcraft", "soundcraft"], ["deckcraft", "effectcraft", "wordcraft", "materialcraft", "filmcraft", "craft-anything"]

def shared(n): return "один слой на всех возможен, если программы править" if n >= 15 else "для группы"
def cost(median): return "цена не измерена" if median is None else "мелкая" if median <= 50 else "заметная" if median <= 150 else "крупная"
def changed(broke, ran): return broke / ran > 0.01 if ran else None
def judged(seen, measured): return "судья не измерен" if not measured else f"уцелело проверок" if seen / measured < 0.5 else "программа работает как прежде"
def failed(moved, hurt): return moved < 6 or hurt * 2 > moved
def stands(it): return it["код"]["код"] == 0 and it["проверки"]["код"] == 0 and not it["запрещённое"]

def rounds(folder):
    """Круги одного клона по порядку: номер → ответ компилятора."""
    return {int(m[1]): json.loads(f.read_text()) for f in folder.glob("move*.json") if (m := re.fullmatch(r"move(\d+)\.json", f.name))}

def one(turns, first, tests):
    """Клон: стоит ли, цена, круги, все ошибки; first — сколько ошибок назвал ONION-07, если круга 0 здесь не было."""
    order = sorted(turns); errors = {n: turns[n]["код"]["ошибок"] + turns[n]["ошибок только в проверках"] for n in order}
    if 0 not in errors: errors = {0: first, **errors}
    last = turns[order[-1]]; lines = {k: v["добавлено"] + v["убрано"] for k, v in (last["цена"] or {}).items()}
    pulled = [sum(v["подтянуто"]) for v in last["код"].get("свои копии кусков слоя", {}).values()]
    row = {"стоит": stands(last), "кругов": max(order), "ошибок по кругам": [errors[n] for n in sorted(errors)], "ошибок всего": sum(errors.values()), "строк": lines.get("код", 0) + lines.get("проверки", 0), "из них в проверках": lines.get("проверки", 0),
           "строк в зависимостях": lines.get("зависимости", 0), "файлов": sum(v["файлов"] for v in (last["цена"] or {}).values()), "строк слияния": sum(pulled), "ревизий библиотеки в сборке": last["код"]["ревизий craft-libs в сборке"], "запрещённое": last["запрещённое"]}
    if tests:
        c, j = tests.get("сравнение"), tests.get("судья") or {}
        row["проверки"] = {"доля": tests["своя"].get("доля"), "сравнены": bool(c), **({"проходило": c["проверок, проходящих на своей"], "сломалось": c["сломались"], "исчезло": c["исчезли"], "то так, то эдак": c["то так, то эдак"], "какие": c["какие сломались"]} if c else {"почему": tests["своя"] if "не прошли оба раза" not in tests["своя"] else tests.get("общая")})}
        if j: row["судья"] = {"измерен": "замечена" in j, "замечена": j.get("замечена"), "покраснели": len(j.get("покраснели и во второй раз", [])), "проверок": j.get("проверок")}
    return row

def read(out, first, ready):
    """out — папка gha_out; first — ошибки ONION-07 по клонам; ready — клоны, стоящие без правок. Правила пунктов 1–4 и провал — из плана."""
    table = {}
    for c in FIRST + HEAVY:
        turns = rounds(out / f"onion09_{c.replace('-', '_')}"); f = out / f"onion09_tests_{c.replace('-', '_')}/tests.json"
        tests, j = json.loads(f.read_text()) if f.exists() else None, out / f"onion09_judge_{c.replace('-', '_')}/judge.json"
        if tests and j.exists() and "замечена" not in (tests.get("судья") or {}): tests["судья"] = json.loads(j.read_text())["судья"]          # судья проверен отдельным прогоном
        if turns: table[c] = one(turns, first.get(c, 0), tests)
    moved = [c for c, r in table.items() if r["стоит"]]; run = {c: table[c]["проверки"] for c in moved if table[c].get("проверки", {}).get("сравнены")}
    hurt = [c for c, t in run.items() if changed(t["сломалось"], t["проходило"])]; seen = {c: r["судья"]["замечена"] for c, r in table.items() if r.get("судья", {}).get("измерен")}
    median = statistics.median(table[c]["строк"] for c in moved) if moved else None
    return {"клоны": table, "переведены": moved, "стоят всего": len(ready) + len(moved), "пункт 1": shared(len(ready) + len(moved)), "медиана строк": median, "пункт 2": cost(median), "сравнены": list(run), "сломалось": sum(t["сломалось"] for t in run.values()), "проходило": sum(t["проходило"] for t in run.values()),
            "пункт 3, поведение изменилось": hurt, "судья": seen, "пункт 4": judged(sum(seen.values()), len(seen)), "провал": failed(len(moved), len(hurt))}

def load():
    old = json.loads((ROOT / "experiments/2026-12-26_ONION-07/summary.json").read_text()); price = old["цена на свежей"]["клоны"]
    return read(ROOT / "gha_out", {c: v["полный слой"][0] for c, v in price.items()}, old["layer"]["на свежей"])

if __name__ == "__main__":
    r = load()
    for c, v in r["клоны"].items(): print(c, json.dumps(v, ensure_ascii=False)[:420])
    print(json.dumps({k: v for k, v in r.items() if k != "клоны"}, ensure_ascii=False, indent=1))
