"""Проверяющий, LADDER-01 р4 (регистрация). Есть ли у шкалы В3 (симметричный log κ, задачи FT области 1) ворота на пилоте:
(1) нуль «свежая против свежей» (R90alt против R90, «жизнь», область 1) — значение и интервал;
(2) положительный контроль известной величины: R90slow2 и R90slow4 против R90 (область 1) — ожидаемый log κ = log 2 и log 4 точно
    (замедленная ссылка учится каждые k-е сутки: её кривая на всём бюджете — это R90 на [0, бюджет/k]); отклонение и TOST 90 % (ρ 0,1);
(3) мощность таких ворот при n = 60 (подстановка средних и разброса пилота).
Свой κ (recompute_r3.run_mean_cross, точное пересечение), без kid/ladder_read.py. Запуск: PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 python3 b3_gates_r4.py <корень>"""
import sys, os, io, contextlib, importlib.util, math
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = sys.argv[1]
spec = importlib.util.spec_from_file_location("rc", os.path.join(HERE, "..", "2026-12-15_LADDER-01_3", "recompute_r3.py")); rc = importlib.util.module_from_spec(spec)
argv0 = sys.argv; sys.argv = [sys.argv[0], ROOT]
with contextlib.redirect_stdout(io.StringIO()): spec.loader.exec_module(rc)
sys.argv = argv0
SEEDS = rc.SEEDS; auc = rc.auc; cross = rc.run_mean_cross; ci = rc.ci; t_q = rc.t_q
def lk_sym(yo, yr):
    g = cross(yr, auc(yo))
    if g is not None and g < 1 - 1e-12: return -math.log(max(g, 1 / 12000))
    g2 = cross(yo, auc(yr)); return 0. if g2 is None else math.log(max(g2, 1 / 12000))
def cv(s, arm, ar): return np.asarray(rc.ref(s, arm, ar)["curve"], float)
kf = rc.EXC[1][0]
print("задачи FT области 1:", [rc.AREAS[1][j] for j in kf])
null = np.array([np.mean([lk_sym(cv(s, "R90alt", 1)[:, j], cv(s, "R90", 1)[:, j]) for j in kf]) for s in SEEDS])
print("нуль R90alt против R90 (симм. log κ):", [round(v, 4) for v in ci(null)], "ст. откл.", round(float(null.std(ddof=1)), 4))
for k in (2, 4):
    v = np.array([np.mean([lk_sym(cv(s, f"R90slow{k}", 1)[:, j], cv(s, "R90", 1)[:, j]) for j in kf]) for s in SEEDS])
    pt = np.array([[lk_sym(cv(s, f"R90slow{k}", 1)[:, j], cv(s, "R90", 1)[:, j]) for j in kf] for s in SEEDS]).mean(0)
    dev = v - math.log(k); w = .1 * math.log(k)
    lo90 = dev.mean() - t_q(.95, 9) * dev.std(ddof=1) / math.sqrt(10); hi90 = dev.mean() + t_q(.95, 9) * dev.std(ddof=1) / math.sqrt(10)
    print(f"R90slow{k}: log κ {v.mean():+.4f} (ожидание {math.log(k):.4f}); по задачам {[round(x, 3) for x in pt]}; отклонение {dev.mean():+.4f} "
          f"[90 %: {lo90:+.4f}; {hi90:+.4f}]; допуск ρ·log k = ±{w:.4f}; TOST при n = 10: {'проходит' if lo90 > -w and hi90 < w else 'нет'}")
    r = np.random.default_rng(1); X = r.normal(dev.mean(), dev.std(ddof=1), (20000, 60)); m = X.mean(1); h = t_q(.95, 59) * X.std(1, ddof=1) / math.sqrt(60)
    print(f"   мощность TOST при n = 60 (средние и разброс пилота): {((m - h > -w) & (m + h < w)).mean():.4f}")
r = np.random.default_rng(2); X = r.normal(null.mean(), null.std(ddof=1), (20000, 60)); m = X.mean(1); h = t_q(.95, 59) * X.std(1, ddof=1) / math.sqrt(60)
for e in (.025, .05, .1): print(f"нуль: мощность TOST |log κ| < {e} при n = 60 (подстановка пилота «жизни»): {((m - h > -e) & (m + h < e)).mean():.4f}")
