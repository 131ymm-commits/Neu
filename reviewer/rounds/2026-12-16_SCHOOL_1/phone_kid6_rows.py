"""Дополнение к phone_kid6_check.py: свежее состояние (без сохранённого), мозг kid6, страница 24748b79 (DAY=96), 2 дня.
Учатся ли строки входов новых задач (Wz, строки 49–54) — их у kid6 нет, страница дорастила их нулями."""
import base64, json, os, subprocess, sys, numpy as np
repo, work = sys.argv[1:3]; os.makedirs(work, exist_ok=True)
t = subprocess.run(["git", "--no-optional-locks", "-C", repo, "show", "24748b792ac6d655a1c119ffe02b22526ed474f0:apps/phone/index.html"], check=True, capture_output=True, text=True).stdout
f = os.path.join(work, "page_new96.html"); open(f, "w").write(t.replace("DAY=1000,", "DAY=96,"))
tp, op = os.path.join(work, "rows_task.json"), os.path.join(work, "rows_out.json"); json.dump({"days": 2}, open(tp, "w"))
p = subprocess.run(["node", os.path.join(repo, "kid/phone_harness.js"), f, os.path.join(repo, "gha_out/kid6_export/brain.json"), tp, op], capture_output=True, text=True, timeout=900)
assert p.returncode == 0, p.stderr[-1500:]
o = json.load(open(op)); st = json.loads(o["store"][o["key"]]); H = st["H"]
W = np.frombuffer(base64.b64decode(o["p"]["Wz"]), "<f4").reshape(-1, H)
print(json.dumps({"stage": st["stage"], "rows": W.shape[0], "nonzero_rows_49_54": int((np.abs(W[49:55]).sum(1) > 0).sum()),
                  "max_abs_rows_49_54": float(np.abs(W[49:55]).max()), "row_29_code": float(np.abs(W[20 + 29]).max())}, ensure_ascii=False))
