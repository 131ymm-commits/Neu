"""Моя заглушка log κ из записки пилота (PILOT_RESULTS.md 3bca9538, §1): запускалась в чате 15.12.2026 в 23:08 UTC, в репозиторий
не попала (раунд 3 проверяющего, находка 2; ERRORS № 438). Здесь — дословно, только с шапкой.

Оговорка (р3 № 2): форма заглушки не та. Белый шум 0,01–0,04 на точку вокруг одной кривой не воспроизводит разброс траекторий
по сидам и задачам. На настоящем нуле пилота («свежая против свежей», R90alt против R90) усечённый log κ — +0,03…+0,08, интервал
выше 0 во всех трёх областях, то есть заглушка занижала смещение в 2–15 раз. Вывод записки «среднее log κ > 0 только из-за
усечения» неверен: симметричный log κ на L3 — около +0,23 (ERRORS № 438).
Запуск: python3 experiments/2026-12-15_LADDER-01/kappa_stub_pilot.py (из корня; kappa по умолчанию — с усечением, как тогда)."""
import sys, math, numpy as np
sys.path.insert(0, 'kid')
from ladder_read import kappa, auc
rng = np.random.default_rng(12345)
t = np.linspace(0, 1, 121)
res = {}
for noise in (0.0, 0.01, 0.02, 0.04):
    L = []
    for seed in range(10):
        vals = []
        for j in range(8):
            base = 0.3 + 0.6 * (1 - np.exp(-t / 0.15))
            yr = np.clip(base + rng.normal(0, noise, len(t)), 0, 1); yo = np.clip(base + rng.normal(0, noise, len(t)), 0, 1)
            vals.append(math.log(kappa(yo, yr)))
        L.append(np.mean(vals))
    L = np.array(L); res[noise] = (L.mean(), L.std(ddof=1) / math.sqrt(len(L)))
for k, v in res.items(): print(f"шум {k}: среднее log κ при равных кривых {v[0]:.4f} (ст. ош. {v[1]:.4f})")
# ветвь быстрее ссылки: усечение даёт κ = 1
yr = 0.3 + 0.6 * (1 - np.exp(-t / 0.15)); yo = 0.3 + 0.6 * (1 - np.exp(-t / 0.10))
print('ветвь быстрее ссылки: κ =', kappa(yo, yr))
