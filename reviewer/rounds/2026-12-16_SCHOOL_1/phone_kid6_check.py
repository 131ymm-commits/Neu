"""Прежний мозг kid6 (49 входов, H 180, урок 28 — gha_out/kid6_export/brain.json) на странице 24748b79 (35 задач) и на прежней (e044474b, 29 задач).
Сохранённое состояние телефона — как у страницы kid6 после многих дней на последнем уроке: stage 28, sd 40, best на 29 задач.
Страницы — копии с DAY=96 (6 пачек днём и 6 ночью; правило открытия уроков и best от DAY не зависят), стенд kid/phone_harness.js.
python3 phone_kid6_check.py <репозиторий> <рабочая папка>"""
import json, os, subprocess, sys
repo, work = sys.argv[1:3]; os.makedirs(work, exist_ok=True)
def page(commit):
    t = subprocess.run(["git", "--no-optional-locks", "-C", repo, "show", f"{commit}:apps/phone/index.html"], check=True, capture_output=True, text=True).stdout
    assert t.count("DAY=1000,") == 1; f = os.path.join(work, f"page_{commit[:8]}.html"); open(f, "w").write(t.replace("DAY=1000,", "DAY=96,")); return f
def run(html, task, name):
    tp, op = os.path.join(work, name + "_task.json"), os.path.join(work, name + "_out.json"); json.dump(task, open(tp, "w"))
    p = subprocess.run(["node", os.path.join(repo, "kid/phone_harness.js"), html, os.path.join(repo, "gha_out/kid6_export/brain.json"), tp, op], capture_output=True, text=True, timeout=900)
    assert p.returncode == 0, p.stderr[-1500:]
    return json.load(open(op))
new, old = page("24748b792ac6d655a1c119ffe02b22526ed474f0"), page("e044474bd0e9243a315a1550a029e1249442f50c")
o0 = run(old, {"days": 1}, "seed_old")  # состояние страницы kid6 после одного дня (формат её save)
KEY = o0["key"]; saved = json.loads(o0["store"][KEY]); saved.update(sd=40)
res = {"key": KEY, "saved": {"stage": saved["stage"], "sd": saved["sd"], "best_len": len(saved["best"]), "H": saved["H"], "brainDay": saved["brainDay"]}}
for label, html in (("new_page_24748b79", new), ("old_page_e044474b", old)):
    o = run(html, {"days": 2, "saved": {KEY: saved}}, label); st = json.loads(o["store"][KEY])
    res[label] = {"F": len(o["names"]), "stage_after_2_days": st["stage"], "sd": st["sd"], "best_len": len(st["best"]),
                  "best_29": st["best"][29] if len(st["best"]) > 29 else "нет", "log_fg": [x["fg"] for x in o["log"][-2:]],
                  "log_per_len": [len(x["per"]) for x in o["log"][-2:]], "who": o["who"][:120]}
fresh = run(new, {"days": 1}, "fresh_new")  # без сохранённого состояния: урок и sd — из мозга сервера (sd 0)
fs = json.loads(fresh["store"][KEY]); res["fresh_new_page_1day"] = {"stage": fs["stage"], "sd": fs["sd"], "best_len": len(fs["best"])}
print(json.dumps(res, ensure_ascii=False, indent=1))
