"""MODLAB-6: проверка правил выбора снимка, тестов и меры на синтетике с известным ответом (положительные контроли до прогона).
python3 kid/test_modlab6.py — падает, если хоть одна проверка не прошла. Дополнено после независимой проверки (ERRORS № 401)."""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import modlab as M

M.set_regime(13)


def snap(step, inn, pa, pn, meas, p2=None):
    inn = inn if isinstance(inn, list) else [inn] * 13
    x = {"step": step, "in": inn, "probe_acc": pa, "probe_nll": [pn] * 3, "meas": meas}
    if p2 is not None: x["probe2_acc"] = p2
    return x


def run(snaps):
    return {"steps": snaps[-1]["step"], "snaps": snaps, "final": {f"acc{L}": v for L, v in zip(M.MEAS, snaps[-1]["meas"])}}


# 1. Правила. Снимок 0 не кандидат (длины обучения 0,5); 1–4 кандидаты
S = [snap(1000, .5, [1, 1, 1], .001, [1.] * 12),        # лучший по всем меркам, но не кандидат: правила и оракул не должны его брать
     snap(2000, 1., [1, 1, 1], .1, [1.] * 12),           # решён; первый из равных по зонду
     snap(3000, 1., [1, 1, 1], .01, [.95] * 12),         # решён; наименьший NLL зонда среди кандидатов
     snap(4000, 1., [1, 1, .5], .5, [.5] * 12),          # не решён; зонд это видит
     snap(5000, 1., [1, 1, 1], .2, [1.] * 6 + [0.] * 6)]  # итог: зонд 1,0, мера проваливается — «выучен и потерян»
o = M.select(run(S))
assert o["final"]["step"] == 5000 and o["final"]["solved"] == 0. and o["final"]["is_final"]
assert o["probe_acc"]["step"] == 5000 and o["probe_acc"]["is_final"]   # равные → поздний: совпал с итогом (вырождение, № 401)
assert o["probe_first"]["step"] == 2000 and o["probe_first"]["solved"] == 1.
assert o["probe_tie"]["n_set"] == 3 and abs(o["probe_tie"]["solved"] - 2 / 3) < 1e-12   # снимки 2000, 3000, 5000
assert o["probe_nll"]["step"] == 3000 and o["probe_nll"]["solved"] == 1.
assert o["first_cand"]["step"] == 2000 and o["last_cand"]["step"] == 5000
assert o["rand"]["n_cand"] == 4 and o["rand"]["solved"] == .5 and abs(o["rand"]["mean"] - (1 + .95 + .5 + .5) / 4) < 1e-12
assert o["oracle"]["solved"] == 1. and o["oracle"]["mean"] == 1.
assert abs(o["final"]["gap"] - (1 - .5)) < 1e-12 and abs(o["probe_nll"]["gap"] - (1 - .95)) < 1e-12
assert o["_cand_sol"] == [1., 1., 0., 0.] and o["_tie_n"] == 3

# 2. Кандидат — минимум по длинам 1–13, а не среднее; оракул — только по кандидатам
S2 = [snap(1000, [1.] * 12 + [.98], [1, 1, 1], .001, [1.] * 12),  # среднее 0,998, минимум 0,98 — не кандидат
      snap(2000, 1., [1, 1, 1], .1, [.5] * 12)]
o2 = M.select(run(S2))
assert o2["rand"]["n_cand"] == 1 and o2["probe_nll"]["step"] == 2000 and o2["oracle"]["mean"] == .5 and o2["oracle"]["solved"] == 0.

# 3. Равенства зонда ниже 1,0 — по целым: 199 + 200 + 198 и 200 + 198 + 199 верных — одно число 597
S3 = [snap(1000, 1., [.995, 1., .99], .1, [1.] * 12), snap(2000, 1., [1., .99, .995], .2, [0.] * 12), snap(3000, 1., [.9, .9, .9], .3, [1.] * 12)]
o3 = M.select(run(S3))
assert o3["probe_tie"]["n_set"] == 2 and o3["probe_first"]["step"] == 1000 and o3["probe_acc"]["step"] == 2000, o3

# 4. Без кандидатов все правила = итог
S4 = [snap(1000, .5, [1, 1, 1], .1, [1.] * 12), snap(2000, .9, [1, 1, 1], .2, [0.] * 12)]
o4 = M.select(run(S4))
assert all(o4[k]["step"] == 2000 for k in ("final", "probe_nll", "probe_acc", "probe_first", "first_cand", "last_cand"))
assert o4["rand"]["n_cand"] == 0 and o4["rand"]["solved"] == 0. and o4["oracle"]["mean"] == 0.

# 5. Порог «решено» — каждая длина 17–28 ≥ 0,9; граница кандидата 0,99 — включительно
S5 = [snap(1000, .99, [1, 1, 1], .1, [1.] * 11 + [.89]), snap(2000, 1., [1, 1, 1], .1, [.9] * 12)]
o5 = M.select(run(S5))
assert o5["rand"]["n_cand"] == 2 and o5["probe_nll"]["step"] == 2000 and o5["final"]["solved"] == 1. and o5["rand"]["solved"] == .5

# 6. Итог должен совпадать с последним снимком
bad = run(S); bad["final"]["acc17"] = .123
try:
    M.select(bad); raise SystemExit("не поймано расхождение итога и последнего снимка")
except AssertionError:
    pass

# 7. Проклятие победителя зонда: при втором зонде — обещание минус свежий зонд
S7 = [snap(1000, 1., [1, 1, 1], .1, [1.] * 12, p2=[.9, .9, .9]), snap(2000, 1., [.5, .5, .5], .2, [1.] * 12, p2=[.5, .5, .5])]
o7 = M.select(run(S7))
assert abs(o7["probe_tie"]["curse"] - .1) < 1e-12 and abs(o7["probe_tie"]["promise2"] - .9) < 1e-12

# 8. Тесты. Точный тест знаков: 10 из 10 в одну сторону — p = 2/1024; 0 расхождений — p = 1
assert abs(M.p_sign_exact([1] * 10)["p_two_sided_exact"] - 2 / 1024) < 1e-15 and M.p_sign_exact([0] * 5)["p_two_sided_exact"] == 1.
assert abs(M.p_sign_exact([1, 1, -1, 0])["p_two_sided_exact"] - 1.0) < 1e-12   # 2 из 3: p = 2·(1 + 3)/8 = 1
# «как случайный кандидат»: правило всегда берёт решённый снимок при доле решённых кандидатов 0,5 у 10 сидов — p ≈ 2/1024 (Монте-Карло)
A = {s: {"r1": {"solved": 1., "n_set": 1}, "rand": {"solved": .5}, "_cand_sol": [1., 0.]} for s in range(10)}
t = M.p_rule_vs_rand(A, list(range(10)), "r1", draws=200000)
assert t["stat"] == .5 and t["p_two_sided_mc"] < .005 and abs(t["p_upper_mc"] - 2 ** -10) < 5e-4 and t["p_two_sided_doubled"] < .005, t
# скошенный нуль (№ 403): у 10 сидов q = 0,99, у одного 0,6; правило всегда решено — наибольший возможный эффект.
# Верхний хвост = P(все случайные выборы решены) = 0,99¹⁰·0,6; прежний |нуль| ≥ |набл.| даёт 1,0 — поэтому решение по хвостам
A = {s: {"r1": {"solved": 1., "n_set": 1}, "rand": {"solved": .99}, "_cand_sol": [1.] * 99 + [0.]} for s in range(10)}
A[10] = {"r1": {"solved": 1., "n_set": 1}, "rand": {"solved": .6}, "_cand_sol": [1.] * 6 + [0.] * 4}
t = M.p_rule_vs_rand(A, list(range(11)), "r1", draws=200000)
assert abs(t["p_upper_mc"] - .99 ** 10 * .6) < .005 and t["p_two_sided_mc"] > .99 and t["p_lower_mc"] == 1., t
A = {s: {"r1": {"solved": 1., "n_set": 1}, "rand": {"solved": .6}, "_cand_sol": [1.] * 6 + [0.] * 4} for s in range(12)}
t = M.p_rule_vs_rand(A, list(range(12)), "r1", draws=200000)   # 0,6¹² = 0,0022: удвоенный хвост 0,0044
assert abs(t["p_two_sided_doubled"] - 2 * .6 ** 12) < .001, t
# при нуле (правило = случайный кандидат) ложный уровень около 0,05 (оценка Монте-Карло по 400 наборам)
rng = np.random.default_rng(3); fa = fd = 0
for rep in range(400):
    A = {}
    for s in range(20):
        c = list((rng.random(rng.integers(5, 40)) < rng.random()).astype(float)); i = rng.integers(0, len(c))
        A[s] = {"r": {"solved": c[i], "n_set": 1}, "rand": {"solved": float(np.mean(c))}, "_cand_sol": c}
    t = M.p_rule_vs_rand(A, list(range(20)), "r", draws=4000, seed=rep); fa += t["p_two_sided_mc"] < .05; fd += t["p_two_sided_doubled"] < .05
assert fa / 400 < .09 and fd / 400 < .09, (fa / 400, fd / 400)   # 0,05 ± шум 400 наборов

# 9. Правда: заглушки-сети через ту же меру (наборы tests_count, функция acc) — положительные контроли
T = M.tests_count(8)
class Stub:
    def __init__(s, f): s.f = f
    def fwd(s, X):
        L = X.shape[0]; P = np.full((X.shape[1], 8), 1e-6); P[:, s.f(L) % 8] = 1; return None, P
exact, stuck, fail17 = Stub(lambda L: L), Stub(lambda L: min(L, 20)), Stub(lambda L: L if L < 17 else L + 1)
meas = lambda net: [M.acc(net, *T[L]) for L in M.MEAS]
probe = lambda net: [M.acc(net, *T[L]) for L in M.PROBE]
assert min(meas(exact)) == 1. and min(meas(stuck)) < .9 and min(meas(fail17)) < .9
assert meas(stuck)[-1] == 1.   # 28 ≡ 20 (mod 8): застревание на 20 угадывает длину 28 — мера всё равно ловит провал на 21–27
assert probe(exact) == probe(stuck) == probe(fail17) == [1., 1., 1.]   # зонд 14–16 слеп к провалам за 16 — ради этого опыт

# 10. Мощность (modlab6_power.py): ноль даёт ложный уровень, известная альтернатива — ожидаемую мощность
import modlab6_power as PW
from math import comb
assert not PW.has_room({"_cand_sol": [1.]}) and not PW.has_room({"_cand_sol": [1., 1.]}) and not PW.has_room({"_cand_sol": [0., 0., 0.]})
assert PW.has_room({"_cand_sol": [1., 0.]})
A0 = {s: {"_cand_sol": [1., 1., 0., 0.]} for s in range(10)}          # у каждого сида q = 0,5
assert PW.power_rule(A0, 30, 0., reps=300) < .06                     # ноль: «p < 0,05 и знак +» — около 0,025
assert PW.power_rule(A0, 40, .3, reps=300) > .9                      # δ 0,3 при n 40: z ≈ 3,8
A0n = {s: {"_cand_sol": [1.] if s % 2 else [0.]} for s in range(10)}  # без простора правило = случайный кандидат: мощности нет
assert PW.power_rule(A0n, 40, .3, reps=100) == 0.
assert PW.power_sign(40, .1, .1) < .035                              # ноль: точный тест знаков, одна сторона ≤ 0,025
exact20 = 1 - sum(comb(20, i) * .2 ** i * .8 ** (20 - i) for i in range(6))   # (0,2; 0): нужно ≥ 6 расхождений, все «+»
assert abs(PW.power_sign(20, .2, 0.) - exact20) < .03, exact20
# 11. Ворота 5 (вторая проверка, после пилота): оценщик (зонд) может поймать мутанта; границы правды (меры); ошибка по примерам.
class Conf:  # верный ответ с уверенностью c, остальные поровну
    def __init__(s, c): s.c = c
    def fwd(s, X):
        P = np.full((X.shape[1], 8), (1 - s.c) / 7); P[:, X.shape[0] % 8] = s.c; return None, P
class Every:  # ошибка у каждого k-го примера на длинах ≥ L0
    def __init__(s, k, L0): s.k, s.L0 = k, L0
    def fwd(s, X):
        L, n = X.shape[:2]; y = np.full(n, L % 8)
        if L >= s.L0: y[::s.k] = (L + 1) % 8
        P = np.full((n, 8), 1e-6); P[np.arange(n), y] = 1; return None, P
pnll = lambda net: [M.nll(net, *T[L]) for L in M.PROBE]
solved = lambda net: min(meas(net)) >= .9
# (а) мутанты, которых ловит оценщик: неверна только длина 15 или только 16 — зонд видит, мера (17–28) решена
w15, w16 = Stub(lambda L: L + 1 if L == 15 else L), Stub(lambda L: L + 1 if L == 16 else L)
assert probe(w15) == [1., 0., 1.] and probe(w16) == [1., 1., 0.] and solved(w15) and solved(w16)
assert np.mean(pnll(w15)) > 4 and np.mean(pnll(w16)) > 4 and np.mean(pnll(exact)) < 1e-5
c6, c99 = Conf(.6), Conf(.99)  # одна точность, разная уверенность: NLL различает, точность — нет
assert probe(c6) == probe(c99) == [1., 1., 1.] and abs(np.mean(pnll(c6)) - .5108) < 1e-3 and abs(np.mean(pnll(c99)) - .01005) < 1e-4
# (б) границы меры: неверна только 17 или только 28 — не решено при среднем 11/12; только 16 — решено (16 не в мере)
w17, w28 = Stub(lambda L: L + 1 if L == 17 else L), Stub(lambda L: L + 1 if L == 28 else L)
assert not solved(w17) and not solved(w28) and abs(np.mean(meas(w17)) - 11 / 12) < 1e-9 and solved(w16)
# (в) ошибка по примерам на длинах 20–28: каждый 9-й неверен — точность 0,885 < 0,9, не решено; каждый 20-й — 0,95, решено
e9, e20 = Every(9, 20), Every(20, 20)
assert abs(min(meas(e9)) - .885) < 1e-9 and not solved(e9) and abs(min(meas(e20)) - .95) < 1e-9 and solved(e20) and probe(e9) == [1., 1., 1.]
# (г) выбор по NLL зонда берёт снимок без мутанта: кандидаты — точный, «неверна 15» и уверенность 0,6
nets = [w15, c6, exact, w16]; rr = run([snap(1000 * (i + 1), 1., probe(n_), float(np.mean(pnll(n_))), meas(n_)) for i, n_ in enumerate(nets)])
rr["snaps"][-1]["probe_nll"] = pnll(w16); sel = M.select(rr)
assert sel["probe_nll"]["step"] == 3000 and sel["final"]["step"] == 4000 and sel["probe_acc"]["step"] in (2000, 3000)
print("MODLAB-6: ворота 5 — 4 мутанта для оценщика (15, 16, уверенность 0,6, выбор), 3 границы меры, 2 контроля ошибки по примерам")
print("MODLAB-6: правила, тесты, мера и мощность — все положительные контроли прошли")
