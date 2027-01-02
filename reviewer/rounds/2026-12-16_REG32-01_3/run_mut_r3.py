"""Раннер моих мутантов REG32-01 р3.
python3 run_mut_r3.py <вывод.json> [id-префикс или список через запятую] [--extra <файл проверки>…]
Мутант применяется к копии файлов предмета (снимок коммита d4d2247e в _tmp/src) во временной папке раунда; репозиторий не трогается.
Проверки — то, что задания гоняют до жизней (README §5, make_pilot.py коммита d4d2247e):
  kid/reg32.py       → kid/reg32.py --selftest, kid/test_reg32_r2.py <корень>, kid/test_reg32_r1.py <корень> (до первого провала);
  kid/reg32_read.py  → kid/reg32_read.py --selftest, kid/test_reg32_read_r1.py, kid/test_reg32_boundary_r1.py, kid/test_reg32_read_r2.py (все);
  make_pilot.py      → jobs/test_make_pilot_r1.py <корень>, jobs/test_make_pilot_r2.py <корень> (до первого провала).
--extra: мои проверки р3 (патч) — добавляются к проверкам своего файла по имени (test_reg32_r3 → reg32.py, test_reg32_read_r3 → сводка,
test_make_pilot_r3 → генератор). 4 мутанта параллельно."""
import json, os, shutil, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); SRC = os.path.join(HERE, "_tmp", "src")
sys.path.insert(0, HERE)
from mutants_r3 import M
R32 = "kid/reg32.py"; RR = "kid/reg32_read.py"; MP = "experiments/2026-12-16_REG32-01/jobs/make_pilot.py"
FILES = [os.path.relpath(os.path.join(dp, f), SRC) for dp, _, fs in os.walk(SRC) for f in fs if f.endswith(".py")]
ENV = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")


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


def checks(mut, root, env, extra):
    f = mut["file"] if mut else None; res = {}; py = sys.executable
    def go(name, cmd, all_=False):
        if all_ or not mut or all(v[0] for v in res.values()): res[name] = run(cmd, env, root)
    if f in (None, R32):
        go("author_reg32", [py, "kid/reg32.py", "--selftest"]); go("r2_reg32", [py, "kid/test_reg32_r2.py", root]); go("r1_reg32", [py, "kid/test_reg32_r1.py", root])
        for x in extra:
            if "test_reg32_r3" in x: go("r3_reg32", [py, x, root], all_=True)
    if f in (None, RR):
        for nm, cmd in (("author_read", [py, "kid/reg32_read.py", "--selftest"]), ("r1_read", [py, "kid/test_reg32_read_r1.py", root]),
                        ("r1_boundary", [py, "kid/test_reg32_boundary_r1.py", root]), ("r2_read", [py, "kid/test_reg32_read_r2.py", root])):
            go(nm, cmd, all_=True)
        for x in extra:
            if "test_reg32_read_r3" in x: go("r3_read", [py, x, root], all_=True)
    if f in (None, MP):
        go("r1_pilot", [py, "experiments/2026-12-16_REG32-01/jobs/test_make_pilot_r1.py", root]); go("r2_pilot", [py, "experiments/2026-12-16_REG32-01/jobs/test_make_pilot_r2.py", root])
        for x in extra:
            if "test_make_pilot_r3" in x: go("r3_pilot", [py, x, root], all_=True)
    return res


def one(x, extra):
    root, env = stage(x["id"], x); r = checks(x, root, env, extra); shutil.rmtree(root, ignore_errors=True)
    base = {k: v for k, v in r.items() if not k.startswith("r3_")}
    killed = any(not v[0] for v in base.values()) if base else False
    killed_r3 = any(not v[0] for v in r.values()) if r else False
    return x["id"], {"note": x["note"], "file": x["file"], "killed": killed, "killed_with_r3": killed_r3, "checks": r}


def main():
    a = sys.argv[1:]; extra = []
    if "--extra" in a: i = a.index("--extra"); extra = [os.path.abspath(p) for p in a[i + 1:]]; a = a[:i]
    out = a[0]; sel = a[1] if len(a) > 1 else ""
    ids = sel.split(",") if "," in sel else None
    todo = [x for x in M if (x["id"] in ids if ids else x["id"].startswith(sel))]
    files = {x["file"] for x in todo}
    log = {"extra": extra, "orig": {}, "mutants": {}}
    root, env = stage("ORIG", None)
    for f in sorted(files): log["orig"].update(checks_for(f, root, env, extra))
    shutil.rmtree(root, ignore_errors=True)
    print("исходный код:", {k: v[0] for k, v in log["orig"].items()}, flush=True)
    assert all(v[0] for v in log["orig"].values()), f"исходный код не проходит: {log['orig']}"
    with ThreadPoolExecutor(4) as ex:
        for mid, rec in ex.map(lambda x: one(x, extra), todo):
            log["mutants"][mid] = rec
            print(mid, "УБИТ" if rec["killed"] else "ЖИВ", ("(р3: убит)" if rec["killed_with_r3"] and not rec["killed"] else ""), rec["note"],
                  {k: (v[0], v[1][:2]) for k, v in rec["checks"].items() if not v[0]}, flush=True)
    json.dump(log, open(out, "w"), ensure_ascii=False, indent=1)
    n = len(log["mutants"]); k = sum(v["killed"] for v in log["mutants"].values()); k3 = sum(v["killed_with_r3"] for v in log["mutants"].values())
    print(f"ИТОГ: проверками заданий убиты {k} из {n}; живы: {[i for i, v in log['mutants'].items() if not v['killed']]}")
    if extra: print(f"с моими проверками р3 убиты {k3} из {n}; живы: {[i for i, v in log['mutants'].items() if not v['killed_with_r3']]}")


def checks_for(f, root, env, extra):
    """Проверки исходного кода только для файлов выборки (исходный код — без мутанта)."""
    py = sys.executable; res = {}
    if f == R32:
        for nm, cmd in (("author_reg32", [py, "kid/reg32.py", "--selftest"]), ("r2_reg32", [py, "kid/test_reg32_r2.py", root]), ("r1_reg32", [py, "kid/test_reg32_r1.py", root])):
            res[nm] = run(cmd, env, root)
        for x in extra:
            if "test_reg32_r3" in x: res["r3_reg32"] = run([py, x, root], env, root)
    if f == RR:
        for nm, cmd in (("author_read", [py, "kid/reg32_read.py", "--selftest"]), ("r1_read", [py, "kid/test_reg32_read_r1.py", root]),
                        ("r1_boundary", [py, "kid/test_reg32_boundary_r1.py", root]), ("r2_read", [py, "kid/test_reg32_read_r2.py", root])):
            res[nm] = run(cmd, env, root)
        for x in extra:
            if "test_reg32_read_r3" in x: res["r3_read"] = run([py, x, root], env, root)
    if f == MP:
        for nm, cmd in (("r1_pilot", [py, "experiments/2026-12-16_REG32-01/jobs/test_make_pilot_r1.py", root]), ("r2_pilot", [py, "experiments/2026-12-16_REG32-01/jobs/test_make_pilot_r2.py", root])):
            res[nm] = run(cmd, env, root)
        for x in extra:
            if "test_make_pilot_r3" in x: res["r3_pilot"] = run([py, x, root], env, root)
    return res


if __name__ == "__main__":
    main()
