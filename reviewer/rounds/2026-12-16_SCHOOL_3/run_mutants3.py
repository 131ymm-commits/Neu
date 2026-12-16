"""Раннер мутантов SCHOOL р3. Код — из коммита предмета (git show <commit>:путь), мутант — копия в рабочей папке раунда (_tmp, вне /tmp/claude-0).
python3 run_mutants3.py --list                          — «было» входит ровно один раз в файл коммита предмета; повторов id нет
python3 run_mutants3.py --base                          — вся самопроверка задания дня на неизменённом коде (время, «всё прошло»)
python3 run_mutants3.py --run [--procs 4] [--out results.jsonl] [--suite author|mine|all] [id ...]
Самопроверка задания дня (docs/school/jobs/school_day.sh, строки 22–35) — шесть файлов:
  a   kid/test_noah.py
  r1  kid/test_noah_r1.py --all
  r2  kid/test_noah_r2.py --all
  b2  kid/test_school_boundary_r2.py
  md  docs/school/jobs/test_make_day.py --all
  fx  kid/test_school_r2fix.py --all
Мутант убит, если его убивает хотя бы одна. Для убийства тест идёт до первого «ПРОВАЛ» (группа процессов снимается) — в задании
каждый тест с --all идёт до конца, но код возврата тот же (≠ 0 при любом провале), так что «убит» одинаково.
Порядок тестов для мутанта — сначала тот, что вероятнее убьёт (ускорение); живой мутант проходит все шесть.
mine — мои дополнения р3 (test_school_r3.py), если есть: идут после шести, только для учёта «убивает мой патч»."""
import json, os, re, shutil, signal, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
REPO = "/home/user/Neu"; COMMIT = "34196400b6a8492eec24614ae4abcb5555803ad6"
WORK = os.environ.get("MUT_WORK", os.path.join(HERE, "_tmp", "mut"))
FILES = ["kid/noah.py", "kid/kid2.py", "kid/gru.py", "kid/dup.py", "kid/subjects.py", "kid/school_read.py", "kid/ladder.py",
         "kid/test_noah.py", "kid/test_noah_r1.py", "kid/test_noah_r2.py", "kid/test_school_boundary_r2.py", "kid/test_school_r2fix.py",
         "docs/school/jobs/make_day.py", "docs/school/jobs/school_day.sh", "docs/school/jobs/test_make_day.py", "docs/school/phone_brain.txt",
         "apps/phone/index.html", "gha_par/school_d01.sh", "gha_par/school_d02.sh", "gha_par/school_d03.sh"]
# gha_out — копии (не ссылки: мутант не должен писать в репозиторий); school_d03 и дальше не берутся (запрет задания)
DATA = ["gha_out/kid6_grow/state/state.npz", "gha_out/kid6_grow/state/meta.json",
        "gha_out/school_d01/state/state.npz", "gha_out/school_d01/state/meta.json", "gha_out/school_d01/summary.json",
        "gha_out/school_d01_v2/summary.json",
        "gha_out/school_d02/state/state.npz", "gha_out/school_d02/state/meta.json", "gha_out/school_d02/summary.json", "gha_out/school_d02/log.jsonl.gz"]
TESTS = {"a": ("kid/test_noah.py", ()), "r1": ("kid/test_noah_r1.py", ("--all",)), "r2": ("kid/test_noah_r2.py", ("--all",)),
         "b2": ("kid/test_school_boundary_r2.py", ()), "md": ("docs/school/jobs/test_make_day.py", ("--all",)),
         "fx": ("kid/test_school_r2fix.py", ("--all",)), "mine": ("kid/test_school_r3.py", ("--all",))}
AUTHOR = ["a", "r1", "r2", "b2", "md", "fx"]
MINE = os.path.join(HERE, "test_school_r3.py")
_cache = {}


def base(path):
    if path not in _cache:
        _cache[path] = subprocess.run(["git", "--no-optional-locks", "-C", REPO, "show", f"{COMMIT}:{path}"], check=True, capture_output=True, text=True).stdout
    return _cache[path]


def make(mid, mut=None):
    d = os.path.join(WORK, mid); shutil.rmtree(d, ignore_errors=True)
    for f in FILES + DATA:
        os.makedirs(os.path.dirname(os.path.join(d, f)), exist_ok=True)
    for f in DATA:
        shutil.copy(os.path.join(REPO, f), os.path.join(d, f))
    for f in FILES:
        t = base(f)
        if mut and f == mut[1]:
            assert t.count(mut[2]) == 1, (mid, t.count(mut[2])); t = t.replace(mut[2], mut[3])
        open(os.path.join(d, f), "w", encoding="utf-8").write(t)
    if os.path.exists(MINE): shutil.copy(MINE, os.path.join(d, "kid", "test_school_r3.py"))
    os.makedirs(os.path.join(d, "tmp"))
    return d


ENV = {k: v for k, v in os.environ.items() if not k.startswith(("NOAH_", "KID_"))}
ENV.update(KID_CELL="gru", KID_LEN="7", KID_ORDER="msb", KID_DREAMFRESH="1", KID_EMA="0.999", KID_TASKS="matmul", KID_GROW="24",
           OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1")


def run_test(d, name, failfast=True, timeout=900):
    test, args = TESTS[name]
    env = dict(ENV, TMPDIR=os.path.join(d, "tmp")); t0 = time.time(); lines = []; first_fail = None
    p = subprocess.Popen([sys.executable, test, *args], cwd=d, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True)
    try:
        for ln in p.stdout:
            lines.append(ln.rstrip("\n"))
            if ln.startswith("ПРОВАЛ") and failfast:
                first_fail = ln.strip()[:240]; os.killpg(p.pid, signal.SIGKILL); break
            if time.time() - t0 > timeout:
                first_fail = "ТАЙМАУТ"; os.killpg(p.pid, signal.SIGKILL); break
        p.wait(timeout=60)
    except Exception as e:
        first_fail = f"раннер: {e!r}"
        try: os.killpg(p.pid, signal.SIGKILL)
        except Exception: pass
    passed = p.returncode == 0 and first_fail is None and any(l.startswith("ИТОГ: всё прошло") or l.startswith("ИТОГ:") and "всё прошло" in l for l in lines)
    # test_school_boundary_r2.py печатает свой итог; код возврата — главный признак (как в задании: `|| exit 1`)
    if name == "b2": passed = p.returncode == 0 and first_fail is None
    status = "alive" if passed else "killed"
    if status == "killed" and first_fail is None:
        fl = [l for l in lines if l.startswith("ПРОВАЛ")]
        first_fail = (fl[0][:240] if fl else "падение/код: " + " | ".join(lines[-3:])[:300])
    return {"status": status, "first_fail": first_fail, "sec": round(time.time() - t0, 1), "rc": p.returncode}


def one(m, order, with_mine=False):
    res = {"id": m[0], "file": m[1], "note": m[4]}
    d = make(m[0], m); skip = (m[5] if len(m) > 5 else {}).get("skip", [])
    for name in order:
        if name in skip: res[name] = {"status": "n/a", "why": "тест не читает изменённый файл (grep)"}; continue
        r = run_test(d, name); res[name] = r
        if r["status"] == "killed": break
    res["author"] = "killed" if any(res.get(k, {}).get("status") == "killed" for k in AUTHOR) else "alive"
    if with_mine and os.path.exists(MINE):
        res["mine"] = run_test(d, "mine")
    shutil.rmtree(d, ignore_errors=True)
    return res


def order_for(m):
    hint = m[5].get("order") if len(m) > 5 else None
    if hint: return hint + [t for t in AUTHOR if t not in hint]
    f = m[1]
    if f == "kid/school_read.py": return ["fx", "r2", "b2", "a", "r1", "md"]
    if f == "docs/school/jobs/make_day.py": return ["fx", "md", "a", "r1", "r2", "b2"]
    if f == "docs/school/jobs/school_day.sh": return ["fx", "md", "a", "r1", "r2", "b2"]
    if f == "kid/noah.py": return ["fx", "r1", "a", "r2", "b2", "md"]
    if f == "kid/subjects.py": return ["a", "r1", "r2", "fx", "b2", "md"]
    return list(AUTHOR)


if __name__ == "__main__":
    if "--list" in sys.argv:
        from mutants3 import M
        bad = []
        for m in M:
            t = base(m[1]); c = t.count(m[2])
            if c != 1: bad.append((m[0], c))
        ids = [m[0] for m in M]; dup_ids = sorted({i for i in ids if ids.count(i) > 1})
        print(json.dumps({"mutants": len(M), "by_file": {f: sum(m[1] == f for m in M) for f in sorted({m[1] for m in M})}, "bad": bad, "dup_ids": dup_ids}, ensure_ascii=False))
        sys.exit(1 if bad or dup_ids else 0)
    if "--base" in sys.argv:
        d = make("BASE"); out = {}
        names = AUTHOR + (["mine"] if os.path.exists(MINE) and "--mine" in sys.argv else [])
        for name in names:
            out[name] = run_test(d, name, failfast=False); print(name, json.dumps(out[name], ensure_ascii=False), flush=True)
        shutil.rmtree(d, ignore_errors=True); print(json.dumps(out, ensure_ascii=False)); sys.exit(0)
    from mutants3 import M
    procs = int(sys.argv[sys.argv.index("--procs") + 1]) if "--procs" in sys.argv else 4
    out = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else os.path.join(HERE, "results_author.jsonl")
    with_mine = "--mine" in sys.argv
    ids = [a for a in sys.argv[1:] if re.fullmatch(r"[A-Z]+\d+[a-z]?", a)]
    todo = [m for m in M if not ids or m[0] in ids]
    with ThreadPoolExecutor(procs) as ex:
        for r in ex.map(lambda m: one(m, order_for(m), with_mine), todo):
            open(out, "a").write(json.dumps(r, ensure_ascii=False) + "\n"); print(json.dumps(r, ensure_ascii=False), flush=True)
