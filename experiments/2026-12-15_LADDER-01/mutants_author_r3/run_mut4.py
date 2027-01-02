"""Мои мутанты нового кода LADDER-01 (ворота 5, самопроверка автора). Каждый — одна механическая правка; прогон наборов проверок в копии kid/."""
import os, shutil, subprocess, sys, json
ROOT = sys.argv[1]; WORK = sys.argv[2]
M = [
 ("R-M18 TOST: t 0,975 вместо 0,95", "kid/ladder_read.py", "m = X.mean(1); h = tq(.95, n - 1)", "m = X.mean(1); h = tq(.975, n - 1)"),
 ("R-M19 TOST: «или» вместо «и»", "kid/ladder_read.py", "return float(((m[:, 0] - h[:, 0] > 0) & (m[:, 1] + h[:, 1] < 0)).mean())", "return float(((m[:, 0] - h[:, 0] > 0) | (m[:, 1] + h[:, 1] < 0)).mean())"),
 ("R-M20 мощность R90alt: знаки средних наоборот", "kid/ladder_read.py", "[e * (1 - rr_.mean()), -e * (1 - rr_.mean())], n)", "[-e * (1 - rr_.mean()), e * (1 - rr_.mean())], n)"),
 ("R-M21 мощность R90alt: 1 + AUC", "kid/ladder_read.py", "[e * (1 - rr_.mean()), -e * (1 - rr_.mean())], n)", "[e * (1 + rr_.mean()), -e * (1 + rr_.mean())], n)"),
 ("R-M22 мощность замедленных: среднее без ρ", "kid/ladder_read.py", "[ro * b_.mean(), -ro * b_.mean()], n)", "[b_.mean(), -b_.mean()], n)"),
 ("R-M23 накладные: среднее вместо медианы", "kid/ladder_read.py", "jps = len(raw) / len(by_seed); o = float(np.median(ov))", "jps = len(raw) / len(by_seed); o = float(np.mean(ov))"),
 ("R-M24 накладные: без × заданий на сид", "kid/ladder_read.py", '{k: round(v + o * jps, 1) for k, v in rows.items()}', '{k: round(v + o, 1) for k, v in rows.items()}'),
 ("R-M25 код теста без LR90alt", "kid/ladder_read.py", "te_fix_alt=per_seed(te_fix=True, alt=True))", "te_fix_alt=per_seed(te_fix=True, alt=False))"),
 ("R-M26 потолок по своей ссылке — по AUC R90", "kid/ladder_read.py", 'if tl[str(a)][str(codes[j])]["auc_Rsize"] < CEIL] for a, codes in areas.items()}', 'if tl[str(a)][str(codes[j])]["auc_R90"] < CEIL] for a, codes in areas.items()}'),
 ("R-M27 потолок по своей ссылке — из задач «в мере»", "kid/ladder_read.py", 'kown = {a: [j for j in meas[a][0] if tl', 'kown = {a: [j for j in meas[a][1] if tl'),
 ("R-M28 потолок по своей ссылке: удержание от g_sp", "kid/ladder_read.py", 'else: cols.append(np.array(Dvec["a_freeze"][k]))', 'else: cols.append(np.array(Dvec["g_sp"][k]))'),
 ("R-M29 LR90alt в модели — со временем LR90nb ×2", "kid/ladder_read.py", 'first.append(("LR90alt", dur["LR90"]))', 'first.append(("LR90alt", 2 * dur["LR90"]))'),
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
