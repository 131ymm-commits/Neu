"""Мои мутанты нового кода LADDER-01 (ворота 5, самопроверка автора). Каждый — одна механическая правка; прогон наборов проверок в копии kid/."""
import os, shutil, subprocess, sys, json
ROOT = sys.argv[1]; WORK = sys.argv[2]
M = [
 ("R-M1 κ<1 обращён", "kid/ladder_read.py", "g2 = _first_mean(y_o, auc(y_r), fine); return g2 if", "g2 = _first_mean(y_o, auc(y_r), fine); return 1 / g2 if"),
 ("R-M2 TOST нижний контраст", "kid/ladder_read.py", "lo = ao - (1 + eps) * ar + eps", "lo = ao - (1 - eps) * ar + eps"),
 ("R-M3 скорость +1", "kid/ladder_read.py", "float(k[0] / (len(c) - 1))", "float((k[0] + 1) / (len(c) - 1))"),
 ("R-M4 самообман abs", "kid/ladder_read.py", "max(0., e[str(c)][1] - e[str(c)][0])", "abs(e[str(c)][1] - e[str(c)][0])"),
 ("R-M5 пул argmax", "kid/ladder_read.py", "i = int(np.argmin(free))", "i = int(np.argmax(free))"),
 ("R-M6 поправка te не применяется", "kid/ladder_read.py", 'if te_fix and "L_int3" in dur:', 'if False and te_fix and "L_int3" in dur:'),
 ("R-M7 child_A из lifeB", "kid/ladder_read.py", 'child_A=a["child"]', 'child_A=b["child"]'),
 ("R-M8 списки PREREG не подставляются", "kid/ladder_read.py", 'fx = fixed_exclusions[str(a)]; kf = [codes.index(c) for c in fx["in_FT"]]; ka = [codes.index(c) for c in fx["in_all"]]', 'pass'),
 ("R-M9 R0 у (а) от lifeB", "kid/ladder_read.py", 'own = d.get("child_A", d["child"]) if arm.startswith("a_") else d["child"]  # парное', 'own = d["child"]  # парное'),
 ("R-M10 χ² lgamma(a+1)", "kid/ladder_read.py", "math.exp(-z + a * math.log(z) - math.lgamma(a))", "math.exp(-z + a * math.log(z) - math.lgamma(a + 1))"),
 ("R-M11 порог скорости 0,5", "kid/ladder_read.py", "P = np.mean([tail(ref(d, rk, a)[:, j]) for d in L]); thr = c0 + .9 * (P - c0)", "P = np.mean([tail(ref(d, rk, a)[:, j]) for d in L]); thr = c0 + .5 * (P - c0)"),
 ("R-M12 «без задачи» наоборот", "kid/ladder_read.py", "for i in kf if i != j]) for d in Cz])", "for i in kf if i == j]) for d in Cz])"),
 ("R-M13 ИОИ по ret_start", "kid/ladder_read.py", '["areas"][i - 1]["ret_end"]["in"], codes) for d in L])', '["areas"][i - 1]["ret_start"]["in"], codes) for d in L])'),
 ("R-M14 нуль шкалы усечённый вместо симм.", "kid/ladder_read.py", 'out["null_logkappa_sym"] = paired_t([arm_logk_sym(d, "LR90alt", "LR90")', 'out["null_logkappa_sym"] = paired_t([arm_logk(d, "LR90alt", "LR90")'),
 ("L-M1 te на шаг позже", "kid/ladder.py", "b1, b2 = np.float32(1 - .9 ** (s.t - s.te0)), np.float32(1 - .999 ** (s.t - s.te0))", "b1, b2 = np.float32(1 - .9 ** (s.t - s.te0 + 1)), np.float32(1 - .999 ** (s.t - s.te0 + 1))"),
 ("L-M2 LR90alt с зерном LR90", "kid/ladder.py", '4 if arm == "LR90alt" else 3', '3'),
 ("L-M3 угадывание ood по ret", "kid/ladder.py", "_evalset(kind, codes)]); out[str(c)]", '_evalset("ret", codes)]); out[str(c)]'),
 ("L-M4 нет LR90alt в «причине»", "kid/ladder.py", '("LR90nb", False), ("LR90alt", True))]', '("LR90nb", False))]'),
]
SUITES = {"kid/ladder_read.py": [["kid/ladder_read.py", "--selftest"], ["kid/test_ladder_read.py", "kid"]],
          "kid/ladder.py": [["kid/test_ladder.py"], ["kid/test_ladder_wiring.py"]]}
env = dict(os.environ, OMP_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1")
res = []
for name, f, old, new in M:
    d = os.path.join(WORK, "m"); shutil.rmtree(d, ignore_errors=True); shutil.copytree(os.path.join(ROOT, "kid"), os.path.join(d, "kid"))
    src = open(os.path.join(d, f), encoding="utf-8").read(); n = src.count(old)
    if n != 1: res.append((name, f"правка не применилась ({n})")); print(name, "правка не применилась", n, flush=True); continue
    open(os.path.join(d, f), "w", encoding="utf-8").write(src.replace(old, new))
    killed = []
    for cmd in SUITES[f]:
        r = subprocess.run([sys.executable] + cmd, cwd=d, env=env, capture_output=True, text=True, timeout=900)
        bad = [ln for ln in (r.stdout + r.stderr).splitlines() if ln.startswith("ПРОВАЛ") or "Traceback" in ln]
        if r.returncode != 0 or bad: killed.append(f"{cmd[0]}: {bad[:2] if bad else 'код ' + str(r.returncode)}")
    res.append((name, "убит — " + "; ".join(killed) if killed else "ЖИВ")); print(res[-1], flush=True)
json.dump(res, open(os.path.join(WORK, "result.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("живых:", sum(1 for _, v in res if v == "ЖИВ"), "из", len(res))
