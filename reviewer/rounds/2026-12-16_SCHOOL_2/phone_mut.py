"""Мутанты страницы телефона против kid/test_phone_js.py --brain (Г5 на самом мозге, README §8.9). SCHOOL р2.
Код — из коммита предмета; работ-копия вне репозитория; страница прежних коммитов (п. 4) — через обёртку git (только чтение).
python3 phone_mut.py --base | --run [id ...]   (мозг — конец дня 2, gha_out/school_d02/state; NOAH_SUBJ=1)"""
import json, os, shutil, subprocess, sys, time
REPO = "/home/user/Neu"; COMMIT = "274798af6fc633d6062bd5f2ea9f070c34535fa0"
WORK = "/tmp/claude-0/s/165575337334/scratchpad/rv2/phone"; BIN = "/tmp/claude-0/s/165575337334/scratchpad/rv2/bin"
HERE = os.path.dirname(os.path.abspath(__file__))
FILES = ["apps/phone/index.html", "kid/test_phone_js.py", "kid/phone_harness.js", "kid/export_phone2.py", "kid/kid2.py", "kid/gru.py", "kid/dup.py",
         "kid/noah.py", "kid/subjects.py"]
P = "apps/phone/index.html"
# (id, файл, было, стало, что ломает)
M = [
 ("PH01", P, "BRAIN.w.Wz.s[0]-20:F", "BRAIN.w.Wz.s[0]-21:F", "число задач мозга на единицу меньше"),
 ("PH02", P, "if(st<Math.min(F,S.nb)-1&&", "if(st<Math.min(F,S.nb)&&", "урок открывается за пределом знаний мозга"),
 ("PH03", P, "const pick=()=>{if(r()<.6)return st;", "const pick=()=>{if(r()<.4)return st;", "доля «нового» на телефоне 0,4"),
 ("PH04", P, "S.nb=S.nb||(own?", "S.nb=F||(own?", "nb всегда — число задач страницы"),
 ("PH05", P, "nb:S.nb,H,p", "H,p", "nb не сохраняется"),
]
def base(path):
    return subprocess.run(["git", "--no-optional-locks", "-C", REPO, "show", f"{COMMIT}:{path}"], check=True, capture_output=True, text=True).stdout
def make(mid, mut=None):
    d = os.path.join(WORK, mid); shutil.rmtree(d, ignore_errors=True)
    for f in FILES:
        os.makedirs(os.path.join(d, os.path.dirname(f)), exist_ok=True); t = base(f)
        if mut and f == mut[1]:
            assert t.count(mut[2]) == 1, (mid, t.count(mut[2])); t = t.replace(mut[2], mut[3])
        open(os.path.join(d, f), "w").write(t)
    os.makedirs(os.path.join(d, "gha_out"), exist_ok=True)
    os.symlink(os.path.join(REPO, "gha_out", "school_d02"), os.path.join(d, "gha_out", "school_d02"))
    os.symlink(os.path.join(REPO, "gha_out", "kid6_grow"), os.path.join(d, "gha_out", "kid6_grow"))
    os.makedirs(os.path.join(d, "tmp")); return d
def run(d, brain="gha_out/school_d02/state"):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("NOAH_", "KID_"))}
    env.update(NOAH_SUBJ="1", OMP_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1", TMPDIR=os.path.join(d, "tmp"), PATH=BIN + ":" + os.environ["PATH"])
    # только п. 9 (real_brain) — новый код раунда; полный тест идёт 168 с, больше моего предела в 2 минуты (база полного — в phone_base.log)
    code = "import sys, json; sys.path.insert(0, 'kid'); import test_phone_js as T; print(json.dumps(T.real_brain(sys.argv[1]), ensure_ascii=False))"
    t0 = time.time(); r = subprocess.run([sys.executable, "-c", code, brain], cwd=d, env=env, capture_output=True, text=True, timeout=900)
    return {"rc": r.returncode, "sec": round(time.time() - t0, 1), "tail": (r.stdout[-300:] + " | " + r.stderr[-400:]).replace("\n", " ")}
if __name__ == "__main__":
    if "--list" in sys.argv:
        print([(m[0], base(m[1]).count(m[2])) for m in M]); sys.exit(0)
    if "--base" in sys.argv:
        d = make("BASE"); print(json.dumps({"d02": run(d), "kid6": run(d, "gha_out/kid6_grow/state")}, ensure_ascii=False)); sys.exit(0)
    ids = [a for a in sys.argv[1:] if a.startswith("PH")]
    for m in M:
        if ids and m[0] not in ids: continue
        d = make(m[0], m); r = run(d); r.update(id=m[0], note=m[4], status="alive" if r["rc"] == 0 else "killed")
        open(os.path.join(HERE, "results_phone.jsonl"), "a").write(json.dumps(r, ensure_ascii=False) + "\n"); print(json.dumps(r, ensure_ascii=False), flush=True)
        shutil.rmtree(d, ignore_errors=True)
