"""ONION-09: собирает REPORT.md; все числа — из ответов в gha_out и файлов опыта. python3 -B run/report.py [--check]"""
import json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
from kinds import complaints, load as patches, sort
from read import FIRST, HEAVY, load
ROOT = HERE.parents[2]; OUT = ROOT / "gha_out"; r = load(); T = r["клоны"]; get = lambda f, d: json.loads(f.read_text()) if f.exists() else d
old = json.loads((ROOT / "experiments/2026-12-26_ONION-07/summary.json").read_text()); size = {c: v["строк"] for c, v in json.loads((ROOT / "experiments/2026-12-26_ONION-05/results/analysis.json").read_text())["клоны"].items()}
plan = json.loads((HERE / "layers.json").read_text()); causes = json.loads((HERE / "causes.json").read_text()); theirs = get(HERE.parent / "results/publisher.json", {}); read_by_eye = get(HERE / "publisher_read.json", {})
m = lambda x, n=1: f"{x:.{n}f}".replace(".", ","); k = lambda x: f"{x:,}".replace(",", " "); names = lambda c: ", ".join(c)
moved, run, seen = r["переведены"], r["сравнены"], r["судья"]; lines = {c: T[c]["строк"] for c in T}; broke, ran = r["сломалось"], r["проходило"]; wait = [c for c in T if "проверки" not in T[c]]
dates = {}
for f in OUT.glob("onion07_*/matrix.json"):
    for s, i in json.loads(f.read_text()).get("ревизии", {}).items(): dates[s] = i["дата"]
born = lambda c: (lambda d: f"{d[8:10]}.{d[5:7]}")(next((v for s, v in dates.items() if plan["клоны"][c]["ревизии"][0].startswith(s) or s.startswith(plan["клоны"][c]["ревизии"][0])), "????-??-??"))
def checks(c):
    t = T[c].get("проверки")
    return "ждёт" if not t else f"{t['сломалось']} из {k(t['проходило'])}" if t["сравнены"] else "не сравнить"
def noticed(c):
    j = T[c].get("судья"); return "—" if c == "texturecraft" else "ждёт" if not j else ("да" if j["замечена"] else "нет") if j["измерен"] else "не измерено"
rows = "\n".join(f"| {c} | {born(c)} | {' → '.join(map(str, T[c]['ошибок по кругам']))} | {T[c]['строк'] - T[c]['из них в проверках']} / {T[c]['из них в проверках']} / {T[c]['строк в зависимостях']} | {T[c]['файлов']} | {checks(c)} | {noticed(c)} |" for c in FIRST + HEAVY if c in T)
kinds = sort(patches()); total = [sum(x[i] for c in kinds.values() for x in c.values()) for i in (0, 1)]; order = sorted(kinds, key=lambda n: -sum(x[0] for x in kinds[n].values())); top = sum(sum(x[0] for x in kinds[n].values()) for n in order[:3])
what = "\n".join(f"| {n} | {sum(x[0] for x in kinds[n].values())} | {sum(x[1] for x in kinds[n].values())} | {names(kinds[n]) if len(kinds[n]) < 4 else str(len(kinds[n]))} |" for n in order)
first, every = sum(T[c]["ошибок по кругам"][0] for c in T), sum(T[c]["ошибок всего"] for c in T); listed = {c: v["полный слой"][0] for c, v in old["цена на свежей"]["клоны"].items() if c in T}
wrong, lost = {}, []
for c in run:
    for test in T[c]["проверки"]["какие"]:
        hit = causes["проверки"].get(test.split(" ", 1)[1]); wrong.setdefault(hit[1], []).append((c, test)) if hit and hit[0] == c else lost.append((c, test))
why = "\n".join(f"| {causes['виды'][n]} | {len(v)} | {names(sorted({c for c, _ in v}))} |" for n, v in sorted(wrong.items(), key=lambda x: -len(x[1]))) + (f"\n| не разобрано | {len(lost)} | {names(sorted({c for c, _ in lost}))} |" if lost else "")
clean = [c for c in run if T[c]["проверки"]["сломалось"] == 0]; share = lambda a, b: m(100 * a / b, 2) if b else "—"; merged = {c: T[c]["строк слияния"] for c in T if T[c]["строк слияния"]}
six = [c for c in FIRST if c in moved]; seen6 = [seen[c] for c in FIRST if c in seen]
hopes = [("первая шестёрка встанет вся", 0.75, len(six) == 6), ("у пяти и больше из шести — не больше 50 строк", 0.7, sum(lines[c] <= 50 for c in six) >= 5), ("ошибок за все круги у первой шестёрки больше 14", 0.6, sum(T[c]["ошибок всего"] for c in FIRST) > 14),
         ("на одной ревизии встанет не меньше 15 клонов из 20", 0.75, r["стоят всего"] >= 15), ("встанут все 20", 0.25, r["стоят всего"] == 20), ("медиана цены — не больше 50 строк", 0.6, r["медиана строк"] <= 50),
         ("у половины и больше переведённых не сломается ни одной проверки", 0.5, None if wait else len(clean) * 2 >= len(run)), ("проверки заметят меньше половины неверных правок первой шестёрки", 0.65, None if len(seen6) < 5 else sum(seen6) * 2 < len(seen6)),
         ("моя правка совпадёт с правкой издателя по смыслу хотя бы в половине случаев", 0.7, read_by_eye.get("совпало в половине и больше"))]
tell = lambda b: "ждёт" if b is None else "да" if b else "нет"
if __name__ == "__main__":
    print(rows); print(what); print("мест", total, "первые три", top, "| ошибок в первых списках", first, "за все круги", every, "| ONION-07 называл", sum(listed.values())); print(why); print("чистых", clean, "ждут", wait, "сломалось", broke, "из", ran, share(broke, ran))
    print("судья", seen, "| медиана", r["медиана строк"], "сумма", sum(lines[c] for c in moved), "собственного кода", sum(size[c] for c in moved), "слияние", merged); [print(tell(b), h, p) for h, p, b in hopes]
    texts = [f.read_text() for c in T for f in sorted((OUT / f"onion09_{c.replace('-', '_')}").glob("errors*.txt"))]; print("жалоб", complaints(texts))
