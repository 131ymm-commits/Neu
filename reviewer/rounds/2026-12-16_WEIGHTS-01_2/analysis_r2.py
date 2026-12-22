"""Р2 проверяющего WEIGHTS-01: пересчёты по готовому json второго пилота (gha_out/weights01_pilot2/wdiary.json) и заглушки с известным знаком.
Запуск из корня: PYTHONDONTWRITEBYTECODE=1 python3 reviewer/rounds/2026-12-16_WEIGHTS-01_2/analysis_r2.py"""
import json, math, os, sys
import numpy as np
O = json.load(open("gha_out/weights01_pilot2/wdiary.json")); W = ("kid", "twin"); P = O["pairs"]; T = O["triples"]
print("1. Нуль Adam: среднее и среднеквадратичное lr малыша по коду (noah.py:127 день, ночь 5e-4; DAY = NIGHT = 20000, B = 32)")
i = np.arange(0, 20000, 32)
for f in (1.0, 1.2):
    day = 1e-3 * (1 - .5 * i / 20000) * f; nig = np.full(len(i), 5e-4); allr = np.concatenate([day, nig])
    print(f"   mood-множитель {f}: шагов {len(allr)}; среднее {allr.mean():.4e}; среднеквадр. {np.sqrt((allr ** 2).mean()):.4e}; отношение {np.sqrt((allr ** 2).mean()) / allr.mean():.4f}")
print("   Δt пар / 1250 шагов в сутки:", [p["kid"]["nulls"]["adam_units"]["dt"] / 1250 for p in P], "дни:", [p["day_b"] - p["day_a"] for p in P])
print("\n2. М1 в единицах нуля против Δt (наклон log единиц на log Δt; при γ = 0,7 ждём ≈ 0,2)")
dt = np.array([p["kid"]["nulls"]["adam_units"]["dt"] for p in P], float)
for w in W:
    u = np.array([p[w]["nulls"]["adam_units"]["at_lr_lo"]["all"] for p in P])
    sl = np.polyfit(np.log(dt), np.log(u), 1)[0]; r = np.corrcoef(np.log(dt), np.log(u))[0, 1]
    ng = [j for j, p in enumerate(P) if not p["grows_in_pair"]]
    sl2 = np.polyfit(np.log(dt[ng]), np.log(u[ng]), 1)[0]
    print(f"   {w}: наклон {sl:.3f} (r = {r:.2f}); только пары без роста {ng}: {sl2:.3f}; единицы {np.round(u, 3).tolist()}")
print("\n3. Доля начала и радиальный рост: пара 0 (kid5 → kid6) — блок пары = блок рождения (IN 44, H 90)")
for w in W:
    rel = P[0][w]["m1"]["all_raw"]; c = P[0][w]["nulls"]["cos_delta_wa"]["all"]; rho = rel * c
    a0, a1 = O["start"]["rows"][0][w], O["start"]["rows"][1][w]
    print(f"   {w}: ρ = rel·cos = {rel:.4f}·{c:.4f} = {rho:.4f}; радиальный прирост ρ·a0 = {rho * a0:.4f}; наблюдаемый {a1 - a0:.4f}; доля {rho * a0 / (a1 - a0):.2f}")
for w in W:
    un = [n[w]["Un_by_block"]["0-89"] for n in O["norms"]]; a = [q[w] for q in O["start"]["rows"]]
    print(f"   {w}: ‖U_n‖ блока 0–89 {un[0]:.1f} → {un[-1]:.1f} (×{un[-1] / un[0]:.2f}); a_t {a[0]:.3f} → {a[-1]:.3f} (×{a[-1] / a[0]:.3f})")
N0 = 3 * 44 * 90 + 3 * 90 * 90 + 3 * 90 + 90 * 10 + 10
print(f"   N блока рождения = {N0}; 1/√N = {1 / math.sqrt(N0):.4f}; cos(малыш − W0, близнец − W0) {O['start']['rows'][-1]['cos_kid_twin_from_W0']:.4f} — в {O['start']['rows'][-1]['cos_kid_twin_from_W0'] * math.sqrt(N0):.0f} раз выше")
print("\n4. М5 без радиальной: утечка радиального роста дня 2 по W_B (код вычитает только W_A)")
print("   смещение ≈ cos(d2, W_B)·rel1·sin1/sin2·‖W_A‖/‖W_B‖; точно на общем блоке, где блок B = блок A (тройки 2, 3, 4)")
for w in W:
    rows = []
    for a, tr in enumerate(T):
        rel1, c1 = P[a][w]["m1"]["all_raw"], P[a][w]["nulls"]["cos_delta_wa"]["all"]; c2 = P[a + 1][w]["nulls"]["cos_delta_wa"]["all"]
        s1, s2 = math.sqrt(1 - c1 ** 2), math.sqrt(1 - c2 ** 2); nb = math.sqrt(1 + 2 * rel1 * c1 + rel1 ** 2)
        leak = c2 * rel1 * s1 / s2 / nb; code = tr[w]["radial"]["all"]; raw = tr[w]["all_raw"]
        same = P[a]["kid"]["nulls"]["m3_spec"]["n"]["overlap"]["chance"] == P[a + 1]["kid"]["nulls"]["m3_spec"]["n"]["overlap"]["chance"]
        rows.append(f"т{a}{'' if same else '*'}: сырой {raw:.3f}, код {code:.3f}, утечка ≈ {leak:.3f}, без утечки ≈ {code - leak:.3f}; доля радиального {(raw - code + leak) / raw:.2f} (README: {(raw - code) / raw:.2f})")
    print(f"   {w}:"); [print("     ", x) for x in rows]
print("   * — блок B больше блока A (рост): приближение")
print("\n5. Заглушка с известным знаком: чисто радиальный рост + независимый шум (нет общего нерадиального направления)")
sys.path.insert(0, "kid"); os.environ.update(KID_CELL="gru")
import wdiary as Wd
rng = np.random.default_rng(20261216)
def rp(IN=44, H=90): return {k: rng.normal(size=s) for k, s in (("Wz", (IN, H)), ("Uz", (H, H)), ("bz", (H,)), ("Wr", (IN, H)), ("Ur", (H, H)), ("br", (H,)), ("Wn", (IN, H)), ("Un", (H, H)), ("bn", (H,)), ("Wo", (H, 10)), ("bo", (10,)))}
res = []
for rho, sd in ((0.047, 0.17), (0.068, 0.22), (0.03, 0.13)):
    for rep in range(5):
        A = rp(); nA = math.sqrt(sum((v ** 2).sum() for v in A.values())); N = sum(v.size for v in A.values())
        n1 = {k: rng.normal(size=v.shape) * sd * nA / math.sqrt(N) for k, v in A.items()}
        B = {k: A[k] * (1 + rho) + n1[k] for k in A}
        n2 = {k: rng.normal(size=v.shape) * sd * nA / math.sqrt(N) for k, v in A.items()}
        C = {k: B[k] * (1 + rho) + n2[k] for k in A}
        code = Wd.m5_radial(A, B, C, np.random.default_rng(rep))["all"]
        d1 = Wd.cat(Wd.sub(B, A)); d2 = Wd.cat(Wd.sub(C, B)); own = Wd.cos(Wd.radial(d1, Wd.cat(A)), Wd.radial(d2, Wd.cat(B)))
        res.append((rho, sd, code, own))
for rho, sd in sorted({(r[0], r[1]) for r in res}):
    xs = [r for r in res if (r[0], r[1]) == (rho, sd)]
    print(f"   ρ {rho}, шум {sd}: код m5_radial 'all' = {np.mean([r[2] for r in xs]):.4f} (min {min(r[2] for r in xs):.4f}); своя радиальная у каждого Δ = {np.mean([r[3] for r in xs]):+.4f}")
print("\n6. М3ф: запас у R = 128 (выбор и проверка), примеров из 400 на худшей задаче сверх допуска 8")
for w in W:
    out = []
    for j, p in enumerate(P):
        m = p[w]["m3f_task"]; g = m["grid"]; below = g[-2]
        rs = [r for r in m["select"]["rows"] if r["R"] == below][0]; rc = [r for r in m["confirm"]["rows"] if r["R"] == below][0]
        out.append(f"п{j} R{below}: {rs['max_dev'] * 400:.0f}/{rc['max_dev'] * 400:.0f}")
    print(f"   {w}: " + "; ".join(out))
print("\n7. Кандидаты: в скольких шагах держатся и наименьший запас")
k5 = [(t[w]["radial"]["all"]) for t in T for w in W]
print(f"   М5 без радиальной > 0: {sum(x > 0 for x in k5)}/{len(k5)}, min {min(k5):.3f}; нуль знаков max |…| {max(abs(t[w]['radial']['signs_null_all']) for t in T for w in W):.3f}")
for w in W:
    a = [q[w] for q in O["start"]["rows"]]; inc = np.diff(a)
    print(f"   доля начала растёт ({w}): {int((inc > 0).sum())}/{len(inc)}, приросты {np.round(inc, 4).tolist()}")
d8 = [p["kid"]["m8"]["cka_minus_untrained"] - p["twin"]["m8"]["cka_minus_untrained"] for p in P]
d8r = [p["kid"]["m8"]["next"]["cka_common"] - p["twin"]["m8"]["next"]["cka_common"] for p in P]
d8u = [p["kid"]["m8"]["untrained"]["cka_common"] - p["twin"]["m8"]["untrained"]["cka_common"] for p in P]
print(f"   М8 малыш − близнец: CKA − необученная {np.round(d8, 3).tolist()}; сырая CKA {np.round(d8r, 3).tolist()}; разность необученных баз {np.round(d8u, 3).tolist()}")
sp = [p[w]["nulls"]["m4_bases"]["sign_p"]["agree"] for p in P for w in W]
print(f"   sign(p) > 0,5: {sum(x > .5 for x in sp)}/{len(sp)}, min {min(sp):.3f}")
print("   правило Лапласа для 7 из 7: (7+1)/(7+2) = %.3f на день; тест И повтор: %.3f" % (8 / 9, (8 / 9) ** 2))
