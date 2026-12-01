"""KAGGLE-01, пост-хок (после вердикта; вердикт не меняет): чувствительность средних к выбросам.
В тесте у двух соревнований основного блока |z_priv| > 10 (следующее по модулю — 1,22), они тянут средние K4 и кривой дозы.
Здесь — те же функции вердикта (kg_verdicts.block) без соревнований с |z_priv| > 10 или |K1| > 10, медианы и кривая дозы по медианам.
Порог 10 выбран после данных; любой порог от 2 до 12 отбирает те же два соревнования.
  python3 kg_posthoc.py <меры теста .json> <выход .json>"""
import json, sys
import numpy as np
import kg_verdicts as V
R = json.load(open(sys.argv[1]))
rows = {b: [r for r in R.values() if r['block'] == b and r.get('usable') and 'K1_median_z' in r] for b in ('main', 'community')}
bad = lambda r: abs(r['z_priv_median']) > 10 or abs(r['K1_median_z']) > 10
out = {}
for b, rr in rows.items():
    keep = [r for r in rr if not bad(r)]; o = dict(competitions=len(rr), excluded=len(rr) - len(keep), excluded_ids=sorted(k for k, r in R.items() if r in rr and bad(r)))
    for key, kind, name in (('K1', 'dir', 'K1_inflation_of_chosen'), ('K2', 'dir', 'K2_dose_submissions'), ('K3', 'three', 'K3_leaders_vs_formula'), ('K4', 'upper', 'K4_fit_beyond_noise')):
        d = V.block(keep, key, kind); o[name] = {k: d.get(k) for k in ('verdict', 'n', 'mean', 'median', 'ci95', 'p_up', 'p_down')}
        allv = [V.MEASURES[key](r) for r in rr]; allv = [x for x in allv if x is not None and x == x]
        o[name]['median_all'] = round(float(np.median(allv)), 5)
    for k in ('z_priv_median', 'z_median_n_5_9', 'z_median_n_10_19', 'z_median_n_20_49', 'z_median_n_50_plus'):
        v = np.array([r[k] for r in keep if r.get(k) is not None]); va = np.array([r[k] for r in rr if r.get(k) is not None])
        o[k] = dict(n=int(len(v)), mean_without=round(float(v.mean()), 4), median_without=round(float(np.median(v)), 4), median_all=round(float(np.median(va)), 4))
    dose = [o[f'z_median_n_{g}']['median_all'] for g in ('5_9', '10_19', '20_49', '50_plus')]
    o['T5_by_medians_strictly_increasing'] = all(a < c for a, c in zip(dose, dose[1:]))
    out[b] = o
json.dump(out, open(sys.argv[2], 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
for b, o in out.items():
    print(b, 'исключено', o['excluded'], o['excluded_ids'])
    for name in ('K1_inflation_of_chosen', 'K2_dose_submissions', 'K3_leaders_vs_formula', 'K4_fit_beyond_noise'): print('  ', name, o[name])
    print('   T5 по медианам:', o['T5_by_medians_strictly_increasing'])
