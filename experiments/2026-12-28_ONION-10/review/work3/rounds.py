import json, sys
from pathlib import Path
B = Path("/home/user/Neu/gha_out")
P = "photocraft vectorcraft filmcraft wordcraft gridcraft soundcraft lightcraft designcraft deckcraft effectcraft cadcraft figcraft texturecraft materialcraft loopcraft stencilcraft boxcraft craft-anything".split()
R = {}
for r in (1, 2, 3):
    for p in P:
        for k in ("обычная", "О"):
            R[r, p, k] = json.loads((B / f"onion10_judge{r}_{p}" / f"judge_{k}.json").read_text())
for r in (1, 2, 3):
    print(f"\n=== прогон {r}")
    for k in ("обычная", "О"):
        T = dict(q=0, goodq=0, badq=0, alike=0, wrong=0, shaky=0, tot=0, run=0, twice=0, own=0, common=0, broke=0, gone=0, tshaky=0, fixed=0)
        rows = []
        for p in P:
            j = R[r, p, k]; q = j["вопросы"]; t = j.get("проверки", {}); c = t.get("сравнение", {})
            v = dict(q=q["вопросов"], goodq=q["годных"], badq=q["вопросов"] - q["годных"], alike=q["ответила так же"], wrong=q["разошлись"], shaky=q["то так, то эдак"], tot=t.get("всего", 0), run=t.get("запускают программу", 0), twice=t.get("проходят дважды", 0), own=c.get("проверок, проходящих на своей", 0), common=c.get("из них проходят на общей", 0), broke=c.get("сломались", 0), gone=c.get("исчезли", 0), tshaky=c.get("то так, то эдак", 0), fixed=c.get("починились", 0))
            assert v["goodq"] == v["alike"] + v["wrong"] + v["shaky"], (r, p, k)
            assert v["own"] == v["twice"], (r, p, k, v)
            if len(q["негодные"]) != v["badq"]: print("обрезан список негодных", r, p, k, len(q["негодные"]), v["badq"])
            for x in v: T[x] += v[x]
            rows.append((p, v))
        print(k, T, "годных вместе", T["goodq"] + T["own"], "проверок запускающих и не прошедших дважды", T["run"] - T["twice"])
        print("   расходятся:", [(p, v["wrong"], v["broke"] + v["gone"]) for p, v in rows if v["wrong"] or v["broke"] or v["gone"]], "| то так то эдак:", [(p, v["shaky"], v["tshaky"]) for p, v in rows if v["shaky"] or v["tshaky"]], "| починились", [(p, v["fixed"]) for p, v in rows if v["fixed"]], "| нет проверок:", [p for p, v in rows if not v["tot"]])
# вид «обычная» и «О» — одни и те же Р, поэтому годные должны совпасть
for r in (1, 2, 3):
    for p in P:
        a, b = R[r, p, "обычная"], R[r, p, "О"]
        if a["вопросы"]["негодные"] != b["вопросы"]["негодные"]: print("негодные различны у видов", r, p)
print("\n=== прежние расхождения: где они теперь")
for p in P:
    for k in ("обычная",):
        q1 = set(R[1, p, k]["вопросы"]["где разошлись"]); q2 = set(R[2, p, k]["вопросы"]["где разошлись"]); s1 = set(R[1, p, k]["вопросы"].get("какие то так, то эдак", [])); s2 = set(R[2, p, k]["вопросы"].get("какие то так, то эдак", []))
        bad = {r: set(R[r, p, k]["вопросы"]["негодные"]) for r in (1, 2, 3)}
        now3 = set(R[3, p, k]["вопросы"]["где разошлись"]); s3 = set(R[3, p, k]["вопросы"].get("какие то так, то эдак", []))
        for q in sorted(q1 | q2 | s1 | s2):
            print(p, "|", q[:90], "| 1:", "разошлась" if q in q1 else "то-так" if q in s1 else "негоден" if q in bad[1] else "годен,так же", "| 2:", "разошлась" if q in q2 else "то-так" if q in s2 else "негоден" if q in bad[2] else "годен,так же", "| 3:", "разошлась" if q in now3 else "то-так" if q in s3 else "негоден" if q in bad[3] else "годен,так же")
        for r in (1, 2):
            for n in R[r, p, k].get("проверки", {}).get("сравнение", {}).get("какие сломались", []): print("   проверка", r, p, n)
print("\n=== негодные вопросы")
for p in P:
    bad = {r: set(R[r, p, "обычная"]["вопросы"]["негодные"]) for r in (1, 2, 3)}
    if any(bad.values()): print(p, {r: len(b) for r, b in bad.items()}, "| 1->2 ушли", len(bad[1] - bad[2]), "пришли", len(bad[2] - bad[1]), "| 2->3 ушли", sorted(bad[2] - bad[3]), "пришли", sorted(bad[3] - bad[2]))
print("\n=== собственные проверки по прогонам")
for p in P:
    t = [R[r, p, "обычная"].get("проверки", {}) for r in (1, 2, 3)]
    row = [(x.get("всего"), x.get("запускают программу"), x.get("проходят дважды")) for x in t]
    print(p, row, "" if len(set(row)) == 1 else "<-- меняется", "вопросов:", [R[r, p, "обычная"]["вопросы"]["вопросов"] for r in (1, 2, 3)], "годных:", [R[r, p, "обычная"]["вопросы"]["годных"] for r in (1, 2, 3)])
