"""Мутанты kid/social01_test.py (ворота 5 для кода вердикта SOCIAL-01): каждая — одна механическая правка; самопроверка мутанта должна упасть.
python3 kid/social01_mutants.py — печатает «убит / ЖИВ» по каждому; код выхода 1, если жив хоть один."""
import os, shutil, subprocess, sys, tempfile
KID = os.path.dirname(os.path.abspath(__file__)); SRC = os.path.join(KID, "social01_test.py")
src = open(SRC).read()
M = [
 ("квантиль 0,975", "t = tq(1 - ALPHA, len(SEEDS) - 1); out =", "t = tq(.975, len(SEEDS) - 1); out ="),
 ("α 0,05/4", "ALPHA = 0.05 / 5;", "ALPHA = 0.05 / 4;"),
 ("ddof 0", "h = t * float(d.std(ddof=1))", "h = t * float(d.std(ddof=0))"),
 ("граница = точка", "lo, hi = m - h, m + h", "lo, hi = m, m"),
 ("H3 по нижней границе", "int(lo > thr) if sign > 0 else int(hi < thr),", "int(lo > thr) if sign > 0 else int(lo < thr),"),
 ("все сиды файла", "for s in SEEDS], float)", "for s in sorted(runs[arm])], float)"),
 ("уровень без H1b", 'LEVEL = ("H1", "H1b", "H2", "H3")', 'LEVEL = ("H1", "H2", "H3")'),
 ("уровень с H4", 'LEVEL = ("H1", "H1b", "H2", "H3")', 'LEVEL = ("H1", "H1b", "H2", "H3", "H4")'),
 ("без проверки шага", 'if bad: out.append(f"{arm}: шаг не {STEPS} у сидов {bad}")', "pass"),
 ("без проверки steps", 'r[s].get("steps") != STEPS or ', ""),
 ("опровержение наоборот", '"опровергнута": int(hi < thr) if sign > 0 else int(lo > thr)', '"опровергнута": int(lo < thr) if sign > 0 else int(hi > thr)'),
 ("порог H1 0,05", '("cut10", "in"), +1, 0.10),\n       ("H1b"', '("cut10", "in"), +1, 0.05),\n       ("H1b"'),
 ("знак H3 +1", '("cut10", "in"), -1, 0.02)', '("cut10", "in"), +1, 0.02)'),
 ("счёт задач по верхней", "sum(v[1] > 0 for v", "sum(v[2] > 0 for v"),
 ("H1b на длинах 1–7", '("talk10", "ood"), ("cut10", "ood")', '("talk10", "in"), ("cut10", "in")'),
 ("без проверки списка задач", 'if len({tuple(r[s].get("tasks") or ()) for s in SEEDS}) != 1: out.append(f"{arm}: разные списки задач у сидов")', "pass"),
 ("средняя по сидам вместо задач", "d = D.mean(1); m = float(d.mean())", "d = D.mean(0); m = float(d.mean())"),
 ("порог H3 0,05", '("cut10", "in"), -1, 0.02)', '("cut10", "in"), -1, 0.05)'),
 ("уровень: любой из", "int(all(h[k][\"исход\"] for k in LEVEL))", "int(any(h[k][\"исход\"] for k in LEVEL))"),
 ("пропуск сида не ловится", "miss = [s for s in SEEDS if s not in r]", "miss = []"),
]
alive = []
for name, a, b in M:
    assert src.count(a) == 1, (name, src.count(a))
    with tempfile.TemporaryDirectory() as d:
        for f in ("tstat.py", "social_read.py"): shutil.copy(os.path.join(KID, f), d)
        open(os.path.join(d, "social01_test.py"), "w").write(src.replace(a, b))
        r = subprocess.run([sys.executable, os.path.join(d, "social01_test.py"), "--selftest"], capture_output=True, text=True, timeout=120)
        killed = r.returncode != 0
        why = [l for l in (r.stdout + r.stderr).splitlines() if l.startswith("ПРОВАЛ") or "Error" in l][:2]
        print(("убит   " if killed else "ЖИВ    ") + name + ("  — " + " | ".join(why)[:150] if why else ""))
        if not killed: alive.append(name)
print("живых мутантов:", len(alive), "из", len(M), alive); sys.exit(1 if alive else 0)
