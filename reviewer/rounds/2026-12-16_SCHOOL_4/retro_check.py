"""SCHOOL р4: снятие награды задним числом (noah.retro_no_reward) — второй способ и пути, которых нет в H1/H2.
1) Своя реализация UCB (math, без numpy и без кода noah.py) на meta.json конца дня 3: без перехода 28 → 29 (796 дней) — какой рычаг.
2) noah.retro_no_reward из коммита предмета на той же meta при NOAH_SUBJ=1 и NOAH_SUBJ=2 (день 5 после смены предмета идёт с SUBJ=2).
3) Порядок: рычаг в момент первого шага дня — до или после снятия (место вызова в run()).
Запуск: python3 retro_check.py <src дерева предмета> > retro_check.json"""
import copy, json, math, os, subprocess, sys
SRC = sys.argv[1]
m3 = json.load(open(os.path.join(SRC, "gha_out/school_d03/state/meta.json")))
T = copy.deepcopy(m3["teacher"])
# 1) своя реализация: снять 1/796 у рычага 0,4, n − 1; UCB = r/n + 0,3·sqrt(ln(tot+1)/n), неопробованный — 9 (kid2.py, стр. 255 — формула перехода)
j = T["arms"].index(0.4); n = list(T["n"]); r = list(T["r"]); n[j] -= 1; r[j] -= 1 / 796
tot = sum(n); ucb = [(r[k] / n[k] + .3 * math.sqrt(math.log(tot + 1) / n[k])) if n[k] else 9 for k in range(3)]
mine = {"n": n, "ucb": ucb, "arm": T["arms"][max(range(3), key=lambda k: ucb[k])]}
out = {"day3_end": {"n": T["n"], "r": T["r"], "cur": T["cur"], "arm": T["arms"][T["cur"]]}, "mine": mine}
# 2) функция предмета при SUBJ=1 и SUBJ=2
code = r"""
import json, sys, copy
sys.path.insert(0, sys.argv[1] + '/kid'); import noah
m = json.load(open(sys.argv[1] + '/gha_out/school_d03/state/meta.json')); fx = noah.retro_no_reward(m); T = m['teacher']
print(json.dumps({"SUBJ": noah.SUBJ, "F": noah.K.F, "nfix": len(fx), "n": T["n"], "cur": T["cur"], "arm": T["arms"][T["cur"]], "ucb": T.get("retro", [{}])[0].get("ucb")}))
"""
env = {k: v for k, v in os.environ.items() if not k.startswith(("NOAH_", "KID_"))}
env.update(KID_CELL="gru", KID_LEN="7", KID_ORDER="msb", KID_DREAMFRESH="1", KID_EMA="0.999", KID_TASKS="matmul", KID_GROW="24", PYTHONDONTWRITEBYTECODE="1")
for s in ("1", "2"):
    p = subprocess.run([sys.executable, "-c", code, SRC], env=dict(env, NOAH_SUBJ=s), capture_output=True, text=True)
    out[f"subj{s}"] = json.loads(p.stdout.strip().splitlines()[-1]) if p.returncode == 0 else p.stderr[-300:]
out["mine_equals_code"] = all(isinstance(out[f"subj{s}"], dict) and out[f"subj{s}"]["n"] == mine["n"] and out[f"subj{s}"]["arm"] == mine["arm"]
                              and all(abs(a - b) < 1e-12 for a, b in zip(out[f"subj{s}"]["ucb"], mine["ucb"])) for s in ("1", "2"))
# 3) место вызова: строка вызова в run() — до цикла дней (рычаг первого шага — уже новый)
src = open(os.path.join(SRC, "kid/noah.py"), encoding="utf-8").read().split("\n")
i_call = [i for i, x in enumerate(src) if x.strip().startswith("if SUBJ: retro_no_reward(meta)")]
i_loop = [i for i, x in enumerate(src) if x.strip().startswith("for _ in range(days):")]
i_pnew = [i for i, x in enumerate(src) if 'pnew = meta["teacher"]["arms"][meta["teacher"]["cur"]]' in x]
out["call_lines"] = {"retro_call": [i + 1 for i in i_call], "day_loop": [i + 1 for i in i_loop], "pnew": [i + 1 for i in i_pnew]}
print(json.dumps(out, ensure_ascii=False, indent=1))
