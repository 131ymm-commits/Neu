"""Проверяющий, LADDER-01 р3: числа PILOT_RESULTS.md против моего пересчёта из сырого вывода (recompute_r3.py), не через генератор автора.
Запуск: python3 check_md_r3.py <PILOT_RESULTS.md> <mine.json> <корень>"""
import json, re, sys, glob, os
md = open(sys.argv[1], encoding="utf-8").read(); M = json.load(open(sys.argv[2], encoding="utf-8")); ROOT = sys.argv[3]
def num(s): return float(s.replace("−", "-").replace(",", "."))
NUM = r"[+−-]?\d+,\d+"
bad, n = [], 0
def eq(name, got, want, tol=6e-5):
    global n; n += 1
    if abs(got - want) > tol: bad.append((name, got, want))
def ci3(s): v = re.findall(NUM, s); return [num(x) for x in v[:3]]
# §1
m = re.search(r"G = AUC_LR90 − AUC_L_base_L3 = (" + NUM + r") \[(" + NUM + r"); (" + NUM + r")\]", md)
for i in range(3): eq(f"G[{i}]", num(m.group(i + 1)), M["gap_L3"]["G"][i])
for L in ("L1", "L2", "L3"):
    m = re.search(L + r" (" + NUM + r") \[(" + NUM + r"); (" + NUM + r")\]", md.split("Доза—ответ")[1])
    for i in range(3): eq(f"dose {L}[{i}]", num(m.group(i + 1)), M["gap_dose"][L][i])
m = re.search(r"В шкале log κ на L3 — (" + NUM + r") \[(" + NUM + r"); (" + NUM + r")\]", md)
for i in range(3): eq(f"logk[{i}]", num(m.group(i + 1)), M["gap_L3_logkappa"][i], 2e-3)
# §2 таблица исключений
for ln in md.splitlines():
    m = re.match(r"\| (\d) \| (\d+) \| ([\d, ]+) \((\d+)\) \| ([^|]+) \| ([^|]+) \|", ln)
    if m:
        a = m.group(1); ex = M["exclusions"][a]; codes = [int(c) for c in ex["tasks"]]
        n += 1
        inft = [int(x) for x in m.group(3).split(",")]; easy = [int(x) for x in m.group(5).split(",")] if m.group(5).strip() != "—" else []
        flo = [int(x) for x in m.group(6).split(",")] if m.group(6).strip() != "—" else []
        if inft != ex["in_FT"] or easy != [c for c in ex["in_all"] if c not in ex["in_FT"]] or flo != [c for c in codes if c not in ex["in_all"]] or int(m.group(2)) != len(codes):
            bad.append(("исключения " + a, ln, ex))
t17 = M["exclusions"]["1"]["tasks"]["17"]
m = re.search(r"с запасом (" + NUM + r"): плато (" + NUM + r"), угадывание (" + NUM + r")", md)
eq("17 запас", num(m.group(1)), t17["plateau"] - t17["chance"] - .1, 1e-4); eq("17 плато", num(m.group(2)), t17["plateau"]); eq("17 угадывание", num(m.group(3)), t17["chance"])
for a in ("1", "2", "3"):
    m = re.search(a + r": (" + NUM + r") \(замена (да|нет)\)", md); eq("новизна " + a, num(m.group(1)), M["novelty"][a]["mean"])
m = re.search(r"\(`child_L3_in`\): (" + NUM + ")", md); eq("child_L3_in", num(m.group(1)), M["child_L3_in"])
# §3
for a in ("1", "2", "3"):
    m = re.search(r"область " + a + r": (" + NUM + r") \[(" + NUM + r"); (" + NUM + r")\]", md)
    for i in range(3): eq(f"хвост {a}[{i}]", num(m.group(i + 1)), M["R90_tail_gain"][a][i])
# §4 таблица ворот
for ln in md.splitlines():
    m = re.match(r"\| ([123]) \| (" + NUM + r") \| (.+?) \| (.+?) \| (.+?) \| (" + NUM + r"), (верен|НЕВЕРЕН) \|", ln)
    if m:
        a = m.group(1); g = M["gates"]
        eq(f"neg FT {a}", num(m.group(2)), g["neg|" + a]["FT"])
        for i, v in enumerate(ci3(m.group(3))): eq(f"neg D {a}[{i}]", v, g["neg|" + a]["D"][i])
        for i, v in enumerate(ci3(m.group(4))): eq(f"slow2 {a}[{i}]", v, g["slow2|" + a]["dev_auc"][i])
        for i, v in enumerate(ci3(m.group(5))): eq(f"slow4 {a}[{i}]", v, g["slow4|" + a]["dev_auc"][i])
        eq(f"pretrain {a}", num(m.group(6)), g["pretrain_up|" + a]["FT"])
m = re.search(r"`dmg_desc\|1`\): FT (" + NUM + r"), D (" + NUM + r") \[(" + NUM + r"); (" + NUM + r")\]", md)
eq("dmg FT", num(m.group(1)), M["gates"]["dmg_desc|1"]["FT"])
for i in range(3): eq(f"dmg D[{i}]", num(m.group(i + 2)), M["gates"]["dmg_desc|1"]["D"][i])
# §7 доли закрытия
for ln in md.splitlines():
    m = re.match(r"\| (L_int\w+) \| (" + NUM + r") \| (.+?) \| (" + NUM + r") \| (.+?) \|", ln)
    if m:
        k = m.group(1); c = M["closure"][k]
        eq(k + " доля", num(m.group(2)), c["closure"], 1e-3)
        for i, v in enumerate(ci3(m.group(3))): eq(f"{k} D_half[{i}]", v, c["D_half"][i])
        eq(k + " доля κ", num(m.group(4)), c["closure_kappa"], 6e-3)
        for i, v in enumerate(ci3(m.group(5))): eq(f"{k} D_half_κ[{i}]", v, c["D_half_kappa"][i], 2e-3)
# §8 динамика
for ln in md.splitlines():
    m = re.match(r"\| (\w+) \| ([123]) \| (" + NUM + r") \| (" + NUM + r") \| (" + NUM + r") \| (" + NUM + r") \| (" + NUM + r") \|", ln)
    if m:
        k = m.group(1) + "|" + m.group(2)
        for i in range(5): eq(f"dyn {k}[{i}]", num(m.group(3 + i)), M["dynamics_points"][k][i])
# §6 время
t = M["time_min"]; per = [a + b + c for a, b, c in zip(t["lifeA"], t["lifeB"], t["cause"])]; mm = sum(per) / len(per)
m = re.search(r"в среднем (\d+,\d) мин", md); eq("мин на сид", num(m.group(1)), mm, .05)
m = re.search(r"lifeA (\d+,\d) мин, lifeB (\d+,\d), cause (\d+,\d)", md)
eq("max lifeA", num(m.group(1)), max(t["lifeA"]), .05); eq("max lifeB", num(m.group(2)), max(t["lifeB"]), .05); eq("max cause", num(m.group(3)), max(t["cause"]), .05)
for nn, h in re.findall(r"n = (\d+) — (\d+,\d) ч", md): eq(f"часов при n={nn}", num(h), int(nn) * mm / 60, .05)
ms = []
for p in sorted(glob.glob(os.path.join(ROOT, "gha_out/ladder_p9[0-9][0-9]_*/test_ladder.txt"))):
    s = re.search(r"([0-9.]+) мс на шаг", open(p, encoding="utf-8").read()); ms.append(float(s.group(1)))
m = re.search(r"(\d+,\d\d)–(\d+,\d\d) мс", md); eq("мс min", num(m.group(1)), min(ms), .005); eq("мс max", num(m.group(2)), max(ms), .005)
print(f"чисел записки сверено: {n}; расхождений: {len(bad)}; заданий с «мс на шаг»: {len(ms)}")
for b in bad: print("  ", b)
