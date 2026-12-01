"""KAGGLE-01: исходы ставок K1–K4 и T1–T11 (PREREG §4, §9) — механически, по записанным правилам. Написан во время теста,
до того как вывод теста был виден (коммит раньше коммита результатов).
  python3 kg_bets.py <вердикты теста .json> <меры теста .json> <вердикты пилота .json> <выход .json>"""
import json, sys
V, R, P = (json.load(open(f)) for f in sys.argv[1:4]); M, C = V['main'], V['community']; d = M['descriptive']
def get(b, k, f='mean'):
    x = b.get(k, {}); return x.get(f) if isinstance(x, dict) else None
pil_ci = P['main']['K1_inflation_of_chosen']['ci95']
dose = [get(d, f'z_median_n_{g}') for g in ('5_9', '10_19', '20_49', '50_plus')]
era = M.get('by_era', {}); eras = ('до 2016', '2016–2019', '2020 и позже')
main_valid = [r for r in R.values() if r.get('block') == 'main']
bets = [
    ('K1 «подтверждено»', 0.97, M['K1_inflation_of_chosen']['verdict'] == 'подтверждено'),
    ('K2 «подтверждено»', 0.94, M['K2_dose_submissions']['verdict'] == 'подтверждено'),
    ('K3 «выше нуля»', 0.85, M['K3_leaders_vs_formula']['verdict'] == 'выше нуля'),
    ('K4 «не выше границы»', 0.85, M['K4_fit_beyond_noise']['verdict'] == 'не выше границы'),
    ('T1 z_priv: верхняя граница интервала ниже нуля', 0.97, (get(d, 'z_priv_median', 'ci95') or [0, 0])[1] < 0),
    ('T2 связь z_priv с числом подач: среднее меньше нуля', 0.90, (get(d, 'K2p_spearman_zpriv_n') or 0) < 0),
    ('T3 число независимых выборов: медиана меньше 3', 0.90, (get(d, 'neff_of_median_z', 'median') or 99) < 3),
    ('T4 лучшая минус последняя: нижняя граница выше нуля', 0.97, (get(d, 'best_minus_last', 'ci95') or [0, 0])[0] > 0),
    ('T5 кривая дозы строго растёт', 0.80, all(x is not None for x in dose) and all(a < b for a, b in zip(dose, dose[1:]))),
    ('T6 среднее K1 в интервале пилота', 0.65, pil_ci[0] <= M['K1_inflation_of_chosen']['mean'] <= pil_ci[1]),
    ('T7 K1 положительно во всех трёх группах по сроку', 0.85, all(g in era and era[g]['K1'] > 0 for g in eras)),
    ('T8 Community: K1 выше нуля, нижняя граница выше нуля', 0.95, C['K1_inflation_of_chosen'].get('mean', 0) > 0 and C['K1_inflation_of_chosen'].get('ci95', [0, 0])[0] > 0),
    ('T9 Community: среднее K2 выше нуля', 0.85, C['K2_dose_submissions'].get('mean', 0) > 0),
    ('T10 доля пригодных среди основных с годными подачами не меньше 0,85', 0.85, bool(main_valid) and sum(1 for r in main_valid if r.get('usable')) / len(main_valid) >= 0.85),
    ('T11 медиана K3 меньше 0,05', 0.85, M['K3_leaders_vs_formula'].get('median', 1) < 0.05),
]
out = dict(bets=[dict(id=b, p=p, outcome=int(bool(o))) for b, p, o in bets], pilot_K1_ci=pil_ci, dose=dose,
           main_valid=len(main_valid), main_usable=sum(1 for r in main_valid if r.get('usable')))
n = len(bets); out['summary'] = dict(n=n, came_true=sum(b['outcome'] for b in out['bets']), brier=round(sum((b['p'] - b['outcome']) ** 2 for b in out['bets']) / n, 3),
                                     right_side=sum(1 for b in out['bets'] if (b['p'] > 0.5) == bool(b['outcome'])), mean_probability=round(sum(b['p'] for b in out['bets']) / n, 3))
json.dump(out, open(sys.argv[4], 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
for b in out['bets']: print(b['outcome'], b['p'], b['id'])
print(out['summary'])
