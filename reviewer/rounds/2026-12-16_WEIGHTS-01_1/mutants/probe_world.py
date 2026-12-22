"""Зонд живых мутантов на мире настоящей формы (world/make_world.py): main() мутанта против main() исходного кода, тот же мир,
то же зерно; сравнение json по всем ключам. python3 probe_world.py [--3f] ID …  → дописывает probe_r1.json"""
import json, os, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); R = os.path.join(HERE, "..")
ENV = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1", KID_CELL="gru", KID_LEN="7", KID_ORDER="msb",
           KID_DREAMFRESH="1", KID_EMA="0.999", KID_TASKS="matmul", KID_GROW="24", NOAH_SUBJ="2")
WORLD = [os.path.join(R, "_tmp", "world", f"s{i}") for i in range(3)]
def main_json(d, out, do3f):
    cmd = [sys.executable, os.path.join(d, "wdiary.py"), "--json", out, "--probes", "300", "--seed", "777"] + ([] if do3f else ["--no3f"]) + WORLD
    p = subprocess.run(cmd, capture_output=True, text=True, env=dict(ENV, TMPDIR=os.path.join(R, "_tmp")), timeout=100)
    if p.returncode: return None, (p.stderr.strip().splitlines() or ["?"])[-1]
    return json.load(open(out)), None
def diff(a, b, path="", out=None):
    out = [] if out is None else out
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b), key=str):
            if k not in a or k not in b: out.append((path + "/" + str(k), "ключ есть не везде", None)); continue
            diff(a[k], b[k], path + "/" + str(k), out)
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b): out.append((path, f"длина {len(a)} против {len(b)}", None))
        for i, (x, y) in enumerate(zip(a, b)): diff(x, y, f"{path}[{i}]", out)
    elif isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool) and not isinstance(b, bool):
        if a != b: out.append((path, f"{a!r} → {b!r}", abs(a - b)))
    elif a != b: out.append((path, f"{a!r} → {b!r}", None))
    return out
if __name__ == "__main__":
    args = sys.argv[1:]; do3f = "--3f" in args; ids = [a for a in args if a != "--3f"]
    RES = os.path.join(HERE, "probe_r1.json"); res = json.load(open(RES)) if os.path.exists(RES) else {}
    ref_path = os.path.join(R, "_tmp", "world_orig.json" if do3f else "world_orig_no3f.json")
    if not os.path.exists(ref_path):
        ref, err = main_json(os.path.join(R, "_tmp", "orig"), ref_path, do3f); assert ref is not None, err
    ref = json.load(open(ref_path))
    for mid in ids:
        t = time.time(); out = os.path.join(R, "_tmp", f"world_{mid}.json")
        mj, err = main_json(os.path.join(R, "_tmp", "mut", mid), out, do3f)
        if mj is None: r = {"changes": True, "how": "падение: " + err}
        else:
            d = diff(ref, mj); big = [x for x in d if x[2] is None or x[2] > 1e-12]
            r = {"changes": bool(big), "n_diff": len(d), "n_big": len(big), "max_abs": max([x[2] for x in d if x[2] is not None], default=0.),
                 "first": [f"{p}: {s}" for p, s, _ in big[:4]]}
        r["do3f"] = do3f; r["sec"] = round(time.time() - t, 1); res[mid] = r
        print(mid, "МЕНЯЕТ" if r["changes"] else "не меняет", r.get("how", ""), r.get("n_big", ""), "|", "; ".join(r.get("first", [])[:2])[:300], flush=True)
        if os.path.exists(out): os.remove(out)
    json.dump(res, open(RES, "w"), ensure_ascii=False, indent=1)
