"""Раннер моих мутантов REG32-01 р4.
python3 run_mut_r4.py <вывод.json> [id-префикс или список через запятую] [--extra <файл проверки>…] [--all]
Мутант применяется к копии kid/ и experiments/2026-12-16_REG32-01/ из снимка f9b1f8b7 (код = ea093902; _tmp/src) во временной папке раунда.
Проверки — те, что гоняют задания (make_pilot.py ea093902) и стенды генератора:
  kid/reg32_read.py → --selftest, test_reg32_read_r3, test_reg32_read_r2, test_reg32_boundary_r1, test_reg32_read_r1 (задание сводки);
  make_pilot.py     → jobs/test_make_pilot_r3, _r1, _r2 (стенды генератора).
По умолчанию — до первого провала; мутант с флагом all (или --all) — все проверки, чтобы видеть, какая убивает.
--extra: мои проверки р4 (патч) — гоняются после проверок заданий всегда. 4 мутанта параллельно."""
import json, os, shutil, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); SRC = os.path.join(HERE, "_tmp", "src")
sys.path.insert(0, HERE)
from mutants_r4b import M
RR = "kid/reg32_read.py"; MP = "experiments/2026-12-16_REG32-01/jobs/make_pilot.py"
SUBS = ("kid", "experiments/2026-12-16_REG32-01")
FILES = [os.path.relpath(os.path.join(dp, f), SRC) for sub in SUBS for dp, _, fs in os.walk(os.path.join(SRC, sub)) for f in fs if f.endswith(".py")]
ENV = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")
JOBS_DIR = "experiments/2026-12-16_REG32-01/jobs"


def stage(mid, mut):
    root = os.path.join(HERE, "_tmp", "m_" + mid); shutil.rmtree(root, ignore_errors=True)
    for f in FILES:
        os.makedirs(os.path.dirname(os.path.join(root, f)), exist_ok=True); shutil.copy(os.path.join(SRC, f), os.path.join(root, f))
    if mut:
        p = os.path.join(root, mut["file"]); s = open(p).read(); n = s.count(mut["old"])
        assert n == 1, f"{mid}: old входит {n} раз"
        open(p, "w").write(s.replace(mut["old"], mut["new"]))
    tmp = os.path.join(root, "_t"); os.makedirs(tmp, exist_ok=True)
    return root, dict(ENV, TMPDIR=tmp)


def run(cmd, env, cwd, timeout=170):
    t0 = time.time()
    try:
        r = subprocess.run(cmd, env=env, cwd=cwd, capture_output=True, text=True, timeout=timeout)
        out = r.stdout + r.stderr; ok = r.returncode == 0 and "ЕСТЬ ПРОВАЛЫ" not in out
    except subprocess.TimeoutExpired:
        out, ok = "TIMEOUT", False
    fails = [l for l in out.splitlines() if l.startswith("✗") or "Error" in l or "TIMEOUT" in l][:6]
    return ok, fails, round(time.time() - t0, 1)


def plan(f, root):
    py = sys.executable
    if f == RR:
        return [("author_read", [py, "kid/reg32_read.py", "--selftest"]), ("r3_read", [py, "kid/test_reg32_read_r3.py", root]),
                ("r2_read", [py, "kid/test_reg32_read_r2.py", root]), ("r1_boundary", [py, "kid/test_reg32_boundary_r1.py", root]),
                ("r1_read", [py, "kid/test_reg32_read_r1.py", root])]
    if f == MP:
        return [("r3_pilot", [py, f"{JOBS_DIR}/test_make_pilot_r3.py", root]), ("r1_pilot", [py, f"{JOBS_DIR}/test_make_pilot_r1.py", root]),
                ("r2_pilot", [py, f"{JOBS_DIR}/test_make_pilot_r2.py", root])]
    return []


def checks(f, root, env, extra, all_):
    res = {}
    for nm, cmd in plan(f, root):
        if all_ or all(v[0] for v in res.values()): res[nm] = run(cmd, env, root)
    for x in extra:
        if (f == RR and "read" in os.path.basename(x)) or (f == MP and "pilot" in os.path.basename(x)) or (f not in (RR, MP)):
            res["mine:" + os.path.basename(x)] = run([sys.executable, x, root], env, root)
    return res


def one(x, extra, force_all):
    root, env = stage(x["id"], x); r = checks(x["file"], root, env, extra, x.get("all") or force_all); shutil.rmtree(root, ignore_errors=True)
    base = {k: v for k, v in r.items() if not k.startswith("mine:")}
    killed = any(not v[0] for v in base.values()) if base else False
    killed_mine = any(not v[0] for v in r.values()) if r else False
    return x["id"], {"note": x["note"], "file": x["file"], "killed": killed, "killed_with_mine": killed_mine, "checks": r}


def main():
    a = sys.argv[1:]; extra = []; force_all = "--all" in a; a = [x for x in a if x != "--all"]
    if "--extra" in a: i = a.index("--extra"); extra = [os.path.abspath(p) for p in a[i + 1:]]; a = a[:i]
    out = a[0]; sel = a[1] if len(a) > 1 else ""
    ids = sel.split(",") if "," in sel else None
    todo = [x for x in M if (x["id"] in ids if ids else x["id"].startswith(sel))]
    files = sorted({x["file"] for x in todo})
    log = {"extra": extra, "orig": {}, "mutants": {}}
    root, env = stage("ORIG", None)
    for f in files: log["orig"].update(checks(f, root, env, extra, True))
    shutil.rmtree(root, ignore_errors=True)
    print("исходный код:", {k: v[0] for k, v in log["orig"].items()}, flush=True)
    assert all(v[0] for v in log["orig"].values()), f"исходный код не проходит: {log['orig']}"
    t0 = time.time()
    with ThreadPoolExecutor(4) as ex:
        for mid, rec in ex.map(lambda x: one(x, extra, force_all), todo):
            log["mutants"][mid] = rec
            print(mid, "УБИТ" if rec["killed"] else "ЖИВ", ("(мой патч: убит)" if rec["killed_with_mine"] and not rec["killed"] else ""), rec["note"],
                  {k: (v[0], v[1][:2]) for k, v in rec["checks"].items() if not v[0]}, flush=True)
    log["wall_s"] = round(time.time() - t0, 1)
    json.dump(log, open(out, "w"), ensure_ascii=False, indent=1)
    n = len(log["mutants"]); k = sum(v["killed"] for v in log["mutants"].values()); km = sum(v["killed_with_mine"] for v in log["mutants"].values())
    print(f"ИТОГ: проверками заданий и стендов убиты {k} из {n}; живы: {[i for i, v in log['mutants'].items() if not v['killed']]}")
    if extra: print(f"с моими проверками р4 убиты {km} из {n}; живы: {[i for i, v in log['mutants'].items() if not v['killed_with_mine']]}")


if __name__ == "__main__":
    main()
