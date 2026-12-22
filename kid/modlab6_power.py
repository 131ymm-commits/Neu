"""MODLAB-6, разбор пилота (переписан после независимой проверки, ERRORS № 401): динамика по снимкам, сверка с архивом MODLAB-4,
правило выбора w* (считает код) и мощность главных сравнений моделированием тем же тестом, которым будет решаться тест.
python3 kid/modlab6_power.py <папка прогонов пилота со снимками>
Строки динамики: один знак на снимок (раз в 1000 шагов). Мера 17–28: '#' решено (каждая длина ≥ 0,9), '+' среднее ≥ 0,5, '.' ниже, 'x' не кандидат
(какая-то длина 1–13 < 0,99). Зонд 14–16: '#' 1,0, '+' ≥ 0,9, '.' ниже.
Мощность (δ — наименьший интересный эффект в доле решённых, 0,2). P2 ниже — редакция до пилота (`probe_tie` − `rand`); после пилота P2 = probe_nll − final
(точный тест знаков, мощность — power_sign, поле P2_power; docs/2026-12-14_modlab6.md, «Тест: ожидания»). Поля P1_P2_power_* — это P1:
- P1 (probe_nll − rand) и P2 (probe_tie − rand): сиды теста — выборка с возвращением из сидов пилота (их доли решённых кандидатов q);
  при альтернативе выбор правила решён с вероятностью min(1, q + δ); решение — тест «как случайный кандидат» (удвоенный меньший хвост < 0,05, знак +; № 403).
  P2 считается той же моделью одиночного выбора (приближение: набор равных по зонду; направление ошибки не проверялось).
- P3 (final wd w* − wd 0): доли сидов «решил только с wd» p₊ и «только без wd» p₋, p₊ − p₋ = δ; p₋ — доля таких сидов в пилоте, не меньше 0,05;
  решение — точный тест знаков (p < 0,05, знак +). Число сидов теста — наименьшее из 20, 30, 40, 60, 80, 100 с мощностью ≥ 0,8 у P1 (δ 0,2) и P3 (сценарий пилота)."""
import glob, json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import modlab as M

NS = (20, 30, 40, 60, 80, 100)   # кандидаты на число сидов теста: задания GHA делятся, время не держит


def has_room(o):
    """У сида есть простор для выбора: кандидатов больше одного, среди них есть и решённые, и нерешённые."""
    c = o["_cand_sol"]; return len(c) > 1 and 0 < float(np.mean(c)) < 1


def power_rule(A0, n, delta, reps=1000, rng=None, draws=2000):
    """Мощность P1/P2: сиды теста — выборка с возвращением из сидов пилота A0 (выход select). У сида с простором правило решено
    с вероятностью min(1, q + δ), у сида без простора совпадает со случайным кандидатом. Решение — удвоенный меньший хвост p_rule_vs_rand < 0,05 и знак + (№ 403)."""
    rng = rng or np.random.default_rng(1); s0 = sorted(A0); hit = 0
    for rep in range(reps):
        A = {}
        for j, i in enumerate(rng.integers(0, len(s0), n)):
            o = A0[s0[i]]; c = o["_cand_sol"]; qq = float(np.mean(c))
            b = float(rng.random() < min(1., qq + delta)) if has_room(o) else qq
            A[j] = {"r": {"solved": b, "n_set": 1}, "rand": {"solved": qq}, "_cand_sol": c}
        t = M.p_rule_vs_rand(A, list(range(n)), "r", draws=draws, seed=rep)
        hit += bool(t["p_two_sided_doubled"] < .05 and t["stat"] > 0)
    return hit / reps


def power_sign(n, pp, pm, reps=4000, rng=None):
    """Мощность P3: у сида разность +1 с вероятностью p₊, −1 с вероятностью p₋, иначе 0; решение — точный тест знаков < 0,05 и знак +."""
    rng = rng or np.random.default_rng(2); u = rng.random((reps, n))
    D = (u < pp).astype(int) - ((u >= pp) & (u < pp + pm)).astype(int); hit = 0
    for row in D:
        hit += bool(M.p_sign_exact(row.tolist())["p_two_sided_exact"] < .05 and row.sum() > 0)
    return hit / reps


def main(out):
    R = [json.load(open(p)) for p in sorted(glob.glob(os.path.join(out, "count*_s*.json")))]
    assert R and all("snaps" in r for r in R)
    M.set_regime(13)
    arms = {}
    for r in sorted(R, key=lambda r: (r.get("wd", 0.), r["seed"])):
        w = r.get("wd", 0.); S = r["snaps"]; o = M.select(r); arms.setdefault(w, {})[r["seed"]] = (o, r)
        meas = "".join("x" if min(x["in"]) < .99 else "#" if min(x["meas"]) >= .9 else "+" if np.mean(x["meas"]) >= .5 else "." for x in S)
        prb = "".join("#" if np.mean(x["probe_acc"]) == 1 else "+" if np.mean(x["probe_acc"]) >= .9 else "." for x in S)
        print(f"wd {w:g} сид {r['seed']} ({r['seconds']:.0f} с): шаг выбора final {o['final']['step']}, probe_nll {o['probe_nll']['step']}, "
              f"probe_tie — снимков {o['probe_tie']['n_set']}; кандидатов {o['rand']['n_cand']}, доля решённых среди них {o['rand']['solved']:.2f}")
        print(f"   мера  {meas}\n   зонд  {prb}")

    res = {}
    W = sorted(arms); A0 = {s: o for s, (o, r) in arms[0.].items()} if 0. in arms else None
    # правило w* (записано до пилота): больше половины сидов плеча 0,05 кончают с длинами 1–13 ниже 0,99 → w* = 0,01, иначе 0,05
    if .05 in arms:
        bad = [s for s, (o, r) in arms[.05].items() if min(r["snaps"][-1]["in"]) < .99]
        res["w_rule"] = {"seeds": len(arms[.05]), "final_in_below_099": len(bad), "seeds_below": bad}
        res["w_star"] = .01 if len(bad) > len(arms[.05]) / 2 else .05
        print(f"правило w*: у плеча 0,05 длины 1–13 в конце ниже 0,99 у {len(bad)} из {len(arms[.05])} сидов → w* = {res['w_star']:g}"
              + (" — плечо 0,01 без пилота: сначала его пилот" if res["w_star"] == .01 else ""))
    if A0:
        s0 = sorted(A0); fin = float(np.mean([A0[s]["final"]["solved"] for s in s0]))
        res["archive"] = {"pilot_wd0_final_solved": fin, "modlab4_seeds10_19_final_solved_17_28": .5}
        print(f"сверка с архивом: пилот, wd 0, решено в конце {fin:.2f}; MODLAB-4 (сиды 10–19) — 0,50")
        q = [A0[s]["rand"]["solved"] for s in s0]
        res["pilot_rand_solved_by_seed"] = q
        res["pilot_probe_tie_is_final"] = sum(A0[s]["probe_tie"]["is_final"] for s in s0); res["pilot_probe_acc_is_final"] = sum(A0[s]["probe_acc"]["is_final"] for s in s0)

        room = [s for s in s0 if has_room(A0[s])]
        res["pilot_seeds_with_room"] = room  # только у таких сидов выбор может что-то дать
        print(f"сиды пилота, где выбор может что-то дать (кандидаты есть решённые и нерешённые): {room} — {len(room)} из {len(s0)}")
        for dl in (.2, .3):
            res[f"P1_P2_power_d{dl:g}"] = {str(n): power_rule(A0, n, dl) for n in NS}
            print(f"P1 (выбор правила против случайного кандидата), мощность при δ {dl:g} у сидов с простором, n 20/30/40/60/80/100: {res[f'P1_P2_power_d{dl:g}']}")
        if .05 in arms:
            common = sorted(set(arms[.05]) & set(A0)); d = [arms[.05][s][0]["final"]["solved"] - A0[s]["final"]["solved"] for s in common]
            pm = max(.05, sum(x < 0 for x in d) / len(d)); pp = pm + .2
            res["P3_pilot_discordant"] = {"plus": sum(x > 0 for x in d), "minus": sum(x < 0 for x in d), "n": len(d)}

            res["P3_power"] = {f"{a:.2f}/{b:.2f}": {str(n): power_sign(n, a, b) for n in NS}
                               for a, b in ((pp, pm), (.2, 0.), (.25, .05), (.3, .1))}
            res["P3_scenario_for_n"] = f"{pp:.2f}/{pm:.2f}"
            print(f"P3 (точный тест знаков): расхождения в пилоте +{res['P3_pilot_discordant']['plus']} / −{res['P3_pilot_discordant']['minus']} из {len(d)}; "
                  f"мощность при δ 0,2 по сценариям p₊/p₋, n 20/30/40/60/80/100: {res['P3_power']}")
            # P2 после пилота (№ 403): probe_nll − final при wd 0, точный тест знаков; сценарий — как у P3: p₋ из пилота (не меньше 0,05), p₊ = p₋ + 0,2
            d2 = [A0[s]["probe_nll"]["solved"] - A0[s]["final"]["solved"] for s in s0]
            pm2 = max(.05, sum(x < 0 for x in d2) / len(d2)); pp2 = pm2 + .2
            res["P2_pilot_discordant"] = {"plus": sum(x > 0 for x in d2), "minus": sum(x < 0 for x in d2), "n": len(d2)}
            res["P2_scenario"] = f"{pp2:.2f}/{pm2:.2f}"; res["P2_power"] = {str(n): power_sign(n, pp2, pm2) for n in NS}
            print(f"P2 (probe_nll − final, точный тест знаков): расхождения в пилоте +{res['P2_pilot_discordant']['plus']} / −{res['P2_pilot_discordant']['minus']}; "
                  f"сценарий {res['P2_scenario']}, мощность n 20/30/40/60/80/100: {res['P2_power']}")
            ok = [n for n in NS if res["P1_P2_power_d0.2"][str(n)] >= .8 and res["P2_power"][str(n)] >= .8 and res["P3_power"][res["P3_scenario_for_n"]][str(n)] >= .8]
            res["n_test"] = ok[0] if ok else NS[-1]; res["n_test_reason"] = "наименьшее n с мощностью ≥ 0,8 у P1, P2 и P3" if ok else f"мощность 0,8 не достигается и при {NS[-1]}; беру {NS[-1]}"
            print(f"число сидов теста: {res['n_test']} ({res['n_test_reason']})")
    json.dump(res, open(os.path.join(out, "power.json"), "w"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main(sys.argv[1])
