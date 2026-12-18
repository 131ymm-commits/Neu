"""SCHOOL р3: учитель (UCB, noah.py стр. 128–132) — что дала бы правка № 10 (без награды за ступень дольше 15 дней в школе)
состоянию учителя, которое уже несёт награду дня 1 (ступень 28, 796 дней). Только чтение meta.json; формула UCB — из кода noah.py."""
import json, numpy as np
def ucb(n, r):
    tot = sum(n); return [(r[j] / n[j] + .3 * np.sqrt(np.log(tot + 1) / n[j])) if n[j] else 9 for j in range(len(n))]
k6 = json.load(open("/home/user/Neu/gha_out/kid6_grow/state/meta.json"))["teacher"]
d2 = json.load(open("/home/user/Neu/gha_out/school_d02/state/meta.json"))["teacher"]
out = {"arms": k6["arms"], "kid6": {"n": k6["n"], "r": k6["r"], "cur": k6["cur"]}, "day2": {"n": d2["n"], "r": d2["r"], "cur": d2["cur"]}}
# 1) первое решение дня 1 (после открытия 28 → 29): как было (награда 1/796) и по правке (без награды)
n, r = list(k6["n"]), list(k6["r"]); i = k6["cur"]
n_p, r_p = list(n), list(r); n_p[i] += 1; r_p[i] += 1 / 796
u_paid, u_unpaid = ucb(n_p, r_p), ucb(n, r)
out["first_decision"] = {"arm_used": k6["arms"][i], "ucb_paid": u_paid, "cur_paid": int(np.argmax(u_paid)), "ucb_unpaid": u_unpaid, "cur_unpaid": int(np.argmax(u_unpaid))}
# 2) нынешнее состояние (конец дня 2 = вход дня 3 и дальше, пока не откроется урок): без той же награды
h = d2["hist"]; j = [x for x in h if x["stage"] == 28 and x["days"] == 796]; assert len(j) == 1 and j[0]["arm"] == .4
a = d2["arms"].index(j[0]["arm"]); n2, r2 = list(d2["n"]), list(d2["r"]); n2[a] -= 1; r2[a] -= 1 / 796
u_now, u_fix = ucb(d2["n"], d2["r"]), ucb(n2, r2)
out["now"] = {"ucb": u_now, "cur": int(np.argmax(u_now)), "pnew": d2["arms"][int(np.argmax(u_now))]}
out["now_without_day1_reward"] = {"n": n2, "r": r2, "ucb": u_fix, "cur": int(np.argmax(u_fix)), "pnew": d2["arms"][int(np.argmax(u_fix))]}
# 3) и без такой же награды kid6 (ступень 23, 4708 дней — переход к матрицам, до школы)
k = [x for x in h if x["days"] > 15]; out["long_stages_in_hist"] = k
n3, r3 = list(n2), list(r2)
for x in k:
    if x["days"] != 796: b = d2["arms"].index(x["arm"]); n3[b] -= 1; r3[b] -= 1 / x["days"]
u3 = ucb(n3, r3); out["now_without_both"] = {"n": n3, "r": r3, "ucb": u3, "cur": int(np.argmax(u3)), "pnew": d2["arms"][int(np.argmax(u3))]}
json.dump(out, open("teacher_replay.json", "w"), ensure_ascii=False, indent=1); print(json.dumps(out, ensure_ascii=False, indent=1))
