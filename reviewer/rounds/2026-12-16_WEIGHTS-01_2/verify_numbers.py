"""Р2 проверяющего: числа README §5–§6 WEIGHTS-01 — прямо из json раннера, мимо pilot_table.py и pilot2_table.py.
Запуск: python3 verify_numbers.py (из корня репозитория). Печатает диапазоны по ключам; сравнение с README — в findings.md."""
import json, math
P1 = json.load(open("gha_out/weights01_pilot/wdiary.json"))
P2 = json.load(open("gha_out/weights01_pilot2/wdiary.json"))
W = ("kid", "twin")
def rng(xs, n=3):
    xs = [x for x in xs if x is not None]
    return f"{min(xs):.{n}f}…{max(xs):.{n}f}" if xs else "—"
def ag(x): return x["agree"] if isinstance(x, dict) else x
def first_last(xs, n=3): return f"{xs[0]:.{n}f} → {xs[-1]:.{n}f}"
def mono(xs): return all(b > a for a, b in zip(xs, xs[1:]))
print("=== Пилот 1 (учебные дни 1–6 = пары 1..6; все 7 пар отдельно) ===")
for lab, idx in (("пары 1..6", range(1, 7)), ("все 7", range(7))):
    pr = [P1["pairs"][i] for i in idx]
    for w in W:
        print(lab, w,
              "M1 all_raw", rng([p[w]["m1"]["all_raw"] for p in pr]), "all_fixed", rng([p[w]["m1"]["all_fixed"] for p in pr]),
              "| M2 S", rng([p[w]["m2"]["share_S"] for p in pr]),
              "| M3n top10", rng([p[w]["m3"]["n"]["delta"]["top10"] for p in pr]), "gauss", rng([p[w]["m3"]["n"]["gauss"]["top10"] for p in pr]),
              "| eff", rng([p[w]["m3"]["n"]["delta"]["eff_rank"] for p in pr], 1), "gauss", rng([p[w]["m3"]["n"]["gauss"]["eff_rank"] for p in pr], 1),
              "| M4", rng([ag(p[w]["m4"]["pred"]) for p in pr]), "shuf", rng([ag(p[w]["m4"]["shuffled"]) for p in pr]),
              "| M6", rng([p[w]["m6"]["probe_F"]["spearman_F_absD"] for p in pr]),
              "| M8 ge.9", rng([p[w]["m8"]["next"]["frac_rho_ge_0.9"] for p in pr]), "untr", rng([p[w]["m8"]["untrained"]["frac_rho_ge_0.9"] for p in pr]),
              "| M8 ident", rng([p[w]["m8"]["next"]["ident"] for p in pr]), "untr", rng([p[w]["m8"]["untrained"]["ident"] for p in pr]))
print("M3f (пилот 1) func_rank по парам:", [(P1["pairs"][i]["kid"]["m3f"].get("func_rank"), P1["pairs"][i]["twin"]["m3f"].get("func_rank")) for i in range(7)])
r64 = [[r for r in P1["pairs"][i][w]["m3f"]["rows"] if r["R"] == 64][0]["holds"] for i in range(7) for w in W]
print("M3f R=64 holds false в", sum(1 for h in r64 if not h), "из", len(r64))
print("M3 eff ΔU < gauss во всех 14:", all(P1["pairs"][i][w]["m3"]["n"]["delta"]["eff_rank"] < P1["pairs"][i][w]["m3"]["n"]["gauss"]["eff_rank"] for i in range(7) for w in W))
print("M8 ge.9 kid > twin по 7 парам:", [P1["pairs"][i]["kid"]["m8"]["next"]["frac_rho_ge_0.9"] > P1["pairs"][i]["twin"]["m8"]["next"]["frac_rho_ge_0.9"] for i in range(7)])
print("M6 kid <0 по парам 1..6:", [round(P1["pairs"][i]["kid"]["m6"]["probe_F"]["spearman_F_absD"], 3) for i in range(7)])
print("M6 twin по парам:", [round(P1["pairs"][i]["twin"]["m6"]["probe_F"]["spearman_F_absD"], 3) for i in range(7)])
for w in W:
    print("M5 (пилот 1)", w, "тройки 1..5", rng([P1["triples"][a][w]["all_raw"] if "all_raw" in P1["triples"][a][w] else None for a in range(1, 6)]),
          "все 6", rng([P1["triples"][a][w].get("all_raw") for a in range(6)]))
sd = P1["same_day"]
print("same_day ident 0-89:", first_last([s["m9"]["ident_by_block"]["0-89"] for s in sd]), "answers", first_last([s["m9"]["answers_agree"] for s in sd]),
      "CKA", rng([s["m9"]["cka"] for s in sd]), "untr CKA", rng([s["m9"]["untrained"]["cka"] for s in sd]))
m10a = [s["m10"]["aligned_fixed"] for s in sd]; m10r = [s["m10"]["raw"] for s in sd]
print("M10 aligned", first_last(m10a), "монотонно:", mono(m10a), [round(x, 3) for x in m10a], "| raw", first_last(m10r), mono(m10r))
for w in W:
    un = [n[w]["all"]["Un"] for n in P1["norms"]]
    print("‖U_n‖", w, first_last(un, 1), "монотонно:", mono(un))
print("\n=== Пилот 2 (все 7 пар, 6 троек) ===")
pr = P2["pairs"]
for w in W:
    a = [p[w]["nulls"]["adam_units"] for p in pr]
    print(w, "M1 units lo", rng([x["at_lr_lo"]["all"] for x in a]), "hi", rng([x["at_lr_hi"]["all"] for x in a]), "lr", a[0]["lr"],
          "Un lo", rng([x["at_lr_lo"]["Un"] for x in a]), "Un hi", rng([x["at_lr_hi"]["Un"] for x in a]))
    print("   по парам lo:", [round(x["at_lr_lo"]["all"], 3) for x in a], "dt", [x["dt"] for x in a])
    print("   cos(Δ,W_A) all", rng([p[w]["nulls"]["cos_delta_wa"]["all"] for p in pr]), [round(p[w]["nulls"]["cos_delta_wa"]["all"], 3) for p in pr])
    s = [p[w]["m2"]["share_S"] for p in pr]; c = [p[w]["nulls"]["m2"]["chance_S"] for p in pr]; g = [p[w]["nulls"]["m2"]["signs_S"] for p in pr]
    print("   M2 share_S", rng(s, 4), "ratio/chance", rng([x / y for x, y in zip(s, c)], 2), "chance", rng(c, 4), "signs", rng(g, 4))
    print("   M2 по парам share/chance/signs:", [(round(x, 4), round(y, 4), round(z, 4)) for x, y, z in zip(s, c, g)])
    print("   M4 pred", rng([ag(p[w]["m4"]["pred"]) for p in pr]), "sign_p", rng([ag(p[w]["nulls"]["m4_bases"]["sign_p"]) for p in pr]),
          "sign_p_ema", rng([ag(p[w]["nulls"]["m4_bases"]["sign_p_minus_ema"]) for p in pr]), "shuf", rng([ag(p[w]["m4"]["shuffled"]) for p in pr]))
    print("   M4 sign_p по парам", [round(ag(p[w]["nulls"]["m4_bases"]["sign_p"]), 3) for p in pr], "ema", [None if ag(p[w]["nulls"]["m4_bases"]["sign_p_minus_ema"]) is None else round(ag(p[w]["nulls"]["m4_bases"]["sign_p_minus_ema"]), 4) for p in pr])
    d = [p[w]["m3"]["n"]["delta"]["eff_rank"] for p in pr]; u = [p[w]["nulls"]["m3_spec"]["n"]["UA"]["eff_rank"] for p in pr]
    ol = [p[w]["nulls"]["m3_spec"]["n"]["overlap"] for p in pr]
    print("   M3 eff ΔU", rng(d, 1), "U_A", rng(u, 1), "ratio ΔU/U_A", rng([x / y for x, y in zip(d, u)], 2))
    print("   M3 overlap left", rng([o["left"] for o in ol]), "right", rng([o["right"] for o in ol]), "chance", rng([o["chance"] for o in ol]),
          "left/chance", rng([o["left"] / o["chance"] for o in ol], 2), "right/chance", rng([o["right"] / o["chance"] for o in ol], 2))
    m = [p[w]["m3f_task"] for p in pr]
    print("   M3f select", [x["select"]["func_rank"] for x in m], "confirm", [x["confirm"]["func_rank"] for x in m], "holds", [x["confirm"]["holds_at_select_rank"] for x in m],
          "grid_last", [x["grid"][-1] for x in m], "shuf", rng([x["shuffled_full_max_dev"] for x in m]))
    m8 = [p[w]["m8"]["cka_minus_untrained"] for p in pr]
    print("   M8 cka-untr", rng(m8), [round(x, 3) for x in m8])
for w in W:
    tr = P2["triples"]
    print(w, "M5 raw", rng([t[w]["all_raw"] for t in tr]), "radial", rng([t[w]["radial"]["all"] for t in tr]),
          "signs", rng([t[w]["radial"]["signs_null_all"] for t in tr]), "2/sqrtN", rng([t[w]["radial"]["chance_2_over_sqrtN_all"] for t in tr]))
    print("   по тройкам raw→radial", [(round(t[w]["all_raw"], 3), round(t[w]["radial"]["all"], 3)) for t in tr])
print("M8 kid > twin cka-untr:", [p["kid"]["m8"]["cka_minus_untrained"] > p["twin"]["m8"]["cka_minus_untrained"] for p in pr])
print("gamma", {w: (round(P2["gamma"][w]["gamma"], 3), round(P2["gamma"][w]["gamma_Un"], 3)) for w in W})
st = P2["start"]["rows"]
for w in W:
    xs = [q[w] for q in st]; print("start", w, first_last(xs, 4), "растёт шагов:", sum(b > a for a, b in zip(xs, xs[1:])), "из", len(xs) - 1, [round(x, 4) for x in xs])
cs = [q["cos_kid_twin_from_W0"] for q in st]; print("cos kid-twin from W0", first_last(cs, 4), [round(x, 4) for x in cs])
sd = P2["same_day"]
print("M9 answers_sep", first_last([s["m9"]["answers_agree_sep"] for s in sd]), [round(s["m9"]["answers_agree_sep"], 3) for s in sd])
print("M9 ident_live 0-89", first_last([s["m9"]["ident_live_by_block"]["0-89"] for s in sd]), [round(s["m9"]["ident_live_by_block"]["0-89"], 3) for s in sd])
print("M9 cka", rng([s["m9"]["cka"] for s in sd]), "untr", rng([s["m9"]["untrained"]["cka"] for s in sd]))
for q in P2["truth_ladder"]["rows"]:
    print("ladder", {k: (round(v, 3) if isinstance(v, float) else v) for k, v in q.items()})
