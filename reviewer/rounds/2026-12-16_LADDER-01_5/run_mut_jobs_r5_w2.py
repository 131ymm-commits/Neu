"""Проверяющий, LADDER-01 р5: раннер мутантов генератора заданий против стенда stand_jobs_r5.py.
У автора самопроверки генератора нет (в сводном задании её нет): «убит самопроверкой автора» — только если ломается сама генерация
(assert генератора). Меняет ли мутант поведение — по исходам сценариев стенда против исхода исходного генератора.
Запуск: PYTHONDONTWRITEBYTECODE=1 python3 run_mut_jobs_r5.py <генератор.py> <рабочая папка> <out.json>"""
import json, os, subprocess, sys, importlib.util
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); GEN, WORK, OUT = sys.argv[1:4]
spec = importlib.util.spec_from_file_location("mj", os.path.join(HERE, "mutants_jobs_r5_w2.py")); mj = importlib.util.module_from_spec(spec); spec.loader.exec_module(mj)
src = open(GEN, encoding="utf-8").read(); bad = [(i, src.count(o)) for i, o, n, k in mj.M if src.count(o) != 1]
print("мутантов:", len(mj.M), "; неприменимых:", bad)
if bad: sys.exit(1)
os.makedirs(WORK, exist_ok=True)
def one(m):
    mid, o, n, k = m; g = os.path.join(WORK, f"{mid}_gen.py"); open(g, "w", encoding="utf-8").write(src.replace(o, n))
    oj = os.path.join(WORK, f"{mid}.json")
    p = subprocess.run([sys.executable, os.path.join(HERE, "stand_jobs_r5.py"), g, os.path.join(WORK, mid), oj], capture_output=True, text=True,
                       env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"), timeout=900)
    r = json.load(open(oj)) if os.path.exists(oj) else {"res": {"crash": p.stderr[-300:]}}
    return mid, k, r, p.returncode
base = subprocess.run([sys.executable, os.path.join(HERE, "stand_jobs_r5.py"), GEN, os.path.join(WORK, "orig"), os.path.join(WORK, "orig.json")],
                      capture_output=True, text=True, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
B = json.load(open(os.path.join(WORK, "orig.json")))["res"]
out = {}
with ThreadPoolExecutor(4) as ex:
    for mid, k, r, rc in ex.map(one, mj.M):
        R = r.get("res", {}); diff = sorted(x for x in set(B) | set(R) if B.get(x) != R.get(x))
        out[mid] = {"kind": k, "gen_broken": "build" in R, "behavior_changed": bool(diff), "diff": diff, "stand_rc": rc}
        print(mid, k, "| генерация сломана" if "build" in R else "", "| меняет поведение:", diff if diff else "нет", "| стенд:", "убил" if rc else "жив")
json.dump({"orig": B, "mutants": out}, open(OUT, "w"), ensure_ascii=False, indent=1)
