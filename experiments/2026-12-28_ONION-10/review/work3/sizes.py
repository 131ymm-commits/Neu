import json, itertools, math
from pathlib import Path
B = Path("/home/user/Neu/gha_out")
P = "photocraft vectorcraft filmcraft wordcraft gridcraft soundcraft lightcraft designcraft deckcraft effectcraft cadcraft figcraft texturecraft materialcraft loopcraft stencilcraft boxcraft craft-anything".split()
rd = lambda j, f: json.loads((B / f"onion10_{j}" / f"{f}.json").read_text())
one = {p: rd(f"one_{p}", "one")["размер"]["без неё"] for p in P}
S = sum(one.values()); print("сумма отдельных", S, S / 1e6, "самая большая", max(one.values()) / S)
sz = {}
for j in ("chimera", "chimera2", "chimera3"):
    m = rd(j, "many"); sz[j] = {k: {f: v["без неё"] for f, v in t.items()} for k, t in m["размер"].items()}
    c = sz[j]["обычная"]["chimera"]; o = sum(sz[j]["обычная"][f"{p}-cli"] for p in P)
    print(j, "химера", c, round(c / 1e6, 1), "доля к отдельным", round(c / S, 4), "| О сумма", o, round(o / 1e6, 1), "О к Р", round(o / S, 4), "химера к О", round(c / o, 4), "| закреплённая", sz[j]["закреплённая"]["chimera"], "слитая", sz[j].get("слитая", {}).get("chimera"), "| сборка", m["сборка"], "минут всего", m["минут всего"])
d = sz["chimera3"]["обычная"]["chimera"] - sz["chimera2"]["обычная"]["chimera"]
print("рост второй круг", d, "байт", d / 1e6, "МБ,", 100 * d / sz["chimera2"]["обычная"]["chimera"], "%")
o2, o3 = (sum(sz[j]["обычная"][f"{p}-cli"] for p in P) for j in ("chimera2", "chimera3")); print("О: круг 1 → круг 2", (o3 - o2) / 1e6)
print("закреплённая: рост", (sz["chimera3"]["закреплённая"]["chimera"] - sz["chimera2"]["закреплённая"]["chimera"]) / 1e6, "слитая", (sz["chimera3"]["слитая"]["chimera"] - sz["chimera2"]["слитая"]["chimera"]) / 1e6 if "слитая" in sz["chimera3"] else None)
print("клон | отдельно | О0 | О1 | О2 | О2-О1 | О2/отдельно")
for p in P:
    a = [sz[j]["обычная"][f"{p}-cli"] / 1e6 for j in ("chimera", "chimera2", "chimera3")]; print(f"{p:15} {one[p]/1e6:7.1f} {a[0]:7.1f} {a[1]:7.1f} {a[2]:7.1f} {a[2]-a[1]:7.2f}  {a[2]/(one[p]/1e6):.3f}")
m = rd("chimera3", "many"); 
for c, v in m["свои копии"].items(): print(c, "скопировано", v["скопировано пакетов"], "на пути своих", v["своих пакетов на пути"], "адресов", v["адресов переписано у программы"], "спорные", list(v["спорные"])); print("    ", [x.split(" · ")[0] for x in v["копии"]], len(v["копии"])); print("     ", {k: (x["настроен у программы"], x["был в общем списке"]) for k, x in v["спорные"].items()})
print("всего копий", sum(v["скопировано пакетов"] for v in m["свои копии"].values()), "адресов", sum(v["адресов переписано у программы"] for v in m["свои копии"].values()))
t = rd("chimera", "many")["дерево"]; f = lambda v: len(v) if isinstance(v, (list, dict)) else v or 0
print("поднято версий", sum(f(t[p]["поднято версий"]) for p in P), "у программ", sum(f(t[p]["поднято версий"]) > 0 for p in P), "подмен", sum(f(t[p]["подмен добавлено"]) for p in P), "с правками", sum(bool(t[p]["правка"]) for p in P))
print("строк ради входа", {p: v["добавлено"] + v["изменено"] for p, v in rd("chimera", "many")["химера"]["вход"].items()})
print("== память")
al = []
for j in ("chimera", "chimera_b", "chimera2", "chimera3"):
    x = rd(j, "measure"); mem = x["память"]; row = {}
    for k in ("обычная", "закреплённая"):
        a = [q["всего, КБ"] for q in mem[f"{k}, раздельно"]]; b = [q["всего, КБ"] for q in mem[f"{k}, химера"]]; row[k] = (sorted(a)[1], sorted(b)[1], round(sorted(b)[1] / sorted(a)[1], 4), [round(v / 1000) for v in a], [round(v / 1000) for v in b])
        if k == "закреплённая": al.append((a, b))
    print(j, row, "запуск:", {k: x["запуск, мс [раздельная, химера]"][k] for k in x["запуск, мс [раздельная, химера]"]} if j == "chimera2" else "")
mean = lambda v: sum(v) / len(v)
real = sum(mean(b) - mean(a) for a, b in al); per = []
for a, b in al:
    v = a + b; per.append([mean([v[i] for i in c]) - mean([v[i] for i in range(6) if i not in c]) for c in itertools.combinations(range(6), 3)])
tot = [0.0]
for g in per: tot = [x + y for x in tot for y in g]
print("p двусторонний", sum(abs(x) >= abs(real) - 1e-6 for x in tot) / len(tot), "перестановок", len(tot), "доля", sum(mean(b) for a, b in al) / sum(mean(a) for a, b in al))
tot3 = [0.0]
for g in per[:3]: tot3 = [x + y for x in tot3 for y in g]
r3 = sum(mean(b) - mean(a) for a, b in al[:3]); print("p на трёх заданиях", sum(abs(x) >= abs(r3) - 1e-6 for x in tot3) / len(tot3))
