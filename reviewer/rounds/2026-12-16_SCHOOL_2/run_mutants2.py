"""Раннер мутантов SCHOOL р2. Код — из коммита предмета (git show <commit>:путь), мутант — копия в рабочей папке вне репозитория.
python3 run_mutants2.py --list                         — «было» входит ровно один раз в файл коммита предмета
python3 run_mutants2.py --base                          — самопроверки автора на неизменённом коде (время, «всё прошло»)
python3 run_mutants2.py --run [--procs 3] [--out results.jsonl] [--tests a,r1,mine] [id ...]
Самопроверка автора дня — две: kid/test_noah.py (a) и kid/test_noah_r1.py (r1); обе идут в каждом учебном дне (шаблон school_day.sh,
строки 17 и 19). Мутант убит, если его убивает хотя бы одна. Тесты идут до первого «ПРОВАЛ» (группа процессов снимается).
Вырезки ради времени (довод — в docstring функций): для мутантов school_read.py из test_noah.py вырезан раздел 4 (school_read там не
исполняется); из test_noah_r1.py для мутантов school_read.py оставлены только разделы, где school_read исполняется (J0, I, D, J, J2, E, E2, F2);
для мутантов noah.py с путём NOAH_FINAL test_noah_r1.py не нужен: он снимает NOAH_* и NOAH_FINAL не ставит нигде (проверено grep).
mine — мой патч test_noah_r2.py (второй заход)."""
import json, os, re, shutil, signal, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
REPO = "/home/user/Neu"; COMMIT = "274798af6fc633d6062bd5f2ea9f070c34535fa0"
WORK = os.environ.get("MUT_WORK", "/tmp/claude-0/s/165575337334/scratchpad/rv2/mut")
FILES = ["kid/noah.py", "kid/kid2.py", "kid/gru.py", "kid/dup.py", "kid/subjects.py", "kid/school_read.py", "kid/test_noah.py", "kid/test_noah_r1.py",
         "kid/ladder.py"]
MINE = os.path.join(HERE, "test_noah_r2.py")


def base(path):
    return subprocess.run(["git", "--no-optional-locks", "-C", REPO, "show", f"{COMMIT}:{path}"], check=True, capture_output=True, text=True).stdout


def make(mid, mut=None, extra=None):
    d = os.path.join(WORK, mid); shutil.rmtree(d, ignore_errors=True); os.makedirs(os.path.join(d, "kid")); os.makedirs(os.path.join(d, "gha_out"))
    for g in ("kid6_grow", "school_d01", "school_d02", "school_d01_v2"):
        os.symlink(os.path.join(REPO, "gha_out", g), os.path.join(d, "gha_out", g))
    for f in FILES:
        t = base(f)
        if mut and f == mut[1]:
            assert t.count(mut[2]) == 1, (mid, t.count(mut[2])); t = t.replace(mut[2], mut[3])
        if extra and f in extra: t = extra[f](t)
        open(os.path.join(d, f), "w").write(t)
    if os.path.exists(MINE): shutil.copy(MINE, os.path.join(d, "kid", "test_noah_r2.py"))
    os.makedirs(os.path.join(d, "tmp"))
    return d


ENV = {k: v for k, v in os.environ.items() if not k.startswith(("NOAH_", "KID_"))}
ENV.update(KID_CELL="gru", KID_LEN="7", KID_ORDER="msb", KID_DREAMFRESH="1", KID_EMA="0.999", KID_TASKS="matmul", KID_GROW="24",
           OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1")


def run_test(d, test, args=(), timeout=600):
    env = dict(ENV, TMPDIR=os.path.join(d, "tmp")); t0 = time.time(); lines = []; first_fail = None
    p = subprocess.Popen([sys.executable, test, *args], cwd=d, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True)
    try:
        for ln in p.stdout:
            lines.append(ln.rstrip("\n"))
            if ln.startswith("ПРОВАЛ"):
                first_fail = ln.strip()[:240]; os.killpg(p.pid, signal.SIGKILL); break
            if time.time() - t0 > timeout:
                first_fail = "ТАЙМАУТ"; os.killpg(p.pid, signal.SIGKILL); break
        p.wait(timeout=30)
    except Exception as e:
        first_fail = f"раннер: {e!r}"
        try: os.killpg(p.pid, signal.SIGKILL)
        except Exception: pass
    passed = any(l.startswith("ИТОГ: всё прошло") for l in lines)
    status = "alive" if passed and first_fail is None else "killed"
    if status == "killed" and first_fail is None: first_fail = "падение: " + " | ".join(lines[-3:])[:300]
    return {"status": status, "first_fail": first_fail, "sec": round(time.time() - t0, 1)}


def cut_s4(t):
    """test_noah.py для мутантов school_read.py: раздел 4 (noah против kid2, подпроцессы noah.py/kid2.py) school_read не исполняет."""
    a = t.index('r1 = life("kid2.py", 3'); b = t.index('S1 = {"NOAH_SUBJ": "1"')
    return t[:a] + t[b:]


def cut_r1_school(t):
    """test_noah_r1.py для мутантов school_read.py: оставить разделы, где school_read исполняется (J0, I, D, J, J2, E, E2, F2).
    Вырезаются B, C (add_fresh, grow_more — без school_read), F (отказы роста — без school_read), G, G2, H (жизни noah против kid2)."""
    def drop(t, a_mark, b_mark):
        a = t.index(a_mark); b = t.index(b_mark); return t[:a] + t[b:]
    t = drop(t, "# B. add_fresh на настоящих формах", "# J0. сводка")
    t = drop(t, "# G. ветвь открытия урока", "shutil.rmtree(tmp, ignore_errors=True)\nprint(\"ИТОГ:\"")
    return t


def one(m, tests):
    res = {"id": m[0], "file": m[1], "note": m[4]}
    for name in tests:
        if name == "r1" and m[1] == "kid/noah.py" and m[5].get("final_only"):
            res["r1"] = {"status": "n/a", "why": "test_noah_r1 не ставит NOAH_FINAL"}; continue
        extra = {}
        if name == "a" and m[1] == "kid/school_read.py": extra["kid/test_noah.py"] = cut_s4
        if name == "r1" and m[1] == "kid/school_read.py": extra["kid/test_noah_r1.py"] = cut_r1_school
        d = make(m[0], m, extra)
        test = {"a": "kid/test_noah.py", "r1": "kid/test_noah_r1.py", "mine": "kid/test_noah_r2.py"}[name]
        r = run_test(d, test); r["cut"] = bool(extra); res[name] = r   # r1 без --all: до первого провала
        shutil.rmtree(d, ignore_errors=True)
        if r["status"] == "killed" and name != "mine": break   # убит самопроверкой автора — дальше не нужно
    res["author"] = "killed" if any(res.get(k, {}).get("status") == "killed" for k in ("a", "r1")) else "alive"
    return res


if __name__ == "__main__":
    from mutants2 import M
    if "--list" in sys.argv:
        bad = []
        for m in M:
            t = base(m[1]); c = t.count(m[2])
            if c != 1: bad.append((m[0], c))
        ids = [m[0] for m in M]; dup_ids = sorted({i for i in ids if ids.count(i) > 1})
        print(json.dumps({"mutants": len(M), "by_file": {f: sum(m[1] == f for m in M) for f in sorted({m[1] for m in M})}, "bad": bad, "dup_ids": dup_ids}, ensure_ascii=False))
        sys.exit(1 if bad or dup_ids else 0)
    if "--base" in sys.argv:
        d = make("BASE"); out = {}
        for name, test, args in (("a", "kid/test_noah.py", ()), ("r1", "kid/test_noah_r1.py", ("--all",))):
            out[name] = run_test(d, test, args)
        if os.path.exists(MINE): out["mine"] = run_test(d, "kid/test_noah_r2.py")
        shutil.rmtree(d, ignore_errors=True); print(json.dumps(out, ensure_ascii=False)); sys.exit(0)
    procs = int(sys.argv[sys.argv.index("--procs") + 1]) if "--procs" in sys.argv else 3
    out = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else os.path.join(HERE, "results_author.jsonl")
    tests = sys.argv[sys.argv.index("--tests") + 1].split(",") if "--tests" in sys.argv else ["a", "r1"]
    ids = [a for a in sys.argv[1:] if re.fullmatch(r"[A-Z]+\d+[a-z]?", a)]
    todo = [m for m in M if not ids or m[0] in ids]
    with ThreadPoolExecutor(procs) as ex:
        for r in ex.map(lambda m: one(m, tests), todo):
            open(out, "a").write(json.dumps(r, ensure_ascii=False) + "\n"); print(json.dumps(r, ensure_ascii=False), flush=True)
