"""CHILD-01R: величины первого теста (CHILD-01, сиды 100–119) по сидам — архив для расчёта мощности повтора и для сухого прогона вторичных разборов.
Читает сырые прогоны первого опыта; сиды 100–119 в повтор не входят.
  python3 archive_stats.py → archive_seed_stats.json"""
import json, os
import numpy as np
import child01_analyze as A
import stats01 as S
H = os.path.dirname(os.path.abspath(__file__)); ARCH = os.path.join(os.path.dirname(H), '2026-11-28_CHILD-01', 'runs')
R = A.load(ARCH, expect_seeds=tuple(range(100, 120)))
T5, T6 = A.TASKS_INFL, A.TASKS6
def per_seed(keys, vals):
    seeds, m = S.seed_means(keys, vals)
    return dict(seeds=len(m), mean=round(float(m.mean()), 5), sd=round(float(m.std(ddof=1)), 5), values=[round(float(x), 5) for x in m],
                by_task={t: round(float(np.mean([v for k, v in zip(keys, vals) if k[0] == t])), 5) for t in sorted({k[0] for k in keys})})
out = dict(note='первый тест CHILD-01, сиды 100–119: средние по сидам (единица проверки) и разброс между сидами', runs=len(R))
out['P1a'] = per_seed(*A.neg_slope(R, 'W_ind', T5))
out['P1b'] = per_seed(*A.neg_slope(R, 'W_ind', T5, [(a, q) for a, q in A.DOSES if a in A.INNER]))
out['P3'] = per_seed(*A.diff(R, 'T_ind', 'ALT_50', 'NOISE_50', T6))
out['P4'] = per_seed(*A.diff(R, 'W_ind', 'NOISE_50', 'ALT_50', T5))
out['P5_mT'] = per_seed(*A.diff(R, 'mT', 'ALT_25', 'FINAL_25', T6))
kf = sorted((t, s) for (t, a, s) in R if a == 'FIX' and t in T5)
out['P2_bI'] = per_seed(kf, [A.metric(R[(t, 'FIX', s)], 'bI') for t, s in kf]); out['P2_bT'] = per_seed(kf, [A.metric(R[(t, 'FIX', s)], 'bT') for t, s in kf])
json.dump(out, open(os.path.join(H, 'archive_seed_stats.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
for k, v in out.items():
    if isinstance(v, dict): print(k, 'среднее', v['mean'], 'разброс', v['sd'], 'отношение', round(v['mean'] / v['sd'] * np.sqrt(v['seeds']), 2))
