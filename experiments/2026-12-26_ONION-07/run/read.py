"""ONION-07: чтение ответов по правилам PLAN.md. python3 -B run/read.py ПАПКА_gha_out [ФАЙЛ_СВОДКИ]"""
import json, statistics, sys
from pathlib import Path

def good(it):
    """Собрался — компилятор закончил без ошибок; не успел или ответа нет — None."""
    return None if it is None or it["код"] == -1 else it["код"] == 0

def verdict(share):
    return "один слой на всех возможен уже сейчас" if share >= 0.75 else "возможен для группы" if share >= 0.25 else "без правок одного слоя нет"

def read(answers, plan):
    """answers: клон → ответы частей. Клон в счёте, если собрался как опубликован и на своей ревизии через замену номеров — на каждой машине."""
    table, out, dates = {}, {}, {}
    for clone, me in plan["клоны"].items():
        parts = answers.get(clone, []); mine = parts[0]["своя ревизия"] if parts else None; row = {"numbers": {}, "layer": {}}
        base = [good(p.get("как опубликован")) for p in parts]; own = [good(p.get("ревизии", {}).get(mine, {}).get("номера")) for p in parts]; full = [good(p.get("ревизии", {}).get(mine, {}).get("полный слой")) for p in parts]
        for p in parts:
            for sha, it in p.get("ревизии", {}).items():
                n, f = good(it["номера"]), good(it.get("полный слой")); dates[sha] = it["дата"]
                row["numbers"][sha] = n; row["layer"][sha] = True if n or f else None if None in (n, f) and "полный слой" in it or n is None else False
        reason = "нет ответа" if not parts or None in base else "не собрался как опубликован" if False in base else "замена номеров на своей ревизии его ломает" if not all(own) else None
        if reason: out[clone] = reason
        else: table[clone] = {"своя": mine, **row, "полный слой на своей": all(full)}
    fresh, total = plan["свежая"][:12], len(table); revs = sorted(dates, key=dates.get, reverse=True); said = {"в счёте": sorted(table), "вне счёта": out, "ревизий": len(revs), "свежая": fresh}
    for kind in ("numbers", "layer"):
        count = {s: sorted(c for c, t in table.items() if t[kind].get(s)) for s in revs}; best = max(revs, key=lambda s: (len(count[s]), dates[s]), default=None); share = len(count[best]) / total if total else 0
        said[kind] = {"на свежей": count.get(fresh, []), "лучшая": best, "на лучшей": count.get(best, []), "доля на лучшей": round(share, 3), "ответ": verdict(share), "по ревизиям": {s: [dates[s][:10], len(count[s])] for s in revs},
                      "без ответа": sum(t[kind].get(s) is None for t in table.values() for s in revs)}
    price = {}
    for clone in table:
        it = next((p["ревизии"][fresh] for p in answers[clone] if fresh in p.get("ревизии", {})), None)
        if it and not good(it["номера"]):
            f = it.get("полный слой") or it["номера"]; price[clone] = {"номера": [it["номера"]["ошибок в клоне"], it["номера"]["ошибок в библиотеке"]], "полный слой": [f["ошибок в клоне"], f["ошибок в библиотеке"]], "файлов": f["файлов клона с ошибкой"], "собрался с полным": bool(good(f)), "пример": (f["примеры"] or f["иначе"] or [""])[0][:170]}
    left = [v["полный слой"][0] for v in price.values() if not v["собрался с полным"]]
    said["цена на свежей"] = {"медиана ошибок у несобравшихся с полным слоем": statistics.median(left) if left else None, "клоны": price}; said["таблица"] = table
    return said

def load(root, plan):
    return {c: [json.loads(f.read_text()) for f in sorted(root.glob(f"onion07_{c}_[0-9]/matrix.json"))] for c in plan["клоны"]}

if __name__ == "__main__":
    plan = json.loads((Path(__file__).parent / "layers.json").read_text()); said = read(load(Path(sys.argv[1]), plan), plan)
    if len(sys.argv) > 2: Path(sys.argv[2]).write_text(json.dumps(said, ensure_ascii=False, indent=1) + "\n")
    print("в счёте", len(said["в счёте"]), "вне", said["вне счёта"], "ревизий", said["ревизий"])
    for k in ("numbers", "layer"): v = said[k]; print(k, "свежая", len(v["на свежей"]), v["на свежей"], "| лучшая", v["лучшая"], len(v["на лучшей"]), v["доля на лучшей"], v["ответ"], "| без ответа", v["без ответа"], "\n  ", " ".join(f"{s[:7]}:{d[5:]}:{n}" for s, (d, n) in v["по ревизиям"].items()))
    print("медиана", said["цена на свежей"]["медиана ошибок у несобравшихся с полным слоем"])
    for c, v in said["цена на свежей"]["клоны"].items(): print(" ", c, v["номера"], v["полный слой"], v["файлов"], "СОБРАЛСЯ" if v["собрался с полным"] else v["пример"][:120])
    for c, t in said["таблица"].items(): print(" ", c, "номера", sum(map(bool, t["numbers"].values())), "слой", sum(map(bool, t["layer"].values())), "из", len(t["layer"]), "" if t["полный слой на своей"] else "ПОЛНЫЙ СЛОЙ НА СВОЕЙ НЕ СОБРАЛСЯ")
