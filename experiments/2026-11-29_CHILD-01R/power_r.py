"""CHILD-01R: мощность проверок повтора — оценка Монте-Карло до прогона.
Правило проекта с 29.11.2026: мощность считать от наименьшего интересного эффекта и разброса из архива. Архив — первый тест CHILD-01 (20 сидов, archive_seed_stats.json).
Наименьший интересный эффект — 0,05 на шкале меры (та же граница, что записана в CHILD-01 для «разницы нет»). Справочно: эффект первого теста и его половина.
Сид — единица (20 сидов); средние по сидам берутся нормальными; проверка — точная перестановка знаков из stats01.py.
  python3 power_r.py → power_r.json"""
import json, math, os
import numpy as np
import stats01 as S
H = os.path.dirname(os.path.abspath(__file__)); P = json.load(open(os.path.join(H, 'archive_seed_stats.json')))
r = np.random.default_rng(0); REPS = 2000; SESOI = 0.05
out = {'_': 'доли исходов; оценка Монте-Карло, 2000 повторов; 0,005 на сторону; разброс — из первого теста', 'sesoi': SESOI,
       'archive': {k: dict(mean=v['mean'], sd=v['sd']) for k, v in P.items() if isinstance(v, dict)}}
def sim(mu, sd, n=20):
    up = dn = 0
    for _ in range(REPS):
        pu, pd = S.signflip_p(r.normal(mu, sd, n)); up += pu <= S.ALPHA_SIDE; dn += pd <= S.ALPHA_SIDE
    return dict(confirmed=round(up / REPS, 3), reverse=round(dn / REPS, 3))
for name, key in (('P1a_dose_slope', 'P1a'), ('P1b_inner_slope', 'P1b'), ('P3_truth_ALT50_vs_NOISE50', 'P3'), ('P5_popmean_truth_ALT25_vs_FINAL25', 'P5_mT')):
    mu, sd = P[key]['mean'], P[key]['sd']
    out[name] = {'наименьший интересный эффект 0,05': sim(SESOI, sd), 'как в первом тесте': sim(mu, sd), 'половина первого теста': sim(mu / 2, sd), 'эффекта нет': sim(0.0, sd)}
def sim3(mu, sd, lim, n=20):
    c = dict(up=0, down=0, same=0, open=0)
    for _ in range(REPS):
        x = r.normal(mu, sd, n); pu, pd = S.signflip_p(x); m, h = x.mean(), 1.96 * x.std(ddof=1) / np.sqrt(n)
        if pu <= S.ALPHA_SIDE: c['up'] += 1
        elif pd <= S.ALPHA_SIDE: c['down'] += 1
        elif -lim < m - h and m + h < lim: c['same'] += 1
        else: c['open'] += 1
    return {k: round(v / REPS, 3) for k, v in c.items()}
m4, s4 = P['P4']['mean'], P['P4']['sd']
out['P4_purge_NOISE50_minus_ALT50'] = {'_': 'up — «экзамен чистит», down — «обратный эффект», same — «разницы нет» (±0,05), open — «не решено»',
    'разницы нет': sim3(0.0, s4, 0.05), 'как в первом тесте (0,021)': sim3(m4, s4, 0.05), 'половина первого теста': sim3(m4 / 2, s4, 0.05),
    'экзамен чистит на 0,05': sim3(0.05, s4, 0.05), 'обратный эффект 0,02': sim3(-0.02, s4, 0.05)}
# веса опоры по правилу проекта: log2(мощность / ложный уровень); мощность — на наименьшем интересном эффекте
w = {}
for name in ('P1a_dose_slope', 'P1b_inner_slope', 'P3_truth_ALT50_vs_NOISE50', 'P5_popmean_truth_ALT25_vs_FINAL25'):
    pw = out[name]['наименьший интересный эффект 0,05']['confirmed']
    w[name] = dict(power_at_sesoi=pw, bits_if_confirmed=round(math.log2(max(pw, 1e-6) / 0.005), 2), bits_if_undecided=round(math.log2(max(1 - pw, 1 / REPS) / 0.995), 2),      # мощность 1,000 в оценке Монте-Карло значит «не меньше 1 − 1/REPS»
                   power_as_first_test=out[name]['как в первом тесте']['confirmed'])
p4 = out['P4_purge_NOISE50_minus_ALT50']
w['P4_purge_NOISE50_minus_ALT50'] = dict(bits_no_difference=round(math.log2(p4['разницы нет']['same'] / max(p4['экзамен чистит на 0,05']['same'], 1e-6 if p4['экзамен чистит на 0,05']['same'] > 0 else 1 / REPS)), 2),
                                         bits_cleans=round(math.log2(p4['экзамен чистит на 0,05']['up'] / max(p4['разницы нет']['up'], 1 / REPS)), 2),
                                         same_if_no_difference=p4['разницы нет']['same'], same_if_cleans_0_05=p4['экзамен чистит на 0,05']['same'])
out['weights'] = w
json.dump(out, open(os.path.join(H, 'power_r.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
for k, v in out.items():
    if k not in ('_', 'archive', 'sesoi'): print(k, json.dumps(v, ensure_ascii=False))
