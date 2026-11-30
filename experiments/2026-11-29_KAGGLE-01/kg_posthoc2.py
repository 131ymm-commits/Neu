"""KAGGLE-01, пост-хок по совету 53 (не в зачёт, вердикт не меняет):
(1) различает ли зарегистрированный анализ K4 эффект 0 и 0,05 на этих данных — те же функции на K4 + 0,05 (все соревнования и без двух выбросов);
(2) соревнование 7559 против остальных по агрегатам test_results.json (шкала sigma_d, z, число команд).
  python3 kg_posthoc2.py <меры теста .json> <выход .json>"""
import json, sys
import numpy as np
import kg_verdicts as V
R = json.load(open(sys.argv[1]))
rows = [r for r in R.values() if r['block'] == 'main' and r.get('usable') and 'K1_median_z' in r]
bad = lambda r: abs(r['z_priv_median']) > 10 or abs(r['K1_median_z']) > 10
out = {}
for name, rr in (('all', rows), ('without_outliers', [r for r in rows if not bad(r)])):
    for shift in (0.0, 0.05):
        V.MEASURES['K4s'] = (lambda s: (lambda r: (None if V.k4(r) is None else V.k4(r) + s)))(shift); V.MARGIN['K4s'] = 0.05
        d = V.block(rr, 'K4s', 'upper'); out[f'{name}_shift_{shift}'] = {k: d.get(k) for k in ('verdict', 'n', 'mean', 'ci95', 'p_up')}
others = [r for k, r in R.items() if k != '7559' and r['block'] == 'main' and r.get('usable') and 'K1_median_z' in r]
q = lambda key: [round(float(np.percentile([r[key] for r in others if r.get(key) is not None], p)), 4) for p in (5, 50, 95)]
c = R.get('7559', {})
out['c7559'] = {k: c.get(k) for k in ('sigma_d', 'teams', 'teams_within', 'median_n', 'same_share', 'K1_median_z', 'z_priv_median', 'z_last_median', 'z_rand_median', 'rho')}
out['others_p5_p50_p95'] = {k: q(k) for k in ('sigma_d', 'teams_within', 'median_n', 'K1_median_z', 'z_priv_median', 'z_last_median')}
json.dump(out, open(sys.argv[2], 'w', encoding='utf-8'), ensure_ascii=False, indent=1); print(json.dumps(out, ensure_ascii=False, indent=1))
