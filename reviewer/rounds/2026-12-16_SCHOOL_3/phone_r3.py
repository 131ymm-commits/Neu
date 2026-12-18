"""SCHOOL р3, хвосты р2 (№ 13): п. 9 страницы на мозге kid6 (nb = 29 < F = 35) и PH03 против полного kid/test_phone_js.py (п. 4).
Код — из коммита предмета (git show); рабочие копии — в _tmp папки раунда; страницы прежних коммитов (п. 4, page_at) — через обёртку git,
которая пускает только «git -C <копия> show <коммит>:apps/phone/index.html» к репозиторию (чтение).
python3 phone_r3.py --p9                 — п. 9 на kid6: неизменённая страница и мутанты PH02, PH04, PH05 (и мозг конца дня 2 для сравнения)
python3 phone_r3.py --full PH03          — полный test_phone_js.py (без --brain) на мутанте PH03, один раз (до 4 мин процессора)"""
import json, os, shutil, stat, subprocess, sys, time
REPO = "/home/user/Neu"; COMMIT = "34196400b6a8492eec24614ae4abcb5555803ad6"; HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(HERE, "_tmp", "phone"); BIN = os.path.join(HERE, "_tmp", "bin")
FILES = ["apps/phone/index.html", "kid/test_phone_js.py", "kid/phone_harness.js", "kid/export_phone2.py", "kid/kid2.py", "kid/gru.py", "kid/dup.py",
         "kid/noah.py", "kid/subjects.py"]
P = "apps/phone/index.html"
M = {"PH02": (P, "if(st<Math.min(F,S.nb)-1&&", "if(st<Math.min(F,S.nb)&&", "урок открывается за пределом знаний мозга"),
     "PH03": (P, "const pick=()=>{if(r()<.6)return st;", "const pick=()=>{if(r()<.4)return st;", "доля «нового» на телефоне 0,4"),
     "PH04": (P, "S.nb=S.nb||(own?", "S.nb=F||(own?", "nb всегда — число задач страницы"),
     "PH05": (P, "nb:S.nb,H,p", "H,p", "nb не сохраняется")}
DATA = ["gha_out/school_d02/state/state.npz", "gha_out/school_d02/state/meta.json", "gha_out/kid6_grow/state/state.npz", "gha_out/kid6_grow/state/meta.json"]


def show(path, commit=COMMIT):
    return subprocess.run(["git", "--no-optional-locks", "-C", REPO, "show", f"{commit}:{path}"], check=True, capture_output=True, text=True).stdout


def git_wrapper():
    os.makedirs(BIN, exist_ok=True); g = os.path.join(BIN, "git")
    open(g, "w").write("#!/bin/bash\n# только чтение: git -C <любая папка> show <коммит>:apps/phone/index.html → репозиторий\n"
                       'if [ "$1" = "-C" ] && [ "$3" = "show" ] && [[ "$4" =~ ^[0-9a-f]{7,40}:apps/phone/index\\.html$ ]]; then\n'
                       f'  exec /usr/bin/git --no-optional-locks -C {REPO} show "$4"\nfi\necho "обёртка git: запрещено $*" >&2; exit 2\n')
    os.chmod(g, os.stat(g).st_mode | stat.S_IEXEC)


def make(mid, mut=None):
    d = os.path.join(WORK, mid); shutil.rmtree(d, ignore_errors=True)
    for f in FILES + DATA: os.makedirs(os.path.dirname(os.path.join(d, f)), exist_ok=True)
    for f in FILES:
        t = show(f)
        if mut and f == mut[0]:
            assert t.count(mut[1]) == 1, (mid, t.count(mut[1])); t = t.replace(mut[1], mut[2])
        open(os.path.join(d, f), "w").write(t)
    for f in DATA: shutil.copy(os.path.join(REPO, f), os.path.join(d, f))
    os.makedirs(os.path.join(d, "tmp")); return d


def env(d):
    e = {k: v for k, v in os.environ.items() if not k.startswith(("NOAH_", "KID_"))}
    e.update(NOAH_SUBJ="1", OMP_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1", TMPDIR=os.path.join(d, "tmp"), PATH=BIN + ":" + os.environ["PATH"]); return e


def p9(d, brain):
    code = "import sys, json; sys.path.insert(0, 'kid'); import test_phone_js as T; print(json.dumps(T.real_brain(sys.argv[1]), ensure_ascii=False))"
    t0 = time.process_time(); w0 = time.time()
    r = subprocess.run([sys.executable, "-c", code, brain], cwd=d, env=env(d), capture_output=True, text=True, timeout=900)
    ch = os.times(); return {"rc": r.returncode, "wall": round(time.time() - w0, 1), "tail": (r.stdout[-400:] + " | " + r.stderr[-500:]).replace("\n", " ")}


if __name__ == "__main__":
    git_wrapper(); out = os.path.join(HERE, "results_phone_r3.jsonl")
    if "--p9" in sys.argv:
        for mid in ("BASE", "PH02", "PH04", "PH05"):
            d = make(mid, M.get(mid))
            for brain in ("gha_out/kid6_grow/state",) + (("gha_out/school_d02/state",) if mid == "BASE" else ()):
                r = p9(d, brain); r.update(id=mid, brain=brain, test="п. 9 (real_brain)", status=("passes" if mid == "BASE" else "alive") if r["rc"] == 0 else ("FAILS" if mid == "BASE" else "killed"))
                open(out, "a").write(json.dumps(r, ensure_ascii=False) + "\n"); print(json.dumps(r, ensure_ascii=False), flush=True)
            shutil.rmtree(d, ignore_errors=True)
    if "--full" in sys.argv:
        mid = sys.argv[sys.argv.index("--full") + 1]; d = make(mid, M[mid]); w0 = time.time()
        r = subprocess.run([sys.executable, "kid/test_phone_js.py"], cwd=d, env=env(d), capture_output=True, text=True, timeout=900)
        res = {"id": mid, "test": "полный test_phone_js.py (п. 1–8)", "rc": r.returncode, "wall": round(time.time() - w0, 1), "status": "alive" if r.returncode == 0 else "killed",
               "tail": (r.stdout[-300:] + " | " + r.stderr[-700:]).replace("\n", " ")}
        open(out, "a").write(json.dumps(res, ensure_ascii=False) + "\n"); print(json.dumps(res, ensure_ascii=False), flush=True)
        shutil.rmtree(d, ignore_errors=True)
