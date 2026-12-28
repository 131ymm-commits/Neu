"""ONION-09: собирает REPORT.md; все числа — из ответов в gha_out и файлов опыта. python3 -B run/report.py [--check]"""
import json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
from kinds import complaints, load as patches, sort
from read import FIRST, HEAVY, load
from statistics import median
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
clean = [c for c in run if T[c]["проверки"]["сломалось"] == 0]; share = lambda a, b: m(100 * a / b, 2) if b else "—"; merged = {c: T[c]["строк слияния"] for c in T if T[c]["строк слияния"]}
six = [c for c in FIRST if c in moved]; seen6 = [seen[c] for c in FIRST if c in seen]
yes = lambda b: "ждёт" if b is None else "да" if b else "нет"
# Проверяющий, круг исправлений (†) и причины, проверенные опытом
review = json.loads((HERE / "review.json").read_text()); found, weak = review["находки"], review["проверки"]; touched = sorted({c for f in found for c in f["клоны"]}); quiet = [f for f in found if not f["моя правка на этом месте"]]
broken_rule = sorted({c for w in weak[:3] for c in w["клоны"]}); strict = [c for c in moved if c not in broken_rule]; stand = len(old["layer"]["на свежей"]) + len(strict)                # строгое чтение плана: правило 2 нарушено — клон не стоит
slug = lambda c: c.replace("-", "_"); again = {c: (get(OUT / f"onion09_fixed_{slug(c)}/movefixed.json", {}), get(OUT / f"onion09_tests_fixed_{slug(c)}/testsfixed.json", {})) for c in touched}
def after(c):
    """Клон после исправлений: собрался ли, строк в коде и проверках, сломалось, проходило."""
    a, b = again.get(c, ({}, {})); built = bool(a) and a["код"]["код"] == a["проверки"]["код"] == 0 and not a["запрещённое"]; x = b.get("сравнение") or {}
    return built if a else None, sum(a["цена"][z][y] for z in ("код", "проверки") for y in ("добавлено", "убрано")) if a else None, x.get("сломались"), x.get("проверок, проходящих на своей")
final = {c: after(c) for c in touched}; ready = all(v[0] is not None and v[2] is not None for v in final.values()); cost2 = {c: final[c][1] if c in final and final[c][1] is not None else lines[c] for c in moved}
broke2 = {c: final[c][2] if c in final else T[c]["проверки"]["сломалось"] for c in run} if ready else {}; built2 = [c for c in moved if c not in final or final[c][0]]
sure, plain, unknown = [], [], []
for c in run:
    asked = {k: v for part in ("cause", "cause2") for k, v in get(OUT / f"onion09_{part}_{slug(c)}/cause.json", {}).get("причины", {}).items() if isinstance(v, dict)}; before = asked.get("как есть", {})      # cause2 — возвраты из DEVIATIONS.md, п. 8
    for test in T[c]["проверки"]["какие"]:
        kind, undo = causes["проверки"].get(c, {}).get(test.split(" ", 1)[1], [None, None]); back = asked.get(undo, {}) if undo else {}; back = back if isinstance(back, dict) else {}
        (sure if undo and before.get(test) is False and back.get(test) is True else plain if kind else unknown).append((c, test, kind))
his = {c: get(OUT / f"onion09_theirs_{c}/theirs.json", {}).get("у издателя", {}).get("проверки", {}) for c in ("effectcraft", "filmcraft", "materialcraft")}
line = {}
for f in sorted(OUT.glob("onion09_when_*/when.json")): line.update(json.loads(f.read_text()).get("промежутки", {}))
same_place = [q for v in theirs.values() if v.get("ревизия библиотеки у снимка") != v.get("ревизия библиотеки сейчас") for q in v["места"] if q["у издателя"] != "не правил"]; apart = sum(len(v) for v in read_by_eye["расходится"].values()); twin = len(same_place) - apart
hopes = [("первая шестёрка встанет вся", 0.75, all(c in strict for c in FIRST)), ("у пяти и больше из шести — не больше 50 строк", 0.7, sum(lines[c] <= 50 for c in FIRST) >= 5), ("ошибок за все круги у первой шестёрки больше 14", 0.6, sum(T[c]["ошибок всего"] for c in FIRST) > 14),
         ("на одной ревизии встанет не меньше 15 клонов из 20", 0.75, stand >= 15), ("встанут все 20", 0.25, stand == 20), ("медиана цены — не больше 50 строк", 0.6, r["медиана строк"] <= 50),
         ("у половины и больше переведённых не сломается ни одной проверки", 0.5, None if wait else len(clean) * 2 >= len(run)), ("проверки заметят меньше половины неверных правок первой шестёрки", 0.65, None if any(c not in seen for c in FIRST if c != "texturecraft") else sum(seen[c] for c in FIRST if c in seen) * 2 < len([c for c in FIRST if c in seen])),
         ("моя правка совпадёт с правкой издателя по смыслу хотя бы в половине случаев", 0.7, twin * 2 >= len(same_place))]
group = {}
for c, test, kind in sure: undo = causes["проверки"][c][test.split(" ", 1)[1]][1]; group.setdefault(undo, []).append(c)
undone = "\n".join(f"| {causes['возвраты'][u]} | {len(v)} | {names(sorted(set(v)))} |" for u, v in sorted(group.items(), key=lambda x: -len(x[1])))
spots = "\n".join(f"| {f['номер']} | {names(f['клоны'])} | {f['что']} ({f['где видно']}) | {'да' if f['моя правка на этом месте'] else 'нет'} | {f.get('у издателя', '—')} | {f['решение']} |" for f in found)
dead = sum(1 for v in seen.values() if not v); word = lambda q: sum(1 for x in same_place if x["у издателя"] == q); few = lambda n, one, two, many: one if n % 10 == 1 and n % 100 != 11 else two if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14 else many
dearest = max(moved, key=lambda c: lines[c]); sum2 = sum(cost2.values()); more = [c for c in broke2 if broke2[c] != T[c]["проверки"]["сломалось"]] if ready else []
fixes = "ждёт прогонов" if not ready else f"""Исправленные клоны собраны и проверены заново. Компилятор принимает {len(built2)} из {len(moved)}. Строк в правках стало {sum2} вместо {sum(lines[c] for c in moved)}, медиана — {m(median(cost2.values()), 0)}. Своих проверок сломано {sum(broke2.values())} вместо {broke}""" + (": " + ", ".join(f"у {c} {broke2[c]} вместо {T[c]['проверки']['сломалось']}" for c in more) if more else ", те же") + "."
passes = {c: [t.split(" ", 1)[1] for t, ok in v.items() if ok] for c, v in his.items()}; fails = {c: [t.split(" ", 1)[1] for t, ok in v.items() if not ok] for c, v in his.items()}
if __name__ == "__main__" and "--numbers" in sys.argv:
    print("строго", stand, "собралось", r["стоят всего"], "| медиана", r["медиана строк"], "по строгим", median(lines[c] for c in strict), "после", median(cost2.values()), "сумма", sum(lines[c] for c in moved), "после", sum(cost2.values()))
    print("сломалось", broke, "из", ran, share(broke, ran), "| подтверждено", len(sure), "видно из ответа", len(plain), "не разобрано", len(unknown), "| с издателем одинаково", twin, "из", len(same_place)); [print(yes(b), h, q) for h, q, b in hopes]
    print("после исправлений", final); print("ждут", wait, [c for c, v in his.items() if not v], "деление пополам", len(line)); print({c: sum(1 for x in unknown if x[0] == c) for c in run})
