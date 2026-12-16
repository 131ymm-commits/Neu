"""Мои мутанты нового кода LADDER-01 (ворота 5): мощность В3 и правила решения В2/В3. Каждый — одна механическая правка.
Снимок kid/ делается один раз в начале (урок 16.12: правка рабочей копии во время прогона меняла базу мутантов); 4 процесса."""
import os, shutil, subprocess, sys, json
from concurrent.futures import ProcessPoolExecutor
ROOT = sys.argv[1]; WORK = sys.argv[2]; ONLY = set(sys.argv[3].split(",")) if len(sys.argv) > 3 else None
F = "kid/ladder_read.py"
M = [
 ("R-M30 остаток вмешательства (1 + close_x)", "[g, (1 - close_x) * g]", "[g, (1 + close_x) * g]"),
 ("R-M31 контроль должен закрывать", "ok &= tst(.5 * gap - Z[..., 2]) < -crit", "ok &= tst(.5 * gap - Z[..., 2]) > crit"),
 ("R-M32 без проверки разрыва", "gap = Z[..., 0]; ok = (tst(gap) > crit) & (tst(.5 * gap - Z[..., 1]) > crit)", "gap = Z[..., 0]; ok = (tst(.5 * gap - Z[..., 1]) > crit)"),
 ("R-M33 уровень 0,05 без деления на 5", "ALPHA_B3 = .05 / len(B3_HYP)", "ALPHA_B3 = .05"),
 ("R-M34 двусторонний порог", "crit = tq(1 - alpha, n - 1); tst", "crit = tq(1 - alpha / 2, n - 1); tst"),
 ("R-M35 пары перепутаны", '("L_int3", "L_int3_dmg"), ("L_int4", "L_int4_rand")', '("L_int3", "L_int4_rand"), ("L_int4", "L_int3_dmg")'),
 ("R-M36 вектора вмешательств в усечённой шкале", "Kz = {nm: np.array([arm_logk_sym(d, nm, rf) for d in Cz])", "Kz = {nm: np.array([arm_logk(d, nm, rf) for d in Cz])"),
 ("R-M37 разрыв мощности в усечённой шкале", '"alt": {str(n): round(power_b3(LKs, Kz[nm], Cv, n), 3)', '"alt": {str(n): round(power_b3(LK, Kz[nm], Cv, n), 3)'),
 ("R-M38 средние пилота — все равны разрыву", "mu = list(V.mean(0)) if means else", "mu = [g] * V.shape[1] if means else"),
 ("R-M39 контроль мощности — само вмешательство", "Cv = Kz[cn] if cn else None", "Cv = Kz[nm] if cn else None"),
 ("R-M40 средние пилота не подставлены", "round(power_b3(LKs, Kz[nm], Cv, n, means=True), 3)", "round(power_b3(LKs, Kz[nm], Cv, n, means=False), 3)"),
 ("R-M41 ст. откл. с ddof 0", "tst = lambda A: A.mean(1) / (A.std(1, ddof=1) / math.sqrt(n))", "tst = lambda A: A.mean(1) / (A.std(1, ddof=0) / math.sqrt(n))"),
 ("R-M42 контроль — незначимость вместо проверки", "ok &= tst(.5 * gap - Z[..., 2]) < -crit", "ok &= tst(.5 * gap - Z[..., 2]) < crit"),
 ("R-M43 ссылка int1 — LR90", 'CAUSE_ARMS = (("L_int1", "LR90nb")', 'CAUSE_ARMS = (("L_int1", "LR90")'),
 ("R-M44 порог закрытия мощности 0,4 вместо ½", "(tst(.5 * gap - Z[..., 1]) > crit)", "(tst(.4 * gap - Z[..., 1]) > crit)"),
 # p односторонний
 ("R-M45 p двусторонний", "return (1 - _cdf(t, df)) if t >= 0 else _cdf(-t, df)", "return 2 * (1 - _cdf(abs(t), df))"),
 ("R-M46 хвост p перевёрнут", "return (1 - _cdf(t, df)) if t >= 0 else _cdf(-t, df)", "return _cdf(t, df) if t >= 0 else 1 - _cdf(-t, df)"),
 ("R-M47 постоянный контраст: знак перевёрнут", "return 0. if x.mean() > 0 else 1.", "return 1. if x.mean() > 0 else 0."),
 ("R-M48 степени свободы n", "/ math.sqrt(len(x)))); df = len(x) - 1", "/ math.sqrt(len(x)))); df = len(x)"),
 # Холм
 ("R-M49 Холм без остановки", "if ps[j] <= alpha / (m - i): rej[j] = True\n        else: break", "if ps[j] <= alpha / (m - i): rej[j] = True\n        else: continue"),
 ("R-M50 Бонферрони", "if ps[j] <= alpha / (m - i): rej[j] = True", "if ps[j] <= alpha / m: rej[j] = True"),
 ("R-M51 порог alpha/(i + 1)", "if ps[j] <= alpha / (m - i): rej[j] = True", "if ps[j] <= alpha / (i + 1): rej[j] = True"),
 ("R-M52 порядок по убыванию", "sorted(range(m), key=lambda k: ps[k])", "sorted(range(m), key=lambda k: -ps[k])"),
 # В2
 ("R-M53 ворота не учитываются", 'verdict = "мера не прошла ворота" if bad_g else', 'verdict = "мера не прошла ворота" if False else'),
 ("R-M54 перенос вверх не учитывается", ' + [f"pretrain_up|{a}" for a in areas if not gates.get(f"pretrain_up|{a}", {}).get("sign_ok", False)]', ""),
 ("R-M55 нет ворот — проходят", '.get("tost", {}).get("pass", False)]', '.get("tost", {}).get("pass", True)]'),
 ("R-M56 уровень В2 0,05", 'arms=("a_freeze", "g_sp"), alpha=ALPHA)', 'arms=("a_freeze", "g_sp"), alpha=.05)'),
 ("R-M58 «проходит» без проверки шести ключей", '("проходит" if len(ps) == 6 and not fail', '("проходит" if not fail'),
 ("R-M59 ветвь g_sp заменена base", 'arms=("a_freeze", "g_sp"), alpha=ALPHA)', 'arms=("a_freeze", "base"), alpha=ALPHA)'),
 ("R-M70 только FT, без удержания", 'for k in ("FT1", "FT2", "FT3", "R0", "R1", "R2") if k in Dvec.get(arm, {})}', 'for k in ("FT1", "FT2", "FT3") if k in Dvec.get(arm, {})}'),
 # В3
 ("R-M60 p_X — наименьший", "pX.append(max(comp.values()))", "pX.append(min(comp.values()))"),
 ("R-M61 хвост контроля перевёрнут", 'comp["control_below_half"] = p_upper(Kz[cn] - .5 * LKs, len(LKs))', 'comp["control_below_half"] = p_upper(.5 * LKs - Kz[cn], len(LKs))'),
 ("R-M62 знак закрытия перевёрнут", '"close_half": p_upper(.5 * LKs - Kz[nm], len(LKs))', '"close_half": p_upper(Kz[nm] - .5 * LKs, len(LKs))'),
 ("R-M63 разрыв решения в усечённой шкале", 'comp = {"gap": p_upper(LKs, len(LKs))', 'comp = {"gap": p_upper(LK, len(LK))'),
 ("R-M64 Холм на 0,1", "rej = holm(pX)", "rej = holm(pX, .1)"),
 ("R-M65 вердикты сдвинуты на одну гипотезу", "for (nm, _), r_ in zip(B3_HYP, rej):", "for (nm, _), r_ in zip(B3_HYP, rej[1:] + rej[:1]):"),
 ("R-M66 без Холма — каждая на 0,05", "rej = holm(pX)", "rej = [v <= .05 for v in pX]"),
 ("R-M67 контроль не входит в p_X", "pX.append(max(comp.values()))", 'pX.append(max(v for k, v in comp.items() if k != "control_below_half"))'),
 ("R-M68 контроль — само вмешательство (решение)", 'comp["control_below_half"] = p_upper(Kz[cn] - .5 * LKs', 'comp["control_below_half"] = p_upper(Kz[nm] - .5 * LKs'),
 ("R-M69 порог закрытия решения 0,4", '"close_half": p_upper(.5 * LKs - Kz[nm]', '"close_half": p_upper(.4 * LKs - Kz[nm]'),
 ("R-M71 Холм по округлённым p разрыва (без контроля в p)", 'pX.append(max(comp.values())); hyp[nm] = {"control": cn, "p": {k: round(v, 6) for k, v in comp.items()}',
  'pX.append(max(comp.values())); hyp[nm] = {"control": cn, "p": {k: round(v, 2) for k, v in comp.items()}'),
]
SUITES = [["kid/ladder_read.py", "--selftest"], ["kid/test_ladder_read.py", "kid"]]
env = dict(os.environ, OMP_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1")
SNAP = os.path.join(WORK, "snap")

def one(arg):
    idx, (name, old, new) = arg
    d = os.path.join(WORK, f"m{idx:02d}"); shutil.rmtree(d, ignore_errors=True); shutil.copytree(os.path.join(SNAP, "kid"), os.path.join(d, "kid"))
    src = open(os.path.join(d, F), encoding="utf-8").read(); n = src.count(old)
    if n != 1: return (name, f"правка не применилась ({n})")
    open(os.path.join(d, F), "w", encoding="utf-8").write(src.replace(old, new))
    killed = []
    for cmd in SUITES:
        r = subprocess.run([sys.executable] + cmd, cwd=d, env=env, capture_output=True, text=True, timeout=1200)
        bad = [ln[:160] for ln in (r.stdout + r.stderr).splitlines() if ln.startswith("ПРОВАЛ") or "Traceback" in ln or "Error" in ln]
        if r.returncode != 0 or bad: killed.append(f"{cmd[0]}: {bad[:3] if bad else 'код ' + str(r.returncode)}")
    shutil.rmtree(d, ignore_errors=True)
    return (name, "убит — " + "; ".join(killed) if killed else "ЖИВ")

if __name__ == "__main__":
    shutil.rmtree(SNAP, ignore_errors=True); shutil.copytree(os.path.join(ROOT, "kid"), os.path.join(SNAP, "kid"))
    import hashlib; h = hashlib.sha256(open(os.path.join(SNAP, F), "rb").read()).hexdigest()[:16]; print("снимок", F, h, flush=True)
    todo = [(i, m) for i, m in enumerate(M) if ONLY is None or m[0].split()[0] in ONLY]
    src = open(os.path.join(SNAP, F), encoding="utf-8").read()
    for _, (name, old, new) in todo:
        if src.count(old) != 1: print("НЕ ПРИМЕНЯЕТСЯ:", name, src.count(old), flush=True)
    res = []
    with ProcessPoolExecutor(4) as ex:
        for r in ex.map(one, todo): res.append(r); print(r, flush=True)
    json.dump({"snapshot_sha256_16": h, "result": res}, open(os.path.join(WORK, "result.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("живых:", sum(1 for _, v in res if v == "ЖИВ"), "из", len(res), "; не применилось:", sum(1 for _, v in res if v.startswith("правка")))
