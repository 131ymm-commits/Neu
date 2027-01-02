import json, os, subprocess, sys, time
R = "/home/user/Neu/reviewer/rounds/2026-12-15_FMM-01_2"
rows = []
for i in range(1, 5): rows += json.load(open(os.path.join(R, f"results_part{i}.json")))["rows"]
f01 = json.load(open(os.path.join(R, "results_F01.json")))["rows"]
rows = [r for r in rows if r["id"] != "F01"] + f01
live = [r["id"] for r in rows if r["alive_author"]]
print("всего", len(rows), "живых на самопроверке автора", len(live))
OUTF = os.path.join(R, "results_selfcheck_r2.json")
out = json.load(open(OUTF)) if os.path.exists(OUTF) else {}
t0 = time.time()
for mid in live:
    if mid in out: continue
    d = next(os.path.join("mw%d" % i, mid) for i in (1, 2, 3, 4, 5) if os.path.isdir(os.path.join("mw%d" % i, mid)))
    try:
        r = subprocess.run([sys.executable, os.path.join(R, "selfcheck_r2.py"), d], capture_output=True, text=True, timeout=120,
                           env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1", OMP_NUM_THREADS="1"))
        fails = [l[8:].split("  [")[0][:60] for l in r.stdout.split("\n") if l.startswith("ПРОВАЛ")]
        out[mid] = {"rc": r.returncode, "fails": fails}
    except subprocess.TimeoutExpired:
        out[mid] = {"rc": -9, "fails": ["таймаут самопроверки"]}
    print(mid, "убит" if out[mid]["rc"] != 0 else "ЖИВ", "|", "; ".join(out[mid]["fails"][:2]), flush=True)
    json.dump(out, open(OUTF, "w"), ensure_ascii=False, indent=1)
json.dump(out, open(os.path.join(R, "results_selfcheck_r2.json"), "w"), ensure_ascii=False, indent=1)
print("время", round(time.time() - t0, 1))
