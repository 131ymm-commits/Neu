"""Раннер мутантов SCHOOL р1. Код — из коммита предмета (git show <commit>:путь), мутант — копия в рабочей папке вне репозитория.
python3 run_mutants.py --list                    — проверка: «было» входит ровно один раз
python3 run_mutants.py --run [--procs 3] [--test kid/test_noah.py] [--out results.jsonl] [id ...]
Тест идёт до первого «ПРОВАЛ» (процесс и его подпроцессы снимаются группой) — мутант убит; «ИТОГ: всё прошло» — жив;
выход без строки ИТОГ — убит падением. Окружение — как в gha_par/school_d01.sh (строка 13)."""
import json, os, shutil, signal, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from mutants import M
REPO = "/home/user/Neu"; COMMIT = "e044474bd0e9243a315a1550a029e1249442f50c"
WORK = os.environ.get("MUT_WORK", "/tmp/claude-0/s/165575337334/scratchpad/mut")
FILES = ["kid/noah.py", "kid/kid2.py", "kid/gru.py", "kid/dup.py", "kid/subjects.py", "kid/school_read.py", "kid/test_noah.py", "kid/ladder.py"]


def base(path):
    return subprocess.run(["git", "--no-optional-locks", "-C", REPO, "show", f"{COMMIT}:{path}"], check=True, capture_output=True, text=True).stdout


def make(mid, mut=None, extra=None):
    d = os.path.join(WORK, mid); shutil.rmtree(d, ignore_errors=True); os.makedirs(os.path.join(d, "kid")); os.makedirs(os.path.join(d, "gha_out"))
    os.symlink(os.path.join(REPO, "gha_out", "kid6_grow"), os.path.join(d, "gha_out", "kid6_grow"))
    for f in FILES:
        t = base(f)
        if mut and f == mut[1]:
            assert t.count(mut[2]) == 1, (mid, t.count(mut[2])); t = t.replace(mut[2], mut[3])
        if extra and f in extra: t = extra[f](t)
        open(os.path.join(d, f), "w").write(t)
    os.makedirs(os.path.join(d, "tmp"))
    return d


ENV = dict(os.environ, KID_CELL="gru", KID_LEN="7", KID_ORDER="msb", KID_DREAMFRESH="1", KID_EMA="0.999", KID_TASKS="matmul", KID_GROW="24",
           OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1")
for k in ("NOAH_SUBJ", "NOAH_GROWS"): ENV.pop(k, None)


def run_test(d, test, timeout=420):
    env = dict(ENV, TMPDIR=os.path.join(d, "tmp")); t0 = time.time(); lines = []; first_fail = None
    p = subprocess.Popen([sys.executable, test], cwd=d, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True)
    try:
        for ln in p.stdout:
            lines.append(ln.rstrip("\n"))
            if ln.startswith("ПРОВАЛ"):
                first_fail = ln.strip()[:200]; os.killpg(p.pid, signal.SIGKILL); break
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
    """Для мутантов kid/school_read.py: раздел 4 самопроверки (noah против kid2, подпроцессы без school_read) на исход не влияет —
    school_read.py впервые исполняется в разделе 7; раздел 4 вырезается ради времени. Разделы 1–3, 5–7 — как есть."""
    a = t.index('r1 = life("kid2.py", 3'); b = t.index('S1 = {"NOAH_SUBJ": "1"')
    return t[:a] + t[b:]


def one(m, test):
    extra = {"kid/test_noah.py": cut_s4} if m[1] == "kid/school_read.py" else None
    d = make(m[0], m, extra); r = run_test(d, test); r.update(id=m[0], file=m[1], note=m[4], cut_s4=bool(extra)); shutil.rmtree(d, ignore_errors=True)
    return r


if __name__ == "__main__":
    if "--list" in sys.argv:
        bad = []
        for m in M:
            t = base(m[1]); c = t.count(m[2])
            if c != 1: bad.append((m[0], c))
        ids = [m[0] for m in M]; dup_ids = sorted({i for i in ids if ids.count(i) > 1})
        print(json.dumps({"mutants": len(M), "by_file": {f: sum(m[1] == f for m in M) for f in sorted({m[1] for m in M})}, "bad": bad, "dup_ids": dup_ids}, ensure_ascii=False))
        sys.exit(1 if bad or dup_ids else 0)
    procs = int(sys.argv[sys.argv.index("--procs") + 1]) if "--procs" in sys.argv else 3
    test = sys.argv[sys.argv.index("--test") + 1] if "--test" in sys.argv else "kid/test_noah.py"
    out = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else os.path.join(HERE, "results_author_test.jsonl")
    skip = {"--procs", "--test", "--out"}; args = sys.argv[2:]; ids = []
    i = 0
    while i < len(args):
        if args[i] in skip: i += 2; continue
        ids.append(args[i]); i += 1
    sel = [m for m in M if not ids or m[0] in ids]
    os.makedirs(WORK, exist_ok=True)
    with ThreadPoolExecutor(procs) as ex, open(out, "a") as fo:
        for r in ex.map(lambda m: one(m, test), sel):
            fo.write(json.dumps(r, ensure_ascii=False) + "\n"); fo.flush(); print(r["id"], r["status"], r["sec"], (r["first_fail"] or "")[:90], flush=True)
