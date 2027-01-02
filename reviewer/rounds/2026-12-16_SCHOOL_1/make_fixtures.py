"""Заготовки для probe.py исходным кодом (коммит e044474b): p1 (предмет 1, 2 дня с копии kid6), p2_start (p1 с уроком 34, sd 20),
p2 (предмет 2 с ростом на 35, 1 день). python3 make_fixtures.py <папка исходного кода> <папка заготовок>"""
import json, os, shutil, subprocess, sys
CODE, FIX = sys.argv[1:3]; shutil.rmtree(FIX, ignore_errors=True); os.makedirs(FIX)
ENV = {k: v for k, v in os.environ.items() if not k.startswith(("NOAH_", "KID_"))}
ENV.update(KID_CELL="gru", KID_LEN="7", KID_ORDER="msb", KID_DREAMFRESH="1", KID_EMA="0.999", KID_TASKS="matmul", KID_GROW="24", KID_DAY="64",
           OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1")
KID6 = "/home/user/Neu/gha_out/kid6_grow/state"
def life(days, st, env_add, src):
    os.makedirs(st, exist_ok=True)
    for fn in ("state.npz", "meta.json"): shutil.copy(os.path.join(src, fn), st)
    r = subprocess.run([sys.executable, "noah.py", str(days), st + "_out", st], cwd=os.path.join(CODE, "kid"), env=dict(ENV, **env_add), capture_output=True, text=True, timeout=900)
    assert r.returncode == 0, r.stderr[-500:]
life(2, os.path.join(FIX, "p1"), {"NOAH_SUBJ": "1", "NOAH_GROWS": "29:30"}, KID6)
s = os.path.join(FIX, "p2_start"); os.makedirs(s)
for fn in ("state.npz", "meta.json"): shutil.copy(os.path.join(FIX, "p1", fn), s)
m = json.load(open(os.path.join(s, "meta.json"))); m.update(stage=34, sd=20); json.dump(m, open(os.path.join(s, "meta.json"), "w"), ensure_ascii=False, indent=1)
life(1, os.path.join(FIX, "p2"), {"NOAH_SUBJ": "2", "NOAH_GROWS": "29:30,35:30"}, s)
for d in ("p1", "p2_start", "p2"):
    mm = json.load(open(os.path.join(FIX, d, "meta.json"))); print(d, mm["day"], mm["stage"], mm.get("subj"), mm.get("grows", {}).keys())
