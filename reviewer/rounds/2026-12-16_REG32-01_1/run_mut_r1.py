"""Раннер моих мутантов REG32-01 р1.
python3 run_mut_r1.py <проверка> <вывод.json> [id-префикс или список через запятую]
проверка: author — самопроверки автора (kid/reg32.py --selftest для G, kid/reg32_read.py --selftest для R; для P самопроверки нет);
          mine   — мои проверки (test_reg32_r1.py, test_reg32_read_r1.py, test_make_pilot_r1.py) вместе с самопроверкой автора;
          patch  — только мои проверки (для мутантов, живых на самопроверке автора).
Мутант применяется к копии файлов во временной папке внутри папки раунда; исходники репозитория не трогаются."""
import json, os, shutil, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)
from mutants_r1 import M
FILES = ["kid/reg32.py", "kid/reg32_read.py", "kid/gru.py", "kid/kid2.py", "kid/subjects.py", "kid/probe32.py", "kid/tstat.py",
         "experiments/2026-12-16_REG32-01/jobs/make_pilot.py"]
ENV = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")


def stage(mid, mut):
    root = os.path.join(HERE, "_tmp", mid); shutil.rmtree(root, ignore_errors=True)
    for f in FILES:
        os.makedirs(os.path.dirname(os.path.join(root, f)), exist_ok=True); shutil.copy(os.path.join(REPO, f), os.path.join(root, f))
    if mut:
        p = os.path.join(root, mut["file"]); s = open(p).read(); n = s.count(mut["old"])
        assert n == 1, f"{mid}: old входит {n} раз"
        open(p, "w").write(s.replace(mut["old"], mut["new"]))
    tmp = os.path.join(root, "_t"); os.makedirs(tmp, exist_ok=True)
    return root, dict(ENV, TMPDIR=tmp)


def run(cmd, env, cwd, timeout=150):
    t0 = time.time()
    try:
        r = subprocess.run(cmd, env=env, cwd=cwd, capture_output=True, text=True, timeout=timeout)
        out = r.stdout + r.stderr; ok = r.returncode == 0 and "ЕСТЬ ПРОВАЛЫ" not in out
    except subprocess.TimeoutExpired:
        out, ok = "TIMEOUT", False
    fails = [l for l in out.splitlines() if l.startswith("✗") or "Error" in l or "TIMEOUT" in l][:6]
    return ok, fails, round(time.time() - t0, 1)


def checks(kind, mut, root, env):
    res = {}
    f = mut["file"] if mut else None
    if kind in ("author", "mine"):
        if f in (None, "kid/reg32.py"): res["author_reg32"] = run([sys.executable, "kid/reg32.py", "--selftest"], env, root)
        if f in (None, "kid/reg32_read.py"): res["author_read"] = run([sys.executable, "kid/reg32_read.py", "--selftest"], env, root)
    if kind in ("mine", "patch"):
        if f in (None, "kid/reg32.py"): res["mine_reg32"] = run([sys.executable, os.path.join(HERE, "test_reg32_r1.py"), root], env, root)
        if f in (None, "kid/reg32_read.py"): res["mine_read"] = run([sys.executable, os.path.join(HERE, "test_reg32_read_r1.py"), root], env, root)
        if f in (None, "experiments/2026-12-16_REG32-01/jobs/make_pilot.py"):
            res["mine_pilot"] = run([sys.executable, os.path.join(HERE, "test_make_pilot_r1.py"), root], env, root)
    return res


def main():
    kind, out = sys.argv[1], sys.argv[2]; sel = sys.argv[3] if len(sys.argv) > 3 else ""
    ids = sel.split(",") if "," in sel else None
    todo = [x for x in M if (x["id"] in ids if ids else x["id"].startswith(sel))]
    log = {"kind": kind, "orig": None, "mutants": {}}
    root, env = stage("ORIG", None); log["orig"] = checks(kind, None, root, env); shutil.rmtree(root, ignore_errors=True)
    print("исходный код:", {k: v[0] for k, v in log["orig"].items()}, flush=True)
    assert all(v[0] for v in log["orig"].values()), f"исходный код не проходит: {log['orig']}"
    for x in todo:
        root, env = stage(x["id"], x); r = checks(kind, x, root, env); shutil.rmtree(root, ignore_errors=True)
        killed = any(not v[0] for v in r.values()) if r else False
        log["mutants"][x["id"]] = {"note": x["note"], "file": x["file"], "killed": killed, "checks": r}
        print(x["id"], "УБИТ" if killed else "ЖИВ", x["note"], {k: (v[0], v[1][:2]) for k, v in r.items() if not v[0]}, flush=True)
    json.dump(log, open(out, "w"), ensure_ascii=False, indent=1)
    n = len(log["mutants"]); k = sum(v["killed"] for v in log["mutants"].values())
    print(f"ИТОГ: {k} убиты из {n}; живы: {[i for i, v in log['mutants'].items() if not v['killed']]}")


if __name__ == "__main__":
    main()
