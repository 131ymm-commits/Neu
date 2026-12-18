"""FMM-01, раунд 2 проверяющего: раннер мутантов (mutants.py) против самопроверки автора кода.
Самопроверка автора — то, что идёт в каждом задании пилота и в его сухом прогоне:
  (а) FMM_KM_DIR=… python3 fmm/test_fmm.py — для мутантов km_import.py (test_fmm.py не собирает C и не импортирует verify.py
      и pilot.py: для мутантов этих файлов он не может провалиться, его не гоняю — так сберегается счёт);
  (б) python3 fmm/test_fmm_c.py --b — для мутантов C и verify.py; остановка на первом «ПРОВАЛ» (дальше самопроверка провалилась бы
      всё равно);
  (в) сухой прогон pilot.py (README §5): p1 --dry, p2 222,223, p3a --dry, p4 (короткий), p3b --dry с заглушкой KM (ожидается
      выход 1: заглушка выдаёт неверную схему). Сиды в копии сдвинуты на +90000 — чтобы в сессии не считать сиды пилота
      (логика не меняется). Части — те, что исполняют изменённый код.
Затем «меняет ли поведение» — пробы: probe_c.py (C), probe_py.py (verify.py, km_import.py, pilot.py).
python3 run_mutants.py ИСХОДНАЯ_ПАПКА_FMM РАБОЧАЯ_ПАПКА [id ...] → results.json рядом с этим файлом."""
import json, os, re, shutil, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
SRC, WORK = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
ONLY = [a for a in sys.argv[3:] if not a.startswith("--")]
OUTJ = os.path.join(HERE, next((a[6:] for a in sys.argv if a.startswith("--out=")), "results.json"))
sys.path.insert(0, HERE)
from mutants import M  # noqa: E402
KMDIR = "/tmp/claude-0/s/165575337334/scratchpad/ext/flips/solutions"
STUB = "/tmp/claude-0/s/165575337334/scratchpad/kmstub"
ENV = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1")
FILES = ["flip.c", "pool.c", "flipcore.h", "scheme.py", "verify.py", "flip.py", "km_import.py", "pilot.py", "test_fmm.py",
         "test_fmm_c.py", "test_flipcore.c", "test_fmm_c_pins.json"]
SEED_SHIFT = [("range(1001, ", "range(91001, "), (", 1101)", ", 91101)"), (", 1005)", ", 91005)"), (", 1100)", ", 91100)"),
              ("seed = 2001", "seed = 92001"), ("range(3001, ", "range(93001, "), (", 3011)", ", 93011)"), (", 3003)", ", 93003)"),
              ("3101 + ", "93101 + "), ("3201 + ", "93201 + "), (", 4001, ", ", 94001, ")]


def sh(cmd, cwd=None, timeout=120, env=None):
    t0 = time.time()
    try:
        r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout, env=env or ENV)
        return r.returncode, r.stdout + r.stderr[-300:], time.time() - t0
    except subprocess.TimeoutExpired:
        return -9, "TIMEOUT", time.time() - t0


def prep(d, mut=None):
    if os.path.exists(d): shutil.rmtree(d)
    os.makedirs(d)
    for f in FILES: shutil.copy(os.path.join(SRC, f), d)
    if mut:
        _, f, old, new, _ = mut; p = os.path.join(d, f); s = open(p).read()
        assert s.count(old) == 1, (mut[0], s.count(old))
        open(p, "w").write(s.replace(old, new))
    # копия pilot.py для сухого прогона — со сдвинутыми сидами
    s = open(os.path.join(d, "pilot.py")).read()
    for a, b in SEED_SHIFT: s = s.replace(a, b)
    open(os.path.join(d, "pilot_dry.py"), "w").write(s)


def stream_test_c(d, timeout=90):
    """test_fmm_c.py --b с остановкой на первом провале. Возврат (провалилась?, первые провалы, секунд)."""
    t0 = time.time()
    p = subprocess.Popen([sys.executable, "-u", "test_fmm_c.py", "--b"], cwd=d, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         text=True, env=ENV)
    fails = []; last = ""
    try:
        for line in p.stdout:
            last = line
            if line.startswith("ПРОВАЛ"):
                fails.append(line[len("ПРОВАЛ "):].split("  [")[0][:70]); p.kill(); break
            if time.time() - t0 > timeout:
                fails.append("время самопроверки вышло"); p.kill(); break
    finally:
        p.wait()
    if not fails and p.returncode != 0: fails.append("выход %d: %s" % (p.returncode, last.strip()[:70]))
    return bool(fails), fails, round(time.time() - t0, 2)


DRY = {"p1": ["p1", "--dry"], "p2": ["p2", "--formats", "222,223", "--seconds", "5"], "p3a": ["p3a", "--dry"],
       "p4": ["p4", "--seconds", "0.3"], "p3b": ["p3b", "--dry", "--formats", "444", "--seconds", "0.5", "--km", STUB]}


def dry(d, parts):
    """Сухой прогон частей. Убит, если p1/p2/p3a/p4 вышли не с 0 или без json, p3b — не с 1 (заглушка KM обязана провалить правду)."""
    killed = []
    for part in parts:
        od = os.path.join(d, "dry_" + part)
        if os.path.exists(od): shutil.rmtree(od)
        os.makedirs(od)
        rc, out, sec = sh([sys.executable, "pilot_dry.py", *DRY[part][:1], od, *DRY[part][1:], "--workers", "4"], cwd=d, timeout=120)
        js = os.path.join(od, part + ".json")
        want = 1 if part == "p3b" else 0
        if rc != want or not os.path.exists(js): killed.append(f"{part}: выход {rc}" + ("" if os.path.exists(js) else ", нет json"))
    return killed


def parts_for(mid, f):
    if f in ("flipcore.h", "flip.c"): return ["p1", "p3a", "p4"]
    if f == "pool.c": return ["p2"]
    if f == "verify.py": return ["p1", "p2", "p3b"]
    if f == "km_import.py": return ["p3b"]
    q = int(mid[1:])
    if q in (1, 2, 3, 4, 5, 6, 7, 28, 29): return ["p1"]
    if q in (8, 9, 10, 11): return ["p2"]
    if q in (12, 13, 14, 15, 16, 17, 27): return ["p3a"]
    if q in (18, 19, 22): return ["p1", "p2", "p3a", "p4", "p3b"]
    return ["p3b"]


def probe(d, f, mid):
    pj = os.path.join(WORK, mid + "_probe.json")
    if os.path.exists(pj): os.remove(pj)
    if f in ("flipcore.h", "flip.c", "pool.c"):
        sh([sys.executable, os.path.join(HERE, "probe_c.py"), d, pj], timeout=180)
    else:
        sh([sys.executable, os.path.join(HERE, "probe_py.py"), d, pj], timeout=180)
    return json.load(open(pj)) if os.path.exists(pj) else None


def diff_keys(a, b, prefix=""):
    if isinstance(a, dict) and isinstance(b, dict):
        out = []
        for k in sorted(set(a) | set(b)): out += diff_keys(a.get(k), b.get(k), prefix + "/" + str(k))
        return out
    return [] if a == b else [prefix or "/"]


if __name__ == "__main__":
    orig = os.path.join(WORK, "orig")
    if "--skip-orig" not in sys.argv:
        prep(orig)
        k, fails, sec = stream_test_c(orig); assert not k, fails
        assert not dry(orig, ["p1", "p2", "p3a", "p4", "p3b"]), "сухой прогон исходного кода"
        probe(orig, "flip.c", "orig_c"); probe(orig, "verify.py", "orig_py")
    P0c = json.load(open(os.path.join(WORK, "orig_c_probe.json"))); P0p = json.load(open(os.path.join(WORK, "orig_py_probe.json")))
    rows = json.load(open(OUTJ))["rows"] if os.path.exists(OUTJ) else []
    rows = [r for r in rows if r["id"] not in ONLY]
    t_all = time.time()
    for mut in M:
        mid, f = mut[0], mut[1]
        if ONLY and mid not in ONLY: continue
        d = os.path.join(WORK, mid); prep(d, mut)
        how = []
        if f == "km_import.py":
            rc, out, _ = sh([sys.executable, "test_fmm.py"], cwd=d, env=dict(ENV, FMM_KM_DIR=KMDIR))
            if rc != 0: how.append("test_fmm.py")
        if not how and f in ("flipcore.h", "flip.c", "pool.c", "verify.py"):
            k, fails, sec = stream_test_c(d)
            if k: how.append("test_fmm_c.py: " + "; ".join(fails))
        if not how:
            kd = dry(d, parts_for(mid, f))
            if kd: how.append("сухой прогон: " + "; ".join(kd))
        alive = not how
        changed, dk = None, []
        if alive:
            P = probe(d, f, mid); base = P0c if f in ("flipcore.h", "flip.c", "pool.c") else P0p
            dk = diff_keys(base, P) if P is not None else ["нет пробы"]
            changed = bool(dk)
        rows.append(dict(id=mid, file=f, what=mut[4], alive_author=alive, killed_by=how, changed=changed, diff=dk[:8], n_diff=len(dk)))
        print(mid, f, "ЖИВ" if alive else "убит", ("| меняет: " + ", ".join(dk[:3])) if changed else ("| не меняет" if alive else ""),
              "" if alive else "| " + how[0][:90], flush=True)
        json.dump(dict(rows=rows, wall_s=round(time.time() - t_all, 1)), open(OUTJ, "w"), ensure_ascii=False, indent=1)
