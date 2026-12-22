"""Раннер моих мутантов REG32-01 р2.
python3 run_mut_r2.py <вывод.json> [id-префикс или список через запятую] [--extra <файл проверки>…]
Мутант применяется к копии файлов предмета (снимок коммита 36540a05 в _tmp/src) во временной папке раунда; репозиторий не трогается.
Проверки — то, что задания гоняют до жизней (README §5, make_pilot.py):
  kid/reg32.py       → kid/reg32.py --selftest (автор) и kid/test_reg32_r1.py <корень> (копия моей проверки р1);
  kid/reg32_read.py  → kid/reg32_read.py --selftest (автор), kid/test_reg32_read_r1.py, kid/test_reg32_boundary_r1.py (копии моих);
  make_pilot.py      → jobs/test_make_pilot_r1.py <корень> (мой стенд р1, литералы обновлены автором).
--extra: мои проверки р2 (патч), добавляются к проверкам своего файла (по имени: test_reg32_r2 → reg32.py, test_reg32_read_r2 → сводка,
test_make_pilot_r2 → генератор). 4 мутанта параллельно."""
import json, os, shutil, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); SRC = os.path.join(HERE, "_tmp", "src")
sys.path.insert(0, HERE)
from mutants_r2 import M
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
    if f in (None, R32):
        res["author_reg32"] = run([py, "kid/reg32.py", "--selftest"], env, root)
        if res["author_reg32"][0] or not mut:  # экономия счёта: проверку р1 зову, только если самопроверка автора прошла (убит — убит)
            res["r1_reg32"] = run([py, "kid/test_reg32_r1.py", root], env, root)
        for x in extra:
            if "test_reg32_r2" in x and (all(v[0] for v in res.values()) or not mut): res["r2_reg32"] = run([py, x, root], env, root)
    if f in (None, RR):
        res["author_read"] = run([py, "kid/reg32_read.py", "--selftest"], env, root)
        res["r1_read"] = run([py, "kid/test_reg32_read_r1.py", root], env, root)
        res["r1_boundary"] = run([py, "kid/test_reg32_boundary_r1.py", root], env, root)
        for x in extra:
            if "test_reg32_read_r2" in x: res["r2_read"] = run([py, x, root], env, root)
    if f in (None, MP):
        res["r1_pilot"] = run([py, "experiments/2026-12-16_REG32-01/jobs/test_make_pilot_r1.py", root], env, root)
        for x in extra:
            if "test_make_pilot_r2" in x: res["r2_pilot"] = run([py, x, root], env, root)
    return res


def one(x, extra):
    root, env = stage(x["id"], x); r = checks(x, root, env, extra); shutil.rmtree(root, ignore_errors=True)
    killed = any(not v[0] for v in r.values()) if r else False
    return x["id"], {"note": x["note"], "file": x["file"], "killed": killed, "checks": r}


def main():
    a = sys.argv[1:]; extra = []
    if "--extra" in a: i = a.index("--extra"); extra = [os.path.abspath(p) for p in a[i + 1:]]; a = a[:i]
    out = a[0]; sel = a[1] if len(a) > 1 else ""
    ids = sel.split(",") if "," in sel else None
    todo = [x for x in M if (x["id"] in ids if ids else x["id"].startswith(sel))]
    log = {"extra": extra, "orig": None, "mutants": {}}
    root, env = stage("ORIG", None); log["orig"] = checks(None, root, env, extra); shutil.rmtree(root, ignore_errors=True)
    print("исходный код:", {k: v[0] for k, v in log["orig"].items()}, flush=True)
    assert all(v[0] for v in log["orig"].values()), f"исходный код не проходит: {log['orig']}"
    with ThreadPoolExecutor(4) as ex:
        for mid, rec in ex.map(lambda x: one(x, extra), todo):
            log["mutants"][mid] = rec
            print(mid, "УБИТ" if rec["killed"] else "ЖИВ", rec["note"], {k: (v[0], v[1][:2]) for k, v in rec["checks"].items() if not v[0]}, flush=True)
    json.dump(log, open(out, "w"), ensure_ascii=False, indent=1)
    n = len(log["mutants"]); k = sum(v["killed"] for v in log["mutants"].values())
    print(f"ИТОГ: {k} убиты из {n}; живы: {[i for i, v in log['mutants'].items() if not v['killed']]}")


if __name__ == "__main__":
    main()
