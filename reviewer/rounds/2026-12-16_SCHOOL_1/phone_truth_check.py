"""Независимая сверка правды телефона (apps/phone/index.html, коммит 24748b79) с kid/subjects.py для задач 29–34.
Пары: случайные длины 1–13 у a и b независимо; числа из двух цифр (ничьи наибольшей/наименьшей/частой); нули внутри и в конце;
b mod 7 за длиной a; края. Страница исполняется настоящим стендом kid/phone_harness.js (мозга нет — «Сервер недоступен»).
python3 phone_truth_check.py <index.html> <kid-папка> <рабочая папка>"""
import json, os, subprocess, sys, numpy as np
html, kid, work = sys.argv[1:4]; sys.path.insert(0, kid); os.environ.setdefault("KID_TASKS", "matmul")
import subjects
r = np.random.default_rng(20261216); pairs = set()
def num(L, digs=None):
    d = [int(r.choice(digs)) if digs is not None else int(r.integers(0, 10)) for _ in range(L)]
    if d[0] == 0: d[0] = int(r.choice([x for x in (digs if digs is not None else range(1, 10)) if x != 0] or [1]))
    return int("".join(map(str, d)))
for _ in range(20000):
    La, Lb = int(r.integers(1, 14)), int(r.integers(1, 14)); pairs.add((num(La), num(Lb)))
for _ in range(20000):
    La, Lb = int(r.integers(1, 14)), int(r.integers(1, 14)); ds = list(r.choice(10, int(r.integers(1, 3)), replace=False))
    pairs.add((num(La, ds), num(Lb)))
edge = [0, 1, 7, 9, 10, 90, 100, 909, 1000, 9090, 10 ** 12, 10 ** 13 - 1, 1234567890123, 9876543210123, 1000000000001, 2222222222222, 1212121212121]
pairs |= {(a, b) for a in edge for b in edge + [6, 13, 20, 27, 34, 41, 48]}
pairs = sorted(pairs); truth = [[a, b, f] for a, b in pairs for f in range(29, 35)]
os.makedirs(work, exist_ok=True); tp, op = os.path.join(work, "task.json"), os.path.join(work, "out.json")
json.dump({"truth": truth}, open(tp, "w"))
p = subprocess.run(["node", os.path.join(kid, "phone_harness.js"), html, "-", tp, op], capture_output=True, text=True, timeout=600)
assert p.returncode == 0, p.stderr[-2000:]
o = json.load(open(op)); T = subjects.tasks(1); names = [n for n, _ in T]
bad = [(a, b, f, y, T[f - 29][1](a, b)) for (a, b, f), y in zip(truth, o["truth"]) if T[f - 29][1](a, b) != y]
print(json.dumps({"pairs": len(pairs), "checks": len(truth), "names_29_34_match": o["names"][29:35] == names, "F_page": len(o["names"]),
                  "mismatch": len(bad), "examples": bad[:5],
                  "max_len_a": max(len(str(a)) for a, _ in pairs), "ties_max": sum(1 for a, _ in pairs if str(a).count(max(str(a))) > 1),
                  "ties_min": sum(1 for a, _ in pairs if str(a).count(min(str(a))) > 1),
                  "b_mod7_beyond_len_a": sum(1 for a, b in pairs if b % 7 >= len(str(a)))}, ensure_ascii=False))
