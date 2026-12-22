"""Вторая проверка находки 4 р3: четыре мутанта проверяющего, внесённые мной вручную в чистое дерево (git archive HEAD).
Для каждого: проверки заданий (как в make_pilot.py) и его патч р3. Ожидание по находке: проверки заданий проходят, патч — нет."""
import os, subprocess, sys, shutil, json, time
REPO = "/home/user/Neu"; W = "/tmp/claude-0/s/165575337334/scratchpad/reg32r3v/trees"; R3 = REPO + "/reviewer/rounds/2026-12-16_REG32-01_3"
MUT = {
 "E20": ("kid/reg32.py", "T, a, b = numbers(rng, B); X = pad(arm, encode(a, b, T)); Y = truth(a, b)",
         "T, a, b = numbers(rng, B); X = pad(arm, pad(arm, encode(a, b, T))) if arm in MARK else pad(arm, encode(a, b, T)); Y = truth(a, b)"),
 "R45": ("kid/reg32_read.py", 'if any(sol(b) for b in ("base", "base2", "base3")):', 'if any(sol(b) for b in ("base2", "base3")):'),
 "R40": ("kid/reg32_read.py", "if f is not None and fy.get(s) is not None and f <= fy[s] - gap", "if f is not None and fy.get(s) is not None and abs(f - fy[s]) >= gap"),
 "G13": ("experiments/2026-12-16_REG32-01/jobs/make_pilot.py", '{dirs} --mseed {mseed} | tee "$OUT/pilot_sum.txt"', '{dirs} --mseed {mseed} | tee "$OUT/pilot_sum.txt" || true'),
 "NONE": None}
JOBCHK = {"kid/reg32.py": [["kid/reg32.py", "--selftest"], ["kid/test_reg32_r1.py"], ["kid/test_reg32_r2.py"]],
          "kid/reg32_read.py": [["kid/reg32_read.py", "--selftest"], ["kid/test_reg32_read_r1.py"], ["kid/test_reg32_boundary_r1.py"], ["kid/test_reg32_read_r2.py"]],
          "experiments/2026-12-16_REG32-01/jobs/make_pilot.py": [["experiments/2026-12-16_REG32-01/jobs/test_make_pilot_r1.py"], ["experiments/2026-12-16_REG32-01/jobs/test_make_pilot_r2.py"]]}
PATCH = {"kid/reg32.py": "test_reg32_r3.py", "kid/reg32_read.py": "test_reg32_read_r3.py", "experiments/2026-12-16_REG32-01/jobs/make_pilot.py": "test_make_pilot_r3.py"}
env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1")
res = {}
which = sys.argv[1:] or list(MUT)
for name in which:
    t = os.path.join(W, name); shutil.rmtree(t, ignore_errors=True); os.makedirs(t)
    subprocess.run(f"git -C {REPO} archive HEAD kid experiments/2026-12-16_REG32-01 | tar -x -C {t}", shell=True, check=True)
    files = [MUT[name][0]] if MUT[name] else list(JOBCHK)
    if MUT[name]:
        f, old, new = MUT[name]; p = os.path.join(t, f); s = open(p).read(); assert s.count(old) == 1, (name, s.count(old)); open(p, "w").write(s.replace(old, new))
    r = {}
    for f in files:
        jc = []
        for c in JOBCHK[f]:
            # стенды генератора берут корень из своего пути; проверки kid — из cwd/своего пути
            pr = subprocess.run([sys.executable] + c, cwd=t, env=env, capture_output=True, text=True, timeout=900)
            jc.append((" ".join(c), pr.returncode))
        pt = os.path.join(t, "_p3"); os.makedirs(pt, exist_ok=True); shutil.copy(os.path.join(R3, PATCH[f]), pt)
        pr = subprocess.run([sys.executable, os.path.join(pt, PATCH[f]), t], cwd=t, env=env, capture_output=True, text=True, timeout=900)
        r[f] = {"jobchecks": jc, "patch_rc": pr.returncode, "patch_tail": (pr.stdout + pr.stderr).strip().splitlines()[-3:]}
    res[name] = r; print(name, json.dumps(r, ensure_ascii=False), flush=True)
json.dump(res, open(os.path.join(W, "..", "mut4_" + "_".join(which) + ".json"), "w"), ensure_ascii=False, indent=1)
