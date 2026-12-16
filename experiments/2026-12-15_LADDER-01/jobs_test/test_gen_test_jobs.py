"""Стенд генератора заданий LADDER-01 — копия стенда проверяющего (reviewer/rounds/2026-12-16_LADDER-01_5/stand_jobs_r5.py, р5 № 6) с моими
дополнениями после р5 (16.12.2026): заглушки и сценарии новой проверки сводки test_ladder_read_r5.py (её провал останавливает сводку; её правка —
задание), новых файлов замка (проверки файла области 4, сам стенд); переименованное задание теперь останавливается (р5 № 5: сводка читает
только gha_out/ladder_t<сид>_<часть>/); повтор после остановки замком — ожидание, а не наблюдение (р5 № 4).
Исходный текст проверяющего: стенд для experiments/2026-12-15_LADDER-01/jobs_test/gen_test_jobs.py (замок, самосверка заданий,
сверка json и замков в сводке, печать вердиктов В3). Временный git-репозиторий: заглушки всех файлов замка (kid/ladder.py пишет json
с сидом, частью и масштабом; kid/ladder_read.py пишет test_sum.json; проверки — «ИТОГ: всё прошло»), фальшивый pip. Коммит — REG;
задания — генератором на REG; запуск — как в workflow: bash gha_par/<имя>.sh gha_out/<имя> из корня.
Сценарии — ловушки с известным исходом (ожидание — словарь WANT). Печатает исход каждого и итог.
Запуск: PYTHONDONTWRITEBYTECODE=1 python3 stand_jobs_r5.py <генератор.py> <пустая рабочая папка> [out.json]"""
import json, os, shutil, subprocess, sys
GEN, WORK = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]); OUTJ = sys.argv[3] if len(sys.argv) > 3 else None
E = "experiments/2026-12-15_LADDER-01"
PASS = 'print("ИТОГ: всё прошло")\n'
STUBS = {
    f"{E}/PREREG-LADDER-01.md": "# PREREG-LADDER-01 (заглушка стенда)\n",
    f"{E}/exclusions_pilot.json": '{"exclusions": {}}\n',
    "kid/kid2.py": "# заглушка\n", "kid/gru.py": "# заглушка\n", "kid/tstat.py": "# заглушка\n",
    "kid/ladder.py": "import json, sys\npart, seed, out = sys.argv[1], int(sys.argv[2]), sys.argv[3]\n"
                     "json.dump({'part': part, 'seed': seed, 'scale': int(sys.argv[4])}, open(out, 'w'))\n",
    "kid/ladder_read.py": "import json, os, sys\na = sys.argv[1:]\n"
                          "if '--selftest' in a: print('ИТОГ: всё прошло'); sys.exit(0)\n"
                          "out = a[a.index('--json') + 1]; life = a[a.index('--life') + 1: a.index('--cause')]; cause = a[a.index('--cause') + 1: a.index('--fixed-exclusions')]\n"
                          "ap = os.environ.get('STAND_APPLIED', '1') == '1'\n"
                          "d = {'seeds_life': sorted({json.load(open(f))['seed'] for f in life}), 'seeds_cause': [json.load(open(f))['seed'] for f in cause],\n"
                          "     'decision_b2': {'g_sp': {'verdict': 'проходит', 'fail': [], 'gates_failed': []}},\n"
                          "     'decision_b3': {'gates_applied': ap, 'gates_failed': [], 'hyp': {'L_int3': {'verdict': 'причина', 'p_X': 0.001}}}}\n"
                          "json.dump(d, open(out, 'w'), ensure_ascii=False)\n",
    "kid/test_ladder.py": PASS, "kid/test_ladder_wiring.py": PASS, "kid/test_ladder_read.py": PASS,
    "kid/test_ladder_read_r4.py": "import os, sys\nok = os.environ.get('STAND_R4_FAIL') != '1'\nprint('ИТОГ:', 'всё прошло' if ok else 'ЕСТЬ ПРОВАЛЫ'); sys.exit(0 if ok else 1)\n",
    "kid/test_ladder_read_r5.py": "import os, sys\nok = os.environ.get('STAND_R5_FAIL') != '1'\nprint('ИТОГ:', 'всё прошло' if ok else 'ЕСТЬ ПРОВАЛЫ'); sys.exit(0 if ok else 1)\n",
    "kid/ladder_hidden_check.py": "# заглушка\n", "kid/test_ladder_hidden_check.py": PASS, "kid/test_ladder_hidden_check_r5.py": PASS,
    f"{E}/jobs_test/test_gen_test_jobs.py": "# заглушка стенда\n",
    "tools/raw_status.py": "# заглушка\n", "tools/test_raw_status.py": PASS,
}
SEEDS = (1000, 1001, 1059); PARTS = ("lifeA", "lifeB", "cause")
ROOT = os.path.join(WORK, "repo"); BIN = os.path.join(WORK, "bin")
ENV = dict(os.environ, PATH=BIN + os.pathsep + os.environ["PATH"], PYTHONDONTWRITEBYTECODE="1", GIT_AUTHOR_NAME="s", GIT_AUTHOR_EMAIL="s@s",
           GIT_COMMITTER_NAME="s", GIT_COMMITTER_EMAIL="s@s", LC_ALL="C.UTF-8")


def sh(cmd, env=None, cwd=None):
    return subprocess.run(cmd, cwd=cwd or ROOT, shell=True, capture_output=True, text=True, env=env or ENV)


def build():
    os.makedirs(BIN); open(os.path.join(BIN, "pip"), "w").write("#!/bin/sh\nexit 0\n"); os.chmod(os.path.join(BIN, "pip"), 0o755)
    for rel, txt in STUBS.items():
        p = os.path.join(ROOT, rel); os.makedirs(os.path.dirname(p), exist_ok=True); open(p, "w", encoding="utf-8").write(txt)
    os.makedirs(os.path.join(ROOT, E, "jobs_test"), exist_ok=True); shutil.copy(GEN, os.path.join(ROOT, E, "jobs_test", "gen_test_jobs.py"))
    for c in ("git init -q", "git add -A", "git commit -qm REG"): assert sh(c).returncode == 0, c
    reg = sh("git rev-parse HEAD").stdout.strip()
    g = sh(f"python3 {E}/jobs_test/gen_test_jobs.py {reg} gha_par")
    if g.returncode: return reg, f"генератор упал: {g.stderr.strip().splitlines()[-1] if g.stderr.strip() else g.returncode}"
    for c in ("git add -A", "git commit -qm jobs"): sh(c)
    return reg, ""


def rd(p):
    p = os.path.join(ROOT, p); return open(p, encoding="utf-8").read() if os.path.exists(p) else ""


def job(name, out=None, env=None):
    out = out or name; os.makedirs(os.path.join(ROOT, "gha_out", out), exist_ok=True)
    p = sh(f'bash "gha_par/{name}.sh" "gha_out/{out}"', env=env); return p.returncode, rd(f"gha_out/{out}/lock.txt")


def restore(): sh("git checkout -q -- . && git clean -qfd gha_out gha_par/ladder_t1000_lifeA_r1.sh")


def sum_job(env=None):
    shutil.rmtree(os.path.join(ROOT, "gha_out", "ladder_test_sum"), ignore_errors=True); os.makedirs(os.path.join(ROOT, "gha_out", "ladder_test_sum"))
    p = sh('bash "gha_par/ladder_test_sum.sh" "gha_out/ladder_test_sum"', env=env)
    return p.returncode, rd("gha_out/ladder_test_sum/lock.txt"), rd("gha_out/ladder_test_sum/verdicts.txt")


def main():
    shutil.rmtree(WORK, ignore_errors=True); os.makedirs(WORK)
    reg, err = build(); res = {}
    if err:
        print(err); res["build"] = err
        if OUTJ: json.dump(res, open(OUTJ, "w"), ensure_ascii=False, indent=1)
        return res
    # --- задания счёта
    rc, lk = job("ladder_t1000_lifeA"); res["J_ok"] = rc == 0 and "задание — как из генератора" in lk
    restore()
    shutil.copy(os.path.join(ROOT, "gha_par/ladder_t1000_lifeA.sh"), os.path.join(ROOT, "gha_par/ladder_t1000_lifeA_r1.sh"))
    rc, lk = job("ladder_t1000_lifeA_r1"); res["J_retry_other_name_stops"] = rc != 0 and "имя задания" in lk  # р5 № 5: переименованное — стоит
    restore()
    for nm, (path, old, new) in {"J_edit_seed": ("gha_par/ladder_t1000_cause.sh", "ladder.py cause 1000", "ladder.py cause 1001"),
                                 "J_edit_procs": ("gha_par/ladder_t1000_cause.sh", '"$OUT/cause.json" 1 4', '"$OUT/cause.json" 1 2'),
                                 "J_edit_check": ("gha_par/ladder_t1000_cause.sh", "python3 kid/test_ladder.py >", "true || python3 kid/test_ladder.py >")}.items():
        p = os.path.join(ROOT, path); s = open(p, encoding="utf-8").read(); assert s.count(old) == 1, nm; open(p, "w", encoding="utf-8").write(s.replace(old, new))
        rc, lk = job("ladder_t1000_cause"); res[nm + "_stops"] = rc != 0 and "ОТЛИЧАЕТСЯ" in lk; restore()
    for nm, path in {"J_gen_changed": f"{E}/jobs_test/gen_test_jobs.py", "J_r4_changed": "kid/test_ladder_read_r4.py", "J_read_changed": "kid/ladder_read.py",
                     "J_prereg_changed": f"{E}/PREREG-LADDER-01.md", "J_excl_changed": f"{E}/exclusions_pilot.json",
                     "J_r5_changed": "kid/test_ladder_read_r5.py", "J_hid_changed": "kid/ladder_hidden_check.py", "J_hid_r5_changed": "kid/test_ladder_hidden_check_r5.py",
                     "J_stand_changed": f"{E}/jobs_test/test_gen_test_jobs.py"}.items():
        open(os.path.join(ROOT, path), "a", encoding="utf-8").write("\n# правка после REG\n")
        rc, lk = job("ladder_t1001_lifeB"); res[nm + "_stops"] = rc != 0 and "ИЗМЕНЁН" in lk; restore()
    # правка файла замка, закоммиченная после REG (так в workflow: рабочая копия = коммит пуша), — задание стоит
    head0 = sh("git rev-parse HEAD").stdout.strip()
    open(os.path.join(ROOT, "kid/ladder.py"), "a", encoding="utf-8").write("\n# правка после REG, закоммичена\n"); sh("git commit -qam after_reg")
    rc, lk = job("ladder_t1001_lifeB"); res["J_committed_change_stops"] = rc != 0 and "ИЗМЕНЁН" in lk
    sh(f"git reset -q --hard {head0}"); restore()
    # --- выход заданий для сводки (сиды 1000, 1001, 1059)
    oks = []
    for s in SEEDS:
        for p_ in PARTS: rc, lk = job(f"ladder_t{s}_{p_}"); oks.append(rc == 0)
    res["jobs_all_ok"] = all(oks)
    sh("git add -A gha_out && git commit -qm out")   # вывод заданий закоммичен, как в workflow
    def tamper(rel, fn):
        p = os.path.join(ROOT, rel); s = fn(open(p, encoding="utf-8").read()); open(p, "w", encoding="utf-8").write(s)
    def jset(rel, **kw):
        tamper(rel, lambda s: json.dumps(dict(json.loads(s), **kw)))
    rc, lk, vd = sum_job(); res["S_ok"] = rc == 0 and "сверка json и замков заданий: да" in lk and "В3 L_int3 причина" in vd
    res["S_ok_counts"] = "файлов: life 6, cause 3" in lk
    sh("git checkout -q -- . && git clean -qfd gha_out")
    traps = {"S_seed_cause": lambda: jset("gha_out/ladder_t1001_cause/cause.json", seed=1000),
             "S_seed_last": lambda: jset("gha_out/ladder_t1059_lifeB/lifeB.json", seed=1058),
             "S_part": lambda: jset("gha_out/ladder_t1000_lifeA/lifeA.json", part="lifeB"),
             "S_scale": lambda: jset("gha_out/ladder_t1001_lifeA/lifeA.json", scale=4),
             "S_lock_reg": lambda: tamper("gha_out/ladder_t1000_cause/lock.txt", lambda s: s.replace(reg, "f" * 40)),
             "S_lock_missing": lambda: os.remove(os.path.join(ROOT, "gha_out/ladder_t1001_lifeB/lock.txt")),
             "S_lock_changed": lambda: tamper("gha_out/ladder_t1059_cause/lock.txt", lambda s: s + "kid/ladder.py ИЗМЕНЁН после X — задание остановлено\n"),
             "S_lock_differs": lambda: tamper("gha_out/ladder_t1059_lifeA/lock.txt", lambda s: s + "задание ОТЛИЧАЕТСЯ от генератора X — остановлено\n"),
             "S_sum_edit": lambda: tamper("gha_par/ladder_test_sum.sh", lambda s: s.replace("for s in $(seq 1000 1059); do", "for s in $(seq 1000 1001); do")),
             "S_raw_changed": lambda: tamper("tools/raw_status.py", lambda s: s + "# правка\n"),
             "S_testraw_changed": lambda: tamper("tools/test_raw_status.py", lambda s: s + "# правка\n"),
             # нет lifeA сида 1001, а у его lifeB чужой сид: проверка не должна обрываться на пропуске
             "S_missing_then_bad": lambda: (os.remove(os.path.join(ROOT, "gha_out/ladder_t1001_lifeA/lifeA.json")), jset("gha_out/ladder_t1001_lifeB/lifeB.json", seed=1000))}
    for nm, fn in traps.items():
        fn(); rc, lk, vd = sum_job(); res[nm + "_stops"] = rc != 0 and "В3 L_int3" not in vd
        sh("git checkout -q -- . && git clean -qfd gha_out")
    rc, lk, vd = sum_job(env=dict(ENV, STAND_R4_FAIL="1")); res["S_r4_fail_stops"] = rc != 0 and "В3 L_int3" not in vd
    sh("git checkout -q -- . && git clean -qfd gha_out")
    rc, lk, vd = sum_job(env=dict(ENV, STAND_R5_FAIL="1")); res["S_r5_fail_stops"] = rc != 0 and "В3 L_int3" not in vd
    sh("git checkout -q -- . && git clean -qfd gha_out")
    rc, lk, vd = sum_job(env=dict(ENV, STAND_APPLIED="0")); res["S_not_applied_no_verdict"] = rc == 0 and "нет вердикта" in vd and "В3 L_int3 причина" not in vd
    sh("git checkout -q -- . && git clean -qfd gha_out")
    # повтор после остановки замком (PREREG §2: «после разбора — по тому же правилу», то же имя): первая попытка — ИЗМЕНЁН, вторая — чистая
    open(os.path.join(ROOT, "kid/ladder.py"), "a", encoding="utf-8").write("\n# правка после REG\n")
    rc1, _ = job("ladder_t1001_cause"); sh("git checkout -q -- kid/ladder.py"); rc2, lk2 = job("ladder_t1001_cause")
    rc, lk, vd = sum_job(); res["S_retry_after_lock_sum_runs"] = rc1 != 0 and rc2 == 0 and rc == 0
    sh("git checkout -q -- . && git clean -qfd gha_out")
    if OUTJ: json.dump({"reg": reg, "res": res}, open(OUTJ, "w"), ensure_ascii=False, indent=1)
    return res


WANT = {"J_ok": True, "J_retry_other_name_stops": True, "S_retry_after_lock_sum_runs": True, "S_r5_fail_stops": True,
        "J_r5_changed_stops": True, "J_hid_changed_stops": True, "J_hid_r5_changed_stops": True, "J_stand_changed_stops": True, "J_edit_seed_stops": True, "J_edit_procs_stops": True, "J_edit_check_stops": True,
        "J_gen_changed_stops": True, "J_r4_changed_stops": True, "J_read_changed_stops": True, "J_prereg_changed_stops": True, "J_excl_changed_stops": True,
        "jobs_all_ok": True, "S_ok": True, "S_ok_counts": True, "S_seed_cause_stops": True, "S_seed_last_stops": True, "S_part_stops": True, "S_scale_stops": True,
        "S_lock_reg_stops": True, "S_lock_missing_stops": True, "S_lock_changed_stops": True, "S_lock_differs_stops": True, "S_sum_edit_stops": True,
        "S_raw_changed_stops": True, "S_testraw_changed_stops": True, "S_r4_fail_stops": True, "S_not_applied_no_verdict": True,
        "J_committed_change_stops": True, "S_missing_then_bad_stops": True}
if __name__ == "__main__":
    r = main()
    for k, v in r.items(): print(("OK  " if WANT.get(k, v) == v else "ПРОВАЛ ") + f"{k}: {v}" + ("" if k in WANT else "  (наблюдение, без ожидания)"))
    bad = [k for k in WANT if r.get(k) != WANT[k]]
    print("ИТОГ:", "всё прошло" if not bad else f"ЕСТЬ ПРОВАЛЫ {bad}"); sys.exit(0 if not bad else 1)
