"""REG32-01 р2, проверяющий: патч к стенду генератора (jobs/test_make_pilot_r1.py проверяет вызов жизней только у задания A сида 93).
python3 test_make_pilot_r2.py [<корень с experiments/>]     (≈ 10 с)
Стенд — временный git-репозиторий: заглушки kid/reg32.py (пишет json с argv, без сна) и прочих файлов замка, поддельный pip.
Гоняет все 30 заданий сидов и сверяет КАЖДЫЙ вызов жизни с литералами README §5: ветви своего задания, сид задания,
1 000 000 шагов, зерно мер 3240, без --lam и --H (λ 0,3 — по умолчанию, у reg1, regshuf1, regb1 — ARM_LAM), H 210 по умолчанию.
Убивает мои живые мутанты р2: P21 (B и C — другое число шагов), P22 (C — другое зерно мер)."""
import json, os, shutil, subprocess, sys
ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
GEN = os.path.join(ROOT, "experiments", "2026-12-16_REG32-01", "jobs", "make_pilot.py")
TMP = os.environ.get("TMPDIR") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "_tmp")
ST = os.path.join(TMP, f"stand2_{os.getpid()}"); shutil.rmtree(ST, ignore_errors=True); os.makedirs(ST)
JOBS = {"p": ("base", "reg", "regshuf", "regb"), "q": ("base2", "think", "thinkpre", "endmark"), "l": ("base3", "reg1", "regshuf1", "regb1")}  # README §5
LOCK = ("kid/reg32.py", "kid/reg32_read.py", "kid/gru.py", "kid/kid2.py", "kid/subjects.py", "kid/probe32.py", "kid/tstat.py",
        "kid/construct_gru.py", "kid/test_reg32_r1.py", "kid/test_reg32_read_r1.py", "kid/test_reg32_boundary_r1.py",
        "kid/test_reg32_r2.py", "kid/test_reg32_read_r2.py",
        "kid/test_reg32_r3.py", "kid/test_reg32_read_r3.py", "experiments/2026-12-16_REG32-01/jobs/test_make_pilot_r3.py")  # копия автора (р2 № 4): замок — 13 файлов; (р3 № 4) — 16
STUB = r'''import json, os, sys
a = sys.argv[1:]
if a[:1] == ["--selftest"]: print("ИТОГ: всё прошло"); sys.exit(0)
out = a[0]; arm = a[a.index("--arm") + 1]; lo, hi = map(int, a[a.index("--seeds") + 1].split("-")); os.makedirs(out, exist_ok=True)
for s in range(lo, hi + 1): json.dump({"arm": arm, "seed": s, "argv": a}, open(os.path.join(out, f"{arm}_s{s}.json"), "w"))
'''
OKT = "print('ИТОГ: всё прошло')\n"
ok = []
def chk(name, cond): ok.append((name, bool(cond)))
def sh(cmd, cwd, env=None, timeout=60):
    return subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, timeout=timeout, shell=isinstance(cmd, str))
try:
    os.makedirs(os.path.join(ST, "kid")); os.makedirs(os.path.join(ST, "bin"))
    for f in LOCK:
        os.makedirs(os.path.dirname(os.path.join(ST, f)), exist_ok=True)  # копия автора (р3 № 4): в замке есть файл из experiments/…/jobs/
        open(os.path.join(ST, f), "w").write(STUB if f == "kid/reg32.py" else (OKT if "test_" in f else "# заглушка\n"))
    open(os.path.join(ST, "bin", "pip"), "w").write("#!/bin/bash\nexit 0\n"); os.chmod(os.path.join(ST, "bin", "pip"), 0o755)
    G = ["git", "-c", "user.name=stand", "-c", "user.email=stand@example.invalid", "-c", "core.hooksPath=/dev/null", "-c", "commit.gpgsign=false"]
    assert sh(["git", "init", "-q"], ST).returncode == 0 and sh(G + ["add", "-A"], ST).returncode == 0 and sh(G + ["commit", "-qm", "стенд"], ST).returncode == 0
    CODE = sh(["git", "rev-parse", "HEAD"], ST).stdout.strip()
    ENV = dict(os.environ, PATH=os.path.join(ST, "bin") + os.pathsep + os.environ["PATH"], PYTHONDONTWRITEBYTECODE="1")
    J = os.path.join(ST, "jobs"); g = sh([sys.executable, GEN, CODE, J], ROOT)   # без --steps и --mseed: README §5 — 1 000 000 и 3240
    bad = []
    for j, arms in JOBS.items():
        for s in range(90, 100):
            o = os.path.join(ST, "gha_out", f"reg32_{j}{s}"); os.makedirs(o, exist_ok=True)
            r = sh(["bash", os.path.join(J, f"reg32_{j}{s}.sh"), o], ST, ENV, timeout=60)
            d = os.path.join(o, "runs"); fs = sorted(os.listdir(d)) if os.path.isdir(d) else []
            if r.returncode != 0 or fs != sorted(f"{a}_s{s}.json" for a in arms): bad.append((j, s, "состав", r.returncode, fs)); continue
            for a in arms:
                v = json.load(open(os.path.join(d, f"{a}_s{s}.json")))["argv"]
                want = {"--arm": a, "--seeds": f"{s}-{s}", "--steps": "1000000", "--mseed": "3240"}
                keys = [x for x in v if x.startswith("--")]
                if sorted(keys) != sorted(want) or any(v[v.index(k) + 1] != w for k, w in want.items()): bad.append((j, s, a, v))
    chk("1 генератор отработал (полный хеш, без --steps и --mseed)", g.returncode == 0)
    chk("2 все 30 заданий: ветви своего задания и сида; у каждой жизни ровно --arm, --seeds s-s, --steps 1000000, --mseed 3240 (без --lam и --H)",
        not bad)
    if bad: print("расхождения:", bad[:4])
finally:
    shutil.rmtree(ST, ignore_errors=True)
for nm, v in ok: print(("✓ " if v else "✗ ") + nm)
print("ИТОГ: всё прошло" if all(v for _, v in ok) else "ИТОГ: ЕСТЬ ПРОВАЛЫ"); sys.exit(0 if all(v for _, v in ok) else 1)
