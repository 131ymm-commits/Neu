"""Таблица второго пилота WEIGHTS-01 (после правок по р1): нули и новые меры из gha_out/weights01_pilot2/wdiary.json.
Описательно (все снимки видены). Запуск: python3 experiments/2026-12-16_WEIGHTS-01/pilot2_table.py [путь к json]."""
import json, sys
o = json.load(open(sys.argv[1] if len(sys.argv) > 1 else "gha_out/weights01_pilot2/wdiary.json", encoding="utf-8"))
f = lambda x, n=3: "—" if x is None else (f"{x:.{n}f}" if isinstance(x, float) else str(x))
ag = lambda x: x["agree"] if isinstance(x, dict) and "agree" in x else x
day = lambda p: f"{p['day_a']}→{p['day_b']}"
print("М1 в единицах lr·√(Δt·N) (all; малыш: lr 0,625e-3 и 0,70e-3; близнец: 1e-3), cos(Δ, W_A), Δt")
for p in o["pairs"]:
    k, t = p["kid"]["nulls"], p["twin"]["nulls"]
    print(day(p), "рост" if p["grows_in_pair"] else "", "Δt", k["adam_units"]["dt"], t["adam_units"]["dt"],
          "| малыш", f(k["adam_units"]["at_lr_lo"]["all"]), f(k["adam_units"]["at_lr_hi"]["all"]), "Un", f(k["adam_units"]["at_lr_hi"]["Un"]),
          "| близнец", f(t["adam_units"]["at_lr_lo"]["all"]), "Un", f(t["adam_units"]["at_lr_lo"]["Un"]),
          "| cos(Δ,W_A)", f(k["cos_delta_wa"]["all"]), f(t["cos_delta_wa"]["all"]))
print("\nМ2: доля share_S против случая k/N_S и против случайных знаков; малыш | близнец")
for p in o["pairs"]:
    r = [(p[w]["m2"]["share_S"], p[w]["nulls"]["m2"]["chance_S"], p[w]["nulls"]["m2"]["signs_S"]) for w in ("kid", "twin")]
    print(day(p), " | ".join(" ".join(f(x, 4) for x in q) for q in r))
print("\nМ4: согласие прогноза по m против баз sign(p), sign(p − ema) и перемешанного; малыш | близнец")
for p in o["pairs"]:
    r = [(ag(p[w]["m4"]["pred"]), ag(p[w]["nulls"]["m4_bases"]["sign_p"]), ag(p[w]["nulls"]["m4_bases"]["sign_p_minus_ema"]), ag(p[w]["m4"]["shuffled"])) for w in ("kid", "twin")]
    print(day(p), " | ".join(" ".join(f(x) for x in q) for q in r))
print("\nМ3 (ворота n): ΔU top10 / эфф. ранг; U_A top10 / эфф. ранг; перекрытие верхних 10 (лев., прав.) и случай; малыш | близнец")
for p in o["pairs"]:
    r = []
    for w in ("kid", "twin"):
        d, s = p[w]["m3"]["n"]["delta"], p[w]["nulls"]["m3_spec"]["n"]
        r.append(" ".join(f(x) for x in (d["top10"], d["eff_rank"], s["UA"]["top10"], s["UA"]["eff_rank"], s["overlap"]["left"], s["overlap"]["right"], s["overlap"]["chance"])))
    print(day(p), " | ".join(r))
print("\nМ3ф по задачам: ранг на выборе, на проверке, держит ли проверка ранг выбора, перемешанный ΔU (макс. откл.); сетка")
for p in o["pairs"]:
    r = []
    for w in ("kid", "twin"):
        m = p[w]["m3f_task"]; r.append(f"{f(m['select']['func_rank'])} {f(m['confirm']['func_rank'])} {f(m['confirm']['holds_at_select_rank'])} {f(m['shuffled_full_max_dev'])}")
    print(day(p), " | ".join(r), p["kid"]["m3f_task"]["grid"][-2:])
print("\nМ5: cos соседних сдвигов — сырой (all_raw), без радиальной, нуль случайных знаков, 2/√N; малыш | близнец")
for i, tr in enumerate(o["triples"]):
    r = [" ".join(f(x) for x in (tr[w]["all_raw"], tr[w]["radial"]["all"], tr[w]["radial"]["signs_null_all"], tr[w]["radial"]["chance_2_over_sqrtN_all"])) for w in ("kid", "twin")]
    print(i, " | ".join(r))
print("\nγ (наклон log‖ΔW‖ на log Δt, все пары на блоке первого снимка; ½ — диффузия, 1 — дрейф):",
      {w: (f(o["gamma"][w]["gamma"]), f(o["gamma"][w]["gamma_Un"])) for w in ("kid", "twin")})
print("\nДоля начала ⟨W_t, W_0⟩/‖W_0‖² (W_0 = GRU(default_rng(1)), IN", o["start"]["IN0"], "H", o["start"]["H0"], "); cos(малыш − W_0, близнец − W_0)")
for q in o["start"]["rows"]: print(q["i"], f(q["kid"], 4), f(q["twin"], 4), f(q["cos_kid_twin_from_W0"], 4))
print("\nЛестница с правдой от кода (снимок", o["truth_ladder"]["i"], "): σ, восстановлено, живых, ответы, CKA, М10")
for q in o["truth_ladder"]["rows"]: print(" ".join(f(q[x]) for x in ("sigma", "recovered", "recovered_live", "answers_agree", "cka", "m10_aligned")))
print("\nОдин день, малыш ↔ близнец: ответы (пробы 2), тождественные среди живых по блокам, живых пар, CKA − необученная (М9); М8 CKA − необученная (малыш | близнец)")
for i, s in enumerate(o["same_day"]):
    m = s["m9"]; m8 = [o["pairs"][i][w]["m8"]["cka_minus_untrained"] for w in ("kid", "twin")] if i < len(o["pairs"]) else [None, None]
    print(i, f(m["answers_agree_sep"]), {b: f(v) for b, v in m["ident_live_by_block"].items()}, m["n_live_by_block"], f(m["cka_minus_untrained"]), "| М8", f(m8[0]), f(m8[1]))
