# Закон сдвига C-097: y(m) = a + b (n/m). Тогда (y¼ − y1)/(y½ − y1) = 3. Складной нож по 13 средам для отношения сумм; степенной закон
# y = a + b (n/m)^g даёт отношение 2^g + 1 и предел a = y1 − (y½ − y1)/(2^g − 1). Данные — gha_out/ocint_real/real.json.
import json, sys, numpy as np
d = json.load(open(sys.argv[1]))['envs']; names = list(next(iter(d.values()))['stats'])
print('статистика | отношение сумм ¼/½ ± складной нож | показатель g | доля в пределе: закон 1/m; степенной закон')
for s in names:
    v = [(e['stats'][s]['point'], e['stats'][s]['curve']['0.25'], e['stats'][s]['curve']['0.5']) for e in d.values() if e['stats'].get(s, {}).get('curve')]
    v = np.array(v, float); f = lambda w: (w[:, 1] - w[:, 0]).sum() / (w[:, 2] - w[:, 0]).sum(); r = f(v); n = len(v)
    j = np.array([f(np.delete(v, i, 0)) for i in range(n)]); se = np.sqrt((n - 1) / n * ((j - j.mean()) ** 2).sum()); y = v.sum(0); h = y[2] - y[0]
    g = np.log2(r - 1) if r > 1 else np.nan; print(f'{s:28s} | {r:6.3f} ± {se:.3f} | {g:5.2f} | {1 - h / y[0]:.3f}; {1 - h / (r - 2) / y[0] if r > 2 else np.nan:.3f}')
