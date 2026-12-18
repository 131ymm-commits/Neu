# Мои мутанты новой части kid/reg32_read.py (ветви шагов и повтор base между машинами; 16.12.2026). Запуск из корня:
#   python3 experiments/2026-12-16_REG32-01/mutants_z1/run_mut_read_think.py
# Как run_mut_read.py: копия сводки с одной правкой во временной папке (рядом — kid/tstat.py); убит, если самопроверка падает.
import os, subprocess, sys, shutil, tempfile
SRC = "kid/reg32_read.py"; s0 = open(SRC).read(); TMP = tempfile.mkdtemp(prefix="reg32_read_mutt_")
M = [
 ("RT01 бит в бит — счёт несовпавших", '"same_final": int(sum(a_["final"] == b_["final"] for a_, b_ in zip(bx, by)))', '"same_final": int(sum(a_["final"] != b_["final"] for a_, b_ in zip(bx, by)))'),
 ("RT02 нет пары think − base2", '("think", "base2"), ("think", "thinkpre")', '("think", "thinkpre")'),
 ("RT03 λ — у всех ветвей, кроме base", 'lam = sorted({r["lam"] for r in R.values() if r["lam"]})', 'lam = sorted({r["lam"] for r in R.values() if r["arm"] != "base"})'),
 ("RT04 thinkpre не читается", 'ARMS = ("base", "reg", "regshuf", "regb", "base2", "think", "thinkpre")', 'ARMS = ("base", "reg", "regshuf", "regb", "base2", "think")'),
 ("RT05 бит в бит — только по длине 7", '"same_final": int(sum(a_["final"] == b_["final"] for a_, b_ in zip(bx, by)))', '"same_final": int(sum(a_["final"]["acc7"] == b_["final"]["acc7"] for a_, b_ in zip(bx, by)))'),
 ("RT06 think сравнивается с base, а не с base2", '("think", "base2"), ("think", "thinkpre"), ("thinkpre", "base2")', '("think", "base"), ("think", "thinkpre"), ("thinkpre", "base2")'),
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
