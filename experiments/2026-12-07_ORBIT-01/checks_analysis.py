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

    # итог «не число» без расходимости (переполнение прямого прохода при конечных весах): прогон — «не решено», разбор не падает
    runs_n = copy.deepcopy(runs)
    hit_n = {}
    for r in runs_n:
        if r["cond"] == "iso_l1" and r["eval"][-1] > -500 and "final" not in hit_n:
            r["eval"] = list(r["eval"])
            r["eval"][-1] = None
            hit_n["final"] = r["seed"]
        elif r["cond"] == "iso_l4" and r["eval"][-1] > -500 and "middle" not in hit_n:
            r["eval"] = list(r["eval"])
            r["eval"][3] = None
            hit_n["middle"] = r["seed"]
    d_n = synth_stage.write_parts(plan, runs_n, os.path.join(out, "mut_nonnumber"), 4)
    c_n, an_n = analyze("nonnumber", d_n)
    cn = an_n["conditions"] if an_n else {}
    chk("А27: прогон без расходимости с итогом «не число» разбор не роняет и считается нерешённым (решённых у iso_l1 на один "
        "меньше, без числового итога — один); прогон с «не число» в середине кривой и числовым итогом остаётся решённым; "
        "кривые по поколениям у обоих условий записаны",
        an is not None and an_n is not None and c_n.returncode == 0 and "Traceback" not in c_n.stderr and len(hit_n) == 2
        and cn["iso_l1"]["solved"] == an["conditions"]["iso_l1"]["solved"] - 1 and cn["iso_l1"]["diverged"] == 1
        and cn["iso_l4"]["solved"] == an["conditions"]["iso_l4"]["solved"] and cn["iso_l4"]["diverged"] == 0
        and len(cn["iso_l1"].get("curve_solved_share", [])) == len(synth_stage.G_LIST)
        and len(cn["iso_l4"].get("curve_solved_share", [])) == len(synth_stage.G_LIST),
        "если строка сводки сравнивает «не число» с порогом (так было до правки после независимой проверки кода), разбор "
        "падает и вердикты не выносятся; если такой прогон выпадает из пары, число пар у K1 стало бы меньше")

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

    # исход по правилам до данных и ставки (outcome_orbit.py): у каждого вида правила есть вход «да» и вход «нет»
    oc_note = None
    if an is not None and an_m is not None and an_t is not None and an_ds is not None and an_sw is not None:
        import outcome_orbit as oo
        bets_path = os.path.join(HERE, "bets.json")
        bets = json.load(open(bets_path, encoding="utf-8"))

        def ev(a):
            o = oo.evaluate(bets, a)
            return o, {r["id"]: r["outcome"] for r in o["bets"]}

        def mod(fn, src=an):
            a = copy.deepcopy(src)
            fn(a)
            return ev(a)

        def setk(name, **kw):
            def fn(a):
                a["checks"]["confirmatory"][name].update(kw)
            return fn

        def both(*fns):
            def fn(a):
                for f in fns:
                    f(a)
            return fn

        o_b, b_b = ev(an)
        rd = o_b["reading"]
        chk("А20: исход на основном искусственном выводе читается как подложено: цепочка пройдена; ставки С1 (K1 вниз), С7 (K7, у iso "
            "потеря больше), С8, С9, С10, С11, С12, С13 сбылись; С2–С6 не сбылись; чтение: зависимость у iso в точке 4, у diag "
            "эквивалентно в обеих точках, настройка заново возвращает уровень, «слабее» подтверждено",
            o_b["gates"]["chain_ok"] and o_b["gates"]["V4"]["ok"]
            and [b_b[x] for x in ("С1", "С2", "С3", "С4", "С5", "С6", "С7", "С8", "С9", "С10", "С11", "С12", "С13")]
            == [1, 0, 0, 0, 0, 0, 1, 1, 1, 1, 1, 1, 1]
            and rd["iso (K1, K2)"]["category"].startswith("зависимость от точки орбиты подтверждена")
            and rd["iso (K1, K2)"]["points"] == ["λ = 4"]
            and rd["diag (K5, K6)"]["category"].startswith("в обеих точках эквивалентно")
            and all(v.startswith("после настройки заново уровень тот же") for v in rd["настройка заново (K3, K4)"].values())
            and rd["iso против diag (K7, K8)"]["category"].startswith("«слабее» подтверждено")
            and "оговорка V4" not in rd and o_b["bets_played"] == 14,
            "если ярлыки или знаки читаются не из тех полей разбора, подложенные эффекты дадут другие исходы ставок и другое чтение")

        # вход «нет» для каждого вида правила
        _, b_sw = ev(an_sw)                                                    # K1 «различие» вверх
        _, b_small = mod(setk("K1", verdict=oo.SMALL, diff=-0.05))             # другой ярлык
        _, b_desc1 = mod(lambda a: a["checks"]["confirmatory"]["K1"]["spec"].update(descriptive=True))
        o_eq, b_eq = mod(both(setk("K1", verdict=oo.EQUIV, differs=False, equivalent=True, diff=-0.01),
                              setk("K2", verdict=oo.EQUIV, differs=False, equivalent=True)))
        _, b_k6 = mod(setk("K6", verdict=oo.DIFFERS, differs=True, diff=0.2))
        o_up, b_up = mod(setk("K7", diff_of_diffs=0.3))                        # «различие» обратного знака
        _, b_ds = ev(an_ds)                                                    # K7 и K8 в описании
        o_v4, b_v4 = mod(lambda a: a["checks"]["positive"]["V4"].update(verdict=oo.UNSET))
        _, b_s0 = mod(lambda a: a["checks"]["secondary"]["S0a"].update(diff=-0.29))
        _, b_s0e = mod(lambda a: a["checks"]["secondary"]["S0a"].update(diff=-0.3))

        def drift(m4, p4, m025, p025):
            def fn(a):
                a["conditions"]["iso_l4"].update(drift_median=m4)
                a["conditions"]["iso_l4"]["drift_sign_test"]["p"] = p4
                a["conditions"]["iso_l0.25"].update(drift_median=m025)
                a["conditions"]["iso_l0.25"]["drift_sign_test"]["p"] = p025
            return fn

        d_yes = mod(drift(-0.2, 1e-5, 0.1, 1e-4))[1]["С12"]
        d_no = [mod(drift(0.2, 1e-5, 0.1, 1e-4))[1]["С12"], mod(drift(-0.2, 0.02, 0.1, 1e-4))[1]["С12"],
                mod(drift(-0.2, 1e-5, -0.1, 1e-4))[1]["С12"], mod(drift(None, 1.0, 0.1, 1e-4))[1]["С12"]]

        def adapt_set(v):
            def fn(a):
                a["checks"]["adapt"]["diag λ = 4"]["index_median"] = v
            return fn

        a_no = [mod(adapt_set(0.95))[1]["С13"], mod(adapt_set(0.1))[1]["С13"]]
        a_none = mod(lambda a: a["checks"]["adapt"].pop("diag λ = 1/4"))[1]["С13"]

        def best(sa, cia, sb, cib):
            def fn(a):
                s2 = a["checks"]["secondary"]
                s2["S2a"].update(share_a=sa, ci95=cia)
                s2["S2b"].update(share_a=sb, ci95=cib)
                s2["S2c"].update(share_a=0.1, ci95=[0.5, 0.6])
            return fn

        w_no = [mod(best(0.9, [-0.2, 0.1], 0.5, [0.0, 0.1]))[1]["С14"],      # лучшее по доле — S2a, низ интервала ниже границы
                mod(best(0.9, [-0.2, 0.1], 0.9, [0.0, 0.1]))[1]["С14"]]      # при равенстве долей берётся первое в списке
        w_yes = [mod(best(0.9, [-0.1, 0.1], 0.5, [-0.4, 0.1]))[1]["С14"], mod(best(0.5, [-0.4, 0.1], 0.9, [-0.1, 0.1]))[1]["С14"]]
        chk("А21: у каждого вида правила ставок есть вход с ответом «нет» (и граничные случаи): «различие» вверх и ярлык «различие меньше "
            "интересного» не засчитываются как С1; проверка в описании — «не разыгрывается»; С3 сбывается только при двух «эквивалентно»; "
            "С6 — при «различии» любого знака; С7 не сбывается при обратном знаке и не разыгрывается, если K7 и K8 в описании; "
            "С9 — при другом ярлыке V4; С10 — граница −0,3 включена, −0,29 нет; С12 — неверный знак, p не ниже порога, нет медианы; "
            "С13 — границы 0,1 и 0,9 не включены, без показателя — не разыгрывается; С14 — лучшее по доле, при равенстве первое в списке",
            b_sw["С1"] == 0 and b_small["С1"] == 0 and b_desc1["С1"] is None
            and b_b["С3"] == 0 and b_eq["С3"] == 1 and b_eq["С1"] == 0
            and b_b["С6"] == 0 and b_k6["С6"] == 1
            and b_up["С7"] == 0 and b_ds["С7"] is None
            and b_v4["С9"] == 0 and b_v4["С8"] == 1
            and b_s0["С10"] == 0 and b_s0e["С10"] == 1
            and d_yes == 1 and d_no == [0, 0, 0, 0]
            and a_no == [0, 0] and a_none is None
            and w_no == [0, 0] and w_yes == [1, 1],
            "если правило ставки читает не тот ярлык, знак или границу, ставка засчитается при исходе, который её не подтверждает")

        # сбой цепочки
        o_m, b_m = ev(an_m)
        o_t, b_t = ev(an_t)
        o_v2, b_v2 = mod(lambda a: a["checks"]["gates"]["V2"].update(p_mcnemar_exact=0.005))
        o_v3, b_v3 = mod(lambda a: a["checks"]["gates"]["V3"].update(p_mcnemar_exact=0.01))
        o_i7, b_i7 = mod(lambda a: a["checks"]["identity"].pop("norm λ = 4"))
        ks = ("С1", "С2", "С3", "С4", "С5", "С6", "С7")
        chk("А22: сбой любого из V1, V2, V5 (подмена точки кривой; p ниже 0,01; кривые-близнецы; пропавшая сверка тождества) — вердикты "
            "K1–K8 не выносятся, ставки С1–С7 не разыгрываются, С8 не сбылась; p ровно 0,01 у V3 — контроль пройден",
            o_m["gates"]["chain_ok"] is False and o_m["reading"]["failed_controls"] == ["V1"] and b_m["С8"] == 0
            and all(b_m[x] is None for x in ks) and all(l["label"].startswith("не выносится") for l in o_m["labels"].values())
            and o_t["gates"]["chain_ok"] is False and o_t["reading"]["failed_controls"] == ["V5"] and b_t["С8"] == 0
            and o_v2["gates"]["chain_ok"] is False and o_v2["reading"]["failed_controls"] == ["V2"] and all(b_v2[x] is None for x in ks)
            and o_v3["gates"]["chain_ok"] is True and b_v3["С8"] == 1
            and o_i7["gates"]["chain_ok"] is False and o_i7["gates"]["V1"]["checks"] == 7 and b_i7["С8"] == 0,
            "если сбой контроля не доходит до ярлыков, вердикты были бы вынесены по сломанной цепочке")

        # чтение исхода по §6 на подложенных ярлыках
        o_sm, _ = mod(both(setk("K1", verdict=oo.SMALL, differs=True, equivalent=True, diff=-0.05),
                           setk("K2", verdict=oo.EQUIV, differs=False, equivalent=True)))
        o_un, _ = mod(setk("K1", verdict=oo.UNSET, differs=False, equivalent=False))
        o_k3, _ = mod(setk("K3", verdict=oo.DIFFERS, differs=True, equivalent=False, diff=-0.3))
        chk("А23: чтение исхода: два «эквивалентно» у K1 и K2 — «опровергнута»; «различие меньше интересного» в одной точке при "
            "эквивалентности в другой — «не больше интересного»; «не установлено» у K1 при «эквивалентно» у K2 — «не установлено»; "
            "K3 «различие» вниз — «уровень не возвращается»; обратный знак у K7 — «у diag потеря больше»; V4 без «различия» — оговорка",
            o_eq["reading"]["iso (K1, K2)"]["category"].endswith("опровергнута")
            and o_sm["reading"]["iso (K1, K2)"]["category"].startswith("в обеих точках отличие не больше интересного")
            and o_sm["reading"]["iso (K1, K2)"]["points"] == ["λ = 4"]
            and o_un["reading"]["iso (K1, K2)"]["category"] == "не установлено"
            and o_k3["reading"]["настройка заново (K3, K4)"]["λ = 4"].startswith("общими σ и α уровень не возвращается")
            and o_up["reading"]["iso против diag (K7, K8)"]["category"].startswith("различие обратного знака")
            and "оговорка V4" in o_v4["reading"] and o_v4["gates"]["chain_ok"] is True,
            "если категории чтения подставляются не по ярлыкам, отчёт назовёт исход не тем словом из списка §6")

        # запуск из командной строки, счёт Брайера, неизвестный вид правила
        oj, om = os.path.join(out, "outcome.json"), os.path.join(out, "outcome.md")
        c_oc = call("outcome_orbit.py", bets_path, os.path.join(out, "base.json"), oj, om)
        o_cli = json.load(open(oj, encoding="utf-8")) if c_oc.returncode == 0 and os.path.exists(oj) else None
        two = {"bets": [{"id": "x", "text": "", "p": 0.8, "rule": {"kind": "gates_all"}},
                        {"id": "y", "text": "", "p": 1.0, "rule": {"kind": "positive_label"}},
                        {"id": "z", "text": "", "p": 0.3, "rule": {"kind": "label_down", "check": "K1"}}]}
        br_ok = oo.evaluate(two, an)["bets_brier"]                 # исходы 1, 1, 1: (0,04 + 0 + 0,49) / 3
        br_bad = oo.evaluate(two, an_m)                            # исходы 0, 1, нет: (0,64 + 0) / 2
        try:
            oo.evaluate({"bets": [{"id": "q", "text": "", "p": 0.5, "rule": {"kind": "нет такого"}}]}, an)
            unknown_raises = False
        except ValueError:
            unknown_raises = True
        chk("А24: outcome_orbit.py из командной строки пишет тот же исход, что и вызов функции; Брайер считается только по разыгранным "
            "ставкам (0,176667 на трёх и 0,32 на двух); неизвестный вид правила — ошибка, а не молчаливый пропуск",
            o_cli is not None and json.dumps(o_cli, sort_keys=True, ensure_ascii=False) == json.dumps(o_b, sort_keys=True, ensure_ascii=False)
            and os.path.getsize(om) > 500
            and abs(br_ok - 0.176667) < 1e-6 and br_bad["bets_played"] == 2 and abs(br_bad["bets_brier"] - 0.32) < 1e-9
            and unknown_raises,
            "если неразыгранные ставки входят в Брайер как ноль или опечатка в виде правила пропускается молча, итог по ставкам неверен")
        oc_note = {"base_bets": b_b, "base_brier": o_b["bets_brier"], "base_reading": rd}

    # условия-близнецы: настройка заново выбрала те же σ и α, что в точке 1 (так вышло в пилоте А на 250 поколений)
    tw_note = None
    if an is not None:
        import outcome_orbit as oo
        bets_tw = json.load(open(os.path.join(HERE, "bets.json"), encoding="utf-8"))
        ch_tw = copy.deepcopy(chosen)
        for c in ("iso_l0.25", "iso_l4"):
            ch_tw["chosen"][c] = {"sigma": ch_tw["chosen"]["iso_l1"]["sigma"], "alpha": ch_tw["chosen"]["iso_l1"]["alpha"]}
        cfg_tw = make_config.build_config(ch_tw, "synth", 500000, 400, 10)
        cfg_tw_path = os.path.join(out, "config_twins.json")
        json.dump(cfg_tw, open(cfg_tw_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        plan_tw, runs_tw = synth_stage.make_runs(cfg_tw, shares, adapt=0.4)
        d_tw = synth_stage.write_parts(plan_tw, runs_tw, os.path.join(out, "twins"), 4)

        def analyze_tw(name, d):
            j, m = os.path.join(out, name + ".json"), os.path.join(out, name + ".md")
            c = call("analyze_orbit.py", "analyze", cfg_tw_path, par_path, j, m, *d)
            return json.load(open(j, encoding="utf-8")) if c.returncode == 0 and os.path.exists(j) else None

        an_tw = analyze_tw("twins", d_tw)
        # мутант: у одного прогона близнеца сдвинута одна точка кривой — счёт «не воспроизвёлся»
        runs_tm = copy.deepcopy(runs_tw)
        for r in runs_tm:
            if r["cond"] == "isoR_l4" and r["seed"] == 500007:
                r["eval"] = list(r["eval"])
                r["eval"][3] += 0.001
        an_tm = analyze_tw("twins_mut", synth_stage.write_parts(plan_tw, runs_tm, os.path.join(out, "twins_mut"), 4))
        ok25 = an_tw is not None and an_tm is not None
        if ok25:
            want_tw = {frozenset(("isoR_l0.25", "iso_l0.25")): (400, 400), frozenset(("isoR_l4", "iso_l4")): (400, 400)}
            got_tw = {frozenset((t["a"], t["b"])): (t["pairs"], t["identical"]) for t in an_tw["twins"]}
            kt = an_tw["checks"]["confirmatory"]
            same_keys = ("n", "share_a", "share_b", "diff", "n10", "n01", "p_mcnemar_exact", "ci95", "ci_tost", "verdict")
            o_tw = oo.evaluate(bets_tw, an_tw)
            b_tw = {r["id"]: r["outcome"] for r in o_tw["bets"]}
            rd_tw = o_tw["reading"]["настройка заново (K3, K4)"]
            o_tm = oo.evaluate(bets_tw, an_tm)
            rd_tm = o_tm["reading"]["настройка заново (K3, K4)"]
            # вход «нет» по записи проверки: у K3 второе условие не то же, что у K1 — повтором K1 она не считается
            a_sp = copy.deepcopy(an_tw)
            a_sp["checks"]["confirmatory"]["K3"]["spec"]["b"] = "diag_l1"
            o_sp = oo.evaluate(bets_tw, a_sp)
            o_base = oo.evaluate(bets_tw, an)
            tw_note = {"twins": an_tw["twins"], "mutant_twins": an_tm["twins"], "repeats": o_tw["repeats"],
                       "reading": rd_tw, "reading_mutant": rd_tm, "bets_C1_C2_C4_C5": [b_tw[x] for x in ("С1", "С2", "С4", "С5")]}
            ok25 = (an["twins"] == [] and o_base["repeats"]["K3"]["repeats"] is None and o_base["repeats"]["K4"]["repeats"] is None
                    and got_tw == want_tw
                    and all(kt["K3"][x] == kt["K1"][x] for x in same_keys) and all(kt["K4"][x] == kt["K2"][x] for x in same_keys)
                    and o_tw["repeats"]["K3"]["repeats"] == "K1" and o_tw["repeats"]["K4"]["repeats"] == "K2"
                    and all(v.startswith("настройка заново выбрала те же σ и α") for v in rd_tw.values())
                    and b_tw["С4"] == b_tw["С1"] == 1 and b_tw["С5"] == b_tw["С2"] == 0
                    and [t["identical"] for t in an_tm["twins"] if "isoR_l4" in (t["a"], t["b"])] == [399]
                    and o_tm["repeats"]["K3"]["repeats"] is None and o_tm["repeats"]["K3"]["twin_declared"] is True
                    and rd_tm["λ = 4"].startswith("условия записаны как близнецы, но бит в бит совпали 399 пар из 400")
                    and rd_tm["λ = 1/4"].startswith("настройка заново выбрала те же σ и α")
                    and o_sp["repeats"]["K3"]["repeats"] is None and o_sp["repeats"]["K3"]["twin_declared"] is False
                    and not o_sp["reading"]["настройка заново (K3, K4)"]["λ = 4"].startswith("настройка заново выбрала"))
        chk("А25: условия-близнецы. Если настройка заново выбрала те же σ и α, что в точке 1, разбор называет пары isoR и iso "
            "близнецами (400 пар из 400 бит в бит), K3 и K4 совпадают с K1 и K2 во всех числах, чтение говорит «повторяет по "
            "построению», ставки С4 и С5 повторяют С1 и С2. Вход «нет»: при разных настройках близнецов нет; при сдвиге одной "
            "точки кривой у одного прогона — 399 из 400, чтение откладывается; при другом втором условии пары повтора нет",
            ok25,
            "если близнецы не распознаны, отчёт прочёл бы совпадение K3 с K1 как отдельный ответ о настройке заново; если "
            "распознаются лишние, настоящая проверка настройки заново была бы снята")
        if not no_scipy and an_tw is not None:
            jt = os.path.join(out, "twins.json")
            c_rt = call("recheck_orbit.py", cfg_tw_path, par_path, jt, *d_tw)
            br_tw = copy.deepcopy(an_tw)
            br_tw["twins"] = br_tw["twins"][:1]
            bt = os.path.join(out, "twins_broken.json")
            json.dump(br_tw, open(bt, "w", encoding="utf-8"), ensure_ascii=False)
            c_rtb = call("recheck_orbit.py", cfg_tw_path, par_path, bt, *d_tw)
            c_rb0 = call("recheck_orbit.py", cfg_path, par_path, os.path.join(out, "base.json"), *dirs)
            chk("А26: пересчёт вторым способом находит тех же близнецов по конфигурации (без плана): согласен с разбором, когда "
                "близнецы есть и когда их нет; пропавшую из разбора пару близнецов ловит (код 1)",
                c_rt.returncode == 0 and c_rb0.returncode == 0 and c_rtb.returncode == 1,
                "если вторая реализация определяет одинаковую запись прогона иначе (не те поля), списки близнецов разойдутся")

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

        # пересчёт покрывает контроль V5, сдвиг ρ (вход ставки С12), показатель подстройки σ (вход С13) и параметры разбора
        def recheck_mut(name, fn):
            m = copy.deepcopy(an)
            fn(m)
            pm = os.path.join(out, "recheck_" + name + ".json")
            json.dump(m, open(pm, "w", encoding="utf-8"), ensure_ascii=False)
            return call("recheck_orbit.py", cfg_path, par_path, pm, *dirs).returncode

        dn = sorted(an["checks"]["distinct"])[0]
        an_name = sorted(an["checks"]["adapt"])[0]
        muts = {
            "V5: число равных кривых": lambda m: m["checks"]["distinct"][dn].update(identical=1),
            "V5: итог сверки": lambda m: m["checks"]["distinct"][dn].update(ok=False),
            "V5: сверка пропала из разбора": lambda m: m["checks"]["distinct"].pop(dn),
            "сдвиг ρ: медиана": lambda m: m["conditions"]["iso_l4"].update(drift_median=m["conditions"]["iso_l4"]["drift_median"] + 0.01),
            "сдвиг ρ: знак медианы": lambda m: m["conditions"]["iso_l4"].update(drift_median=-m["conditions"]["iso_l4"]["drift_median"]),
            "сдвиг ρ: число положительных": lambda m: m["conditions"]["iso_l0.25"]["drift_sign_test"].update(
                pos=m["conditions"]["iso_l0.25"]["drift_sign_test"]["pos"] - 1),
            "сдвиг ρ: p знакового теста": lambda m: m["conditions"]["iso_l4"]["drift_sign_test"].update(p=1e-6),
            "подстройка σ: медиана показателя": lambda m: m["checks"]["adapt"][an_name].update(
                index_median=m["checks"]["adapt"][an_name]["index_median"] + 0.01),
            "подстройка σ: число пар": lambda m: m["checks"]["adapt"][an_name].update(n=m["checks"]["adapt"][an_name]["n"] - 1),
            "подстройка σ: доля между 0 и 1": lambda m: m["checks"]["adapt"][an_name].update(
                share_between_0_and_1=m["checks"]["adapt"][an_name]["share_between_0_and_1"] - 0.01),
            "подстройка σ: запись пропала": lambda m: m["checks"]["adapt"].pop(an_name),
            "параметры: порог T": lambda m: m["params"].update(T=m["params"]["T"] + 10),
            "параметры: граница интересного": lambda m: m["params"].update(margin=0.1),
        }
        mut_codes = {name: recheck_mut("m%02d" % i, fn) for i, (name, fn) in enumerate(muts.items())}
        # вход «да»: разборы с несработавшим V5 и с итогом «не число» пересчёт подтверждает как есть
        c_rt5 = call("recheck_orbit.py", cfg_path, par_path, os.path.join(out, "mut_twin.json"), *d_t)
        c_rnn = call("recheck_orbit.py", cfg_path, par_path, os.path.join(out, "nonnumber.json"), *d_n)
        # разбор кривых-близнецов против основного вывода: число равных кривых не то — код 1
        c_rx = call("recheck_orbit.py", cfg_path, par_path, os.path.join(out, "mut_twin.json"), *dirs)
        if isinstance(rc_note, dict):
            rc_note["new_keys_mutants"] = mut_codes
            rc_note["agree_on_failed_V5"] = c_rt5.returncode
            rc_note["agree_on_nonnumber_final"] = c_rnn.returncode
        chk("А28: пересчёт вторым способом ловит мутант каждого нового ключа (код 1 на каждом из %d: контроль V5 — число равных "
            "кривых, итог, пропавшая сверка; сдвиг ρ — медиана, её знак, число положительных, p знакового теста; подстройка σ — "
            "медиана, число пар, доля между 0 и 1, пропавшая запись; параметры разбора — порог и граница интересного) и "
            "согласен с разбором на входах «да»: при несработавшем V5 и при итоге «не число» без расходимости (код 0)" % len(muts),
            all(v == 1 for v in mut_codes.values()) and len(mut_codes) == len(muts)
            and c_rt5.returncode == 0 and c_rnn.returncode == 0 and c_rx.returncode == 1,
            "если ключ не сверяется (так было с V5 и входами ставок С12 и С13 до правки после независимой проверки кода), "
            "ошибка в нём дошла бы до исхода без второго способа; если пересчёт отвечает «нет» на любом входе, он ничего не меряет")

        # медиана на полушаге округления. У настоящих частей ρ записан с 7 значащими цифрами; медиана чётного числа сдвигов —
        # полусумма двух записей и может лечь ровно на полшага шестого знака. Так вышло у diag_l4 на частях пилота Б (сухой
        # прогон orbit01_dry_test4): пересчёт с допуском ровно в полшага ответил ложным расхождением. Здесь подложены те же
        # числа: у половины прогонов сдвиг −1,689474, у половины — −1,689475
        runs_h = copy.deepcopy(runs)
        seeds_h = sorted(r["seed"] for r in runs_h if r["cond"] == "diag_l4")
        first_half = set(seeds_h[:len(seeds_h) // 2])
        for r in runs_h:
            if r["cond"] == "diag_l4":
                r["rho"] = list(r["rho"])
                r["rho"][0] = 1.456294
                r["rho"][-1] = -0.23318 if r["seed"] in first_half else -0.233181
        d_h = synth_stage.write_parts(plan, runs_h, os.path.join(out, "mut_halfstep"), 4)
        c_h, an_h = analyze("halfstep", d_h)
        jh = os.path.join(out, "halfstep.json")
        c_rh = call("recheck_orbit.py", cfg_path, par_path, jh, *d_h)
        # версия пересчёта с прежним допуском (ровно полшага, без запаса): на этом входе она обязана ответить «нет»
        with open(os.path.join(HERE, "recheck_orbit.py"), encoding="utf-8") as f:
            src_rc = f.read()
        line_tol = "TOL_R6 = 5e-7 + TOL\n"
        old_rc = os.path.join(out, "recheck_old_tolerance.py")
        with open(old_rc, "w", encoding="utf-8") as f:
            f.write(src_rc.replace(line_tol, "TOL_R6 = 5e-7\n"))
        c_rh_old = call(old_rc, cfg_path, par_path, jh, *d_h)
        c_rb_old = call(old_rc, cfg_path, par_path, os.path.join(out, "base.json"), *dirs)
        old_out = json.loads(c_rh_old.stdout) if c_rh_old.stdout.strip().startswith("{") else {"mismatches": ["нет вывода"]}
        dm_h = an_h["conditions"]["diag_l4"]["drift_median"] if an_h else None
        exact_h = 0.5 * ((-0.23318 - 1.456294) + (-0.233181 - 1.456294))

        def shift_h(tag, delta):
            m = copy.deepcopy(an_h)
            m["conditions"]["diag_l4"]["drift_median"] = dm_h + delta
            pm = os.path.join(out, "halfstep_shift_%s.json" % tag)
            json.dump(m, open(pm, "w", encoding="utf-8"), ensure_ascii=False)
            return call("recheck_orbit.py", cfg_path, par_path, pm, *d_h).returncode

        sh_codes = [shift_h("up", 2e-6), shift_h("down", -2e-6)] if an_h else [None, None]
        if isinstance(rc_note, dict):
            rc_note["half_step"] = {"cond": "diag_l4", "pairs": len(seeds_h), "median_unrounded": exact_h,
                                    "drift_median_in_analysis": dm_h, "recheck_exit": c_rh.returncode,
                                    "old_tolerance_lines_replaced": src_rc.count(line_tol),
                                    "old_tolerance_exit": c_rh_old.returncode,
                                    "old_tolerance_mismatches": old_out["mismatches"][:3],
                                    "old_tolerance_exit_on_base": c_rb_old.returncode, "shift_two_steps_exits": sh_codes}
        chk("А29: медиана сдвига ρ ровно на полушаге округления (подложены числа условия diag_l4 с частей пилота Б: у половины "
            "прогонов сдвиг −1,689474, у половины — −1,689475, медиана −1,6894745) — пересчёт согласен с разбором (код 0); "
            "версия пересчёта с прежним допуском (ровно полшага, без запаса) на том же входе отвечает «нет» (код 1, одно "
            "расхождение — эта медиана), а на основном выводе — «да» (код 0); сдвиг медианы в разборе на два шага округления "
            "вверх и вниз пересчёт ловит (код 1 оба раза)",
            an_h is not None and c_h.returncode == 0 and len(seeds_h) % 2 == 0 and dm_h in (-1.689474, -1.689475)
            and abs(abs(exact_h - dm_h) - 5e-7) < 1e-12 and c_rh.returncode == 0 and src_rc.count(line_tol) == 1
            and c_rh_old.returncode == 1 and len(old_out["mismatches"]) == 1 and "diag_l4" in old_out["mismatches"][0]
            and "медиана сдвига" in old_out["mismatches"][0] and c_rb_old.returncode == 0 and sh_codes == [1, 1],
            "если допуск сравнения с округлённым ключом равен ровно половине шага округления (так было до сухого прогона "
            "orbit01_dry_test4), пересчёт отвечает ложным расхождением на настоящих частях и задание анализа останавливается; "
            "если допуск шире шага округления, сдвиг медианы на два шага прошёл бы незамеченным")

    res = {"script": "experiments/2026-12-07_ORBIT-01/checks_analysis.py", "python": sys.version.split()[0],
           "threshold": thr.get("T"), "valley": [round(lo, 3), round(hi, 3)], "recheck": rc_note,
           "K_verdicts": {x: k[x]["verdict"] for x in k} if k else None, "power_edge": pw_note, "outcome": oc_note, "twins": tw_note,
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
