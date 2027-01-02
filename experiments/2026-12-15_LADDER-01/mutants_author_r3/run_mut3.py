"""Мои мутанты нового кода LADDER-01 (ворота 5, самопроверка автора). Каждый — одна механическая правка; прогон наборов проверок в копии kid/."""
import os, shutil, subprocess, sys, json
ROOT = sys.argv[1]; WORK = sys.argv[2]
M = [
 ("R-M15 нуль «жизни»: шкалы перепутаны", "kid/ladder_read.py", 'for nm, sy in (("sym", True), ("trunc", False))}', 'for nm, sy in (("sym", False), ("trunc", True))}'),
 ("R-M16 отпечатки: «причина» без child — падение", "kid/ladder_read.py", 'all("fp" in d.get("child", {}) for d in L + Cz)', 'all("fp" in d["child"] for d in L + Cz)'),
 ("R-M17 нуль «жизни» по всем задачам в мере", "kid/ladder_read.py", 'ref(d, "R90", a)[:, j], sym=sy)) for j in meas[a][0]]))', 'ref(d, "R90", a)[:, j], sym=sy)) for j in meas[a][1]]))'),
]
SUITES = {"kid/ladder_read.py": [["kid/ladder_read.py", "--selftest"], ["kid/test_ladder_read.py", "kid"]],
          "kid/ladder.py": [["kid/test_ladder.py"], ["kid/test_ladder_wiring.py"]]}
env = dict(os.environ, OMP_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1")
res = []
for name, f, old, new in M:
    d = os.path.join(WORK, "m"); shutil.rmtree(d, ignore_errors=True); shutil.copytree(os.path.join(ROOT, "kid"), os.path.join(d, "kid"))
    src = open(os.path.join(d, f), encoding="utf-8").read(); n = src.count(old)
    if n != 1: res.append((name, f"правка не применилась ({n})")); print(name, "правка не применилась", n, flush=True); continue
    open(os.path.join(d, f), "w", encoding="utf-8").write(src.replace(old, new))
    killed = []
    for cmd in SUITES[f]:
        r = subprocess.run([sys.executable] + cmd, cwd=d, env=env, capture_output=True, text=True, timeout=900)
        bad = [ln for ln in (r.stdout + r.stderr).splitlines() if ln.startswith("ПРОВАЛ") or "Traceback" in ln]
        if r.returncode != 0 or bad: killed.append(f"{cmd[0]}: {bad[:2] if bad else 'код ' + str(r.returncode)}")
    res.append((name, "убит — " + "; ".join(killed) if killed else "ЖИВ")); print(res[-1], flush=True)
json.dump(res, open(os.path.join(WORK, "result.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("живых:", sum(1 for _, v in res if v == "ЖИВ"), "из", len(res))
