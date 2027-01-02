"""FMM-01 р3 проверяющего: цена одного успеха П1 (3×3×3 до 23) без перезапусков и с перезапуском через c flip, по путям пилота
(_tmp/out/fmm_p1/p1.json; описательно — c выбрано на тех же данных, оценка оптимистична). Запуск: PYTHONDONTWRITEBYTECODE=1 python3 restart_p1.py"""
import json, os
HERE = os.path.dirname(os.path.abspath(__file__)); p1 = json.load(open(os.path.join(HERE, '_tmp', 'out', 'fmm_p1', 'p1.json'))); res = {}
for w in (1, 0):
    v = [r for r in p1['runs'] if r['walk'] == w]
    X = [r['iters_to_23'] if r['iters_to_23'] is not None else float('inf') for r in v]; F = [r['summary']['flips'] for r in v]
    res[f'walk{w}'] = {'no_restart_flips_per_success': round(sum(F) / sum(1 for x in X if x < float('inf')))}
    for c in (10**5, 2 * 10**5, 5 * 10**5, 10**6):
        ok = sum(1 for x in X if x <= c); cost = sum(min(x, c) for x in X)
        res[f'walk{w}'][f'restart_{c}'] = round(cost / ok) if ok else None
    print(w, res[f'walk{w}'])
json.dump(res, open(os.path.join(HERE, 'restart_p1.json'), 'w'), ensure_ascii=False, indent=1)
