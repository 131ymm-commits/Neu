#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ORBIT-01: сухой прогон цепочки разбора на искусственном выводе с подложенными эффектами.

Запуск: python3 checks_analysis.py <папка вывода> [--no-scipy]
Проверяется код разбора (порог, вердикты, контроли, пересчёт вторым способом, коды выхода), а не опыт: числа выдуманы
(synth_stage.py). У каждой проверки записано, чем она может провалиться. Код выхода 1, если не прошла хоть одна.
"""
import copy
import json
import os
import subprocess
import sys
import time

import make_config
import synth_stage

HERE = os.path.dirname(os.path.abspath(__file__))
checks = {}
fail_modes = {}


def chk(name, ok, can_fail):
    checks[name] = bool(ok)
    fail_modes[name] = can_fail


def call(*a):
    return subprocess.run([sys.executable] + list(a), cwd=HERE, capture_output=True, text=True)


def main():
    t0 = time.time()
    out = os.path.abspath(sys.argv[1])
    no_scipy = "--no-scipy" in sys.argv
    os.makedirs(out, exist_ok=True)
    chosen = {"common": {"pairs": 16, "episodes": 4, "generations": 1000, "eval_every": 50, "omega": 0.1}, "seeds": [9000, 12],
              "chosen": {c: {"sigma": s, "alpha": a} for c, s, a in [
                  ("iso_l1", 0.1, 1e-4), ("iso_l0.25", 0.05, 3e-5), ("iso_l4", 0.02, 1e-5), ("diag_l1", 0.1, 1e-4),
                  ("tanh_l1", 0.1, 1e-4), ("smg_l1", 0.01, 1e-5), ("mult_l1", 0.2, 1e-3), ("norm_l1", 0.2, 1e-3)]}}
    chosen["chosen"]["iso_l1"]["bad_cell"] = {"sigma": 0.4, "alpha": 1e-3}
    cfg = make_config.build_config(chosen, "synth", 500000, 400, 10)
    cfg_path = os.path.join(out, "config_synth.json")
    json.dump(cfg, open(cfg_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    # подложено: у iso_l4 доля решённых ниже базы на 0,30; у iso_bad — 0,2; у diag — база 0,6 во всех точках
    shares = {"*": 0.7, "iso_l4": 0.4, "iso_bad": 0.2, "iso_l16": 0.1, "iso_l0.0625": 0.1}
    for lam in ("0.0625", "0.25", "1", "4", "16"):
        shares["diag_l" + lam] = 0.6
    plan, runs = synth_stage.make_runs(cfg, shares, adapt=0.4)
    dirs = synth_stage.write_parts(plan, runs, os.path.join(out, "base"), 4)

    # --- порог
    thr_path = os.path.join(out, "threshold.json")
    c_thr = call("analyze_orbit.py", "threshold", cfg_path, thr_path, *dirs)
    thr = json.load(open(thr_path, encoding="utf-8")) if c_thr.returncode == 0 else {}
    lo = max(r["eval"][-1] for r in runs if r["eval"][-1] < -500)
    hi = min(r["eval"][-1] for r in runs if r["eval"][-1] > -500)
    chk("А1: порог по правилу наибольшего разрыва попал в подложенную долину между горбами",
        c_thr.returncode == 0 and thr.get("T") is not None and lo < thr["T"] < hi,
        "если разрыв ищется не между соседними итогами или окно стоит не там, порог ляжет внутрь горба")
    par_path = os.path.join(out, "params.json")
    c_par = call("make_params.py", "params_base.json", thr_path, "-", par_path)
    params = json.load(open(par_path, encoding="utf-8")) if c_par.returncode == 0 else {}

    def analyze(name, d, par=par_path):
        j, m = os.path.join(out, name + ".json"), os.path.join(out, name + ".md")
        c = call("analyze_orbit.py", "analyze", cfg_path, par, j, m, *d)
        return c, (json.load(open(j, encoding="utf-8")) if c.returncode == 0 and os.path.exists(j) else None)

    c_an, an = analyze("base", dirs)
    k = an["checks"]["confirmatory"] if an else {}
    chk("А2: подложенный эффект −0,30 у iso_l4 даёт K1 «различие» с отрицательной разностью; пара без эффекта (K3) — не «различие»",
        an is not None and k["K1"]["verdict"] == "различие" and k["K1"]["diff"] < -0.15 and not k["K3"]["differs"],
        "если пары собраны не по сидам или тест считает не те клетки, подложенный эффект не найдётся или найдётся лишний")
    chk("А3: пары без эффекта при 400 сидах получают «эквивалентно» (K2, K3, K4, K5, K6)",
        an is not None and all(k[x]["verdict"] == "эквивалентно" for x in ("K2", "K3", "K4", "K5", "K6")),
        "если интервал вердикта шире положенного или центр сдвинут, равные условия не получат «эквивалентно»")
    chk("А4: положительный контроль V4 (подложена доля 0,2 против 0,7) — «различие» вниз",
        an is not None and an["checks"]["positive"]["V4"]["verdict"] == "различие" and an["checks"]["positive"]["V4"]["diff"] < 0,
        "если контроль сравнивает не те условия, заведомо плохой поиск не отличится от хорошего")
    chk("А5: взаимодействие K7 (потеря только у iso при λ = 4) — «различие» с отрицательным знаком; K8 без эффекта — не «различие»",
        an is not None and k["K7"]["verdict"] == "различие" and k["K7"]["diff_of_diffs"] < 0 and not k["K8"]["differs"],
        "если разность разностей собрана с другим знаком или не по тем условиям, знак или вердикт будут другими")

    # знак: поменять местами a и b
    p_sw = copy.deepcopy(params)
    for c in p_sw.get("confirmatory", []):
        if c["name"] == "K1":
            c["a"], c["b"] = c["b"], c["a"]
    sw_path = os.path.join(out, "params_swapped.json")
    json.dump(p_sw, open(sw_path, "w", encoding="utf-8"), ensure_ascii=False)
    _, an_sw = analyze("swapped", dirs, sw_path)
    chk("А6 (знак): если поменять условия пары местами, разность K1 меняет знак, p и вердикт те же",
        an is not None and an_sw is not None and abs(an_sw["checks"]["confirmatory"]["K1"]["diff"] + k["K1"]["diff"]) < 1e-12
        and an_sw["checks"]["confirmatory"]["K1"]["p_mcnemar_exact"] == k["K1"]["p_mcnemar_exact"],
        "если знак разности не следует определению «a минус b», слова «ниже» и «выше» в отчёте будут стоять наоборот")

    # тождества и их мутант
    ident = an["checks"]["identity"] if an else {}
    runs_m = copy.deepcopy(runs)
    for r in runs_m:
        if r["cond"] == "smg_l4_id" and r["seed"] == 500003:
            r["eval"] = list(r["eval"])
            r["eval"][-1] += 0.001
    d_m = synth_stage.write_parts(plan, runs_m, os.path.join(out, "mut_identity"), 4)
    _, an_m = analyze("mut_identity", d_m)
    chk("А7: тождества проходят на копиях (8 из 8) и не проходят, если у одной записи сдвинуть одну точку кривой на 0,001",
        an is not None and len(ident) == 8 and all(v["ok"] for v in ident.values()) and an_m is not None
        and an_m["checks"]["identity"]["smg λ = 4"]["ok"] is False
        and sum(1 for v in an_m["checks"]["identity"].values() if not v["ok"]) == 1,
        "если сравнение идёт с допуском или не по тем полям, расхождение траекторий не будет замечено")

    # условия-близнецы
    runs_t = copy.deepcopy(runs)
    src = {r["seed"]: r for r in runs_t if r["cond"] == "iso_l1"}
    for r in runs_t:
        if r["cond"] == "iso_l4":
            r["eval"] = src[r["seed"]]["eval"]
    d_t = synth_stage.write_parts(plan, runs_t, os.path.join(out, "mut_twin"), 4)
    _, an_t = analyze("mut_twin", d_t)
    chk("А8: контроль «условия разные» срабатывает, если кривые iso_l4 подменить кривыми iso_l1",
        an is not None and all(v["ok"] for v in an["checks"]["distinct"].values()) and an_t is not None
        and an_t["checks"]["distinct"]["iso λ = 4 против 1"]["ok"] is False,
        "если преобразование не применилось и два условия считают одно и то же, без этого контроля вышло бы «эквивалентно»")

    # неполный вход и вход с ошибкой
    c_inc, _ = analyze("incomplete", dirs[:3])
    chk("А9: неполный вход (нет одной части) — код выхода 1, разбор не пишется",
        c_inc.returncode == 1 and not os.path.exists(os.path.join(out, "incomplete.json")),
        "если пропуск части не проверяется, вердикты были бы вынесены по части сидов")
    d_e = synth_stage.write_parts(plan, runs, os.path.join(out, "mut_error"), 4)
    pe = os.path.join(d_e[0], "runs_part0of4.json")
    obj = json.load(open(pe, encoding="utf-8"))
    obj["error"] = "1 из 100 прогонов с ошибкой"
    json.dump(obj, open(pe, "w", encoding="utf-8"), ensure_ascii=False)
    c_err, _ = analyze("with_error", d_e)
    chk("А10: часть с непустым полем error — код выхода 1, разбор не пишется",
        c_err.returncode == 1 and not os.path.exists(os.path.join(out, "with_error.json")),
        "если поле error не читается, разбор пошёл бы по прогонам с ошибкой")

    # проверка без вердикта
    p_ds = copy.deepcopy(params)
    for c in p_ds.get("confirmatory", []):
        if c["kind"] == "interaction":
            c["descriptive"] = True
    ds_path = os.path.join(out, "params_descriptive.json")
    json.dump(p_ds, open(ds_path, "w", encoding="utf-8"), ensure_ascii=False)
    _, an_ds = analyze("descriptive", dirs, ds_path)
    chk("А11: проверка, ушедшая в описание, ярлыка вердикта не получает; уровень остальных проверок тот же",
        an_ds is not None and an_ds["checks"]["confirmatory"]["K7"]["verdict"].startswith("описание")
        and an_ds["alpha_per_confirmatory"] == an["alpha_per_confirmatory"]
        and an_ds["checks"]["confirmatory"]["K1"]["verdict"] == k["K1"]["verdict"],
        "если пометка descriptive не доходит до вывода, проверка без мощности получила бы ярлык вердикта")

    # выброс и расходившийся прогон
    runs_o = copy.deepcopy(runs)
    hit = 0
    for r in runs_o:
        if r["cond"] == "iso_l1" and r["eval"][-1] < -500 and hit == 0:
            r["eval"] = list(r["eval"])
            r["eval"][-1] = -1e12
            hit += 1
        elif r["cond"] == "iso_l4" and r["eval"][-1] < -500 and hit == 1:
            r["diverged_at"] = 400
            for f in ("g", "eval", "train", "rho", "ln_norm"):
                r[f] = r[f][:9]
            hit += 1
    d_o = synth_stage.write_parts(plan, runs_o, os.path.join(out, "mut_outlier"), 4)
    _, an_o = analyze("outlier", d_o)
    chk("А12: один выброс (итог −1e12) и один расходившийся нерешённый прогон вердиктов K1–K8 не меняют",
        an is not None and an_o is not None
        and all(an_o["checks"]["confirmatory"][x]["verdict"] == k[x]["verdict"] for x in k)
        and an_o["conditions"]["iso_l4"]["diverged"] == 1 and an_o["conditions"]["iso_l4"]["solved"] == an["conditions"]["iso_l4"]["solved"],
        "если мера — среднее, а не доля решённых, один выброс решил бы вердикт; если расходимость роняет разбор, он не допишется")

    # одногорбая мера: порога нет
    plan_u, runs_u = synth_stage.make_runs(cfg, {"*": 0.999999})
    d_u = synth_stage.write_parts(plan_u, runs_u, os.path.join(out, "unimodal"), 2)
    c_u = call("analyze_orbit.py", "threshold", cfg_path, os.path.join(out, "threshold_unimodal.json"), *d_u)
    chk("А13: если все итоги по одну сторону окна (мера не двугорбая), правило порога отвечает отказом — код 1",
        c_u.returncode == 1,
        "если порог выдаётся всегда, одногорбая мера получила бы произвольную границу «решено»")

    # показатель подстройки
    ad = an["checks"]["adapt"] if an else {}
    chk("А14: показатель подстройки покоординатной σ восстанавливает подложенное значение 0,4 (±0,05) во всех четырёх точках",
        len(ad) == 4 and all(abs(v["index_median"] - 0.4) < 0.05 for v in ad.values()),
        "если показатель делится не на 2·ln λ или пары взяты не по сидам, подложенное значение не восстановится")

    # детерминизм и порядок папок
    c_r, an_r = analyze("reordered", list(reversed(dirs)))
    chk("А15: повтор с другим порядком папок даёт тот же json разбора",
        an is not None and an_r is not None and json.dumps(an, sort_keys=True) == json.dumps(an_r, sort_keys=True),
        "если итог зависит от порядка чтения файлов, разбор нельзя воспроизвести")

    # тождества и расходимость: пара с расходимостью не сверяется; меньше половины сверенных пар — сверка не засчитана
    def with_diverged(count):
        rs = copy.deepcopy(runs)
        hit = sorted(r["seed"] for r in rs if r["cond"] == "mult_l4_id")[:count]
        for r in rs:
            if r["cond"] == "mult_l4_id" and r["seed"] in hit:
                r["diverged_at"] = 400
                for f in ("g", "eval", "train", "rho", "ln_norm"):
                    r[f] = r[f][:9]
        return rs

    d_d3 = synth_stage.write_parts(plan, with_diverged(3), os.path.join(out, "mut_div3"), 4)
    d_d6 = synth_stage.write_parts(plan, with_diverged(6), os.path.join(out, "mut_div6"), 4)
    _, an_d3 = analyze("div3", d_d3)
    _, an_d6 = analyze("div6", d_d6)
    i3 = an_d3["checks"]["identity"]["mult λ = 4"] if an_d3 else {}
    i6 = an_d6["checks"]["identity"]["mult λ = 4"] if an_d6 else {}
    chk("А17: пара тождества с расходившимся прогоном не сверяется: при 3 таких парах из 10 сверка засчитана (сверено 7, совпало 7), "
        "при 6 из 10 — не засчитана (сверено меньше половины); остальные семь сверок не затронуты",
        bool(i3) and bool(i6) and i3["ok"] is True and i3["compared"] == 7 and i3["identical"] == 7 and i3["diverged_pairs"] == 3
        and i6["ok"] is False and i6["compared"] == 4 and i6["diverged_pairs"] == 6
        and sum(1 for v in an_d3["checks"]["identity"].values() if v["ok"]) == 8
        and sum(1 for v in an_d6["checks"]["identity"].values() if v["ok"]) == 7,
        "если расходившаяся пара сверяется, тождество падает из-за порога переполнения, а не из-за кода; если исключать без "
        "нижней границы, сверка из одних расходившихся пар была бы «пройдена»")

    # мощность у потолка: в контрольной паре обе доли 1,0 и несогласных пар нет (так вышло в пилоте Б, ERRORS № 364)
    def power(name, analysis):
        pj = os.path.join(out, name + "_an.json")
        json.dump(analysis, open(pj, "w", encoding="utf-8"), ensure_ascii=False)
        oj, om = os.path.join(out, name + ".json"), os.path.join(out, name + ".md")
        c = call("power_orbit.py", pj, par_path, oj, om, "--stub")
        return c, (json.load(open(oj, encoding="utf-8")) if os.path.exists(oj) else None)

    pw_note = None
    if an is not None:
        gate_name = params["power_gate"]
        an_ceil = copy.deepcopy(an)
        gt = an_ceil["checks"]["gates"][gate_name]
        gt["share_a"], gt["share_b"], gt["discordant_share"], gt["n10"], gt["n01"] = 1.0, 1.0, 0.0, 0, 0
        for c in ("iso_l1", "diag_l1"):
            an_ceil["conditions"][c]["solved_share"] = 1.0
        an_floor = copy.deepcopy(an_ceil)
        gt = an_floor["checks"]["gates"][gate_name]
        gt["share_a"], gt["share_b"] = 0.0, 0.0
        c_pc, pw_c = power("power_ceiling", an_ceil)
        c_pf, pw_f = power("power_floor", an_floor)
        c_pb, pw_b = power("power_base", an)
        pw_note = {"ceiling": None if pw_c is None else [pw_c["r_pilot_identified"], pw_c["r_list"], pw_c["bases"]],
                   "floor": None if pw_f is None else [pw_f["r_pilot_identified"], pw_f["r_list"]],
                   "base": None if pw_b is None else [pw_b["r_pilot_identified"], pw_b["r_list"],
                                                      pw_b["pilot_gate_expected_discordant_if_independent"]],
                   "exit": [c_pc.returncode, c_pf.returncode, c_pb.returncode]}
        chk("А19: расчёт мощности досчитывает при долях 1,0 и 0,0 в контрольной паре и называет связь исходов неопределимой; "
            "на обычных долях (0,7 и 0,7 при 400 сидах) связь определяется",
            pw_c is not None and pw_f is not None and pw_b is not None
            and "Traceback" not in (c_pc.stderr + c_pf.stderr + c_pb.stderr)
            and pw_c["r_pilot_identified"] is False and pw_c["r_list"] == [0.0]
            and pw_f["r_pilot_identified"] is False and pw_f["r_list"] == [0.0]
            and pw_b["r_pilot_identified"] is True and len(pw_b["r_list"]) == 2,
            "если модель зовут с долей ровно 0 или 1, срез скрытой величины не определён и расчёт падает (так было до правки); "
            "если признак определимости стоит всегда «нет», на обычных долях сценарий «как в пилоте» пропал бы")

    # пересчёт вторым способом
    if no_scipy:
        rc_note = "scipy нет: пересчёт вторым способом в сессии не проводился"
        chk("А16: пересчёт вторым способом (numpy, scipy) совпал с разбором ключ за ключом", False,
            "без scipy проверка не проведена; на раннере это провал")
        checks.pop("А16: пересчёт вторым способом (numpy, scipy) совпал с разбором ключ за ключом")
    else:
        c_rc = call("recheck_orbit.py", cfg_path, par_path, os.path.join(out, "base.json"), *dirs)
        rc = json.loads(c_rc.stdout) if c_rc.stdout.strip().startswith("{") else {"mismatches": ["нет вывода"], "compared": 0}
        # мутант: испортить одно число разбора — пересчёт обязан это заметить
        broken = copy.deepcopy(an)
        broken["checks"]["confirmatory"]["K2"]["n10"] += 1
        bp = os.path.join(out, "base_broken.json")
        json.dump(broken, open(bp, "w", encoding="utf-8"), ensure_ascii=False)
        c_rb = call("recheck_orbit.py", cfg_path, par_path, bp, *dirs)
        rc_note = {"compared": rc["compared"], "mismatches": rc["mismatches"][:5], "mutant_exit": c_rb.returncode}
        chk("А16: пересчёт вторым способом (numpy, scipy) совпал с разбором ключ за ключом; испорченное число разбора он ловит",
            c_rc.returncode == 0 and rc["compared"] > 100 and not rc["mismatches"] and c_rb.returncode == 1,
            "если две реализации считают разное (хвост теста, поправка интервала, отбор пар), ключи разойдутся")
        c_r3 = call("recheck_orbit.py", cfg_path, par_path, os.path.join(out, "div3.json"), *d_d3)
        c_r6 = call("recheck_orbit.py", cfg_path, par_path, os.path.join(out, "div6.json"), *d_d6)
        chk("А18: пересчёт вторым способом согласен с разбором и там, где часть пар тождества расходилась (3 и 6 пар из 10)",
            c_r3.returncode == 0 and c_r6.returncode == 0,
            "если вторая реализация исключает пары по другому правилу, ключи сверки тождеств разойдутся")

    res = {"script": "experiments/2026-12-07_ORBIT-01/checks_analysis.py", "python": sys.version.split()[0],
           "threshold": thr.get("T"), "valley": [round(lo, 3), round(hi, 3)], "recheck": rc_note,
           "K_verdicts": {x: k[x]["verdict"] for x in k} if k else None, "power_edge": pw_note,
           "checks": checks, "checks_can_fail_by": {x: fail_modes[x] for x in checks},
           "checks_failed": [x for x, v in checks.items() if not v], "seconds": round(time.time() - t0, 1)}
    with open(os.path.join(out, "checks_analysis.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    for x, v in checks.items():
        print("%-4s %s" % ("да" if v else "НЕТ", x))
    print("не прошло: %d из %d; %.1f с" % (len(res["checks_failed"]), len(checks), res["seconds"]))
    return 1 if res["checks_failed"] else 0


if __name__ == "__main__":
    sys.exit(main())
