"""Проверяющий, LADDER-01 р3, ворота 5 (по желанию): мутанты json против генератора записки pilot_results_md.py.
Каждый мутант меняет одно число pilot_sum.json так, что вердикт записки должен измениться. Генератор запускается как есть
(python3 -I, свой корень во временной папке). «Жив» — нужная фраза записки не изменилась (текст стал ложным).
Запуск: python3 gen_mutants_r3.py <корень репозитория> <временная папка>"""
import json, os, shutil, subprocess, sys, copy, glob
ROOT, TMP = sys.argv[1], sys.argv[2]
GEN = os.path.join(ROOT, "experiments/2026-12-15_LADDER-01/pilot_results_md.py")
S0 = json.load(open(os.path.join(ROOT, "gha_out/ladder_pilot_sum/pilot_sum.json"), encoding="utf-8"))
def run(S):
    r = os.path.join(TMP, "root"); shutil.rmtree(r, ignore_errors=True); os.makedirs(os.path.join(r, "gha_out/ladder_pilot_sum"))
    for p in glob.glob(os.path.join(ROOT, "gha_out/ladder_p9[0-9][0-9]_*/test_ladder.txt")):
        d = os.path.join(r, "gha_out", os.path.basename(os.path.dirname(p))); os.makedirs(d, exist_ok=True); shutil.copy(p, d)
    json.dump(S, open(os.path.join(r, "gha_out/ladder_pilot_sum/pilot_sum.json"), "w"), ensure_ascii=False)
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONPYCACHEPREFIX=os.path.join(TMP, "pyc"))
    return subprocess.run([sys.executable, "-I", GEN, r], capture_output=True, text=True, env=env).stdout
base = run(S0)
def mut(fn):
    S = copy.deepcopy(S0); fn(S); return S
M = [  # (имя, правка, фраза, которая на верной записке должна исчезнуть или измениться)
    ("G1 нижняя граница G > 0", lambda S: S["gap_L3"].update(G=[0.03, 0.005, 0.055], lower_raw=0.005, no_gap=False), "Нижняя граница ≤ 0, поэтому **по правилу плана «разрыва нет»**"),
    ("G2 L1 и L2 > 0 (снимок медленнее)", lambda S: S["gap_dose"].update(L1=[0.03, 0.01, 0.05], L2=[0.02, 0.005, 0.035]), "У L1 и L2 снимок учится быстрее свежей сети"),
    ("G3 log κ < 0", lambda S: S.update(gap_L3_logkappa=[-0.1, -0.2, -0.01]), "то есть κ ≈ 1,3: снимок медленнее"),
    ("G4 детство 0,90 < 0,946", lambda S: S.update(child_L3_in=0.90), "не ниже 0,946 (сухой прогон, масштаб 1/10) — выполнено"),
    ("G5 хвост области 1 выше 0", lambda S: S["R90_tail_gain"].update({"1": [0.01, 0.005, 0.015]}), "в области 1 нижняя граница — 0,0000 на округлении json"),
    ("G6 хвост области 3 больше области 2", lambda S: S["R90_tail_gain"].update({"3": [0.03, 0.02, 0.04]}), "Больше всего прирост в области 2"),
    ("G7 мощность a_freeze 0,85", lambda S: S["power"]["a_freeze"].update(power=0.85), "У a_freeze мощность 0,649 даже при n = 60"),
    ("G8 задание 200 мин", lambda S: S["time_min"]["cause"].__setitem__(0, 200.0), "Допуск — 170 мин, отсечение по времени заданий не нужно"),
    ("G9 на сид 300 мин", lambda S: [p.update(lifeA=150.0) for p in S["time_min"]["life_parts"]], "входит не больше 34 сидов"),
    ("G10 знаменатель G = 0,05", lambda S: S["gap_L3"].update(G=[0.05, 0.03, 0.07]), "У G он около 0,011"),
    ("G11 все отпечатки совпали", lambda S: S["child_fp_match"].update({"901": True}), "Задания шли на разных процессорах"),
    ("G12 a_freeze n = 30", lambda S: S["power"]["a_freeze"].update(n=30, power=0.81), "По плану при n > 60 берётся 60, мощность пишется числом"),
]
alive = 0
for name, fn, phrase in M:
    out = run(mut(fn)); keep = phrase in out; alive += keep
    print(f"{'ЖИВ  ' if keep else 'убит '} {name}: фраза {'осталась' if keep else 'исчезла'}")
print(f"мутантов {len(M)}, живых {alive}; исходная записка совпала с генератором: {base == open(os.path.join(ROOT, 'experiments/2026-12-15_LADDER-01/PILOT_RESULTS.md'), encoding='utf-8').read()}")
