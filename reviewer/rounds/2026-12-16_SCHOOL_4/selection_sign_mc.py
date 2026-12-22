"""SCHOOL р4: знак оговорки README §8.11 (№ 9) на заглушке с известным знаком. Истинный уровень L_t, мера M_t = L_t + шум (одни наборы).
(а) Освоение: 6 задач растут к плато, смена — первый день, когда min_k M_k,t ≥ 0,2; уровень ухода — среднее M_k,t в этот день; ошибка = M − L.
(б) Застой: плато (L постоянен), смена — второй подряд день с d = M_t − M_{t−1} < 0,01; ошибка уровня ухода = M_t − L.
Ждём по README: (а) > 0 (завышен), (б) < 0 (занижен). Зерно 4242, 20 000 жизней на случай."""
import json
import numpy as np
rg = np.random.default_rng(4242); N = 20000; out = {}
for sd in (0.005, 0.01, 0.02):
    errs = []
    for _ in range(N):
        start = rg.uniform(-.2, 0, 6); rate = rg.uniform(.002, .02, 6); top = rg.uniform(.15, .8, 6)
        for t in range(1, 400):
            L = np.minimum(start + rate * t, top); M = L + rg.normal(0, sd, 6)
            if M.min() >= .2: errs.append(float(M.mean() - L.mean())); break
    e = np.array(errs); out[f"mastery_sd{sd}"] = {"n": len(e), "mean_err": float(e.mean()), "se": float(e.std(ddof=1) / np.sqrt(len(e)))}
    errs = []
    for _ in range(N):
        L = rg.uniform(.3, .7); Mp = L + rg.normal(0, sd); stall_prev = None
        for t in range(200):
            M = L + rg.normal(0, sd); stall = (M - Mp) < .01
            if stall and stall_prev: errs.append(float(M - L)); break
            stall_prev, Mp = stall, M
    e = np.array(errs); out[f"stall_sd{sd}"] = {"n": len(e), "mean_err": float(e.mean()), "se": float(e.std(ddof=1) / np.sqrt(len(e)))}
print(json.dumps(out, indent=1))
