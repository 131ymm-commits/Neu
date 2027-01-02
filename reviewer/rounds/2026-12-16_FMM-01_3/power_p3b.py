"""FMM-01 р3 проверяющего: грубая мощность повторного сравнения «наш код против KM 2023» по разбросу пилота П3б (4 + 4 прогона на формат;
приближение нормальным, α = 0,05 двусторонний, мощность 0,8: n на ветвь = 2·(z₀.₉₇₅ + z₀.₈)²·σ²/δ²). σ² — объединённая дисперсия пилота
(6 степеней свободы — оценка сама очень неточна). Запуск: PYTHONDONTWRITEBYTECODE=1 python3 power_p3b.py"""
import json, math, os, statistics as st
d = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'stats_p3b.json'))); z = 1.959964 + 0.841621; out = {}
for f in ('444', '445', '555'):
    a, b = d[f]['ours'], d[f]['KM']; s2 = (st.variance(a) + st.variance(b)) / 2
    out[f] = {'sd_ours': round(st.stdev(a), 2), 'sd_km': round(st.stdev(b), 2), 'pooled_var': round(s2, 3),
              'n_per_arm': {str(dl): (math.ceil(2 * z * z * s2 / dl ** 2) if s2 > 0 else None) for dl in (1, 2, abs(d[f]['mean_diff_ours_minus_KM']) or 1)}}
json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'power_p3b.json'), 'w'), ensure_ascii=False, indent=1); print(json.dumps(out, ensure_ascii=False))
