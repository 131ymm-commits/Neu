#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ORBIT-01: проверка генератора отчёта make_report.py на заглушках. Числа выдуманы (synth_stage.py); о задаче они ничего не говорят.

Запуск (из корня репозитория): python3 experiments/2026-12-07_ORBIT-01/checks_report.py <рабочая папка> [<checks_report.json>]

Что делает:
  1) клонирует репозиторий в рабочую папку без gha_out (настоящий вывод теста в клон не попадает), кладёт туда
     текущую версию make_report.py и обёртку задания разбора и коммитит их в клоне (клон никуда не пушится);
  2) для каждого сценария строит искусственный вывод теста полного размера (400 сидов, 8480 прогонов, 20 частей,
     настройки и план регистрации), запускает настоящее задание разбора jobs/test_an.sh и генератор отчёта;
  3) сверяет то, что генератор считает сам, со вторым способом счёта: ветви правила реестра (PREREG §6) и правило
     знака V4 — по ярлыкам outcome.json; исходы ожиданий П1–П10 и счёт Брайера — по json задания разбора;
  4) портит вход по одному месту и проверяет, что генератор отвечает кодом 1 с нужной причиной;
  5) подправляет json разбора, чтобы пройти редкие ветви текста (ярлык «различие меньше интересного», смена ярлыка при
     сдвиге порога и без первого сида, несовпавшие близнецы);
  6) сверяет числа отчёта с файлами данных (`tools/ledger.py audit`);
  7) сценарий Е: в прогоны подложены «был не ниже T на записи и закончил ниже» с известным счётом; после задания разбора
     идёт настоящее пост-хок задание jobs/posthoc_ever.sh; сверяются блок «хоть раз» отчёта, порча входа пост-хок
     задания и ветвь «ярлык по второму чтению другой»;
  8) по второму способу сверяет то, что генератор пишет в записи реестра сам: определение меры, уровень проверки,
     запас до границы эквивалентности; самообман ставок и ожиданий; знак разностей у K7 и K8; строку о точке 1.
Каждая проверка записана с ответом на вопрос «чем она может провалиться». Код выхода 1, если хоть одна не прошла.
Нужны numpy и scipy (их зовёт задание разбора); пакеты проверка не ставит.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
REL = "experiments/2026-12-07_ORBIT-01"
REG = "d62227c3f95860cad9cb7d0eb42bde2908183e56"     # коммит регистрации
PARTS_COMMIT = "507b8a7774e3e29d902ad4bb3e19831088b40c32"   # коммит заданий счёта теста (идёт после регистрации)
DIFFERS, EQUIV, SMALL, UNSET = "различие", "эквивалентно", "различие меньше интересного", "не установлено"
K = 20
# ORBIT_REPORT_GEN — путь к другой версии генератора: так проверяются сами проверки (мутант генератора должен их провалить)
GEN = os.environ.get("ORBIT_REPORT_GEN") or os.path.join(HERE, "make_report.py")
checks, fail_modes, notes = {}, {}, {}


def chk(name, ok, can_fail):
    checks[name] = bool(ok)
    fail_modes[name] = can_fail
    print("%s %s" % ("да " if ok else "НЕТ", name))


def sha_file(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def run(cwd, *cmd, env=None):
    e = dict(os.environ)
    e.update(env or {})
    return subprocess.run(list(cmd), cwd=cwd, capture_output=True, text=True, env=e)


def git(cwd, *a):
    r = run(cwd, "git", "-c", "user.name=Claude", "-c", "user.email=noreply@anthropic.com", *a)
    if r.returncode != 0:
        raise RuntimeError("git %s: %s" % (" ".join(a), r.stderr.strip()))
    return r.stdout.strip()


def J(*p):
    return json.load(open(os.path.join(*p), encoding="utf-8"))


def make_clone(work):
    """Клон без gha_out: папка опыта, tools, workflow и задания; текущий make_report.py и обёртка разбора — коммитом в клоне."""
    rep = os.path.join(work, "rep")
    git(work, "clone", "-q", "--no-checkout", "--local", ROOT, rep)
    git(rep, "sparse-checkout", "set", REL, "tools", ".github", "gha_par")
    git(rep, "checkout", "-q", "--detach", git(ROOT, "rev-parse", "HEAD"))
    d = os.path.join(rep, REL)
    shutil.copy(GEN, os.path.join(d, "make_report.py"))
    for f in ("pilot_numbers.json", "posthoc_ever.py", os.path.join("jobs", "posthoc_ever.sh")):   # рабочие версии: клон берёт HEAD
        shutil.copy(os.path.join(HERE, f), os.path.join(d, f))
    for f in ("REPORT-ORBIT-01.md", "report_numbers.json", "council_report.json", "report_notes.json", "report_check.json", "DEVIATIONS.md"):
        if os.path.exists(os.path.join(d, f)):
            os.remove(os.path.join(d, f))
    w = os.path.join(rep, "gha_par", "orbit01_test_an.sh")
    if not os.path.exists(w):
        with open(w, "w", encoding="utf-8") as f:
            f.write('#!/bin/bash\n# ORBIT-01: разбор теста (обёртка для проверки генератора отчёта)\nset -euo pipefail\n'
                    'exec bash experiments/2026-12-07_ORBIT-01/jobs/test_an.sh "$1"\n')
    for extra in [p for p in os.listdir(os.path.join(rep, "gha_par")) if re.fullmatch(r"orbit01_test_p\d\db\.sh", p)]:
        os.remove(os.path.join(rep, "gha_par", extra))
    git(rep, "add", "-A", REL, "gha_par")
    if git(rep, "status", "--porcelain"):
        git(rep, "commit", "-q", "-m", "проверка генератора отчёта: клон, не пушится")
    return rep


BASE = {"*": 0.6, "iso_l4": 0.42, "iso_l0.25": 0.93, "iso_l2": 0.9, "iso_l0.5": 0.8, "iso_l16": 0.2, "iso_l0.0625": 0.15, "iso_bad": 0.08,
        "diag_l1": 0.55, "diag_l4": 0.55, "diag_l0.25": 0.46, "diag_l16": 0.4, "diag_l0.0625": 0.42, "smg_l1": 0.75, "mult_l1": 0.08,
        "norm_l1": 0.0, "tanh_l1": 0.82, "tanh_flip": 0.85, "perm": 0.6}
SCENARIOS = {
    "А, эффекты разного знака": dict(shares=BASE),
    "Б, сбой цепочки (V2)": dict(shares=dict(BASE, perm=0.35)),
    "В, V4 с обратным знаком": dict(shares=dict(BASE, iso_bad=0.93, iso_l4=0.6, **{"iso_l0.25": 0.6})),
    "Г, повтор части 3": dict(shares=dict(BASE, diag_l4=0.4), retry=3),     # K1 и K5 одного знака: ветвь текста о K7
    "Д, эффектов нет": dict(shares=dict(BASE, iso_l4=0.6, iso_l2=0.6, **{"iso_l0.25": 0.6, "iso_l0.5": 0.6, "diag_l0.25": 0.55})),   # и провала в точке 1 нет
}
# сценарий Е (пост-хок): условие -> (сколько прогонов подложить, номер записи, где правда станет не ниже T)
DIPS = {"diag_l0.25": (7, 3), "diag_l1": (3, 2)}
SCENARIO_E = dict(shares=dict(BASE, **{"diag_l0.25": 0.55}), dips=DIPS)


def ru(x, d=4):
    """Число по-русски, как печатает генератор (формат, а не счёт)."""
    t = ("%.*f" % (d, x)).rstrip("0").rstrip(".")
    return ("0" if t in ("-0", "") else t).replace(".", ",").replace("-", "−")


def build(rep, sc):
    """Искусственный вывод 20 частей теста и задание разбора на нём. Возвращает код задания разбора."""
    d = os.path.join(rep, REL)
    sys.path.insert(0, d)
    import synth_stage
    sys.path.pop(0)
    cfg = J(d, "config_test.json")
    plan, runs = synth_stage.make_runs(cfg, sc["shares"], adapt=0.004)
    idx = (0, 4, 8, 12, 16, 20)                      # запись заглушки идёт до 1000 поколений; беру шесть точек как у теста
    for r in runs:
        for f in ("eval", "train", "rho", "ln_norm", "sig_ratio"):
            if f in r:
                r[f] = [r[f][j] for j in idx]
        r["g"] = [0, 50, 100, 150, 200, 250]
    if sc.get("dips"):
        thr = J(d, "params_test.json")["T"]
        by = {(r["cond"], r["seed"]): r for r in runs}
        ever = lambda c, s_: any(e is not None and e >= thr for e in by[(c, s_)]["eval"])
        id_seeds = {r["seed"] for r in runs if r["cond"].endswith("_id")}        # сиды сверок тождеств V1 не трогаю
        free = [s_ for s_ in sorted({r["seed"] for r in runs if r["cond"] == "diag_l1"})
                if s_ not in id_seeds and not any(ever(c, s_) for c in ("diag_l0.25", "diag_l1", "diag_l4"))]
        pos = 0
        for cond, (count, j) in sc["dips"].items():
            for s_ in free[pos:pos + count]:
                by[(cond, s_)]["eval"][j] = thr + 5.0     # не ниже T на записи j; итог остаётся ниже
            pos += count
        assert pos <= len(free), (pos, len(free))
    out_root = os.path.join(rep, "gha_out")
    shutil.rmtree(out_root, ignore_errors=True)
    for p in ("DEVIATIONS.md", "REPORT-ORBIT-01.md", "report_numbers.json"):
        if os.path.exists(os.path.join(d, p)):
            os.remove(os.path.join(d, p))
    for w in os.listdir(os.path.join(rep, "gha_par")):
        if re.fullmatch(r"orbit01_test_p\d\db\.sh", w):
            os.remove(os.path.join(rep, "gha_par", w))
    fsum = sha_file(os.path.join(d, "frozen.json"))
    plan_sha, core_sha = sha_file(os.path.join(d, "plan_test.json")), sha_file(os.path.join(d, "orbit_core.py"))
    for i in range(K):
        pd = os.path.join(out_root, "orbit01_test_p%02d%s" % (i, "b" if sc.get("retry") == i else ""))
        os.makedirs(pd)
        part = [r for r in runs if r["seed"] % K == i]
        with open(os.path.join(pd, "runs_part%dof%d.json" % (i, K)), "w", encoding="utf-8") as f:
            json.dump({"commit": PARTS_COMMIT, "error": None, "versions": {"python": "3.13.18", "numpy": "2.5.3"}, "seconds": 600.0 + i,
                       "stage": "test", "part": [i, K], "workers": 4, "plan_sha256": plan_sha, "core_sha256": core_sha,
                       "partial": False, "runs_planned": len(part), "runs": part}, f, ensure_ascii=False)
        open(os.path.join(pd, "steps.txt"), "w", encoding="utf-8").write(
            "сверка замороженных файлов: код 0\nrun_orbit.py test %d/%d: код 0, %d с\n" % (i, K, 611 + 13 * i))
        open(os.path.join(pd, "frozen_check.txt"), "w", encoding="utf-8").write(
            "замороженных файлов 21; расхождений 0\n%s  %s/frozen.json\n" % (fsum, REL))
        open(os.path.join(pd, "machine.txt"), "w", encoding="utf-8").write(
            "начало: 2026-12-08T04:46:%02dZ\nэтап test, часть %d из %d\nGITHUB_SHA=%s GITHUB_RUN_ID=1\nпроцессоров: 4\n"
            "Model name:                              %s\nконец: 2026-12-08T04:59:%02dZ\n" % (
                i, i, K, PARTS_COMMIT, "процессор-заглушка А" if i % 3 else "процессор-заглушка Б", i))
    if sc.get("retry") is not None:
        i = sc["retry"]
        fd = os.path.join(out_root, "orbit01_test_failed_p%02d" % i)
        os.makedirs(fd)
        open(os.path.join(fd, "steps.txt"), "w", encoding="utf-8").write("сверка замороженных файлов: код 0\nrun_orbit.py test %d/%d: код 1, 15 с\n" % (i, K))
        open(os.path.join(rep, "gha_par", "orbit01_test_p%02db.sh" % i), "w", encoding="utf-8").write(
            '#!/bin/bash\n# повтор части (заглушка)\nset -euo pipefail\nexec bash experiments/2026-12-07_ORBIT-01/jobs/test_part.sh %d 20 "$1"\n' % i)
        open(os.path.join(d, "DEVIATIONS.md"), "w", encoding="utf-8").write("- (заглушка) Часть %d упала и посчитана заново заданием `orbit01_test_p%02db`.\n" % (i, i))
    an = os.path.join(out_root, "orbit01_test_an")
    os.makedirs(an)
    r = run(rep, "bash", REL + "/jobs/test_an.sh", an, env={"ORBIT_NO_PIP": "1", "GITHUB_SHA": git(rep, "rev-parse", "HEAD"), "GITHUB_RUN_ID": "2"})
    return r.returncode


def gen(rep, *keys):
    r = run(rep, sys.executable, REL + "/make_report.py", REG[:8], *keys)
    return r.returncode, r.stdout + r.stderr


def posthoc_job(rep):
    """Настоящее пост-хок задание в клоне. Коммит задания обязан идти после коммита разбора: в клоне для этого пустой коммит."""
    ph = os.path.join(rep, "gha_out", "orbit01_posthoc_ever")
    shutil.rmtree(ph, ignore_errors=True)
    os.makedirs(ph)
    git(rep, "commit", "-q", "--allow-empty", "-m", "проверка генератора отчёта: коммит пост-хок задания (клон, не пушится)")
    r = run(rep, "bash", REL + "/jobs/posthoc_ever.sh", ph, env={"GITHUB_SHA": git(rep, "rev-parse", "HEAD"), "GITHUB_RUN_ID": "3"})
    return r.returncode, ph


# ---------- второй способ счёта того, что генератор считает сам
def expected_registry(rep, pn):
    out = J(rep, "gha_out", "orbit01_test_an", "outcome.json")
    g = out["gates"]
    v4 = bool(g["V4"]["ok"] and g["V4"]["diff"] < 0)
    res = {}
    for k in ("K1", "K2", "K5", "K6"):
        lab = out["labels"][k]["label"]
        if not g["chain_ok"]:
            res[k] = (None, None)
        elif lab == DIFFERS:
            res[k] = ("подтверждено", pn["w_diff"])
        elif lab == EQUIV:
            res[k] = ("разницы нет", pn["w_eq"]) if v4 else ("запись исхода", None)
        else:
            res[k] = ("гипотеза", None)
    return res, v4


def expected_expectations(rep, retried):
    an = os.path.join(rep, "gha_out", "orbit01_test_an")
    t, o, om, op = J(an, "test.json"), J(an, "outcome.json"), J(an, "outcome_Tm50.json"), J(an, "outcome_Tp50.json")
    lab, chain = o["labels"], o["gates"]["chain_ok"]
    tw = t["twins"]
    e = {"П1": int(lab["K2"]["label"] == DIFFERS and lab["K2"]["diff"] > 0) if chain else None,
         "П2": int(lab["K1"]["label"] == DIFFERS) if chain else None,
         "П3": int(lab["K5"]["label"] == DIFFERS and lab["K5"]["diff"] < 0) if chain else None,
         "П4": int(lab["K6"]["label"] == EQUIV) if chain else None,
         "П5": int(t["checks"]["secondary"]["S1a"]["diff"] >= 0.15),
         "П6": int(t["checks"]["gates"]["V2"]["p_mcnemar_exact"] >= 0.01 and t["checks"]["gates"]["V3"]["p_mcnemar_exact"] >= 0.01),
         "П7": int(len(tw) == 2 and all(x["pairs"] > 0 and x["identical"] == x["pairs"] for x in tw)),
         "П8": int(0.45 <= t["conditions"]["iso_l1"]["solved_share"] <= 0.75),
         "П9": int(all(om["labels"][k]["label"] == lab[k]["label"] == op["labels"][k]["label"] for k in ("K1", "K2", "K5", "K6"))) if chain else None,
         "П10": int(not retried)}
    return e


def brier(pairs):
    pairs = [(p, o) for p, o in pairs if o is not None]
    return round(sum((p - o) ** 2 for p, o in pairs) / len(pairs), 4) if pairs else None


def scenario_checks(rep, name, sc, pn):
    c_an = build(rep, sc)
    c, out = gen(rep, "--draft")
    chk("%s: задание разбора и генератор — код 0" % name, c_an == 0 and c == 0,
        "задание разбора или генератор падает на искусственном выводе полного размера")
    if c_an != 0 or c != 0:
        notes[name] = out[-500:]
        return None
    d = os.path.join(rep, REL)
    nums = J(d, "report_numbers.json")
    text = open(os.path.join(d, "REPORT-ORBIT-01.md"), encoding="utf-8").read()
    want, v4 = expected_registry(rep, pn)
    got = {r["check"]: (r["status"], r["weight"]) for r in nums["registry"]}
    chk("%s: ветви реестра те же, что по второму способу" % name, got == want and nums["V4_read_as_passed"] == v4,
        "генератор ставит статус или вес не по таблице ветвей PREREG §6 либо не применяет правило знака V4")
    exp = expected_expectations(rep, sc.get("retry") is not None)
    got_e = {r["id"]: r["outcome"] for r in nums["expectations"]}
    probs = {r["id"]: r["p"] for r in nums["expectations"]}
    chk("%s: исходы ожиданий П1–П10 те же, что по второму способу" % name, got_e == exp,
        "генератор считает исход ожидания не по правилу expectations_after_pilot.json: %s против %s" % (got_e, exp))
    b_wo = brier([(probs[k], v) for k, v in exp.items() if k != "П7"])
    b_all = brier([(probs[k], v) for k, v in exp.items()])
    o = J(rep, "gha_out", "orbit01_test_an", "outcome.json")
    b_bets = brier([(r["p"], r["outcome"]) for r in o["bets"] if r["id"] not in ("С4", "С5")])
    chk("%s: счёт Брайера (ожидания без П7 и с П7, ставки без С4 и С5) тот же" % name,
        nums["expectations_brier_without_P7"] == b_wo and nums["expectations_brier_all_played"] == b_all and nums["bets_brier_without_C4_C5"] == b_bets,
        "генератор считает Брайер по другому набору строк")
    # ---- то, что генератор пишет в записи сам: по второму способу, из json задания разбора
    t = J(rep, "gha_out", "orbit01_test_an", "test.json")
    why = []
    for r in nums["registry"]:
        k, claim, lab = r["check"], r["claim"], o["labels"][r["check"]]
        if not o["gates"]["chain_ok"]:
            if claim is not None:
                why.append("%s: запись при сбое цепочки" % k)
            continue
        if "Определение меры (PREREG, строки 90 и 126)" not in claim or "после последнего, 250-го, поколения не ниже T" not in claim:
            why.append("%s: нет определения меры" % k)
        if lab["label"] == UNSET and not ("Уровень проверки 0,00625 (семья из 8)" in claim and "опровержением не является (PREREG, строка 269)" in claim):
            why.append("%s: «не установлено» без уровня проверки или без оговорки" % k)
        if lab["label"] == EQUIV:
            lo, hi = lab["ci_tost"]
            want = "до границы %s0,15 остаётся %s." % ("−" if lo + 0.15 < 0.15 - hi else "+", ru(round(min(lo + 0.15, 0.15 - hi), 4)))
            if want not in claim or "о равенстве долей запись не говорит" not in claim or "(уровень 98,75 %)" not in claim:
                why.append("%s: «эквивалентно» без запаса до границы (%s), без оговорки или без уровня интервала" % (k, want))
    chk("%s: записи реестра несут определение меры, уровень проверки и запас до границы (второй способ)" % name, not why,
        "запись реестра читается сильнее своего ярлыка: %s" % why)
    why = []
    played = [(r["p"], r["outcome"]) for r in o["bets"] if r["id"] not in ("С4", "С5") and r["outcome"] is not None]
    over_b = round(sum(p for p, _ in played) / len(played) - sum(v for _, v in played) / len(played), 4)
    pe = [(probs[k], v) for k, v in exp.items() if k != "П7" and v is not None]
    over_e = round(sum(p for p, _ in pe) / len(pe) - sum(v for _, v in pe) / len(pe), 4)
    if nums.get("bets_without_C4_C5_overconfidence") != over_b or nums.get("expectations_without_P7_overconfidence") != over_e:
        why.append("самообман: %s и %s против %s и %s" % (nums.get("bets_without_C4_C5_overconfidence"), nums.get("expectations_without_P7_overconfidence"), over_b, over_e))
    bets_rows = [l for l in text.splitlines() if re.match(r"\| С\d+ \|", l)]
    if len(bets_rows) != len(o["bets"]) or any(re.search(r"(?<![\w.,])[+-]?\d+\.\d", l) or re.search(r"(?<![\w.,])-\d", l) for l in bets_rows):
        why.append("в строках ставок есть десятичная точка или дефис-минус")
    if o["gates"]["chain_ok"]:
        conf = t["checks"]["confirmatory"]
        for kk, ka, kb in (("K7", "K1", "K5"), ("K8", "K2", "K6")):
            da, db = conf[ka]["diff"], conf[kb]["diff"]
            word = "разного знака" if da * db < 0 else ("одного знака" if da * db > 0 else "с нулём у одного из правил")
            if "%s — разности %s (`iso` " % (kk, word) not in text:
                why.append("%s: знак разностей назван не по данным (%s, %s)" % (kk, da, db))
        sec = t["checks"]["secondary"]
        dip = sec["S1a"]["ci95"][0] > 0 and sec["S1b"]["ci95"][0] > 0
        if ("лежат выше нуля: в точке настройки доля ниже, чем у соседей" in text) != dip or ("условие снятия" not in text.lower()):
            why.append("строка о точке 1 не по интервалам S1a и S1b")
        # абзац §5 о том же: ветвь «условие снятия КВ-8 не выполнено» против «по этим интервалам не решается»
        if ("не выполнено: оба интервала лежат выше нуля (читать условие через два интервала 95 % решено после данных), пункт остаётся в описи" in text) != dip \
                or ("по этим двум интервалам не решается: хотя бы один из них содержит ноль или лежит ниже нуля" in text) == dip:
            why.append("абзац §5 о точке 1 и условии снятия КВ-8 не по интервалам S1a и S1b")
        if "в точке 4 — 33 и 33 из 40" not in text:
            why.append("нет чисел длинных пилотов в точке 4")
    chk("%s: самообман, строки ставок, знак разностей у K7 и K8, строка о точке 1 (второй способ)" % name, not why,
        "генератор считает или называет это не по данным: %s" % why)
    branches = None
    if o["gates"]["chain_ok"]:
        conf, sec = t["checks"]["confirmatory"], t["checks"]["secondary"]
        branches = {"k78_same_sign": [kk for kk, ka, kb in (("K7", "K1", "K5"), ("K8", "K2", "K6")) if conf[ka]["diff"] * conf[kb]["diff"] > 0],
                    "k78_opposite_sign": [kk for kk, ka, kb in (("K7", "K1", "K5"), ("K8", "K2", "K6")) if conf[ka]["diff"] * conf[kb]["diff"] < 0],
                    "dip_at_point_1": bool(sec["S1a"]["ci95"][0] > 0 and sec["S1b"]["ci95"][0] > 0),
                    "equiv_low_side_nearer": [k for k in ("K1", "K2", "K5", "K6") if o["labels"][k]["label"] == EQUIV
                                              and o["labels"][k]["ci_tost"][0] + 0.15 < 0.15 - o["labels"][k]["ci_tost"][1]],
                    "equiv_high_side_nearer": [k for k in ("K1", "K2", "K5", "K6") if o["labels"][k]["label"] == EQUIV
                                               and o["labels"][k]["ci_tost"][0] + 0.15 >= 0.15 - o["labels"][k]["ci_tost"][1]],
                    "unset": [k for k in ("K1", "K2", "K5", "K6") if o["labels"][k]["label"] == UNSET]}
    notes[name] = {"registry": {k: list(v) for k, v in got.items()}, "expectations": got_e, "report_lines": text.count("\n"), "branches": branches}
    return text, nums


def main():
    if len(sys.argv) not in (2, 3):
        print(__doc__)
        return 2
    work = os.path.abspath(sys.argv[1])
    if os.path.exists(work):
        shutil.rmtree(work)
    os.makedirs(work)
    rep = make_clone(work)
    d = os.path.join(rep, REL)
    an = os.path.join(rep, "gha_out", "orbit01_test_an")
    pn = J(d, "prereg_numbers.json")
    texts = {}
    for name, sc in SCENARIOS.items():
        texts[name] = scenario_checks(rep, name, sc, pn)
    names = list(SCENARIOS)
    if all(texts.values()):
        ta, tb, tc, tg, td = (texts[x][0] for x in names)
        na, nb, nc, ng, nd = (texts[x][1] for x in names)
        st = lambda nn: sorted(r["status"] or "нет" for r in nn["registry"])
        chk("сценарии дают разные ветви: «подтверждено», «разницы нет», «гипотеза», «запись исхода» и сбой цепочки",
            st(na) == ["гипотеза", "подтверждено", "подтверждено", "разницы нет"] and st(nb) == ["нет"] * 4
            and st(nc) == ["гипотеза", "запись исхода", "запись исхода", "запись исхода"] and st(nd) == ["разницы нет"] * 4,
            "заглушка не доходит до какой-то ветви, и её текст остаётся непроверенным: %s" % [st(x) for x in (na, nb, nc, nd)])
        chk("Б: отчёт называет сбой цепочки и не печатает ни одной записи реестра",
            "**СБОЙ ЦЕПОЧКИ:** не прошли контроли V2" in tb and "Сбой цепочки: в реестр ничего не идёт" in tb and "- **K1.**" not in tb,
            "при сбое цепочки отчёт печатает ярлыки или записи реестра")
        chk("В: отчёт пишет, что V4 читается как не пройденный, и не ставит «разницы нет»",
            "читается как НЕ пройденный" in tc and "| разницы нет |" not in tc and "Правило знака V4" in tc,
            "ярлык «эквивалентно» читается как «разницы нет» при положительном контроле с обратным знаком")
        chk("Г: повтор части назван в §2 и в §8; П10 — не сбылось",
            "Повторные задания: orbit01_test_p03b.sh; папки сбойных частей: orbit01_test_failed_p03" in tg
            and "(найдено скриптом) Повтор сбойной части" in tg and "(заглушка) Часть 3 упала" in tg,
            "повтор части не попадает в отчёт")
        chk("А: «различие вверх» у K2 названо с оговоркой о времени записи чтения",
            "**«Различие вверх»** (K2, λ = 1/4)" in ta and "по отношению к пилоту оно пост-хок" in ta,
            "исход «выше» печатается без оговорки PREREG §7")
        br = [notes[x]["branches"] for x in names if notes[x].get("branches")]
        chk("сценарии дают обе ветви новых текстов: разности у K7 или K8 одного и разного знака; провал в точке 1 есть и нет; "
            "у «эквивалентно» ближе нижняя граница и ближе верхняя; есть запись «не установлено»",
            any(b["k78_same_sign"] for b in br) and any(b["k78_opposite_sign"] for b in br) and any(b["dip_at_point_1"] for b in br)
            and any(not b["dip_at_point_1"] for b in br) and any(b["equiv_low_side_nearer"] for b in br)
            and any(b["equiv_high_side_nearer"] for b in br) and any(b["unset"] for b in br),
            "проверка текста не имеет входа, на котором ответ был бы другим: %s" % br)
        chk("А: у K7 и K8 и у вторичных сравнений ярлык не печатается",
            "| описание, без ярлыка |" in ta and not re.search(r"^\| S\d[a-d] \|.*(различие|эквивалентно|не установлено)", ta, re.M),
            "ярлык функции у описательных сравнений попадает в отчёт как вердикт")

    # ---------- порча входа по одному месту (на выводе сценария А)
    build(rep, SCENARIOS[names[0]])
    c0, _ = gen(rep, "--draft")
    p7 = os.path.join(rep, "gha_out", "orbit01_test_p07")

    def edit_text(path, fn):
        s = open(path, encoding="utf-8").read()
        open(path, "w", encoding="utf-8").write(fn(s))

    def edit_json(path, fn):
        o = json.load(open(path, encoding="utf-8"))
        fn(o)
        json.dump(o, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1, sort_keys=True)

    def setk(o, path, v):
        for k in path[:-1]:
            o = o[k]
        o[path[-1]] = v

    tx = lambda a, b, cnt=-1: (lambda p: edit_text(p, lambda s: s.replace(a, b, cnt)))
    js = lambda path, v: (lambda p: edit_json(p, lambda o: setk(o, path, v)))
    cases = [
        ("обёртка счёта: лишняя строка", os.path.join(rep, "gha_par", "orbit01_test_p05.sh"), lambda p: edit_text(p, lambda s: s + "echo лишняя строка\n"), "обёртка orbit01_test_p05.sh"),
        ("обёртка счёта: чужой номер части", os.path.join(rep, "gha_par", "orbit01_test_p05.sh"), tx("test_part.sh 5 20", "test_part.sh 6 20"), "обёртка orbit01_test_p05.sh"),
        ("обёртка разбора: другой вызов", os.path.join(rep, "gha_par", "orbit01_test_an.sh"), tx('test_an.sh "$1"', 'test_an.sh "$1" || true'), "обёртка orbit01_test_an.sh"),
        ("часть: первая строка steps.txt", os.path.join(p7, "steps.txt"), tx("сверка замороженных файлов: код 0", "сверка замороженных файлов: код 1"), "первая строка steps.txt"),
        ("часть: счёт с кодом 1", os.path.join(p7, "steps.txt"), tx("7/20: код 0", "7/20: код 1"), "строка счёта в steps.txt"),
        ("часть: другая сумма frozen.json", os.path.join(p7, "frozen_check.txt"), tx("  " + REL, "0  " + REL), "в frozen_check.txt нет суммы"),
        ("часть: файл изменён после разбора", os.path.join(p7, "runs_part7of20.json"), lambda p: edit_text(p, lambda s: s + " "), "сумма файла части"),
        ("разбор: другая сумма frozen.json в machine.txt", os.path.join(an, "machine.txt"), tx("  " + REL + "/frozen.json", "0  " + REL + "/frozen.json"), "в machine.txt задания разбора нет суммы"),
        ("разбор: шаг с кодом 1", os.path.join(an, "steps.txt"), tx("исход и ставки: код 0", "исход и ставки: код 1"), "шаги задания разбора"),
        ("разбор: шагов 12", os.path.join(an, "steps.txt"), lambda p: edit_text(p, lambda s: "\n".join(s.splitlines()[:-1]) + "\n"), "шаги задания разбора"),
        ("разбор: расхождение пересчёта", os.path.join(an, "recheck.json"), lambda p: edit_json(p, lambda o: o["mismatches"].append("подложено")), "пересчёт вторым способом"),
        ("разбор: другая сумма плана", os.path.join(an, "test.json"), js(["input", "plan_sha256"], ["0" * 64]), "сумма плана"),
        ("разбор: другая сумма ядра", os.path.join(an, "test.json"), js(["input", "core_sha256"], ["0" * 64]), "сумма ядра"),
        ("разбор: другой порог", os.path.join(an, "test.json"), js(["params", "T"], -400.0), "порог разбора"),
        ("разбор: прогонов меньше плана", os.path.join(an, "test.json"), js(["input", "runs"], 8479), "число прогонов"),
        ("разбор: часть посчитана до регистрации", os.path.join(an, "test.json"), js(["input", "commits"], [git(rep, "rev-parse", REG + "~1")]), "не идёт после регистрации"),
        ("разбор: сверка частей с расхождением", os.path.join(an, "parts_check.txt"), tx("расхождений 0", "расхождений 1"), "parts_check.txt"),
        ("разбор: часть с полем error", os.path.join(an, "raw_status.txt"), tx("с полем error: 0", "с полем error: 1"), "raw_status.txt"),
        ("разбор: чувствительность без другого сида", os.path.join(an, "sens_drop100000.json"), js(["dropped_seed"], 100001), "не без первого сида"),
        ("регистрация: PREREG изменён", os.path.join(d, "PREREG-ORBIT-01.md"), lambda p: edit_text(p, lambda s: s + "\n"), "PREREG-ORBIT-01.md отличается"),
        ("регистрация: ожидания изменены", os.path.join(d, "expectations_after_pilot.json"), tx("0.9", "0.8", 1), "expectations_after_pilot.json отличается"),
        ("регистрация: frozen.json изменён", os.path.join(d, "frozen.json"), lambda p: edit_text(p, lambda s: s + "\n"), "frozen.json отличается"),
        ("замороженный файл изменён", os.path.join(d, "outcome_orbit.py"), lambda p: edit_text(p, lambda s: s + "\n# правка\n"), "замороженные файлы в рабочей копии"),
        ("пилоты: число решённых изменено", os.path.join(d, "pilot_numbers.json"), js(["pilots", 0, "iso", "4", "solved"], 34), "строка таблицы пилотов PREREG не сходится"),
        ("пилоты: число у diag изменено", os.path.join(d, "pilot_numbers.json"), js(["pilots", 1, "diag", "1/4", "solved"], 39), "строка таблицы пилотов PREREG не сходится"),
        ("пилоты: порог изменён", os.path.join(d, "pilot_numbers.json"), js(["pilots", 1, "T"], -670.0), "строка таблицы «скорость» PREREG не сходится"),
    ]
    bad = []
    for name, path, fn, want in cases:
        bak = path + ".bak"
        shutil.copy2(path, bak)
        fn(path)
        c, out = gen(rep, "--draft")
        shutil.move(bak, path)
        if not (c == 1 and want in out):
            bad.append("%s: код %d" % (name, c))
    extra = os.path.join(rep, "gha_out", "orbit01_test_p07b")
    shutil.copytree(p7, extra)
    c, out = gen(rep, "--draft")
    shutil.rmtree(extra)
    if not (c == 1 and "части счёта не 0…19" in out):
        bad.append("лишняя папка части: код %d" % c)
    pil = os.path.join(d, "pilot_numbers.json")
    shutil.move(pil, pil + ".bak")
    c, out = gen(rep, "--draft")
    shutil.move(pil + ".bak", pil)
    if not (c == 1 and "нет pilot_numbers.json" in out):
        bad.append("нет файла чисел пилотов: код %d" % c)
    c_nd, out_nd = gen(rep)             # без --draft и без оценки совета
    if not (c_nd == 1 and "нет council_report.json" in out_nd):
        bad.append("без оценки совета и без --draft: код %d" % c_nd)
    c1, _ = gen(rep, "--draft")
    notes["порча входа"] = {"случаев": len(cases) + 3, "не пойманы": bad}
    chk("порча входа: каждый из %d случаев — код 1 с нужной причиной; до и после порчи — код 0" % (len(cases) + 3),
        not bad and c0 == 0 and c1 == 0, "сверка генератора не умеет отвечать «нет»: %s" % bad)

    # ---------- редкие ветви текста на подправленном json разбора
    def with_edits(edits):
        baks = []
        for fname, fn in edits:
            p = os.path.join(an, fname)
            shutil.copy2(p, p + ".bak")
            baks.append(p)
            edit_json(p, fn)
        c, out = gen(rep, "--draft")
        text = open(os.path.join(d, "REPORT-ORBIT-01.md"), encoding="utf-8").read() if c == 0 else out
        for p in baks:
            shutil.move(p + ".bak", p)
        return c, text

    def m1(o):
        o["labels"]["K5"].update(label=SMALL, differs=True, equivalent=True)
        o["labels"]["K6"].update(label=EQUIV, differs=False, equivalent=True)
        o["reading"]["diag (K5, K6)"] = {"category": "в обеих точках отличие не больше интересного; хотя бы в одной оно есть", "points": ["λ = 4"],
                                         "by_point": {"λ = 4": "отличие есть (доля ниже), но меньше интересного", "λ = 1/4": "в пределах ±порога интересного разницы нет"}}
    c, t = with_edits([("outcome.json", m1)])
    chk("редкая ветвь: «различие меньше интересного» — «гипотеза» без веса; третья категория машинного чтения читается как «не установлено»",
        c == 0 and "| K5 | «различие меньше интересного» | %d | гипотеза | без веса |" % J(d, "report_numbers.json")["prereg_lines"][SMALL] in t
        and "`diag`: не установлено (уточнение машинного чтения" in t and "Запись исхода: отличие есть, но меньше 0,15." in t,
        "ветвь «различие меньше интересного» получает вес или третья категория читается как опровержение")

    def m2a(o):
        o["labels"]["K1"]["label"] = UNSET

    def m2b(o):
        o["confirmatory"]["K2"]["same_verdict"] = False
        o["confirmatory"]["K2"]["without_seed"]["verdict"] = UNSET
        o["secondary"]["S4a"]["same_verdict"] = False
        o["gates"]["V3"]["without_seed"]["p_mcnemar_exact"] = 0.004
    c, t = with_edits([("outcome_Tm50.json", m2a), ("sens_drop100000.json", m2b)])
    chk("редкая ветвь: смена ярлыка при сдвиге порога и без первого сида названа рядом с вердиктом",
        c == 0 and "Чувствительность: при T − 50 ярлык другой: «не установлено»" in t and "Чувствительность: без сида 100000 ярлык другой: «не установлено»" in t
        and "Ярлык меняется при сдвиге порога у: K1." in t and "Без сида 100000 ярлык меняется у: K2." in t and "V3 — **не пройден**" in t
        and "ярлык функции меняется у: S4a" in t and re.search(r"^\| П9 \|.*\| не сбылось \|", t, re.M) is not None,
        "смена ярлыка при T ± 50 или без сида 100000 не попадает в строку вердикта (PREREG §5)")

    def m3a(o):
        o["twins"][0]["identical"] = o["twins"][0]["pairs"] - 1

    def m3b(o):
        o["repeats"]["K4"] = {"repeats": None, "twin_declared": True, "pairs": 400, "identical": 399}
    c, t = with_edits([("test.json", m3a), ("outcome.json", m3b)])
    chk("редкая ветвь: близнецы совпали не на всех сидах — чтение K3 и K4 отложено, П7 не сбылось",
        c == 0 and "близнецы совпали не на всех сидах: чтение отложено до выяснения причины" in t and re.search(r"^\| П7 \|.*\| не сбылось \|", t, re.M) is not None,
        "несовпавшие близнецы читаются как повтор K1 и K2 по построению")

    # ---------- числа отчёта против файлов данных
    c, _ = gen(rep, "--draft")
    DATA = ["gha_out/orbit01_test_an", REL + "/report_numbers.json", REL + "/prereg_numbers.json", REL + "/expectations_after_pilot.json",
            REL + "/bets.json", REL + "/pilot_numbers.json"]
    r = run(rep, sys.executable, "tools/ledger.py", "audit", REL + "/REPORT-ORBIT-01.md", "--data", *DATA)
    m = re.search(r"чисел: (\d+); найдено: (\d+); неинформативно[^:]*: (\d+); не найдено: (\d+)", r.stdout)
    notes["сверка чисел"] = r.stdout.splitlines()[0] if r.stdout else r.stderr[-300:]
    chk("числа отчёта есть в файлах данных (`ledger.py audit`: не найдено 0)", c == 0 and m is not None and int(m.group(4)) == 0,
        "в тексте отчёта есть число, которого нет ни в json раннера, ни в report_numbers.json")
    words = "установлен|доказан|всегда|только|не может|вдвое|причин|потому|механизм|разницы нет|не видно|не нужн"
    text = open(os.path.join(d, "REPORT-ORBIT-01.md"), encoding="utf-8").read()
    hits = sorted(set(x.group(0).lower() for x in re.finditer(words, text, re.I)))
    notes["слова-замки в отчёте сценария А"] = hits
    chk("слова-замки в отчёте: одни имена ярлыка и статуса («не установлено», «разницы нет»)",
        all(h in ("установлен", "разницы нет") for h in hits) and len(re.findall("установлен", text, re.I)) == len(re.findall("не установлено", text, re.I)),
        "в постоянном тексте генератора есть слово-замок без области и опоры: %s" % hits)

    # ---------- сценарий Е: пост-хок задание «хоть раз» на подложенных прогонах с известным счётом
    c_an = build(rep, SCENARIO_E)
    c_ph, ph = posthoc_job(rep)
    c, out = gen(rep, "--draft")
    chk("Е: задание разбора, пост-хок задание и генератор — код 0", c_an == 0 and c_ph == 0 and c == 0,
        "пост-хок задание или генератор падает на выводе с прогонами «был не ниже T и закончил ниже»: %s" % out[-300:])
    if c_an == 0 and c_ph == 0 and c == 0:
        te = open(os.path.join(d, "REPORT-ORBIT-01.md"), encoding="utf-8").read()
        t, p = J(an, "test.json"), J(ph, "posthoc_ever.json")
        cs = t["conditions"]
        fa, fb = cs["diag_l0.25"]["solved"], cs["diag_l1"]["solved"]
        row = next((l for l in te.splitlines() if l.startswith("| K6 | %d и %d из 400;" % (fa, fb))), "")
        chk("Е: счёт «хоть раз» в отчёте равен подложенному (7 и 3 прогона; остальные условия — 0)",
            "`diag_l0.25` — 7 из 400; `diag_l1` — 3 из 400" in te and "`iso_l1` — 0 из 400" in te and "| %d и %d из 400;" % (fa + 7, fb + 3) in row
            and all(v["ever_not_final"] == DIPS.get(c_, (0, 0))[0] for c_, v in p["conditions"].items()),
            "блок «хоть раз» печатает счёт по итогу или не тот столбец пост-хок вывода")
        cells = [x.strip() for x in next((l for l in te.splitlines() if l.startswith("| `diag_l0.25` | %d из 400 |" % fa)), "").split("|")]
        chk("Е: столбец «хоть раз» таблицы условий — доля побывавших не ниже T, а не доля по итогу",
            len(cells) > 5 and cells[5] == ru(cs["diag_l0.25"]["ever_solved_share"]) and cells[3] == ru(cs["diag_l0.25"]["solved_share"])
            and cs["diag_l0.25"]["ever_solved_share"] != cs["diag_l0.25"]["solved_share"],
            "столбец «хоть раз» берётся из доли по итогу")
        chk("Е: пост-хок блок назван пост-хоком и вердиктов не меняет; ярлыки по обоим чтениям — из вывода задания",
            "**К чтению меры — пост-хок, после данных**" in te and "Вердикты опыта выносит разбор регистрации; эта таблица их не меняет." in te
            and all(("Пост-хок, после данных (вердикта не меняет)" in r["claim"]) for r in J(d, "report_numbers.json")["registry"])
            and all("| %s |" % p["checks"]["confirmatory"][k]["ever"]["verdict"] in next((l for l in te.splitlines() if l.startswith("| %s | " % k) and "; p = " in l), "")
                    for k in ("K1", "K2", "K5", "K6")),
            "пост-хок пересчёт подан как вердикт или ярлык второго чтения взят не из вывода задания")

        ph_cases = [
            ("шаг с кодом 1", os.path.join(ph, "steps.txt"), tx("пост-хок: мера «хоть раз»: код 0", "пост-хок: мера «хоть раз»: код 1"), "шаги пост-хок задания"),
            ("шагов меньше", os.path.join(ph, "steps.txt"), lambda q: edit_text(q, lambda s: s.splitlines()[0] + "\n"), "шаги пост-хок задания"),
            ("другая сумма frozen.json", os.path.join(ph, "machine.txt"), tx("  " + REL + "/frozen.json", "0  " + REL + "/frozen.json"), "в machine.txt пост-хок задания нет суммы"),
            ("другой test.json", os.path.join(ph, "machine.txt"), tx("  " + os.path.join(an, "test.json"), "0  " + os.path.join(an, "test.json")), "читало не тот test.json"),
            ("test.json изменён после пост-хока", os.path.join(an, "test.json"), lambda q: edit_text(q, lambda s: s + " "), "читало не тот test.json"),
            ("другой файл части", os.path.join(ph, "machine.txt"), tx("/runs_part7of20.json", "/runs_part7of20.json.старый"), "читало не те файлы частей"),
            ("скрипт изменён после задания", os.path.join(d, "posthoc_ever.py"), lambda q: edit_text(q, lambda s: s + "\n# правка\n"), "posthoc_ever.py в ветке не тот"),
            ("задание на коммите разбора", os.path.join(ph, "machine.txt"), tx("GITHUB_SHA=" + git(rep, "rev-parse", "HEAD"), "GITHUB_SHA=" + git(rep, "rev-parse", "HEAD~1")), "не идёт после задания разбора"),
            ("самопроверка с расхождением", os.path.join(ph, "posthoc_ever.json"), lambda q: edit_json(q, lambda o: o["self_check"]["mismatches"].append("подложено")), "самопроверка пост-хок скрипта"),
            ("другой порог", os.path.join(ph, "posthoc_ever.json"), js(["T"], -400.0), "с другим порогом"),
            ("ярлык по мере регистрации другой", os.path.join(ph, "posthoc_ever.json"), js(["checks", "confirmatory", "K1", "final", "verdict"], "подложено"), "по мере регистрации не равен ярлыку разбора"),
            ("счёт условия другой", os.path.join(ph, "posthoc_ever.json"), js(["conditions", "iso_l1", "final"], 1), "числа условия iso_l1"),
        ]
        bad = []
        for name, path, fn, want in ph_cases:
            shutil.copy2(path, path + ".bak")
            fn(path)
            c, out = gen(rep, "--draft")
            shutil.move(path + ".bak", path)
            if not (c == 1 and want in out):
                bad.append("%s: код %d" % (name, c))
        c1, _ = gen(rep, "--draft")
        notes["порча входа пост-хок задания"] = {"случаев": len(ph_cases), "не пойманы": bad}
        chk("Е: порча входа пост-хок задания: каждый из %d случаев — код 1 с нужной причиной; после порчи — код 0" % len(ph_cases),
            not bad and c1 == 0, "сверки пост-хок задания не умеют отвечать «нет»: %s" % bad)

        def flip(o):
            o["checks"]["confirmatory"]["K6"]["same_verdict"] = False
            o["checks"]["confirmatory"]["K6"]["ever"]["verdict"] = UNSET
            o["verdict_changed"] = sorted(set(o["verdict_changed"]) | {"K6"})
        pj = os.path.join(ph, "posthoc_ever.json")
        shutil.copy2(pj, pj + ".bak")
        edit_json(pj, flip)
        c, out = gen(rep, "--draft")
        tf = open(os.path.join(d, "REPORT-ORBIT-01.md"), encoding="utf-8").read() if c == 0 else out
        k6 = next((r["claim"] for r in J(d, "report_numbers.json")["registry"] if r["check"] == "K6"), "") if c == 0 else ""
        shutil.move(pj + ".bak", pj)
        chk("Е, редкая ветвь: ярлык по второму чтению другой — назван в §1, §4, §9 и в записи реестра",
            c == 0 and "ярлык **другой — «не установлено»**" in tf and "По второму чтению ярлык другой у: K6 — «не установлено» вместо" in tf
            and "ярлык другой у: K6 (§4, пост-хок)" in tf and "ярлык другой: «не установлено»" in k6 and "**" not in k6,
            "смена ярлыка по второму чтению меры не попадает в строку вердикта или в запись")
        c, _ = gen(rep, "--draft")
        r = run(rep, sys.executable, "tools/ledger.py", "audit", REL + "/REPORT-ORBIT-01.md", "--data", *(DATA + ["gha_out/orbit01_posthoc_ever"]))
        m = re.search(r"чисел: (\d+); найдено: (\d+); неинформативно[^:]*: (\d+); не найдено: (\d+)", r.stdout)
        notes["сверка чисел, сценарий Е"] = r.stdout.splitlines()[0] if r.stdout else r.stderr[-300:]
        te = open(os.path.join(d, "REPORT-ORBIT-01.md"), encoding="utf-8").read()
        hits = sorted(set(x.group(0).lower() for x in re.finditer(words, te, re.I)))
        chk("Е: числа отчёта с пост-хок блоком есть в файлах данных; слова-замки — одни имена ярлыка и статуса",
            c == 0 and m is not None and int(m.group(4)) == 0 and all(h in ("установлен", "разницы нет") for h in hits)
            and len(re.findall("установлен", te, re.I)) == len(re.findall("не установлено", te, re.I)),
            "в пост-хок блоке есть число не из файлов данных или слово-замок без опоры: %s" % hits)

    res = {"script": REL + "/checks_report.py", "generator": os.path.relpath(GEN, ROOT), "generator_sha256": sha_file(GEN),
           "checks": checks, "fail_modes": fail_modes, "notes": notes, "passed": sum(checks.values()), "total": len(checks)}
    if len(sys.argv) == 3:
        with open(sys.argv[2], "w", encoding="utf-8") as f:
            json.dump(res, f, ensure_ascii=False, indent=1)
    print("проверок %d, прошло %d" % (len(checks), sum(checks.values())))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
