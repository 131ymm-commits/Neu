"""Проверки kid/partner.py (SOCIAL-3) на заглушках, без настоящих прогонов. python3 kid/test_partner.py
1. Рост с нулевым стартом сохраняет функцию (ответ и состояния старых нейронов — при любом b и любой видимости); see (без новых нейронов) — тоже;
   random pad функцию меняет, а входы новых нейронов у него те же, что у нулевого роста (тот же поток, тот же порядок розыгрыша).
2. Сборка ветвей из одного A: ответ A на старых задачах сразу после сборки — как в конце детства (grow, see, cells, cellscut, talk, cut);
   у growr100 — другой. Точности старых задач в точке 0 новых уроков равны последней точке детства (run, малые числа шагов).
3. Градиенты против конечных разностей (float64): клетки разных размеров (H_A ≠ H_B, вход с кодом задачи на 16) — организм целиком;
   выросший мозг с шагом «дослушать» (Kid.backward).
4. Видимость: доля видимых цифр ≈ v, «не видно» — код 10; v = 1 — b как есть, v = 0 — всё «не видно»; на проверке маска одна и та же.
5. Детство одно у всех ветвей сида (отпечаток весов и кривая); данные новых уроков одни у всех ветвей (запись вызовов data).
6. Бюджет: числа sizes() (пересчёт вручную в docs/2026-12-15_kid_partner.md) и параметры собранных ветвей.
7. Мерные наборы новых задач — tests() из kid/social.py бит в бит (номер задачи + 8).
8. Правда 8 старых задач — вторым способом из массивов цифр (от старшей); положительные контроли — 9 мутантов правды (у каждой задачи свой), каждый даёт расхождения.
9. cellscut: выход сигнала остаётся нулём после обучения; веса GRU клетки B — как у cells того же сида. cut: состояния A не зависят от b;
   talk после обучения — зависят (канал работает).
10. json прогона: поля, отпечаток детства, параметры.
Добавлены по проверке кода до запуска (docs/2026-12-15_kid_partner.md, «Проверка кода»):
11. Маски на проверке: вложены по v; свои у разных задач, длин и повторов; одни и те же при повторном вызове; доля примеров, где видны все цифры,
    по 16 маскам — около номинала.
12. Рост при 0 < v < 1: точность на проверке — среднее по маскам (сверка с ручным счётом); счёт примеров, где видны все цифры (new_len_full), —
    как по маскам напрямую; new_len — по длинам.
13. Общий ответ пары (_joint) — argmax суммы log P. 14. preserve: у ветвей с сохранением функции |ΔP| < 1e-6 и смен ответа нет, у growr100 — есть
    (до 15.12, 11:30 UTC — |ΔP| = 0 ровно: на AMD EPYC 7763 сборка даёт 9e-8 — округление float32 в другом порядке сложения; ERRORS № 424;
    сводка kid/partner_read.py берёт порог 1e-4 и смены ответа, она не менялась).
15. run_seed: детство одно, ветви — бит в бит как отдельные прогоны с своим детством, и при параллельном счёте тоже; в json — процессор и numpy."""
import os, sys, tempfile, json
import numpy as np
os.environ.update(KID_CELL="gru", KID_LEN="7", KID_TASKS="matmul")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kid2, social as so, partner as pa

ok = True
def check(good, msg):
    global ok; ok &= bool(good); print(("OK  " if good else "ПРОВАЛ ") + msg)

r = np.random.default_rng(0)
def batch(n=24, T=5, which="old"):
    a = r.integers(0, 10, (T, n)); b = r.integers(0, 10, (T, n)); ti = r.integers(0, 8, n) + (0 if which == "old" else 8); return a, b, ti

# 1. рост
A = pa.Kid(np.random.default_rng(1), pa.IN_A, 8, 0)
for k in A.p: A.p[k] = A.p[k] + np.random.default_rng(2).normal(0, .3, A.p[k].shape).astype(np.float32)  # «обученный» A: смещения не нули
a, b, ti = batch(); o0 = pa.solo_fwd(A, a, b, ti, 0., None, see_b=False); P0 = o0["P"]; H0 = np.stack(o0["hs"])
import copy
G = copy.deepcopy(A); pa.grow(G, 5, pa.IN_SOLO - pa.IN_A, np.random.default_rng(3))
worst = 0.
for v in (1., .5, 0.):
    for bb in (b, (b + 3) % 10):
        o1 = pa.solo_fwd(G, a, bb, ti, v, np.random.default_rng(4)); worst = max(worst, float(np.abs(o1["P"] - P0).max()), float(np.abs(np.stack(o1["hs"])[:, :, :8] - H0).max()))
new_live = float(np.abs(np.stack(o1["hs"])[:, :, 8:]).max())
check(worst < 1e-6 and new_live > 1e-3 and G.H == 13 and G.t == 0 and not any(G.m[k].any() for k in G.m),
      f"рост (нулевой старт) сохраняет функцию: расхождение {worst:.1e} при v = 1, ½, 0 и разных b; новые нейроны живут ({new_live:.2f}); Adam с нуля")
S = copy.deepcopy(A); pa.grow(S, 0, pa.IN_SOLO - pa.IN_A, np.random.default_rng(3))
o2 = pa.solo_fwd(S, a, (b + 5) % 10, ti, 1., None)
check(S.H == 8 and float(np.abs(o2["P"] - P0).max()) < 1e-6, "see (только вход b): функция сохраняется, нейронов не прибавилось")
Rr = copy.deepcopy(A); pa.grow(Rr, 5, pa.IN_SOLO - pa.IN_A, np.random.default_rng(3), pad="rand")
o3 = pa.solo_fwd(Rr, a, b, ti, 1., None)
same_cols = all(np.array_equal(Rr.p[k][:, 8:], G.p[k][:, 8:]) for k in ("Wz", "Wr", "Wn", "Uz", "Ur", "Un"))
rand_pad = all(Rr.p[k][pa.IN_A:, :8].std() > 0 for k in ("Wz", "Wr", "Wn")) and all(Rr.p[k][8:, :8].std() > 0 for k in ("Uz", "Ur", "Un")) and Rr.p["Wo"][8:].std() > 0
check(float(np.abs(o3["P"] - P0).max()) > 1e-3 and same_cols and rand_pad and np.array_equal(Rr.p["Wo"][:8], A.p["Wo"]),
      "random pad: функция меняется; входы новых нейронов — те же, что у нулевого роста; все новые связи случайные; старые веса не тронуты")

# 2. сборка ветвей из одного A: ответ A на старых задачах сразу после сборки
TO = pa.tests_old(); A0, _ = pa.childhood(5, 40, 40)
ref = {s: pa.old_answer("child", {"A": A0}, *x[:3]) for s, x in enumerate([TO[0][0][2], TO[3][1], TO[7][0][6]])}
diff = {}
for arm in ("grow100", "grow50", "grow0", "see100", "growr100", "cells", "cellscut", "talk", "cut"):
    nets = pa.build(arm, 5, copy.deepcopy(A0))
    diff[arm] = max(float(np.abs(pa.old_answer(arm, nets, *x[:3]) - ref[s]).max()) for s, x in enumerate([TO[0][0][2], TO[3][1], TO[7][0][6]]))
check(all(diff[k] < 1e-5 for k in diff if k != "growr100") and diff["growr100"] > 1e-3,
      "сборка сохраняет ответ A на старых задачах: " + ", ".join(f"{k} {v:.0e}" for k, v in diff.items()))
with tempfile.TemporaryDirectory() as tmp:
    runs = {arm: pa.run(arm, 5, 40, 20, tmp, every=20) for arm in ("grow100", "grow50", "see100", "cells", "talk", "cut", "growr100")}
eq0 = {arm: x["curve"][0]["old_in"] == x["child"][-1]["old_in"] and x["curve"][0]["old_ood"] == x["child"][-1]["old_ood"] for arm, x in runs.items()}
check(all(eq0[k] for k in eq0 if k != "growr100"), "точка 0 новых уроков: точности старых задач — как в конце детства (" + ", ".join(f"{k} {'да' if v else 'НЕТ'}" for k, v in eq0.items()) + ")")

# 3. конечные разности
def as64(k): k.p = {q: v.astype(np.float64) for q, v in k.p.items()}
cA, cB = pa.new_cell(np.random.default_rng(7), pa.IN_CELL, 5), pa.new_cell(np.random.default_rng(8), pa.IN_CELL, 4); as64(cA); as64(cB)
a, b, ti = batch(4, 3, "new"); Gm = np.random.default_rng(9).normal(0, 1, (4, 10))
def loss():
    _, lg, _ = pa.cells_fwd(cA, cB, a, b, ti); return float((Gm * (lg["A"] + lg["B"]) / 2).sum())
st, _, _ = pa.cells_fwd(cA, cB, a, b, ti); g = pa.cells_bwd(cA, cB, st, Gm); worst = 0.; rr = np.random.default_rng(10)
for w, c in (("A", cA), ("B", cB)):
    for q in c.p:
        for idx in [tuple(rr.integers(0, s_) for s_ in c.p[q].shape) for _ in range(5)]:
            old = c.p[q][idx]; c.p[q][idx] = old + 1e-6; lp = loss(); c.p[q][idx] = old - 1e-6; lm = loss(); c.p[q][idx] = old
            num = (lp - lm) / 2e-6; worst = max(worst, abs(num - g[w][q][idx]) / (abs(num) + 1e-7))
check(worst < 1e-4, f"клетки разных размеров (5 и 4), код задачи на 16: градиент организма против конечных разностей, отн. {worst:.1e}")
Sg = pa.Kid(np.random.default_rng(11), pa.IN_SOLO, 6, 0); as64(Sg); a, b, ti = batch(4, 3, "new"); Gm = np.random.default_rng(12).normal(0, .01, (4, 10))
def loss2(): o = pa.solo_fwd(Sg, a, b, ti, .5, np.random.default_rng(13)); return float((Gm * (o["hs"][-1] @ Sg.p["Wo"] + Sg.p["bo"])).sum())
o = pa.solo_fwd(Sg, a, b, ti, .5, np.random.default_rng(13)); g = Sg.backward(o["c"], o["hs"], Gm, [None] * len(o["c"])); worst = 0.
nrm = np.sqrt(sum((v ** 2).sum() for v in g.values()))
for q in Sg.p:
    for idx in [tuple(rr.integers(0, s_) for s_ in Sg.p[q].shape) for _ in range(5)]:
        old = Sg.p[q][idx]; Sg.p[q][idx] = old + 1e-6; lp = loss2(); Sg.p[q][idx] = old - 1e-6; lm = loss2(); Sg.p[q][idx] = old
        num = (lp - lm) / 2e-6; worst = max(worst, abs(num - g[q][idx]) / (abs(num) + 1e-7))
check(worst < 1e-4 and nrm < 5 and len(o["c"]) == 4, f"выросший мозг, 3 цифры + шаг «дослушать», видимость ½: градиент против конечных разностей, отн. {worst:.1e}")

# 4. видимость
bb = np.random.default_rng(14).integers(0, 10, (7, 20000)); vv = {v: pa.bview(bb, v, np.random.default_rng(15)) for v in (.95, .9, .75, .5)}
fr = {v: float((x != pa.D).mean()) for v, x in vv.items()}
check(all(abs(fr[v] - v) < .01 for v in fr) and all(np.array_equal(x[x != pa.D], bb[x != pa.D]) for x in vv.values())
      and np.array_equal(pa.bview(bb, 1., None), bb) and (pa.bview(bb, 0., None) == pa.D).all(),
      "видимость: доли " + ", ".join(f"{v} → {f:.3f}" for v, f in fr.items()) + "; видимые цифры — настоящие; v = 1 и v = 0 — без розыгрыша")
G2 = pa.build("grow50", 5, copy.deepcopy(A0))["S"]; x = pa.tests_new()[2][0][4]
check(np.array_equal(pa.answers("grow50", {"S": G2}, *x[:3])["grp"], pa.answers("grow50", {"S": G2}, *x[:3])["grp"]), "на проверке маска видимости одна и та же (поток 7)")

# 5. детство одно; данные новых уроков одни
check(len({x["child_sha"] for x in runs.values()}) == 1 and all(x["child"] == runs["grow100"]["child"] for x in runs.values()),
      "детство одно у всех ветвей сида: отпечаток " + runs["grow100"]["child_sha"] + " и кривая детства совпадают")
rec = {}; orig = pa.data
def spy(arm):
    def f(rng, n, which, nd=None):
        out = orig(rng, n, which, nd)
        if which == "new": rec.setdefault(arm, []).append(out)
        return out
    return f
with tempfile.TemporaryDirectory() as tmp:
    for arm in ("grow50", "grow100", "cells", "talk", "scratch"): pa.data = spy(arm); pa.run(arm, 6, 10, 12, tmp, every=12)
pa.data = orig
same = all(len(rec[k]) == 12 and all(all(np.array_equal(p, q) for p, q in zip(x, y)) for x, y in zip(rec[k], rec["grow50"])) for k in rec)
check(same, "данные новых уроков одни у ветвей grow50, grow100, cells, talk, scratch (12 шагов, сид 6)")

# 6. бюджет
sz = pa.sizes()
check(sz == dict(delta=23646, n_new=36, H_grow=100, H_talkB=64, base=18122, added_grow=24288, added_talk=24030, added_see=2112),
      "бюджет: " + ", ".join(f"{k} {v}" for k, v in sz.items()))
par = {}
for arm in pa.ARMS:
    A1 = None if arm.startswith("scratch") else copy.deepcopy(A0); par[arm] = pa.nparams_arm(pa.build(arm, 5, A1))
want = {**{k: 18122 + 24288 for k in pa.GROW}, "see100": 18122 + 2112, "cells": 18122 + 23646, "cellscut": 18122 + 23646, "talk": 18122 + 24030,
        "cut": 18122 + 24030, "scratch": pa.n_kid(pa.IN_SOLO, 100), "scratchcells": 2 * pa.n_cell(pa.IN_CELL, 64)}
check(par == want, "параметры собранных ветвей: " + ", ".join(f"{k} {v}" for k, v in par.items()))

# 7. мерные наборы
TN, TS = pa.tests_new(), so.tests()
check(all(np.array_equal(x[0], y[0]) and np.array_equal(x[1], y[1]) and np.array_equal(x[2], y[2] + 8) and np.array_equal(x[3], y[3])
          for (i1, o1), (i2, o2) in zip(TN, TS) for x, y in list(zip(i1, i2)) + [(o1, o2)]) and len(TN) == 8,
      "мерные наборы новых задач — tests() из kid/social.py бит в бит (номер задачи + 8)")

# 8. правда старых задач вторым способом
MUTS = ["цифры от младшей", "чётность по старшей цифре", "mod 3 по последней цифре", "сумма цифр mod 9", "mod 9 по сумме цифр mod 10",
        "mod 4 по последней цифре", "наибольшая без старшей цифры", "последняя цифра вместо последней ненулевой", "семёрки без последней цифры"]
def truth_old(name, da, mut=None):
    """da — цифры a от старшей, с ведущими нулями (учебные пачки) или без (мерные наборы)."""
    d = [int(x) for x in da]
    if mut == "цифры от младшей": d = d[::-1]
    A_ = 0
    for x in d: A_ = A_ * 10 + x
    if name == "чётность a": return d[0] % 2 if mut == "чётность по старшей цифре" else d[-1] % 2
    if name == "a mod 3": return d[-1] % 3 if mut == "mod 3 по последней цифре" else sum(d) % 3
    if name == "сумма цифр a mod 10": return sum(d) % 9 if mut == "сумма цифр mod 9" else sum(d) % 10
    if name == "a mod 9": return sum(d) % 10 % 9 if mut == "mod 9 по сумме цифр mod 10" else sum(d) % 9
    if name == "a mod 4": return d[-1] % 4 if mut == "mod 4 по последней цифре" else (10 * (d[-2] if len(d) > 1 else 0) + d[-1]) % 4
    if name == "наибольшая цифра a": return max(d[1:] or [0]) if mut == "наибольшая без старшей цифры" else max(d)
    if name == "сколько семёрок в a, до 9": return min(9, d[:-1].count(7)) if mut == "семёрки без последней цифры" else min(9, d.count(7))
    if name == "последняя ненулевая цифра a":
        if mut == "последняя цифра вместо последней ненулевой": return d[-1]
        nz = [x for x in d if x]; return nz[-1] if nz else 0
    raise ValueError(name)
rr = np.random.default_rng(31); sets = [pa.data(rr, 400, "old") for _ in range(5)] + [x for ins, oo in pa.tests_old() for x in ins + [oo]]
bad = tot = 0; seen = set()
for a, b, ti, y in sets:
    for j in range(len(y)): nm = pa.OLD[ti[j]]; seen.add(nm); tot += 1; bad += truth_old(nm, a[:, j]) != y[j]
check(bad == 0 and len(seen) == 8, f"правда 8 старых задач вторым способом: расхождений {bad} из {tot} (учебные пачки и мерные наборы)")
caught = {mu: sum(int(truth_old(pa.OLD[ti[j]], a[:, j], mu) != y[j]) for a, b, ti, y in sets for j in range(len(y))) for mu in MUTS}
check(all(v > 0 for v in caught.values()), "мутанты правды пойманы: " + "; ".join(f"{k} — {v}" for k, v in caught.items()))
check(all(not (y_ >= 10).any() for _, _, _, y_ in sets), "ответы старых задач — в 10 классах")

# 9. cellscut, cut, talk
with tempfile.TemporaryDirectory() as tmp:
    nc = pa.build("cellscut", 5, copy.deepcopy(A0)); nn = pa.build("cells", 5, copy.deepcopy(A0)); rng = np.random.default_rng(1); base = {w: np.zeros(16) for w in "AB"}
    for _ in range(15): pa.train_step("cellscut", nc, base, rng, None, None)
check(all(not nc[w].p[q].any() for w in "AB" for q in ("Wc", "bc")) and all(np.array_equal(pa.new_cell(np.random.default_rng([5, 3]), pa.IN_CELL, 64).p[q], nn["B"].p[q])
                                                                          for q in nn["B"].p if q not in ("Wc", "bc")),
      "cellscut: выход сигнала — нули после 15 шагов; клетка B у cells — та же, что у cellscut до обучения")
nt = pa.build("talk", 5, copy.deepcopy(A0)); rng = np.random.default_rng(2); rs = np.random.default_rng(3); base = {w: np.zeros(16) for w in "AB"}
for _ in range(15): pa.train_step("talk", nt, base, rng, rs, None)
a, b, ti = batch(16, 4, "new")
cut1 = pa.talk_fwd(nt["A"], nt["B"], a, b, ti, "cut", np.random.default_rng(4), greedy=True); cut2 = pa.talk_fwd(nt["A"], nt["B"], a, (b + 1) % 10, ti, "cut", np.random.default_rng(4), greedy=True)
tk1 = pa.talk_fwd(nt["A"], nt["B"], a, b, ti, "talk", np.random.default_rng(4), greedy=True); tk2 = pa.talk_fwd(nt["A"], nt["B"], a, (b + 1) % 10, ti, "talk", np.random.default_rng(4), greedy=True)
check(np.array_equal(cut1["A"]["hs"][-1], cut2["A"]["hs"][-1]) and not np.array_equal(tk1["A"]["hs"][-1], tk2["A"]["hs"][-1]),
      "cut: состояние A не зависит от b; talk после 15 шагов — зависит (A слышит символы B)")

# 10. json
need = {"grow100": ["new_in", "new_ood", "old_in", "old_ood"], "cells": ["new_in", "new_in_A", "new_in_B", "new_in_mute", "new_ood_mute", "old_in"],
        "talk": ["new_in", "new_in_A", "new_in_B", "new_in_cut", "new_ood_cut", "old_in"], "cut": ["new_in", "new_in_A", "new_in_B", "old_in"]}
check(all(all(k in runs[arm]["curve"][-1] and len(runs[arm]["curve"][-1][k]) == 8 for k in ks) for arm, ks in need.items())
      and [c["step"] for c in runs["cells"]["curve"]] == [0, 20] and runs["cells"]["params"] == want["cells"] and runs["talk"]["v"] == 1.
      and runs["grow50"]["v"] == .5, "json: поля по ветвям, по 8 задач; точки 0 и 20; параметры; видимость")
# 11. маски на проверке
bb = np.random.default_rng(16).integers(0, 10, (5, 40))
m = {v: pa.eval_mask(bb, v, 9, 3) for v in (.5, .75, .9, .95)}
nested = all((m[x] <= m[y]).all() for x, y in ((.5, .75), (.75, .9), (.9, .95)))
differ = not np.array_equal(pa.eval_mask(bb, .5, 9, 3), pa.eval_mask(bb, .5, 10, 3)) and not np.array_equal(pa.eval_mask(bb, .5, 9, 3), pa.eval_mask(bb, .5, 9, 4)) \
    and not np.array_equal(pa.eval_mask(bb[:4], .5, 9, 3), pa.eval_mask(bb, .5, 9, 3)[:4])
same = np.array_equal(pa.eval_mask(bb, .5, 9, 3), pa.eval_mask(bb, .5, 9, 3))
fullfr = {v: float(np.mean([np.mean([pa.eval_mask(np.zeros((T, 40), int), v, t, r).all(0).mean() for T in range(1, 8)]) for t in range(8, 16) for r in range(16)])) for v in (.5, .75, .9)}
nom = {v: float(np.mean([v ** T for T in range(1, 8)])) for v in fullfr}
check(nested and differ and same and all(abs(fullfr[v] - nom[v]) < .02 for v in fullfr),
      "маски на проверке: вложены по v, свои у задачи, повтора и длины, повторяемы; все цифры видны — " + ", ".join(f"{v}: {fullfr[v]:.3f} (номинал {nom[v]:.3f})" for v in fullfr))
# 12. рост при 0 < v < 1: среднее по маскам, примеры с полной видимостью, точность по длинам
R0 = pa.R_EVAL; pa.R_EVAL = 3
G5 = pa.build("grow50", 5, copy.deepcopy(A0)); TNs = pa.tests_new(); TOs = pa.tests_old()
ev = pa.evaluate("grow50", G5, TNs, TOs)
j = 2; ins = TNs[j][0]; man = []; fh = [[0, 0] for _ in range(7)]
for a, b, ti, y in ins:
    for r in range(3):
        mk = pa.eval_mask(b, .5, ti[0], r); P = pa.solo_fwd(G5["S"], a, b, ti, .5, None, mask=mk)["P"]; h = P.argmax(1) == y; man.append(h.mean() / 3); f = mk.all(0)
        fh[a.shape[0] - 1][0] += int(h[f].sum()); fh[a.shape[0] - 1][1] += int(f.sum())
manual = sum(man) / 7
check(abs(ev["new_in"][j] - manual) < 1e-9 and ev["new_len_full"][j] == fh and abs(np.mean(ev["new_len"][j]) - manual) < 1e-9 and len(ev["new_len"]) == 8,
      f"рост при v = ½: точность — среднее по 3 маскам ({ev['new_in'][j]:.4f} = {manual:.4f}); примеры с полной видимостью и точность по длинам сходятся")
pa.R_EVAL = R0
# 13. общий ответ пары
x = TNs[1][0][3]; ans = pa.answers("talk", nt, *x[:3])
check(np.array_equal(ans["joint"].argmax(1), (np.log(ans["A"] + 1e-12) + np.log(ans["B"] + 1e-12)).argmax(1)), "общий ответ пары — argmax суммы log P")
# 14. сохранение функции при сборке
check(all(runs[a]["preserve"]["maxdp"] < 1e-6 and runs[a]["preserve"]["flips"] == 0 for a in runs if a != "growr100") and runs["growr100"]["preserve"]["flips"] > 0,
      "preserve (|ΔP| < 1e-6, смен нет; у growr100 смены есть): " + ", ".join(f"{a} {runs[a]['preserve']['maxdp']:.0e}/{runs[a]['preserve']['flips']}" for a in runs))
# 15. все ветви сида в одном задании
with tempfile.TemporaryDirectory() as t1, tempfile.TemporaryDirectory() as t2, tempfile.TemporaryDirectory() as t3:
    pa.run_seed(7, ["grow50", "cells", "scratch", "talk"], 30, 20, t1, every=10, par=1)
    pa.run_seed(7, ["grow50", "cells", "scratch", "talk"], 30, 20, t2, every=10, par=2)
    for a in ("grow50", "cells", "scratch", "talk"): pa.run(a, 7, 30, 20, t3, every=10)
    J = {t: {a: json.load(open(os.path.join(t, f"{a}_s7.json"))) for a in ("grow50", "cells", "scratch", "talk")} for t in (t1, t2, t3)}
strip = lambda d: [{k: v for k, v in c.items() if k != "sec"} for c in d["curve"]]
same = all(strip(J[t1][a]) == strip(J[t][a]) and J[t1][a]["child"] == J[t][a]["child"] and J[t1][a]["child_sha"] == J[t][a]["child_sha"] for a in J[t1] for t in (t2, t3))
check(same and J[t1]["grow50"]["child_sha"] == J[t1]["cells"]["child_sha"] and J[t1]["scratch"]["child_sha"] is None and J[t1]["cells"]["cpu"] is not None
      and J[t1]["cells"]["numpy"] == np.__version__ and J[t1]["grow50"]["reps"] == pa.R_EVAL and J[t1]["cells"]["reps"] == 1,
      "run_seed: детство одно; ветви бит в бит как отдельные прогоны, и при параллельном счёте; в json — процессор, numpy, число масок")
print("ИТОГ:", "все проверки прошли" if ok else "ЕСТЬ ПРОВАЛЫ"); sys.exit(0 if ok else 1)
