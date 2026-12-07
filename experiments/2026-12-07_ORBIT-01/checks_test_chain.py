#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ORBIT-01: сухой прогон цепочки теста — задания jobs/test_part.sh и jobs/test_an.sh на заглушках.

Запуск (из корня репозитория): python3 experiments/2026-12-07_ORBIT-01/checks_test_chain.py <рабочая папка> [--no-scipy]

Строит во временной папке копию нужных файлов репозитория («псевдокорень»), кладёт туда искусственные config_test.json,
plan_test.json, params_test.json, вывод частей теста и frozen.json и зовёт задания так же, как их зовёт workflow.
Проверяется обвязка: сверка замороженных файлов, порядок шагов, коды выхода, остановка после первой ошибки, повтор.
Числа выдуманы (synth_stage.py) либо получены на счёте в шесть поколений; о задаче они ничего не говорят.
У каждой проверки записано, чем она может провалиться. Код выхода 1, если не прошла хоть одна.
--no-scipy — для отладки в сессии, где scipy нет: шаг «пересчёт вторым способом» там обязан упасть, и проверяется,
что после него шаги не идут. На раннере флаг не ставится.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
REL = "experiments/2026-12-07_ORBIT-01"
checks = {}
fail_modes = {}


def chk(name, ok, can_fail):
    checks[name] = bool(ok)
    fail_modes[name] = can_fail


def make_root(dst):
    """Псевдокорень: папка опыта (скрипты, json, задания), tools/raw_status.py и workflow — всё, что читают задания."""
    os.makedirs(os.path.join(dst, REL, "jobs"))
    for f in os.listdir(HERE):
        if f.endswith((".py", ".json")) and f != "frozen.json":
            shutil.copy(os.path.join(HERE, f), os.path.join(dst, REL, f))
    for f in os.listdir(os.path.join(HERE, "jobs")):
        shutil.copy(os.path.join(HERE, "jobs", f), os.path.join(dst, REL, "jobs", f))
    os.makedirs(os.path.join(dst, "tools"))
    shutil.copy(os.path.join(ROOT, "tools", "raw_status.py"), os.path.join(dst, "tools", "raw_status.py"))
    os.makedirs(os.path.join(dst, ".github", "workflows"))
    shutil.copy(os.path.join(ROOT, ".github", "workflows", "neu-par.yml"), os.path.join(dst, ".github", "workflows", "neu-par.yml"))
    os.makedirs(os.path.join(dst, "gha_out"))
    return dst


def run(root, *cmd, env=None):
    e = dict(os.environ)
    e.update(env or {})
    return subprocess.run(list(cmd), cwd=root, capture_output=True, text=True, env=e)


def py(root, *a):
    return run(root, sys.executable, *a)


def steps(out):
    p = os.path.join(out, "steps.txt")
    return open(p, encoding="utf-8").read().splitlines() if os.path.exists(p) else []


def sha_file(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def stamp_parts(dirs, plan_sha, core_sha):
    """Записать в искусственные части суммы плана и ядра (у настоящих частей их пишет run_orbit.py)."""
    for dd in dirs:
        for fn in sorted(os.listdir(dd)):
            if fn.startswith("runs_part"):
                path = os.path.join(dd, fn)
                obj = json.load(open(path, encoding="utf-8"))
                obj["plan_sha256"], obj["core_sha256"] = plan_sha, core_sha
                json.dump(obj, open(path, "w", encoding="utf-8"), ensure_ascii=False)


def chosen_stub(common):
    ch = {"common": common, "seeds": [9000, 12],
          "chosen": {c: {"sigma": s, "alpha": a} for c, s, a in [
              ("iso_l1", 0.1, 1e-4), ("iso_l0.25", 0.05, 3e-5), ("iso_l4", 0.02, 1e-5), ("diag_l1", 0.1, 1e-4),
              ("tanh_l1", 0.1, 1e-4), ("smg_l1", 0.01, 1e-5), ("mult_l1", 0.2, 1e-3), ("norm_l1", 0.2, 1e-3)]}}
    ch["chosen"]["iso_l1"]["bad_cell"] = {"sigma": 0.4, "alpha": 1e-3}
    return ch


def build_analysis_root(dst):
    """Псевдокорень для задания разбора: искусственный вывод теста с подложенными эффектами, 200 сидов, 4 части."""
    make_root(dst)
    d = os.path.join(dst, REL)
    sys.path.insert(0, d)
    import make_config
    import synth_stage
    sys.path.pop(0)
    cfg = make_config.build_config(chosen_stub({"pairs": 16, "episodes": 4, "generations": 1000, "eval_every": 50, "omega": 0.1}),
                                   "test", 100000, 200, 10)
    json.dump(cfg, open(os.path.join(d, "config_test.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    shares = {"*": 0.7, "iso_l4": 0.4, "iso_bad": 0.2, "iso_l16": 0.1, "iso_l0.0625": 0.1}
    for lam in ("0.0625", "0.25", "1", "4", "16"):
        shares["diag_l" + lam] = 0.6
    plan, runs = synth_stage.make_runs(cfg, shares, adapt=0.4)
    json.dump(plan, open(os.path.join(d, "plan_test.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    dirs = synth_stage.write_parts(plan, runs, os.path.join(dst, "gha_out"), 4, prefix="orbit01_test_p")
    stamp_parts(dirs, sha_file(os.path.join(d, "plan_test.json")), sha_file(os.path.join(d, "orbit_core.py")))
    thr = os.path.join(dst, "threshold_stub.json")
    c1 = py(d, "analyze_orbit.py", "threshold", "config_test.json", thr, *dirs)
    c2 = py(d, "make_params.py", "params_base.json", thr, "-", "params_test.json")
    c3 = py(dst, REL + "/make_frozen.py", REL + "/frozen.json")
    return c1.returncode == 0 and c2.returncode == 0 and c3.returncode == 0, dirs


def an_job(root, out):
    os.makedirs(out, exist_ok=True)
    return run(root, "bash", REL + "/jobs/test_an.sh", out, env={"ORBIT_NO_PIP": "1"})


def main():
    t0 = time.time()
    work = os.path.abspath(sys.argv[1])
    no_scipy = "--no-scipy" in sys.argv
    if os.path.exists(work):
        shutil.rmtree(work)
    os.makedirs(work)

    # --- задание разбора на целом псевдокорне
    ra = os.path.join(work, "rootA")
    built, dirs = build_analysis_root(ra)
    o1 = os.path.join(work, "an1")
    c = an_job(ra, o1)
    st = steps(o1)
    names = [s.split(":")[0] for s in st]
    want = ["сверка замороженных файлов", "служебные поля частей", "сверка хешей частей с регистрацией", "разбор",
            "пересчёт вторым способом", "исход и ставки",
            "параметры при сдвиге порога -50", "разбор при сдвиге порога -50", "исход при сдвиге порога -50",
            "параметры при сдвиге порога 50", "разбор при сдвиге порога 50", "исход при сдвиге порога 50",
            "чувствительность без сида 100000"]
    oc = json.load(open(os.path.join(o1, "outcome.json"), encoding="utf-8")) if os.path.exists(os.path.join(o1, "outcome.json")) else None
    if no_scipy:
        chk("Т1 (в сессии, без scipy): шаги идут в записанном порядке; шаг «пересчёт вторым способом» падает, после него все шаги "
            "«пропущен после ошибки», код задания 1",
            built and c.returncode == 1 and names == want and all("код 0" in s for s in st[:4]) and "код 1" in st[4]
            and all("пропущен после ошибки" in s for s in st[5:]) and oc is None,
            "если после ошибки шаги продолжаются, исход был бы записан по разбору, который не прошёл пересчёт")
    else:
        bets = {r["id"]: r["outcome"] for r in oc["bets"]} if oc else {}
        files = ["test.json", "test.md", "recheck.json", "outcome.json", "outcome.md", "params_Tm50.json", "test_Tm50.json",
                 "outcome_Tm50.json", "params_Tp50.json", "test_Tp50.json", "outcome_Tp50.json", "frozen_check.txt", "raw_status.txt",
                 "parts_check.txt", "sens_drop100000.json"]
        pm = json.load(open(os.path.join(o1, "params_Tm50.json"), encoding="utf-8")) if os.path.exists(os.path.join(o1, "params_Tm50.json")) else {}
        pp = json.load(open(os.path.join(o1, "params_Tp50.json"), encoding="utf-8")) if os.path.exists(os.path.join(o1, "params_Tp50.json")) else {}
        chk("Т1: задание разбора на целом псевдокорне — 13 шагов в записанном порядке, у всех код 0, код задания 0; файлы вывода на "
            "месте; подложенный эффект читается (цепочка пройдена, ставка С1 сбылась); пороги чувствительности — T − 50 и T + 50",
            built and c.returncode == 0 and names == want and all("код 0" in s for s in st)
            and all(os.path.exists(os.path.join(o1, f)) for f in files)
            and oc is not None and oc["gates"]["chain_ok"] is True and bets.get("С1") == 1
            and pm.get("T") == oc["T"] - 50 and pp.get("T") == oc["T"] + 50 and pm.get("T_registered") == oc["T"],
            "если шаг пропущен, идёт в другом порядке или читает не тот файл, исход не появится или будет посчитан не по порогу регистрации")
        o1b = os.path.join(work, "an1b")
        c_b = an_job(ra, o1b)
        same = all(open(os.path.join(o1, f), "rb").read() == open(os.path.join(o1b, f), "rb").read()
                   for f in ("test.json", "outcome.json", "recheck.json", "test_Tm50.json", "outcome_Tp50.json")
                   if os.path.exists(os.path.join(o1b, f)))
        chk("Т2: повтор задания разбора на тех же входах даёт те же файлы байт в байт",
            c_b.returncode == 0 and os.path.exists(os.path.join(o1b, "outcome.json")) and same,
            "если в вывод попадает время, порядок чтения папок или случайность, разбор нельзя воспроизвести")

    # --- мутанты входа задания разбора: первый шаг или шаг разбора обязан остановить цепочку
    def mutant(tag, change):
        r = os.path.join(work, "root_" + tag)
        shutil.copytree(ra, r)
        change(r)
        o = os.path.join(work, "an_" + tag)
        cc = an_job(r, o)
        return cc, steps(o), o

    def touch_frozen(r):
        with open(os.path.join(r, REL, "analyze_orbit.py"), "a", encoding="utf-8") as f:
            f.write("\n# правка после регистрации\n")

    c_f, st_f, o_f = mutant("frozen", touch_frozen)
    c_d, st_d, o_d = mutant("deleted", lambda r: os.remove(os.path.join(r, REL, "bets.json")))
    chk("Т3: файл из списка регистрации изменён после заморозки (одна строка комментария) или удалён — первый шаг даёт код 1, "
        "остальные шаги не идут, разбор не пишется",
        c_f.returncode == 1 and "код 1" in st_f[0] and all("пропущен после ошибки" in s for s in st_f[1:]) and len(st_f) == 13
        and not os.path.exists(os.path.join(o_f, "test.json"))
        and "сумма не совпала: " + REL + "/analyze_orbit.py" in open(os.path.join(o_f, "frozen_check.txt"), encoding="utf-8").read()
        and c_d.returncode == 1 and "код 1" in st_d[0] and not os.path.exists(os.path.join(o_d, "test.json"))
        and "нет файла: " + REL + "/bets.json" in open(os.path.join(o_d, "frozen_check.txt"), encoding="utf-8").read(),
        "если сверка сумм не останавливает задание, разбор пошёл бы кодом, которого нет в регистрации")

    def set_error(r):
        p = os.path.join(r, "gha_out", "orbit01_test_p00", "runs_part0of4.json")
        obj = json.load(open(p, encoding="utf-8"))
        obj["error"] = "1 из 100 прогонов с ошибкой"
        json.dump(obj, open(p, "w", encoding="utf-8"), ensure_ascii=False)

    c_e, st_e, o_e = mutant("error", set_error)
    c_m, st_m, o_m = mutant("missing", lambda r: shutil.rmtree(os.path.join(r, "gha_out", "orbit01_test_p03")))
    rs = open(os.path.join(o_e, "raw_status.txt"), encoding="utf-8").read() if os.path.exists(os.path.join(o_e, "raw_status.txt")) else ""
    chk("Т4: часть с непустым полем error — сверка сумм проходит, шаг «разбор» даёт код 1, исход не пишется, сводка служебных "
        "полей показывает одну часть с error; пропавшая часть — код 1 даёт уже шаг сверки хешей частей (части 0…k−1 по одному разу)",
        c_e.returncode == 1 and "код 0" in st_e[0] and "код 0" in st_e[2] and "код 1" in st_e[3]
        and all("пропущен после ошибки" in s for s in st_e[4:])
        and not os.path.exists(os.path.join(o_e, "outcome.json")) and "с полем error: 1" in rs
        and c_m.returncode == 1 and "код 0" in st_m[0] and "код 1" in st_m[2] and not os.path.exists(os.path.join(o_m, "test.json"))
        and not os.path.exists(os.path.join(o_m, "outcome.json")),
        "если разбор идёт по неполному входу или по части с ошибкой, вердикты были бы вынесены по части сидов")

    def part_dirs(r):
        return [os.path.join(r, "gha_out", os.path.basename(os.path.normpath(x))) for x in dirs]

    def other_core(r):
        stamp_parts(part_dirs(r), sha_file(os.path.join(r, REL, "plan_test.json")), "0" * 64)

    def other_plan(r):
        stamp_parts(part_dirs(r), "1" * 64, sha_file(os.path.join(r, REL, "orbit_core.py")))

    c_k, st_k, o_k = mutant("core", other_core)
    c_q, st_q, o_q = mutant("plan", other_plan)
    rk = os.path.join(work, "root_core")
    c_direct = py(os.path.join(rk, REL), "analyze_orbit.py", "analyze", "config_test.json", "params_test.json",
                  os.path.join(work, "direct_core.json"), os.path.join(work, "direct_core.md"), *part_dirs(rk))
    pc = open(os.path.join(o_k, "parts_check.txt"), encoding="utf-8").read() if os.path.exists(os.path.join(o_k, "parts_check.txt")) else ""
    chk("Т8: все части записаны с другим ядром (или с другим планом) — одинаково во всех частях: шаг «сверка хешей частей с "
        "регистрацией» даёт код 1, разбор не пишется; сам разбор без этого шага такой вход принимает (код 0) — дыру закрывает шаг",
        c_k.returncode == 1 and "код 0" in st_k[0] and "код 0" in st_k[1] and "код 1" in st_k[2]
        and all("пропущен после ошибки" in s for s in st_k[3:]) and not os.path.exists(os.path.join(o_k, "test.json"))
        and "ядро не то, что в регистрации" in pc
        and c_q.returncode == 1 and "код 1" in st_q[2] and not os.path.exists(os.path.join(o_q, "test.json"))
        and c_direct.returncode == 0,
        "если хеши частей не сверяются с регистрацией, полный набор частей, посчитанный другим ядром или по другому плану "
        "с теми же номерами прогонов, прошёл бы в разбор без следа в steps.txt")

    # --- чувствительность к одному сиду: известный ответ по сырым частям, посчитанный здесь же независимо
    da = os.path.join(ra, REL)
    T_reg = json.load(open(os.path.join(da, "params_test.json"), encoding="utf-8")).get("T")
    sol = {}
    for dd in dirs:
        for fn in sorted(os.listdir(dd)):
            if fn.startswith("runs_part"):
                for r in json.load(open(os.path.join(dd, fn), encoding="utf-8"))["runs"]:
                    ok_run = (r["diverged_at"] is None and len(r["eval"]) > 0 and r["eval"][-1] is not None
                              and T_reg is not None and r["eval"][-1] >= T_reg)
                    sol.setdefault(r["cond"], {})[r["seed"]] = 1 if ok_run else 0
    sa, sb = sol.get("iso_l4", {}), sol.get("iso_l1", {})
    seeds_k1 = sorted(set(sa) & set(sb))

    def counts(skip):
        ss = [x for x in seeds_k1 if x != skip]
        return [len(ss), sum(1 for x in ss if sa[x] and not sb[x]), sum(1 for x in ss if sb[x] and not sa[x])]

    s10 = next((x for x in seeds_k1 if sa[x] and not sb[x]), None)
    s01 = next((x for x in seeds_k1 if sb[x] and not sa[x]), None)

    def sens(seed, tag):
        o = os.path.join(work, "sens_%s.json" % tag)
        cc = py(da, "sens_seed.py", "config_test.json", "params_test.json", str(seed), os.path.join(o1, "test.json"), o, *dirs)
        return cc, (json.load(open(o, encoding="utf-8")) if os.path.exists(o) else None)

    def k1(js, key):
        e = js["confirmatory"]["K1"][key]
        return [e["n"], e["n10"], e["n01"]]

    got = {}
    if s10 is not None and s01 is not None and os.path.exists(os.path.join(o1, "test.json")):
        for seed, tag in ((s10, "s10"), (s01, "s01"), (100000, "first")):
            cc, js = sens(seed, tag)
            got[tag] = (cc.returncode, None if js is None else k1(js, "without_seed"), None if js is None else k1(js, "all_seeds"),
                        None if js is None else js["dropped_seed"])
    c_abs, js_abs = sens(5, "absent")
    full_c = counts(None)
    job_file = os.path.join(o1, "sens_drop100000.json")
    same_job = no_scipy or (os.path.exists(job_file) and os.path.exists(os.path.join(work, "sens_first.json"))
                            and open(job_file, "rb").read() == open(os.path.join(work, "sens_first.json"), "rb").read())
    chk("Т7: чувствительность к одному сиду (sens_seed.py) на искусственном выводе: числа пар K1 без сида равны счёту по сырым "
        "частям, сделанному в самой проверке (сид с парой «решено у первого» уменьшает n10 на один, сид с обратной парой — n01); "
        "сид, которого нет в прогонах, — код 1 и файла нет; файл задания разбора равен прямому вызову для сида 100000",
        len(got) == 3 and all(got[t][0] == 0 for t in got)
        and got["s10"][1] == counts(s10) and got["s01"][1] == counts(s01) and got["first"][1] == counts(100000)
        and all(got[t][2] == full_c for t in got)
        and counts(s10) == [full_c[0] - 1, full_c[1] - 1, full_c[2]] and counts(s01) == [full_c[0] - 1, full_c[1], full_c[2] - 1]
        and got["s10"][3] == s10 and c_abs.returncode == 1 and js_abs is None and same_job,
        "если скрипт убирает не тот сид или убирает его не из всех условий пары, числа несогласных пар разойдутся со счётом по сырым частям")

    # --- задание счёта: малый настоящий план (6 поколений, 4 пары, 2 сида), этап test.
    # Сиды заглушки — 9900 и 9901: вне пилотов (9000–9539) и вне теста (от 100000). До 07.12.2026, 19:00 UTC здесь стоял
    # первый сид теста 100000 (ERRORS № 367): заглушка считала 29 прогонов этого сида по 6 поколений.
    rb = make_root(os.path.join(work, "rootB"))
    db = os.path.join(rb, REL)
    sys.path.insert(0, db)
    import make_config
    sys.path.pop(0)
    cfg = make_config.build_config(chosen_stub({"pairs": 4, "episodes": 1, "generations": 6, "eval_every": 3, "omega": 0.1}),
                                   "test", 9900, 2, 2)
    json.dump(cfg, open(os.path.join(db, "config_test.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    c_pl = py(db, "make_plan.py", "config_test.json", "plan_test.json")
    shutil.copy(os.path.join(ra, REL, "params_test.json"), os.path.join(db, "params_test.json"))
    c_fr = py(rb, REL + "/make_frozen.py", REL + "/frozen.json")
    plan = json.load(open(os.path.join(db, "plan_test.json"), encoding="utf-8"))
    op = os.path.join(work, "part0")
    os.makedirs(op)
    c_p = run(rb, "bash", REL + "/jobs/test_part.sh", "0", "2", op)
    pf = os.path.join(op, "runs_part0of2.json")
    part = json.load(open(pf, encoding="utf-8")) if os.path.exists(pf) else None
    n_want = sum(1 for it in plan["runs"] if it["seed"] % 2 == 0)
    # вторая часть и сверка хешей настоящих частей с регистрацией: суммы плана и ядра пишет сам счёт (run_orbit.py)
    op1 = os.path.join(work, "part1")
    os.makedirs(op1)
    c_p1 = run(rb, "bash", REL + "/jobs/test_part.sh", "1", "2", op1)
    c_pc = py(rb, REL + "/parts_check.py", REL + "/frozen.json", "test", op, op1)
    c_pc_half = py(rb, REL + "/parts_check.py", REL + "/frozen.json", "test", op)
    c_pc_twice = py(rb, REL + "/parts_check.py", REL + "/frozen.json", "test", op, op1, op)
    rc = os.path.join(rb, REL, "orbit_core.py")
    with open(rc, "a", encoding="utf-8") as f:
        f.write("\n# правка после регистрации\n")
    op2 = os.path.join(work, "part0_mut")
    os.makedirs(op2)
    c_p2 = run(rb, "bash", REL + "/jobs/test_part.sh", "0", "2", op2)
    st_p2 = steps(op2)
    chk("Т5: задание счёта на малом плане: сверка сумм проходит, часть 0 из 2 досчитана (все прогоны сидов с чётным номером, "
        "поле error пусто), код 0, сумма самого frozen.json напечатана в frozen_check.txt; после правки ядра (одна строка "
        "комментария) — код 1, счёт не идёт, файла прогонов нет",
        c_pl.returncode == 0 and c_fr.returncode == 0 and c_p.returncode == 0 and part is not None and part["error"] is None
        and len(part["runs"]) == n_want and n_want > 0 and part["stage"] == "test"
        and c_p2.returncode == 1 and not os.path.exists(os.path.join(op2, "runs_part0of2.json"))
        and any("счёт не идёт" in s for s in st_p2)
        and sha_file(os.path.join(db, "frozen.json")) in open(os.path.join(op, "frozen_check.txt"), encoding="utf-8").read(),
        "если задание счёта не сверяет суммы, тест пошёл бы ядром, которого нет в регистрации")
    chk("Т9: сверка хешей частей с регистрацией на настоящих частях счёта (две части малого плана, суммы плана и ядра записал "
        "сам счёт): обе части на месте — код 0 и «расхождений 0»; одна часть из двух — код 1; одна и та же часть дважды — код 1",
        c_p.returncode == 0 and c_p1.returncode == 0 and c_pc.returncode == 0 and "расхождений 0" in c_pc.stdout
        and "файлов частей 2" in c_pc.stdout and c_pc_half.returncode == 1 and "часть 1 из 2 встречается 0 раз" in c_pc_half.stdout
        and c_pc_twice.returncode == 1 and "часть 0 из 2 встречается 2 раз" in c_pc_twice.stdout,
        "если счёт пишет суммы плана и ядра не так, как их считает список регистрации, шаг сверки остановил бы разбор "
        "настоящего теста (или пропускал бы всё, если бы сравнивал не те поля)")

    # --- список регистрации покрывает всё, что читают задания теста
    sys.path.insert(0, HERE)
    import make_frozen
    sys.path.pop(0)
    frozen = set(make_frozen.FILES)
    need = set()
    for job in ("jobs/test_part.sh", "jobs/test_an.sh", "jobs/run_part.sh"):
        need.add(REL + "/" + job)
        text = open(os.path.join(HERE, job), encoding="utf-8").read()
        code = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#"))
        for m in re.findall(r"([\w]+(?:_\$STAGE|_\$tag)?\.(?:py|json|sh))\b", code):
            if m.startswith(("runs_part", "plan_rebuilt", "params_$tag", "test_$tag", "outcome_$tag", "test.", "outcome.", "recheck.",
                             "sens_drop")):
                continue                                   # файлы вывода задания
            if m == "frozen.json":
                continue                                   # сам список регистрации: его сумма пишется в PREREG и в machine.txt
            m = m.replace("$STAGE", "test")
            cand = [REL + "/" + m, REL + "/jobs/" + m, "tools/" + m]
            need.add(next((x for x in cand if os.path.exists(os.path.join(ROOT, x)) or x in frozen), REL + "/" + m))
    grew = True
    while grew:                                            # модули папки опыта, которые импортируют замороженные скрипты
        grew = False
        for f in sorted(need):
            if f.endswith(".py") and os.path.exists(os.path.join(ROOT, f)):
                for mod in re.findall(r"^\s*(?:import|from)\s+(\w+)", open(os.path.join(ROOT, f), encoding="utf-8").read(), re.M):
                    g = REL + "/" + mod + ".py"
                    if os.path.exists(os.path.join(ROOT, g)) and g not in need:
                        need.add(g)
                        grew = True
    missing = sorted(need - frozen)
    chk("Т6: список регистрации (make_frozen.py) содержит каждый скрипт, json и задание, которые читают задания теста, и модули "
        "папки опыта, которые эти скрипты импортируют; сам перебор находит заведомо нужные файлы (ядро, разбор, параметры)",
        not missing and {REL + "/orbit_core.py", REL + "/analyze_orbit.py", REL + "/params_test.json", REL + "/plan_test.json",
                         REL + "/jobs/run_part.sh", "tools/raw_status.py"} <= need,
        "если файл, который читает задание, не заморожен, его можно изменить после регистрации без следа в сверке сумм")

    res = {"script": REL + "/checks_test_chain.py", "python": sys.version.split()[0], "no_scipy": no_scipy,
           "steps_full_run": st, "frozen_needed": sorted(need), "frozen_missing": missing,
           "part_runs": None if part is None else len(part["runs"]),
           "checks": checks, "checks_can_fail_by": {x: fail_modes[x] for x in checks},
           "checks_failed": [x for x, v in checks.items() if not v], "seconds": round(time.time() - t0, 1)}
    with open(os.path.join(work, "checks_test_chain.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    for x, v in checks.items():
        print("%-4s %s" % ("да" if v else "НЕТ", x))
    print("не прошло: %d из %d; %.1f с" % (len(res["checks_failed"]), len(checks), res["seconds"]))
    return 1 if res["checks_failed"] else 0


if __name__ == "__main__":
    sys.exit(main())
