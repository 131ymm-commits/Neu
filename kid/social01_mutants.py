"""Мутанты kid/social01_test.py (ворота 5 для кода вердикта SOCIAL-01): каждая — одна механическая правка кода вердикта (до самопроверки);
самопроверка мутанта должна упасть. Наборы: ведущего (20), арбитра (20 + 5; разбор — docs/2026-12-14_kid_social.md, раздел «SOCIAL-01»), новые (3) — всего 48.
Эквивалентный мутант арбитра «исход по lo >= thr вместо lo > thr» не включён: на непрерывных данных равенство границы и порога не встречается.
python3 kid/social01_mutants.py — печатает «убит / ЖИВ» по каждому; код выхода 1, если жив хоть один или правка неприменима."""
import os, shutil, subprocess, sys, tempfile
KID = os.path.dirname(os.path.abspath(__file__)); SRC = os.path.join(KID, "social01_test.py")
src = open(SRC).read(); cut = src.index("T975_TABLE = "); head, tail = src[:cut], src[cut:]  # мутируется только код вердикта, не самопроверка
M = [
 ('квантиль 0,975', 't = tq(1 - ALPHA, len(SEEDS) - 1); out =', 't = tq(.975, len(SEEDS) - 1); out ='),
 ('α 0,05/4', 'ALPHA = 0.05 / 5;', 'ALPHA = 0.05 / 4;'),
 ('ddof 0', 'h = t * float(d.std(ddof=1))', 'h = t * float(d.std(ddof=0))'),
 ('граница = точка', 'lo, hi = m - h, m + h', 'lo, hi = m, m'),
 ('H3 по нижней границе', 'int(lo > thr) if sign > 0 else int(hi < thr),', 'int(lo > thr) if sign > 0 else int(lo < thr),'),
 ('все сиды файла', 'for s in SEEDS], float)', 'for s in sorted(runs[arm])], float)'),
 ('уровень без H1b', 'LEVEL = ("H1", "H1b", "H2", "H3")', 'LEVEL = ("H1", "H2", "H3")'),
 ('уровень с H4', 'LEVEL = ("H1", "H1b", "H2", "H3")', 'LEVEL = ("H1", "H1b", "H2", "H3", "H4")'),
 ('без проверки шага', 'if bad: out.append(f"{arm}: шаг не {STEPS} у сидов {bad}")', 'pass'),
 ('без проверки steps', 'r[s].get("steps") != STEPS or ', ''),
 ('опровержение наоборот', '"опровергнута": int(hi < thr) if sign > 0 else int(lo > thr)', '"опровергнута": int(lo < thr) if sign > 0 else int(hi > thr)'),
 ('порог H1 0,05', '("cut10", "in"), +1, 0.10),\n       ("H1b"', '("cut10", "in"), +1, 0.05),\n       ("H1b"'),
 ('знак H3 +1', '("cut10", "in"), -1, 0.02)', '("cut10", "in"), +1, 0.02)'),
 ('счёт задач по верхней', 'sum(v[1] > 0 for v', 'sum(v[2] > 0 for v'),
 ('H1b на длинах 1–7', '("talk10", "ood"), ("cut10", "ood")', '("talk10", "in"), ("cut10", "in")'),
 ('без проверки списка задач', 'if len({tuple(r[s].get("tasks") or ()) for s in SEEDS}) != 1: out.append(f"{arm}: разные списки задач у сидов")', 'pass'),
 ('средняя по сидам вместо задач', 'd = D.mean(1); m = float(d.mean())', 'd = D.mean(0); m = float(d.mean())'),
 ('порог H3 0,05', '("cut10", "in"), -1, 0.02)', '("cut10", "in"), -1, 0.05)'),
 ('уровень: любой из', 'int(all(h[k]["исход"] for k in LEVEL))', 'int(any(h[k]["исход"] for k in LEVEL))'),
 ('пропуск сида не ловится', 'miss = [s for s in SEEDS if s not in r]', 'miss = []'),
 ('per_task читает curve[1] (шаг 20 000 на настоящих данных)', 'runs[arm][s]["curve"][-1][key] for s in SEEDS', 'runs[arm][s]["curve"][1][key] for s in SEEDS'),
 ('problems: шаг по curve[1]', 'r[s]["curve"][-1].get("step") != STEPS', 'r[s]["curve"][1].get("step") != STEPS'),
 ('ci95: квантиль 0,95 вместо 0,975', 'h = tq(.975, len(d) - 1)', 'h = tq(.95, len(d) - 1)'),
 ('ci95: квантиль 0,99', 'h = tq(.975, len(d) - 1)', 'h = tq(.99, len(d) - 1)'),
 ('ci95: ddof 0', 'h = tq(.975, len(d) - 1) * float(d.std(ddof=1))', 'h = tq(.975, len(d) - 1) * float(d.std(ddof=0))'),
 ('ci95: нижняя = точка', 'return [m, m - h, m + h]', 'return [m, m, m + h]'),
 ('порог H1 0,15', '("cut10", "in"), +1, 0.10),\n       ("H1b"', '("cut10", "in"), +1, 0.15),\n       ("H1b"'),
 ('порог H1b 0,06', '("cut10", "ood"), +1, 0.10)', '("cut10", "ood"), +1, 0.06)'),
 ('порог H1b 0,20', '("cut10", "ood"), +1, 0.10)', '("cut10", "ood"), +1, 0.20)'),
 ('порог H2 0,0', '("talk10", "in_shuf"), +1, 0.10)', '("talk10", "in_shuf"), +1, 0.0)'),
 ('порог H2 0,25', '("talk10", "in_shuf"), +1, 0.10)', '("talk10", "in_shuf"), +1, 0.25)'),
 ('порог H3 0,03', '("cut10", "in"), -1, 0.02)', '("cut10", "in"), -1, 0.03)'),
 ('порог H3 0,01', '("cut10", "in"), -1, 0.02)', '("cut10", "in"), -1, 0.01)'),
 ('порог H4 0,11', '("talk10", "in"), +1, 0.10)]', '("talk10", "in"), +1, 0.11)]'),
 ('STEPS 30 000', 'STEPS = 300000', 'STEPS = 30000'),
 ('SEEDS 101–112', 'SEEDS = list(range(100, 112))', 'SEEDS = list(range(101, 113))'),
 ('без сверки задач между ветвями', 'if not why and runs[x[0]][SEEDS[0]].get("tasks") != runs[y[0]][SEEDS[0]].get("tasks"): why', 'if False and runs[x[0]][SEEDS[0]].get("tasks") != runs[y[0]][SEEDS[0]].get("tasks"): why'),
 ('H2: основа in_shuf → ood', '("talk10", "in"), ("talk10", "in_shuf"), +1', '("talk10", "in"), ("talk10", "ood"), +1'),
 ('H4: solo ood', '("solo", "in"), ("talk10", "in"), +1', '("solo", "ood"), ("talk10", "in"), +1'),
 ('счёт задач только H1b по H1', 'for hid in ("H1", "H1b"):\n        out[f"{hid}: задач', 'for hid in ("H1", "H1"):\n        out[f"{hid}: задач'),
 ('df 12 в вердикте', 't = tq(1 - ALPHA, len(SEEDS) - 1)', 't = tq(1 - ALPHA, len(SEEDS))'),
 ('ci95 df n', 'tq(.975, len(d) - 1)', 'tq(.975, len(d))'),
 ('ci95 sqrt(n-1)', '/ math.sqrt(len(d))\n    return [m, m - h, m + h]', '/ math.sqrt(len(d) - 1)\n    return [m, m - h, m + h]'),
 ('H3 опровергнута по верхней', 'else int(lo > thr), "95 % парный t"', 'else int(hi > thr), "95 % парный t"'),
 ('уровень None только если все None', 'None if any(h[k]["исход"] is None for k in LEVEL)', 'None if all(h[k]["исход"] is None for k in LEVEL)'),
 ('H2 по малышам: чужая речь не того малыша', 'per_task(runs, "talk10", f"in_shuf_{w}")', 'per_task(runs, "talk10", f"in_shuf_{\'B\' if w == \'A\' else \'A\'}")'),
 ('уровень опровергнут, только если опровергнуты все', 'out["уровень опровергнут"] = 1 if 1 in ref else', 'out["уровень опровергнут"] = 1 if all(r == 1 for r in ref) else'),
 ('уровень опровергнут: пропуски дают 0, а не None', '(None if None in ref else 0)', '0'),
]
alive = []
for name, a, b in M:
    if head.count(a) != 1: print(f"НЕПРИМЕНИМ  {name} (вхождений {head.count(a)})"); alive.append(name); continue
    with tempfile.TemporaryDirectory() as d:
        for f in ("tstat.py", "social_read.py"): shutil.copy(os.path.join(KID, f), d)
        open(os.path.join(d, "social01_test.py"), "w").write(head.replace(a, b) + tail)
        r = subprocess.run([sys.executable, os.path.join(d, "social01_test.py"), "--selftest"], capture_output=True, text=True, timeout=300,
                           env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
        killed = r.returncode != 0
        why = [l for l in (r.stdout + r.stderr).splitlines() if l.startswith("ПРОВАЛ") or "Error" in l][:1]
        print(("убит   " if killed else "ЖИВ    ") + name + ("  — " + why[0][:140] if why else ""))
        if not killed: alive.append(name)
print("живых или неприменимых мутантов:", len(alive), "из", len(M), alive); sys.exit(1 if alive else 0)
