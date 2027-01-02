"""Проверка патча страницы (patch_phone_index.diff) стендом kid/phone_harness.js на копиях с DAY=96:
1) прежний мозг kid6 + сохранённое состояние страницы kid6 (урок 28, sd 40, best на 29): 2 дня — урок 28, best на 35 без NaN;
2) kid6 без сохранённого состояния: 2 дня — урок 28, входы новых задач (строки 49–54) нулевые;
3) мозг школы-заглушка (kid6 с входами, дорощенными до 55, урок 29, день 6000) + своё состояние (sd 40): 1 день — урок 30 (открытие разрешено).
python3 phone_patch_check.py <index.html> <репозиторий> <рабочая папка>"""
import base64, json, os, subprocess, sys, numpy as np
html, repo, work = sys.argv[1:4]; os.makedirs(work, exist_ok=True)
t = open(html).read(); assert t.count("DAY=1000,") == 1; page = os.path.join(work, "page96.html"); open(page, "w").write(t.replace("DAY=1000,", "DAY=96,"))
harn = os.path.join(repo, "kid/phone_harness.js"); kid6 = os.path.join(repo, "gha_out/kid6_export/brain.json")
def run(brain, task, name):
    tp, op = os.path.join(work, name + "_t.json"), os.path.join(work, name + "_o.json"); json.dump(task, open(tp, "w"))
    p = subprocess.run(["node", harn, page, brain, tp, op], capture_output=True, text=True, timeout=900); assert p.returncode == 0, p.stderr[-800:]
    o = json.load(open(op)); return o, json.loads(o["store"][o["key"]])
old = subprocess.run(["git", "--no-optional-locks", "-C", repo, "show", "e044474bd0e9243a315a1550a029e1249442f50c:apps/phone/index.html"], check=True, capture_output=True, text=True).stdout
oldp = os.path.join(work, "old96.html"); open(oldp, "w").write(old.replace("DAY=1000,", "DAY=96,"))
tp, op = os.path.join(work, "seed_t.json"), os.path.join(work, "seed_o.json"); json.dump({"days": 1}, open(tp, "w"))
subprocess.run(["node", harn, oldp, kid6, tp, op], check=True, capture_output=True, timeout=900); o0 = json.load(open(op))
saved = json.loads(o0["store"][o0["key"]]); saved["sd"] = 40
res = {}
o, s = run(kid6, {"days": 2, "saved": {o0["key"]: saved}}, "b"); res["1_saved_kid6"] = {"stage": s["stage"], "best_len": len(s["best"]), "fg": [x["fg"] for x in o["log"][-2:]], "nb": s.get("nb")}
o, s = run(kid6, {"days": 2}, "f"); H = s["H"]; W = np.frombuffer(base64.b64decode(o["p"]["Wz"]), "<f4").reshape(-1, H)
res["2_fresh_kid6"] = {"stage": s["stage"], "nb": s.get("nb"), "new_rows_nonzero": int((np.abs(W[49:55]).sum(1) > 0).sum())}
b = json.load(open(kid6)); b["day"], b["stage"] = 6000, 29
for k in ("Wz", "Wr", "Wn"):
    a = np.frombuffer(base64.b64decode(b["w"][k]["d"]), "<f4").reshape(b["w"][k]["s"]); a = np.concatenate([a, np.zeros((55 - a.shape[0], a.shape[1]), np.float32)])
    b["w"][k] = {"s": list(a.shape), "d": base64.b64encode(a.astype("<f4").tobytes()).decode()}
sb = os.path.join(work, "school_stub.json"); json.dump(b, open(sb, "w"))
o, s0 = run(sb, {"days": 1}, "s0"); s0["sd"] = 40
o, s = run(sb, {"days": 1, "saved": {o["key"]: s0}}, "s1"); res["3_school_stub"] = {"stage_before": s0["stage"], "stage_after": s["stage"], "nb": s.get("nb")}
print(json.dumps(res, ensure_ascii=False))
