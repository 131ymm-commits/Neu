# Мои мутанты kid/reg32_read.py (сводка пилота REG32-01, 16.12.2026). Запуск из корня репозитория:
#   python3 experiments/2026-12-16_REG32-01/mutants_z1/run_mut_read.py
# Мутант — копия сводки с одной правкой во временной папке (рядом — kid/tstat.py); убит, если самопроверка падает.
import os, subprocess, sys, shutil, tempfile
SRC = "kid/reg32_read.py"; s0 = open(SRC).read(); TMP = tempfile.mkdtemp(prefix="reg32_read_mut_")
M = [
 ("R01 порог решения строго больше", "def solved(r): return r[\"final\"][\"acc7\"] >= SOLVED", "def solved(r): return r[\"final\"][\"acc7\"] > SOLVED"),
 ("R02 М2 по длинам 3–7", "for L in (4, 5, 6, 7)]))", "for L in (3, 4, 5, 6, 7)]))"),
 ("R03 М2 без вычета угадывания", "r[\"final\"][f\"acc{L}\"] - r[\"guess\"][f\"guess{L}\"] for L in (4, 5, 6, 7)", "r[\"final\"][f\"acc{L}\"] for L in (4, 5, 6, 7)"),
 ("R04 пары в обратном порядке", "\"M2\": paired_t([m2(a_) - m2(b_) for a_, b_ in zip(bx, by)])", "\"M2\": paired_t([m2(b_) - m2(a_) for a_, b_ in zip(bx, by)])"),
 ("R05 без проверки парного плана", "assert all(a_[\"data_hash\"] == b_[\"data_hash\"] and a_[\"init_hash\"] == b_[\"init_hash\"] for a_, b_ in zip(bx, by)), f\"нарушен парный план {x}−{y}\"", "pass"),
 ("R06 пары — по сидам первой ветви", "common = sorted({s for (a, s) in R if a == x} & {s for (a, s) in R if a == y})", "common = sorted({s for (a, s) in R if a == x})"),
 ("R07 плато от первой точки", "return c[-1][\"acc7\"] - (ref[-1][\"acc7\"] if ref else c[0][\"acc7\"])", "return c[-1][\"acc7\"] - c[0][\"acc7\"]"),
 ("R08 без проверки числа шагов", "assert len(steps) == 1, f\"разное число шагов: {steps}\"", "pass"),
 ("R09 М1 парно: только первый — без условия на второй", "\"M1_only_first\": int(sum(solved(a_) and not solved(b_) for a_, b_ in zip(bx, by)))", "\"M1_only_first\": int(sum(solved(a_) for a_, b_ in zip(bx, by)))"),
 ("R10 М1 — среднее точности, а не доля решённых", "\"M1_solved\": int(sum(solved(r) for r in rs))", "\"M1_solved\": int(round(sum(r[\"final\"][\"acc7\"] for r in rs)))"),
]
alive = []
for nm, a, b in M:
    assert s0.count(a) == 1, (nm, s0.count(a))
    d = os.path.join(TMP, nm.split()[0]); os.makedirs(d, exist_ok=True); shutil.copy("kid/tstat.py", d)
    open(f"{d}/reg32_read.py", "w").write(s0.replace(a, b))
    r = subprocess.run([sys.executable, f"{d}/reg32_read.py", "--selftest"], capture_output=True, text=True, timeout=300)
    killed = r.returncode != 0
    print(("убит " if killed else "ЖИВ  ") + nm)
    if not killed: alive.append(nm)
print(f"живых {len(alive)} из {len(M)}")
