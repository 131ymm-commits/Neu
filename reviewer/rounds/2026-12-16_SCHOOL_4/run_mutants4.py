"""Раннер мутантов SCHOOL р4. Код и данные — дерево коммита предмета e95ce00a (git archive в _tmp/src, вне /tmp/claude-0);
мутант — копия дерева в _tmp/mut/<id> с правкой одного файла.
python3 run_mutants4.py --list                                — каждое «было» входит в файл коммита ровно один раз; id не повторяются
python3 run_mutants4.py --run [--procs 3] [--out f.jsonl] [--mine] [id ...]
Самопроверка задания дня — девять файлов (цикл docs/school/jobs/school_day.sh, e95ce00a, строки 23–37):
  a  kid/test_noah.py            r1 kid/test_noah_r1.py --all     r2 kid/test_noah_r2.py --all
  b2 kid/test_school_boundary_r2.py   md docs/school/jobs/test_make_day.py --all   fx kid/test_school_r2fix.py --all
  r3 kid/test_school_r3.py --all      rt kid/test_school_retry_r3.py               x3 kid/test_school_r3fix.py --all
Мутант убит, если его убивает хотя бы одна: тест идёт до первой строки «ПРОВАЛ» (группа процессов снимается) или до кода ≠ 0.
В задании каждый тест с --all идёт до конца, но код возврата тот же (≠ 0 при любом провале) — «убит» одинаково.
--mine — после девяти ещё мой патч (test_school_r4.py из папки раунда), только для учёта «убивает мой патч»."""
import json, os, re, shutil, signal, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
REPO = "/home/user/Neu"; COMMIT = "e95ce00a7b1b0862999d76e7faccbec9d8aa8ba4"
SRC = os.path.join(HERE, "_tmp", "src"); WORK = os.environ.get("MUT_WORK", os.path.join(HERE, "_tmp", "mut"))
TESTS = {"a": ("kid/test_noah.py", ()), "r1": ("kid/test_noah_r1.py", ("--all",)), "r2": ("kid/test_noah_r2.py", ("--all",)),
         "b2": ("kid/test_school_boundary_r2.py", ()), "md": ("docs/school/jobs/test_make_day.py", ("--all",)),
         "fx": ("kid/test_school_r2fix.py", ("--all",)), "r3": ("kid/test_school_r3.py", ("--all",)), "rt": ("kid/test_school_retry_r3.py", ()),
         "x3": ("kid/test_school_r3fix.py", ("--all",)), "mine": ("kid/test_school_r4.py", ("--all",))}
AUTHOR = ["a", "r1", "r2", "b2", "md", "fx", "r3", "rt", "x3"]
MINE = os.path.join(HERE, "test_school_r4.py")
_cache = {}


def base(path):
    if path not in _cache:
        _cache[path] = subprocess.run(["git", "--no-optional-locks", "-C", REPO, "show", f"{COMMIT}:{path}"], check=True, capture_output=True, text=True).stdout
    return _cache[path]


def make(mid, mut=None):
    d = os.path.join(WORK, mid); shutil.rmtree(d, ignore_errors=True); shutil.copytree(SRC, d)
    if mut:
        t = base(mut[1])
        for old, new in mut[2]:
            assert t.count(old) == 1, (mid, t.count(old), old[:60]); t = t.replace(old, new)
        open(os.path.join(d, mut[1]), "w", encoding="utf-8").write(t)
    if os.path.exists(MINE): shutil.copy(MINE, os.path.join(d, "kid", "test_school_r4.py"))
    os.makedirs(os.path.join(d, "_tmpdir"))
    return d


ENV = {k: v for k, v in os.environ.items() if not k.startswith(("NOAH_", "KID_"))}
ENV.update(KID_CELL="gru", KID_LEN="7", KID_ORDER="msb", KID_DREAMFRESH="1", KID_EMA="0.999", KID_TASKS="matmul", KID_GROW="24",
           OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1")


def run_test(d, name, failfast=True, timeout=900):
    test, args = TESTS[name]
    env = dict(ENV, TMPDIR=os.path.join(d, "_tmpdir")); t0 = time.time(); lines = []; first_fail = None
    p = subprocess.Popen([sys.executable, test, *args], cwd=d, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True)
    try:
        for ln in p.stdout:
            lines.append(ln.rstrip("\n"))
            if ln.startswith("ПРОВАЛ") and failfast:
                first_fail = ln.strip()[:300]; os.killpg(p.pid, signal.SIGKILL); break
            if time.time() - t0 > timeout:
                first_fail = "ТАЙМАУТ"; os.killpg(p.pid, signal.SIGKILL); break
        p.wait(timeout=60)
    except Exception as e:
        first_fail = f"раннер: {e!r}"
        try: os.killpg(p.pid, signal.SIGKILL)
        except Exception: pass
    passed = p.returncode == 0 and first_fail is None
    status = "alive" if passed else "killed"
    if status == "killed" and first_fail is None:
        fl = [l for l in lines if l.startswith("ПРОВАЛ")]
        first_fail = (fl[0][:300] if fl else "падение/код: " + " | ".join(lines[-3:])[:300])
    return {"status": status, "first_fail": first_fail, "sec": round(time.time() - t0, 1), "rc": p.returncode}


def order_for(m):
    hint = m[4].get("order") if len(m) > 4 else None
    if hint: return hint + [t for t in AUTHOR if t not in hint]
    if m[1] == "kid/noah.py": return ["x3", "r3", "fx", "a", "r1", "r2", "b2", "md", "rt"]
    if m[1] == "kid/school_read.py": return ["x3", "r3", "fx", "r2", "b2", "a", "r1", "md", "rt"]
    return list(AUTHOR)


def one(m, with_mine=False):
    res = {"id": m[0], "file": m[1], "note": m[3]}
    d = make(m[0], m); skip = (m[4] if len(m) > 4 else {}).get("skip", [])
    for name in order_for(m):
        if name in skip: res[name] = {"status": "n/a", "why": "тест не читает и не исполняет изменённый файл (grep)"}; continue
        r = run_test(d, name); res[name] = r
        if r["status"] == "killed": break
    res["author"] = "killed" if any(res.get(k, {}).get("status") == "killed" for k in AUTHOR) else "alive"
    if with_mine and os.path.exists(MINE): res["mine"] = run_test(d, "mine")
    shutil.rmtree(d, ignore_errors=True)
    return res


if __name__ == "__main__":
    from mutants4 import M
    if "--list" in sys.argv:
        bad = []
        for m in M:
            t = base(m[1])
            for old, new in m[2]:
                if t.count(old) != 1: bad.append((m[0], t.count(old), old[:50]))
                t = t.replace(old, new)
            if m[1].endswith(".py"):
                try: compile(t, m[1], "exec")
                except SyntaxError as e: bad.append((m[0], "SyntaxError", str(e)))
            if t == base(m[1]): bad.append((m[0], "без изменений"))
        ids = [m[0] for m in M]; dup = sorted({i for i in ids if ids.count(i) > 1})
        print(json.dumps({"mutants": len(M), "by_file": {f: sum(m[1] == f for m in M) for f in sorted({m[1] for m in M})}, "bad": bad, "dup_ids": dup}, ensure_ascii=False))
        sys.exit(1 if bad or dup else 0)
    procs = int(sys.argv[sys.argv.index("--procs") + 1]) if "--procs" in sys.argv else 3
    out = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else os.path.join(HERE, "results_author.jsonl")
    with_mine = "--mine" in sys.argv
    ids = [a for a in sys.argv[1:] if re.fullmatch(r"[A-Z]+\d+[a-z]?", a)]
    todo = [m for m in M if not ids or m[0] in ids]
    with ThreadPoolExecutor(procs) as ex:
        for r in ex.map(lambda m: one(m, with_mine), todo):
            open(out, "a").write(json.dumps(r, ensure_ascii=False) + "\n"); print(json.dumps(r, ensure_ascii=False), flush=True)
