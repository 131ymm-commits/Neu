#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ORBIT-01: проверка самих проверок генератора отчёта. Мутант — одна механическая правка make_report.py.
checks_report.py запускается с мутантом вместо генератора (переменная ORBIT_REPORT_GEN) и обязан ответить кодом 1.
Числа проверок — заглушки (synth_stage.py); о задаче они ничего не говорят.

Запуск (из корня репозитория; идёт около четверти часа на 4 процессорах):
  python3 experiments/2026-12-07_ORBIT-01/mutants_report.py <рабочая папка> [имя мутанта ...]
Итог — experiments/2026-12-07_ORBIT-01/checks_report_mutants.json (пишется, если запущены все мутанты). Код выхода 1, если мутант выжил.
"""
import concurrent.futures as cf
import hashlib
import json
import os
import subprocess
import sys
import time

E = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(E))
SRC = open(os.path.join(E, "make_report.py"), encoding="utf-8").read()

# имя: (что меняется словами, старая строка, новая строка)
MUT = {
    "m1_v4sign": ("правило знака V4 выключено: положительный контроль с обратным знаком читается как пройденный",
                  'V4_SIGN_OK = g["V4"]["diff"] is not None and g["V4"]["diff"] < 0', 'V4_SIGN_OK = True'),
    "m2_brier": ("счёт Брайера ожиданий «без П7» берёт все строки",
                 'BR_E, N_E = brier([r for r in exp_rows if r["brier"]])', 'BR_E, N_E = brier(exp_rows)'),
    "m3_wrappers": ("обёртка задания счёта не сверяется со своей частью",
                    'need(cm is not None and int(cm.group(1)) == int(wm.group(1)) and int(cm.group(2)) == PARTS,', 'need(True,'),
    "m4_small_weight": ("ветвь «различие меньше интересного» получает статус «подтверждено» и вес",
                        '"status": "гипотеза", "weight": None, "line": LINE[SMALL],',
                        '"status": "подтверждено", "weight": PN["w_diff"], "line": LINE[SMALL],'),
    "m5_p10": ("исход ожидания П10 не смотрит на повторные задания и папки сбойных частей",
               'ok = not retry_wrappers and not failed_dirs and len(part_secs) == PARTS and RAW[1] == 0',
               'ok = len(part_secs) == PARTS and RAW[1] == 0'),
    "m6_parts_sum": ("сумма файла части не сверяется с суммой, записанной заданием разбора",
                     'need(an_part_sums.get((base, files[0])) == sha_file(os.path.join(d, files[0])),', 'need(True,'),
    "m7_pilot_row": ("строка таблицы пилотов PREREG не сверяется с pilot_numbers.json",
                     'need(sum(1 for l in PREREG_LINES if l.strip() == row) == 1, "строка таблицы пилотов PREREG не сходится с pilot_numbers.json: %s" % row)',
                     'need(True, "строка таблицы пилотов PREREG не сходится с pilot_numbers.json: %s" % row)'),
    "m7b_speed_row": ("строка таблицы «скорость» PREREG не сверяется с pilot_numbers.json",
                      'need(sum(1 for l in PREREG_LINES if l.strip() == row) == 1, "строка таблицы «скорость» PREREG не сходится с pilot_numbers.json: %s" % row)',
                      'need(True, "строка таблицы «скорость» PREREG не сходится с pilot_numbers.json: %s" % row)'),
    "m8_posthoc_selfcheck": ("самопроверка пост-хок скрипта не читается",
                             'need(PH["self_check"]["mismatches"] == [] and PH["self_check"]["compared"] > 0, "самопроверка пост-хок скрипта не чистая")',
                             'need(True, "самопроверка пост-хок скрипта не чистая")'),
    "m9_measure_def": ("запись реестра идёт без определения меры",
                       'tail = posthoc_sentence(k) + " " + MEASURE_DEF + " " + SCOPE +', 'tail = posthoc_sentence(k) + " " + SCOPE +'),
    "m10_unset_level": ("в записи «не установлено» печатается уровень семьи вместо уровня проверки",
                        'n(ALPHA, 5), FAMILY, UNSET_NOTE[:-1]', 'n(T["params"]["alpha_family"], 5), FAMILY, UNSET_NOTE[:-1]'),
    "m11_reserve": ("запас до границы эквивалентности считается только от верхней границы",
                    'round(min(r["ci_tost"][0] + MARGIN, MARGIN - r["ci_tost"][1]), 4)', 'round(MARGIN - r["ci_tost"][1], 4)'),
    "m12_ru_nums": ("основание ставки печатается с десятичной точкой и дефисом",
                    'ru_nums(r["basis"]) + (', 'r["basis"] + ('),
    "m13_ever_column": ("в столбце «хоть раз» печатается доля по итогу",
                        'n(s["ever_solved_share"], 4), n(s["final_median"], 1)', 'n(s["solved_share"], 4), n(s["final_median"], 1)'),
    "m14_posthoc_sha": ("коммит пост-хок задания не сверяется с коммитом задания разбора",
                        'need(PH_SHA != AN_SHA and is_ancestor(AN_SHA, PH_SHA),', 'need(True,'),
    "m15a_dip_s1": ("строка §1 о точке 1 пишет «провал есть» при любых интервалах",
                    '\n    dip_seen = sec["S1a"]["ci95"][0] > 0 and sec["S1b"]["ci95"][0] > 0\n', '\n    dip_seen = True\n'),
    "m15b_dip_s5": ("абзац §5 о точке 1 пишет «провал есть» при любых интервалах",
                    '\ndip_seen = sec["S1a"]["ci95"][0] > 0 and sec["S1b"]["ci95"][0] > 0\n', '\ndip_seen = True\n'),
    "m16_k78sign": ("у K7 и K8 разности названы «разного знака» при любых данных",
                    '"разного знака" if da * db < 0 else ("одного знака" if da * db > 0 else "с нулём у одного из правил")', '"разного знака"'),
    "m17_calib": ("самообман считается с обратным знаком",
                  'keep(tag + "_overconfidence", round(mp - hit, 4))', 'keep(tag + "_overconfidence", round(hit - mp, 4))'),
    "m18_posthoc_final": ("ярлык пост-хок задания по мере регистрации не сверяется с ярлыком разбора",
                          'need(PH["checks"]["confirmatory"][k]["final"]["verdict"] == T["checks"]["confirmatory"][k]["verdict"],', 'need(True,'),
    "m19_posthoc_cond": ("числа условий пост-хок задания не сверяются с числами разбора",
                         'need(PH["conditions"][c]["final"] == T["conditions"][c]["solved"] and PH["conditions"][c]["ever_share"] == T["conditions"][c]["ever_solved_share"],',
                         'need(True,'),
    "m20_level": ("уровень интервала вердикта печатается как 1 − α вместо 1 − 2α",
                  'round(100.0 * (1.0 - 2.0 * ALPHA), 4)', 'round(100.0 * (1.0 - ALPHA), 4)'),
    "m21_posthoc_same": ("пост-хок фраза записи реестра пишет «тот же» при любом ярлыке",
                         '"тот же" if c["same_verdict"] else "другой", e["verdict"], sg(e["diff"], 4)', '"тот же", e["verdict"], sg(e["diff"], 4)'),
    "m22_low_side": ("сторона ближней границы эквивалентности всегда «+»",
                     'low_side = r["ci_tost"][0] + MARGIN < MARGIN - r["ci_tost"][1]', 'low_side = False'),
}


def one(name, work, gen_dir):
    what, old, new = MUT[name]
    assert SRC.count(old) == 1, (name, SRC.count(old))
    gp = os.path.join(gen_dir, name + ".py")
    with open(gp, "w", encoding="utf-8") as f:
        f.write(SRC.replace(old, new))
    out = os.path.join(gen_dir, name + ".json")
    if os.path.exists(out):
        os.remove(out)
    t0 = time.time()
    r = subprocess.run([sys.executable, os.path.join(E, "checks_report.py"), os.path.join(work, "chk_" + name), out],
                       cwd=ROOT, capture_output=True, text=True, env=dict(os.environ, ORBIT_REPORT_GEN=gp))
    with open(os.path.join(gen_dir, name + ".log"), "w", encoding="utf-8") as f:
        f.write(r.stdout + "\n--- stderr\n" + r.stderr)
    res = {"change": what, "old": old.strip(), "new": new.strip(), "code": r.returncode}
    secs = round(time.time() - t0)
    if os.path.exists(out):
        j = json.load(open(out, encoding="utf-8"))
        res.update(checks_total=j["total"], checks_passed=j["passed"], failed=sorted(k for k, v in j["checks"].items() if not v))
    else:
        res.update(checks_total=None, checks_passed=None, failed=None, crash_tail=(r.stderr or r.stdout)[-600:])
    res["caught"] = bool(r.returncode == 1 and res["failed"])
    print("%s %s: код %s, провалено проверок %s из %s, %d с" % (
        "пойман  " if res["caught"] else "ВЫЖИЛ   ", name, res["code"], None if res["failed"] is None else len(res["failed"]), res["checks_total"], secs), flush=True)
    return name, res


def main():
    work = os.path.abspath(sys.argv[1])
    names = sys.argv[2:] or list(MUT)
    for nm in names:
        what, old, new = MUT[nm]
        assert SRC.count(old) == 1, (nm, SRC.count(old))
    gen_dir = os.path.join(work, "gen")
    os.makedirs(gen_dir, exist_ok=True)
    results = {}
    with cf.ThreadPoolExecutor(max_workers=4) as ex:
        for name, res in ex.map(lambda nm: one(nm, work, gen_dir), names):
            results[name] = res
    res = {"note": "Проверка самих проверок генератора отчёта: мутант — одна механическая правка make_report.py (поля old и new); "
                   "checks_report.py с мутантом вместо генератора обязан ответить кодом 1. Числа проверок — заглушки; о задаче они ничего не говорят.",
           "script": "experiments/2026-12-07_ORBIT-01/mutants_report.py",
           "generator_sha256": hashlib.sha256(SRC.encode("utf-8")).hexdigest(),
           "checks_sha256": hashlib.sha256(open(os.path.join(E, "checks_report.py"), "rb").read()).hexdigest(),
           "mutants": results, "caught": sum(r["caught"] for r in results.values()), "total": len(results)}
    print("мутантов %d, поймано %d" % (res["total"], res["caught"]))
    if names == list(MUT):
        with open(os.path.join(E, "checks_report_mutants.json"), "w", encoding="utf-8") as f:
            json.dump(res, f, ensure_ascii=False, indent=1)
    return 0 if res["caught"] == res["total"] else 1


if __name__ == "__main__":
    sys.exit(main())
