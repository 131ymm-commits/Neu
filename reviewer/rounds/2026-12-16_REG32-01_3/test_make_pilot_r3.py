"""REG32-01 р3, проверяющий: патч к стендам генератора заданий пилота (experiments/2026-12-16_REG32-01/jobs/make_pilot.py) —
то, чего не видят test_make_pilot_r1.py и test_make_pilot_r2.py после правок р2.
python3 test_make_pilot_r3.py [<корень с experiments/>]     (≈ 3 с)
Стенд — как у test_make_pilot_r1.py: отдельный временный git-репозиторий в TMPDIR (не репозиторий проекта), заглушки файлов замка,
поддельный pip. Сценарий: все 120 json на месте, проверки сводки проходят, а сама сводка (kid/reg32_read.py с папками и --mseed)
падает — например, зерно мер жизней не то, что в плане (README §5: «Зерно мер жизней она сверяет с планом»; р2 № 9 д), или нарушен
парный план. Тогда задание сводки должно упасть, а не отчитаться кодом 0 с пустой сводкой.
Убивает мой живой мутант р3 G13 («| tee … || true»: падение сводки не валит задание)."""
import json, os, shutil, subprocess, sys
ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
GEN = os.path.join(ROOT, "experiments", "2026-12-16_REG32-01", "jobs", "make_pilot.py")
TMP = os.environ.get("TMPDIR") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "_tmp")
ST = os.path.join(TMP, f"stand3_{os.getpid()}"); shutil.rmtree(ST, ignore_errors=True); os.makedirs(ST)
SEEDS = list(range(90, 100)); JOBS = {"p": ("base", "reg", "regshuf", "regb"), "q": ("base2", "think", "thinkpre", "endmark"), "l": ("base3", "reg1", "regshuf1", "regb1")}
LOCK = ("kid/reg32.py", "kid/reg32_read.py", "kid/gru.py", "kid/kid2.py", "kid/subjects.py", "kid/probe32.py", "kid/tstat.py", "kid/construct_gru.py",
        "kid/test_reg32_r1.py", "kid/test_reg32_read_r1.py", "kid/test_reg32_boundary_r1.py", "kid/test_reg32_r2.py", "kid/test_reg32_read_r2.py")
STUBT = "print('ИТОГ: всё прошло')\n"
STUBRD = r'''import json, os, sys
a = sys.argv[1:]
if a[:1] == ["--selftest"]: print("ИТОГ: всё прошло"); sys.exit(0)
if os.environ.get("STUB_SUM_FAIL"): print("сводка: AssertionError — зерно мерных наборов жизней 3250, а в плане 3240", file=sys.stderr); sys.exit(1)
json.dump({"argv": a}, open(a[0], "w")); print("сводка: заглушка", len(a) - 1)
'''
ok = []
def chk(name, cond): ok.append((name, bool(cond)))
def sh(cmd, cwd, env=None, timeout=60):
    return subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, timeout=timeout, shell=isinstance(cmd, str))
try:
    os.makedirs(os.path.join(ST, "kid")); os.makedirs(os.path.join(ST, "bin"))
    for f in LOCK: open(os.path.join(ST, f), "w").write(STUBRD if f == "kid/reg32_read.py" else f"# заглушка {f}\n" + (STUBT if "/test_" in f or f == "kid/reg32.py" else ""))
    open(os.path.join(ST, "bin", "pip"), "w").write("#!/bin/bash\nexit 0\n"); os.chmod(os.path.join(ST, "bin", "pip"), 0o755)
    G = ["git", "-c", "user.name=stand", "-c", "user.email=stand@example.invalid", "-c", "core.hooksPath=/dev/null", "-c", "commit.gpgsign=false"]
    assert sh(["git", "init", "-q"], ST).returncode == 0 and sh(G + ["add", "-A"], ST).returncode == 0 and sh(G + ["commit", "-qm", "стенд"], ST).returncode == 0
    CODE = sh(["git", "rev-parse", "HEAD"], ST).stdout.strip()
    ENV = dict(os.environ, PATH=os.path.join(ST, "bin") + os.pathsep + os.environ["PATH"], PYTHONDONTWRITEBYTECODE="1")
    J = os.path.join(ST, "jobs"); g = sh([sys.executable, GEN, CODE, J], ROOT)
    SUM = os.path.join(J, "hold", "reg32_pilot_sum.sh")
    for s in SEEDS:
        for jn, arms in JOBS.items():
            d = os.path.join(ST, "gha_out", f"reg32_{jn}{s}", "runs"); os.makedirs(d, exist_ok=True)
            for a in arms: open(os.path.join(d, f"{a}_s{s}.json"), "w").write("{}")
    def job(out, extra=None):
        os.makedirs(out, exist_ok=True); return sh(["bash", SUM, out], ST, dict(ENV, **(extra or {})), timeout=120)
    o1 = os.path.join(ST, "gha_out", "sum_ok"); r1 = job(o1)
    o2 = os.path.join(ST, "gha_out", "sum_fail"); r2 = job(o2, {"STUB_SUM_FAIL": "1"})
    chk("0 стенд: генератор отработал, сводка при всех json и рабочей заглушке — код 0 и pilot_sum.json", g.returncode == 0 and os.path.exists(SUM)
        and r1.returncode == 0 and os.path.exists(os.path.join(o1, "pilot_sum.json")))
    chk("1 сама сводка упала (код 1; например, зерно мер жизней не то, что в плане) — задание сводки падает (код не 0), а не отчитывается кодом 0",
        r2.returncode != 0 and not os.path.exists(os.path.join(o2, "pilot_sum.json")))
    chk("1б причина падения сводки (её stderr) — в выводе задания, то есть в логе раннера (второй заход р3, мой S11)",
        "зерно мерных наборов жизней 3250" in (r2.stdout + r2.stderr))
finally:
    shutil.rmtree(ST, ignore_errors=True)
for nm, v in ok: print(("✓ " if v else "✗ ") + nm)
print("ИТОГ: всё прошло" if all(v for _, v in ok) else "ИТОГ: ЕСТЬ ПРОВАЛЫ"); sys.exit(0 if all(v for _, v in ok) else 1)
