"""REG32-01 р4, проверяющий: смещение разброса пилота у пар, отобранных правилом «интервал М2 выше 0» (README §5: «Разброс — ст. откл.
парных разностей М2 пилота»; «кандидат» по М2 — парный 95 % интервал целиком выше 0).
Модель: 10 парных разностей ~ N(δ, σ²), σ = 1; отбор — нижняя граница 95 % интервала > 0 (t > t₀,₉₇₅(9) = 2,262, kid/tstat.py).
Считаю E[s | отобрана] / σ и медиану, и что будет с тестом, если n теста посчитать по s отобранной пары для мощности 0,8 при эффекте Δ:
n = ((z₀,₉₇₅ + z₀,₈) · s / Δ)² (нормальное приближение; одна разность, двусторонние 5 %), а настоящая мощность — при σ.
python3 sd_select_r4.py → sd_select_r4.txt"""
import math, os, sys
import numpy as np
from statistics import NormalDist
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "_tmp", "src", "kid"))
from tstat import tq
ND = NormalDist(); T = tq(.975, 9); rng = np.random.default_rng(1612)
za, zb = ND.inv_cdf(.975), ND.inv_cdf(.8)
print(f"t₀,₉₇₅(9) = {T:.4f}; 400 000 пилотов на строку")
print("δ/σ | доля отобранных | E[s]/σ все | E[s]/σ отобранные | медиана s/σ отобранных | Δ = σ·0,5: настоящая мощность теста при n по s отобранной (медиана по пилотам) | при n по σ")
for d in (0., .3, .5, .8, 1.):
    x = rng.normal(d, 1, size=(400000, 10)); m = x.mean(1); s = x.std(1, ddof=1); sel = m - T * s / math.sqrt(10) > 0
    D = .5; n_s = np.ceil(((za + zb) * s[sel] / D) ** 2); pw = np.array([ND.cdf(D * math.sqrt(k) - za) for k in n_s])
    n_true = math.ceil(((za + zb) / D) ** 2)
    print(f"{d} | {sel.mean():.4f} | {s.mean():.3f} | {s[sel].mean():.3f} | {float(np.median(s[sel])):.3f} | {float(np.median(pw)):.3f} (доля пилотов с мощностью < 0,7: {float((pw < .7).mean()):.3f}) | {ND.cdf(D * math.sqrt(n_true) - za):.3f}")
