"""REG32-01 р1, проверяющий (копия из reviewer/rounds/2026-12-16_REG32-01_1; литералы плана обновлены автором по README §5 после р1:
задание C, endmark в B, сводка в hold/, numpy 2.5.5, проверки проверяющего под замком и в заданиях): проверка генератора заданий пилота (experiments/2026-12-16_REG32-01/jobs/make_pilot.py) на стенде.
python3 test_make_pilot_r1.py [<корень с experiments/>]
Стенд — отдельный временный git-репозиторий в _tmp (не репозиторий проекта): заглушки kid/reg32.py и kid/reg32_read.py, прочие файлы
замка, поддельный pip. Задания генератора гоняются bash в сценариях: норма, провал самопроверки, падение жизни, правка каждого
файла замка, нет коммита кода, сводка без одного json, провал самопроверки сводки. Ожидания — литералы README §5:
сиды 90–99; A — base, reg, regshuf, regb; B — base2, think, thinkpre; 1 000 000 шагов; замок — 7 файлов; ветви задания параллельно."""
import json, os, shutil, subprocess, sys
ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
GEN = os.path.join(ROOT, "experiments", "2026-12-16_REG32-01", "jobs", "make_pilot.py")
TMP = os.environ.get("TMPDIR") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "_tmp")
ST = os.path.join(TMP, f"stand_{os.getpid()}"); shutil.rmtree(ST, ignore_errors=True); os.makedirs(ST)
SEEDS = list(range(90, 100)); A = ("base", "reg", "regshuf", "regb"); B = ("base2", "think", "thinkpre", "endmark"); C = ("base3", "reg1", "regshuf1", "regb1")
LOCK7 = {"kid/reg32.py", "kid/reg32_read.py", "kid/gru.py", "kid/kid2.py", "kid/subjects.py", "kid/probe32.py", "kid/tstat.py",
         "kid/construct_gru.py", "kid/test_reg32_r1.py", "kid/test_reg32_read_r1.py", "kid/test_reg32_boundary_r1.py",
         "kid/test_reg32_r2.py", "kid/test_reg32_read_r2.py",
         "kid/test_reg32_r3.py", "kid/test_reg32_read_r3.py", "experiments/2026-12-16_REG32-01/jobs/test_make_pilot_r3.py"}  # README §5 после р1: 11 файлов; копия автора (р2 № 4): + 2 проверки р2 — 13; (р3 № 4): + 3 проверки р3 — 16
STUBT = "import os, sys\nif os.environ.get('STUB_TEST_FAIL') == os.path.basename(__file__): print('ИТОГ: ЕСТЬ ПРОВАЛЫ'); sys.exit(1)\nprint('ИТОГ: всё прошло')\n"
ok = []
def chk(name, cond): ok.append((name, bool(cond)))
def sh(cmd, cwd, env=None, timeout=60):
    return subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, timeout=timeout, shell=isinstance(cmd, str))

STUB32 = r'''import json, os, sys, time
a = sys.argv[1:]
if a[:1] == ["--selftest"]:
    print("✓ заглушка")
    if os.environ.get("STUB_SELFTEST_FAIL"): print("ИТОГ: ЕСТЬ ПРОВАЛЫ"); sys.exit(1)
    print("ИТОГ: всё прошло"); sys.exit(0)
out = a[0]; arm = a[a.index("--arm") + 1]; lo, hi = map(int, a[a.index("--seeds") + 1].split("-")); steps = int(a[a.index("--steps") + 1])
t0 = time.time(); time.sleep(.4)
if os.environ.get("STUB_FAIL_ARM") == arm: sys.exit(3)
os.makedirs(out, exist_ok=True)
for s in range(lo, hi + 1):
    json.dump({"arm": arm, "seed": s, "steps": steps, "argv": a, "omp": os.environ.get("OMP_NUM_THREADS"), "blas": os.environ.get("OPENBLAS_NUM_THREADS"),
               "t0": t0, "t1": time.time()}, open(os.path.join(out, f"{arm}_s{s}.json"), "w"))
print(f"{arm} s{lo}: заглушка")
'''
STUBRD = r'''import json, os, sys
a = sys.argv[1:]
if a[:1] == ["--selftest"]:
    if os.environ.get("STUB_READ_FAIL"): print("ИТОГ: ЕСТЬ ПРОВАЛЫ"); sys.exit(1)
    print("ИТОГ: всё прошло"); sys.exit(0)
json.dump({"argv": a}, open(a[0], "w")); print("сводка: заглушка", len(a) - 1, "папок")
'''
try:
    os.makedirs(os.path.join(ST, "kid")); os.makedirs(os.path.join(ST, "bin"))
    open(os.path.join(ST, "kid", "reg32.py"), "w").write(STUB32); open(os.path.join(ST, "kid", "reg32_read.py"), "w").write(STUBRD)
    for f in LOCK7 - {"kid/reg32.py", "kid/reg32_read.py"}:
        os.makedirs(os.path.dirname(os.path.join(ST, f)), exist_ok=True)  # копия автора (р3 № 4): в замке есть файл из experiments/…/jobs/
        open(os.path.join(ST, f), "w").write(f"# заглушка {f}\n" + (STUBT if "/test_" in f else ""))
    open(os.path.join(ST, "bin", "pip"), "w").write("#!/bin/bash\necho \"$@\" >> \"$PIPLOG\"\nexit 0\n"); os.chmod(os.path.join(ST, "bin", "pip"), 0o755)
    G = ["git", "-c", "user.name=stand", "-c", "user.email=stand@example.invalid", "-c", "core.hooksPath=/dev/null", "-c", "commit.gpgsign=false"]
    assert sh(["git", "init", "-q"], ST).returncode == 0 and sh(G + ["add", "-A"], ST).returncode == 0 and sh(G + ["commit", "-qm", "стенд"], ST).returncode == 0
    CODE = sh(["git", "rev-parse", "HEAD"], ST).stdout.strip()
    ENV = dict(os.environ, PATH=os.path.join(ST, "bin") + os.pathsep + os.environ["PATH"], PYTHONDONTWRITEBYTECODE="1", PIPLOG=os.path.join(ST, "pip.log"))
    ENV.pop("OMP_NUM_THREADS", None); ENV.pop("OPENBLAS_NUM_THREADS", None)
    J = os.path.join(ST, "jobs")
    g = sh([sys.executable, GEN, CODE, J], ROOT)            # без --steps: README §5 — N = 1 000 000
    names = sorted(os.listdir(J)) if os.path.isdir(J) else []
    want = sorted([f"reg32_{j}{s}.sh" for j in "pql" for s in SEEDS] + ["hold"])
    chk("1 генератор: 30 заданий reg32_p90…p99, reg32_q90…q99, reg32_l90…l99 и папка hold со сводкой; все исполняемые", g.returncode == 0 and names == want
        and all(os.access(os.path.join(J, n), os.X_OK) for n in names if n.endswith(".sh")) and os.listdir(os.path.join(J, "hold")) == ["reg32_pilot_sum.sh"]
        and os.access(os.path.join(J, "hold", "reg32_pilot_sum.sh"), os.X_OK))
    shutil.copy(os.path.join(J, "hold", "reg32_pilot_sum.sh"), os.path.join(J, "reg32_pilot_sum.sh"))  # для сценариев сводки ниже
    names = sorted(n for n in os.listdir(J) if n.endswith(".sh")); txt = {n: open(os.path.join(J, n)).read() for n in names}
    lockline = [l for l in txt.get("reg32_p90.sh", "").splitlines() if l.startswith("for f in ")]
    chk("2 замок — ровно 16 файлов кода и проверок README §5 (копия автора: было 11, р2 № 4 — 13, р3 № 4 — 16)", len(lockline) == 1 and set(lockline[0].split(";")[0].split()[3:]) == LOCK7)
    chk("2б numpy закреплён: pip install -q numpy==2.5.5 в каждом задании, другой установки нет", all(t_.count("pip install") == 1 and "pip install -q numpy==2.5.5\n" in t_ for t_ in txt.values()))
    chk("3 у всех заданий set -euo pipefail", all("set -euo pipefail" in t for t in txt.values()))
    g2 = sh([sys.executable, GEN, CODE[:12], os.path.join(ST, "jobs_short")], ROOT)
    chk("4 короткий хеш отвергается (нужен полный)", g2.returncode != 0)

    def job(name, out, env_extra=None):
        os.makedirs(out, exist_ok=True); e = dict(ENV, **(env_extra or {}))
        return sh(["bash", os.path.join(J, name), out], ST, e, timeout=120)
    # норма: задание A сида 93
    o = os.path.join(ST, "gha_out", "reg32_p93"); r = job("reg32_p93.sh", o)
    runs = {f: json.load(open(os.path.join(o, "runs", f))) for f in sorted(os.listdir(os.path.join(o, "runs")))} if os.path.isdir(os.path.join(o, "runs")) else {}
    chk("5 задание A сида 93: код 0; json ветвей base, reg, regshuf, regb сида 93 в runs/, 1 000 000 шагов, без --lam и --H, зерно мерных наборов 3240",
        r.returncode == 0 and sorted(runs) == sorted(f"{a}_s93.json" for a in A) and all(v["steps"] == 1000000 and "--lam" not in v["argv"] and "--H" not in v["argv"]
        and v["argv"][v["argv"].index("--mseed") + 1] == "3240" for v in runs.values()))
    chk("6 потоки BLAS — по одному (OMP и OPENBLAS = 1)", runs and all(v["omp"] == "1" and v["blas"] == "1" for v in runs.values()))
    chk("7 ветви задания идут параллельно (интервалы жизней перекрываются)", runs and max(v["t0"] for v in runs.values()) < min(v["t1"] for v in runs.values()))
    o = os.path.join(ST, "gha_out", "reg32_q95"); r = job("reg32_q95.sh", o)
    runsq = sorted(os.listdir(os.path.join(o, "runs"))) if os.path.isdir(os.path.join(o, "runs")) else []
    chk("8 задание B сида 95: base2, think, thinkpre, endmark", r.returncode == 0 and runsq == sorted(f"{a}_s95.json" for a in B))
    o = os.path.join(ST, "gha_out", "reg32_l96"); r = job("reg32_l96.sh", o)
    runsl = sorted(os.listdir(os.path.join(o, "runs"))) if os.path.isdir(os.path.join(o, "runs")) else []
    chk("8б задание C сида 96: base3, reg1, regshuf1, regb1", r.returncode == 0 and runsl == sorted(f"{a}_s96.json" for a in C))
    o = os.path.join(ST, "gha_out", "x_t1"); r = job("reg32_q94.sh", o, {"STUB_TEST_FAIL": "test_reg32_r1.py"})
    chk("9б провал проверки проверяющего (test_reg32_r1) останавливает задание до жизней", r.returncode != 0 and not os.path.isdir(os.path.join(o, "runs")))
    o = os.path.join(ST, "gha_out", "x_t2"); r = job("reg32_l93.sh", o, {"STUB_TEST_FAIL": "test_reg32_r2.py"})  # копия автора (р2 № 4)
    chk("9в провал проверки проверяющего р2 (test_reg32_r2) останавливает задание до жизней (копия автора)", r.returncode != 0 and not os.path.isdir(os.path.join(o, "runs")))
    o = os.path.join(ST, "gha_out", "x_t3"); r = job("reg32_q94.sh", o, {"STUB_TEST_FAIL": "test_reg32_r3.py"})  # копия автора (р3 № 4)
    chk("9г провал проверки проверяющего р3 (test_reg32_r3) останавливает задание до жизней (копия автора)", r.returncode != 0 and not os.path.isdir(os.path.join(o, "runs")))
    o = os.path.join(ST, "gha_out", "x_self"); r = job("reg32_p90.sh", o, {"STUB_SELFTEST_FAIL": "1"})
    chk("9 провал самопроверки останавливает задание до жизней", r.returncode != 0 and not os.path.isdir(os.path.join(o, "runs")))
    o = os.path.join(ST, "gha_out", "x_fail"); r = job("reg32_p91.sh", o, {"STUB_FAIL_ARM": "reg"})
    chk("10 падение одной жизни — код задания не 0", r.returncode != 0)
    lk = True
    for f in sorted(LOCK7):
        p = os.path.join(ST, f); s0 = open(p).read(); open(p, "a").write("# правка\n")
        o = os.path.join(ST, "gha_out", "x_lock"); shutil.rmtree(o, ignore_errors=True); r = job("reg32_p92.sh", o)
        lk &= r.returncode != 0 and not os.path.isdir(os.path.join(o, "runs")); open(p, "w").write(s0)
    chk("11 правка любого из 7 файлов замка в рабочей копии останавливает задание до жизней", lk)
    p = os.path.join(ST, "kid", "gru.py"); s0 = open(p).read(); open(p, "a").write("# правка после коммита кода\n")
    sh(G + ["commit", "-qam", "правка gru после CODE"], ST)            # HEAD ушёл от CODE, рабочая копия = HEAD
    o = os.path.join(ST, "gha_out", "x_lock2"); r = job("reg32_p92.sh", o)
    chk("11б закоммиченная правка файла замка после коммита кода (HEAD ≠ CODE) останавливает задание", r.returncode != 0 and not os.path.isdir(os.path.join(o, "runs")))
    open(p, "w").write(s0); sh(G + ["commit", "-qam", "возврат gru"], ST)
    sh([sys.executable, GEN, "f" * 40, os.path.join(ST, "jobs_nocode")], ROOT)
    o = os.path.join(ST, "gha_out", "x_nocode"); os.makedirs(o, exist_ok=True)
    r = sh(["bash", os.path.join(ST, "jobs_nocode", "reg32_p90.sh"), o], ST, ENV) if os.path.exists(os.path.join(ST, "jobs_nocode", "reg32_p90.sh")) else None
    chk("12 нет коммита кода — задание остановлено до жизней", r is not None and r.returncode != 0 and not os.path.isdir(os.path.join(o, "runs")))
    # сводка: все 70 json на месте → код 0 и 20 папок; без одного → стоп; провал самопроверки сводки → стоп
    for s in SEEDS:
        for jn, arms in (("p", A), ("q", B), ("l", C)):
            d = os.path.join(ST, "gha_out", f"reg32_{jn}{s}", "runs"); os.makedirs(d, exist_ok=True)
            for a in arms: open(os.path.join(d, f"{a}_s{s}.json"), "w").write("{}")
    o = os.path.join(ST, "gha_out", "reg32_pilot_sum"); r = job("reg32_pilot_sum.sh", o)
    sj = json.load(open(os.path.join(o, "pilot_sum.json"))) if os.path.exists(os.path.join(o, "pilot_sum.json")) else {}
    want_dirs = sorted(f"gha_out/reg32_{jn}{s}/runs" for jn in "pql" for s in SEEDS)
    chk("13 сводка: код 0, все 30 папок runs заданий A, B и C; зерно плана — --mseed 3240 (копия автора, р2 № 9 д)", r.returncode == 0
        and sorted(sj.get("argv", [])[1:-2]) == want_dirs and sj.get("argv", [])[-2:] == ["--mseed", "3240"])  # копия автора: было argv[1:] == папки
    miss = True
    for s, a, jn in ((97, "regb", "p"), (90, "thinkpre", "q"), (99, "base", "p"), (92, "endmark", "q"), (95, "regshuf1", "l")):
        p = os.path.join(ST, "gha_out", f"reg32_{jn}{s}", "runs", f"{a}_s{s}.json"); os.rename(p, p + ".x")
        o = os.path.join(ST, "gha_out", "x_sum"); shutil.rmtree(o, ignore_errors=True); r = job("reg32_pilot_sum.sh", o)
        miss &= r.returncode != 0 and not os.path.exists(os.path.join(o, "pilot_sum.json")); os.rename(p + ".x", p)
    chk("14 сводка без любого одного json (regb s97, thinkpre s90, base s99, endmark s92, regshuf1 s95) — стоп до сводки", miss)
    o = os.path.join(ST, "gha_out", "x_sumself"); r = job("reg32_pilot_sum.sh", o, {"STUB_READ_FAIL": "1"})
    chk("15 провал самопроверки сводки — стоп", r.returncode != 0 and not os.path.exists(os.path.join(o, "pilot_sum.json")))
    tf = True
    for tn in ("test_reg32_read_r1.py", "test_reg32_boundary_r1.py", "test_reg32_read_r2.py", "test_reg32_read_r3.py"):  # копия автора (р2 № 4): + read_r2; (р3 № 4): + read_r3
        o = os.path.join(ST, "gha_out", "x_sumt"); shutil.rmtree(o, ignore_errors=True); r = job("reg32_pilot_sum.sh", o, {"STUB_TEST_FAIL": tn})
        tf &= r.returncode != 0 and not os.path.exists(os.path.join(o, "pilot_sum.json"))
    chk("15б провал проверок проверяющего у сводки (read_r1, boundary, read_r2, read_r3 — копия автора) — стоп", tf)
finally:
    shutil.rmtree(ST, ignore_errors=True)
for nm, v in ok: print(("✓ " if v else "✗ ") + nm)
print("ИТОГ: всё прошло" if all(v for _, v in ok) else "ИТОГ: ЕСТЬ ПРОВАЛЫ"); sys.exit(0 if all(v for _, v in ok) else 1)
