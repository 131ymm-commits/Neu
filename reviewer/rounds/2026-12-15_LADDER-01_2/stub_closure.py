"""LADDER-01, раунд 2: доля закрытия у снятия тормозов (L_int1, L_int2) — заглушка известного ответа.
Кривые y = c + (P − c)·(1 − e^(−t/τ)), c 0,1, P 0,95, сетка 121 точка на [0, 1], трапеция с точкой 0 (как ladder_read.auc).
Старый мозг медленнее свежего в r раз в обоих режимах: пластичность относительно ссылки не меняется, истинная доля закрытия 0.
Снятие тормозов ускоряет правило для всех в s раз (τ → τ/s). Столбцы — доля закрытия в разных шкалах:
  код сводки:      1 − (AUC_LR90nb − AUC_int)/(AUC_LR90 − AUC_base);
  шкала FT:        1 − FT_nb/FT_b, FT = (AUC_o − AUC_r)/(1 − AUC_r);
  FT на плато:     то же, но знаменатель — плато ссылки минус её AUC (плато — последние 13 точек, как ladder_read.tail);
  log времени:     1 − log(t90_o/t90_r)_nb / log(t90_o/t90_r)_b, t90 — первая точка ≥ c + 0,9·(плато − c);
  log κ:           κ — растяжение времени: префикс [0, 1/κ] кривой ссылки даёт ту же среднюю, что старый мозг на [0, 1]
                   (ворота R90slow наоборот); доля 1 − log κ_nb / log κ_b."""
import numpy as np
t = np.linspace(0, 1, 121); FINE = np.linspace(0, 1, 12001)
def auc(y): return float(((y[1:] + y[:-1]) / 2).mean())
def cur(tau, c=.1, P=.95): return c + (P - c) * (1 - np.exp(-t / tau))
def plateau(y): return float(y[-13:].mean())
def t90(y, c=.1):
    thr = c + .9 * (plateau(y) - c); i = int(np.argmax(y >= thr)); return t[i] if y[i] >= thr else 1.
def kappa(y_old, y_ref):
    a = auc(y_old); yr = np.interp(FINE, t, y_ref)
    cum = np.concatenate([[0.], np.cumsum((yr[1:] + yr[:-1]) / 2) / (len(FINE) - 1)])
    mean = cum[1:] / FINE[1:]                      # средняя ссылки на [0, u]; у растущей кривой растёт с u
    k = np.where(mean >= a)[0]; return 1 / FINE[1:][k[0]] if len(k) else 1.


print("τ свежей | r | s | код сводки | шкала FT | FT на плато | log времени | log κ (κ в двух режимах)")
for tf in (.05, .1, .2):
    for r in (1.5, 2., 3.):
        for s in (4 / 3, 2., 3.):
            yf, yo, yfn, yon = cur(tf), cur(tf * r), cur(tf / s), cur(tf * r / s)
            G, Gi = auc(yf) - auc(yo), auc(yfn) - auc(yon)
            ft = lambda o, rr: (auc(o) - auc(rr)) / (1 - auc(rr)); fp = lambda o, rr: (auc(o) - auc(rr)) / (plateau(rr) - auc(rr))
            lt = lambda o, rr: np.log(t90(o) / t90(rr)); kb, kn = kappa(yo, yf), kappa(yon, yfn)
            print(f"{tf:.2f} | {r:.1f} | {s:.2f} | {1 - Gi / G:+.3f} | {1 - ft(yon, yfn) / ft(yo, yf):+.3f} | {1 - fp(yon, yfn) / fp(yo, yf):+.3f} | "
                  f"{1 - lt(yon, yfn) / lt(yo, yf):+.3f} | {1 - np.log(kn) / np.log(kb):+.3f} ({kb:.2f}; {kn:.2f})")
