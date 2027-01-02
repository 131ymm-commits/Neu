"""REG32-01 р3, проверяющий: патч к стендам генератора заданий пилота (experiments/2026-12-16_REG32-01/jobs/make_pilot.py) —
то, чего не видят test_make_pilot_r1.py и test_make_pilot_r2.py после правок р2.
python3 test_make_pilot_r3.py [<корень с experiments/>]     (≈ 3 с)
Стенд — как у test_make_pilot_r1.py: отдельный временный git-репозиторий в TMPDIR (не репозиторий проекта), заглушки файлов замка,
поддельный pip. Сценарий: все 120 json на месте, проверки сводки проходят, а сама сводка (kid/reg32_read.py с папками и --mseed)
падает — например, зерно мер жизней не то, что в плане (README §5: «Зерно мер жизней она сверяет с планом»; р2 № 9 д), или нарушен
парный план. Тогда задание сводки должно упасть, а не отчитаться кодом 0 с пустой сводкой.
Убивает мой живой мутант р3 G13 («| tee … || true»: падение сводки не валит задание).
Копия автора (16.12.2026, после вердиктов р3): замок — 16 файлов (р3 № 4), заглушки — с папками; правки помечены «копия автора».
Р4 проверяющего: проверка 2б — мой живой мутант K10 (machines.txt не в логе раннера).
Копия автора (16.12.2026, после вердиктов р4): патч р4 проверяющего (reviewer/rounds/2026-12-16_REG32-01_4/patch/) внесён без изменений."""
import json, os, shutil, subprocess, sys
ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
GEN = os.path.join(ROOT, "experiments", "2026-12-16_REG32-01", "jobs", "make_pilot.py")
TMP = os.environ.get("TMPDIR") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "_tmp")
ST = os.path.join(TMP, f"stand3_{os.getpid()}"); shutil.rmtree(ST, ignore_errors=True); os.makedirs(ST)
SEEDS = list(range(90, 100)); JOBS = {"p": ("base", "reg", "regshuf", "regb"), "q": ("base2", "think", "thinkpre", "endmark"), "l": ("base3", "reg1", "regshuf1", "regb1")}
LOCK = ("kid/reg32.py", "kid/reg32_read.py", "kid/gru.py", "kid/kid2.py", "kid/subjects.py", "kid/probe32.py", "kid/tstat.py", "kid/construct_gru.py",
        "kid/test_reg32_r1.py", "kid/test_reg32_read_r1.py", "kid/test_reg32_boundary_r1.py", "kid/test_reg32_r2.py", "kid/test_reg32_read_r2.py",
        "kid/test_reg32_r3.py", "kid/test_reg32_read_r3.py", "experiments/2026-12-16_REG32-01/jobs/test_make_pilot_r3.py")  # копия автора: замок — 16 (р3 № 4)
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
    for f in LOCK:
        os.makedirs(os.path.dirname(os.path.join(ST, f)), exist_ok=True)  # копия автора: в замке есть файл из experiments/…/jobs/
        open(os.path.join(ST, f), "w").write(STUBRD if f == "kid/reg32_read.py" else f"# заглушка {f}\n" + (STUBT if "/test_" in f or f == "kid/reg32.py" else ""))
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
    open(os.path.join(ST, "gha_out", "reg32_q93", "revision.txt"), "w").write("numpy 2.5.5\nModel name: ЗАГЛУШКА-ПРОЦ 9000\n")  # копия автора: проверка 2 (р3 № 8)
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
    mt = open(os.path.join(o1, "machines.txt")).read().splitlines() if os.path.exists(os.path.join(o1, "machines.txt")) else []
    chk("2 (копия автора, р3 № 8) задание сводки пишет machines.txt: 30 строк, по одной на задание; у reg32_q93 — модель из revision.txt, у прочих — «не записан»",
        len(mt) == 30 and "reg32_q93: Model name: ЗАГЛУШКА-ПРОЦ 9000" in mt and sum("процессор не записан" in l for l in mt) == 29
        and sorted(l.split(":")[0] for l in mt) == sorted(f"reg32_{j}{s}" for j in JOBS for s in SEEDS))
    chk("2б (р4 проверяющего, мой K10) строки machines.txt — и в выводе задания сводки (лог раннера), а не только в файле",
        "reg32_q93: Model name: ЗАГЛУШКА-ПРОЦ 9000" in r1.stdout and "reg32_p90: процессор не записан" in r1.stdout)
finally:
    shutil.rmtree(ST, ignore_errors=True)
for nm, v in ok: print(("✓ " if v else "✗ ") + nm)
print("ИТОГ: всё прошло" if all(v for _, v in ok) else "ИТОГ: ЕСТЬ ПРОВАЛЫ"); sys.exit(0 if all(v for _, v in ok) else 1)
