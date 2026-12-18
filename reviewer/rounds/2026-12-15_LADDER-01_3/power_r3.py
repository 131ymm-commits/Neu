"""Проверяющий, LADDER-01 р3, вопросы 3 и 5: устойчивость исключений, потолок ссылки Rsize у (а), мощность своим моделированием.
Запуск: PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 python3 power_r3.py <корень>"""
import sys, os, io, contextlib, importlib.util, math, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = sys.argv[1]
spec = importlib.util.spec_from_file_location("rc", os.path.join(HERE, "recompute_r3.py")); rc = importlib.util.module_from_spec(spec)
sys.argv = [sys.argv[0], ROOT]
with contextlib.redirect_stdout(io.StringIO()): spec.loader.exec_module(rc)
SEEDS = rc.SEEDS; auc = rc.auc; t_q = rc.t_q

print("== 1. Задачи у порогов исключения: AUC и плато R90 «жизни» (среднее по 10 сидам), ст. ош. по сидам, запас в ст. ош.")
for ar, codes in rc.AREAS.items():
    cur = [np.asarray(rc.ref(s, "R90", ar)["curve"]) for s in SEEDS]
    A = np.array([[auc(c[:, j]) for j in range(len(codes))] for c in cur]); P = np.array([[c[-13:, j].mean() for j in range(len(codes))] for c in cur])
    for j, t in enumerate(codes):
        ch = rc.CH[str(t)]; mA, sA = A[:, j].mean(), A[:, j].std(ddof=1) / math.sqrt(10); mP, sP = P[:, j].mean(), P[:, j].std(ddof=1) / math.sqrt(10)
        zf = (mP - ch - .1) / sP if sP > 0 else float("inf"); zc = (.95 - mA) / sA if sA > 0 else float("inf")
        # доля из 2000 бутстрепов по сидам, где решение по задаче другое
        r = np.random.default_rng(1000 + t); flip_f = flip_c = 0
        for _ in range(2000):
            i = r.integers(0, 10, 10); flip_f += ((P[i, j].mean() - ch >= .1) != (mP - ch >= .1)); flip_c += ((A[i, j].mean() < .95) != (mA < .95))
        print(f" {ar}/{t}: AUC {mA:.4f} (ст.ош. {sA:.4f}, до 0,95: {zc:+.1f} ст.ош.; бутстреп меняет {flip_c / 2000:.3f}); плато−угад. {mP - ch:.4f} (ст.ош. {sP:.4f}, до 0,1: {zf:+.1f} ст.ош.; бутстреп меняет {flip_f / 2000:.3f})")

print("\n== 2. Потолок ссылки у (а): AUC Rsize и R90 по задачам in_FT (среднее по сидам)")
for ar in rc.AREAS:
    kf = rc.EXC[ar][0]; cds = [rc.AREAS[ar][j] for j in kf]
    for j, t in zip(kf, cds):
        rs = np.mean([auc(np.asarray(rc.ref(s, "Rsize", ar)["curve"])[:, j]) for s in SEEDS]); r9 = np.mean([auc(np.asarray(rc.ref(s, "R90", ar)["curve"])[:, j]) for s in SEEDS])
        print(f" область {ar}, задача {t}: Rsize (H {90 + 30 * ar}) {rs:.4f}; R90 {r9:.4f}")
    ar_s = np.mean([rc.area_auc(rc.ref(s, "Rsize", ar)["curve"], kf) for s in SEEDS]); ar_9 = np.mean([rc.area_auc(rc.ref(s, "R90", ar)["curve"], kf) for s in SEEDS])
    print(f"  область {ar}: запас δ по AUC у (а) = 0,1·(1 − {ar_s:.4f}) = {.1 * (1 - ar_s):.4f}; у (г) = 0,1·(1 − {ar_9:.4f}) = {.1 * (1 - ar_9):.4f}")

print("\n== 3. Мощность своим моделированием (свой генератор, 20 000 опытов, t-квантиль — неполная бета)")
def power(mu, S, n, sims=20000, seed=7):
    r = np.random.default_rng(seed); k = len(mu); L = np.linalg.cholesky(S + 1e-15 * np.eye(k))
    Z = r.standard_normal((sims, n, k)) @ L.T + mu; m = Z.mean(1); sd = Z.std(1, ddof=1); t = m / (sd / math.sqrt(n))
    ok = t > t_q(1 - .025, n - 1); return ok.all(1).mean(), ok.mean(0)
P = {}
for arm in ("a_freeze", "g_sp"):
    keys = ["FT1", "FT2", "FT3", "R0", "R1", "R2"]; M = np.array([rc.DV[arm][k] for k in keys]).T; S = np.cov(M, rowvar=False)
    mu = [.1 * (1 - rc.FT[f"{arm}|{k[2]}"]["auc_r"]) if k.startswith("FT") else .05 * float(np.mean(rc.DV[arm]["Rjj" + k[1]])) for k in keys]
    print(f" {arm}: mu_alt {[round(v, 4) for v in mu]}; ст.откл. {[round(float(v), 4) for v in np.sqrt(np.diag(S))]}")
    for n in (20, 34, 36, 40, 60):
        p, one = power(np.array(mu), S, n); P[(arm, n)] = p; print(f"   n = {n}: всё правило {p:.3f}; по проверкам {[round(float(v), 3) for v in one]}")
    # σ неизвестна: верхняя 80-процентная граница ст. откл. по 10 сидам (χ²₀,₂₀; 9 = 5,380) — множитель √(9/5,380)
    f = math.sqrt(9 / 5.380); p34, _ = power(np.array(mu), S * f * f, 34); p60, _ = power(np.array(mu), S * f * f, 60)
    print(f"   при ст. откл. ×{f:.3f} (верхняя 80 % граница по 10 сидам): n = 34 — {p34:.3f}; n = 60 — {p60:.3f}")
# ст. откл. D у нуля «свежая против свежей» (R90alt против R90) — разброс без эффекта, для сравнения с разбросом a_freeze
for ar in rc.AREAS:
    kf = rc.EXC[ar][0]; d = [rc.area_auc(rc.ref(s, "R90alt", ar)["curve"], kf) - 1.1 * rc.area_auc(rc.ref(s, "R90", ar)["curve"], kf) + .1 for s in SEEDS]
    print(f" ст. откл. D у R90alt против R90, область {ar}: {np.std(d, ddof=1):.4f}")
print(" a_freeze и g_sp вместе (одни сиды): при n = 34 обе проходят под альтернативой не чаще", round(P[("a_freeze", 34)] * P[("g_sp", 34)], 3), "(если независимы; оценка)")
