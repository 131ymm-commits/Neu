import json, os, subprocess, sys
R = "/home/user/Neu/reviewer/rounds/2026-12-15_FMM-01_2"
sys.path.insert(0, R)
from run_mutants import diff_keys  # noqa
base = json.load(open("mw5/orig_c_probe.json"))
out = {}
for mid in sys.argv[1:]:
    d = next(os.path.join("mw%d" % i, mid) for i in range(1, 5) if os.path.isdir(os.path.join("mw%d" % i, mid)))
    pj = os.path.join("mw5", mid + "_probe2.json")
    subprocess.run([sys.executable, os.path.join(R, "probe_c.py"), d, pj], timeout=300)
    P = json.load(open(pj))
    dk = diff_keys(base, P)
    out[mid] = dk
    print(mid, "меняет: " + ", ".join(dk[:6]) if dk else "не меняет", flush=True)
json.dump(out, open("mw5/reprobe.json", "w"), ensure_ascii=False, indent=1)
