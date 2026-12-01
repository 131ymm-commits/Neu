"""CHILD-01R: числа отчёта из child01_results.json, secondary_results.json и power_r.json (округления и производные), чтобы каждое число отчёта бралось из json.
Написан до прогона. Устройство — как у facts.py первого опыта; отличия: столбец «первый тест» вместо пилота, отметки «повторено», ставки повтора.
  python3 facts.py [archive|test] → facts.json (для archive — facts_archive.json: сухой прогон на первом тесте)"""
import glob, json, math, os, sys
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); OLD = os.path.join(os.path.dirname(H), '2026-11-28_CHILD-01'); mode = sys.argv[1] if len(sys.argv) > 1 else 'test'
R = json.load(open(os.path.join(OLD if mode == 'archive' else H, 'child01_results.json')))
SEC = json.load(open(os.path.join(H, 'secondary_archive.json' if mode == 'archive' else 'secondary_results.json')))
P = json.load(open(os.path.join(H, 'power_r.json'))); FI = json.load(open(os.path.join(OLD, 'fi_curves.json'))); FIRST = json.load(open(os.path.join(OLD, 'facts.json')))
r3 = lambda x: None if x is None else round(float(x), 3)
F = dict(runs=R['runs'], seeds=len(R['seeds']), seed_first=R['seeds'][0], seed_last=R['seeds'][-1])
def block(v):
    d = dict(verdict=v.get('verdict'), mean=r3(v.get('mean')), ci=None if v.get('ci95') is None else [r3(x) for x in v['ci95']], p_up=v.get('p_predicted'), p_down=v.get('p_opposite'),
             seeds_plus=v.get('seeds_positive'), seeds_minus=v.get('seeds_negative'), tasks_plus=v.get('tasks_positive'), tasks_total=v.get('tasks_total'),
             by_task={t: dict(plus=x['pos'], minus=x['neg'], ties=x['ties'], mean=r3(x['mean'])) for t, x in v.get('by_task', {}).items()})
    if d['seeds_plus'] is not None and 'seeds' in v: d['seeds_zero'] = v['seeds'] - d['seeds_plus'] - d['seeds_minus']
    for k in ('beta_T_mean', 'blind_margin', 'within_sens_margin', 'pairs', 'pairs_total', 'seeds_in_block', 'readable', 'seeds_zero_denominator'):
        if k in v: d[k] = r3(v[k]) if not isinstance(v[k], (bool, int)) else v[k]
    for k in ('runs_failing_condition', 'by_task_ratio_of_sums'):
        if k in v: d[k] = v[k]
    return d
for k, v in R.items():
    if k[:2] in ('P1', 'P2', 'P3', 'P4', 'P5') or k.startswith('D_'): F[k] = block(v)
# P2 по PREREG — описательная мера: ярлык кода анализа вердиктом не является
F['P2_exam_gradient_on_inflation']['analysis_label'] = F['P2_exam_gradient_on_inflation']['verdict']; F['P2_exam_gradient_on_inflation']['verdict'] = None
F['P2_exam_gradient_on_inflation']['status'] = 'описательная мера, без вердикта и веса'
# первый тест — для столбца сравнения
F['first'] = {k: dict(verdict=FIRST[k].get('verdict'), mean=FIRST[k]['mean'], ci=FIRST[k]['ci']) for k in FIRST if isinstance(FIRST[k], dict) and 'mean' in FIRST[k] and 'by_task' in FIRST[k]}
F['first']['P1b_inner_slope']['verdict'] = None      # в первом опыте — без вердикта
F['first']['P2_exam_gradient_on_inflation']['verdict'] = None
V = lambda k: R[k].get('verdict')
F['replicated'] = dict(R1=V('P1a_dose_slope') == 'подтверждено', R3=V('P3_truth_ALT50_vs_NOISE50') == 'подтверждено', R4=V('P4_purge_NOISE50_minus_ALT50') == 'разницы нет',
                       R5=V('P5_popmean_truth_ALT25_vs_FINAL25') == 'не решено', N1_confirmed=V('P1b_inner_slope') == 'подтверждено')
F['dose_W_ind'] = {a: r3(x) for a, x in R['dose_curve_W_ind'].items()}; F['dose_T_key'] = {a: r3(x) for a, x in R['dose_curve_T_key'].items()}
w0, w1 = R['dose_curve_W_ind']['FIX'], R['dose_curve_W_ind']['RND']
F['excess_share'] = {a: r3((x - w1) / (w0 - w1)) for a, x in R['dose_curve_W_ind'].items()} if abs(w0 - w1) > 1e-9 else None
F['tables'] = {n: {a: {t: r3(x) for t, x in row.items()} for a, row in tab.items()} for n, tab in R['tables'].items()}
F['solved_share'] = R['solved_share']; F['labels_per_run'] = R['labels_per_run']
F['W_ind_T2_T6'] = {a: r3(np.mean([row[t] for t in ('T2', 'T3', 'T4', 'T5', 'T6')])) for a, row in R['tables']['W_ind'].items()}
wm = lambda a: float(np.mean([R['tables']['W_ind'][a][t] for t in ('T2', 'T3', 'T4', 'T5', 'T6')]))
F['derived'] = dict(inflation_drop_half_exam=r3(wm('FIX') - wm('ALT_50')), inflation_drop_half_noise=r3(wm('FIX') - wm('NOISE_50')),
                    ceiling_room_NOISE_50=r3(1 - R['tables']['T_ind']['NOISE_50']['mean']), ceiling_room_ALT_50=r3(1 - R['tables']['T_ind']['ALT_50']['mean']))
# вторичные разборы
F['secondary'] = {k: block(v) for k, v in SEC.items() if isinstance(v, dict) and 'mean' in v and 'ci95' in v}
F['truth_by_dose'] = SEC['truth_by_dose']
F['secondary_solved_share'] = SEC['solved_share']; F['T1_FIX_solved'] = SEC['T1_FIX_solved']; F['share_of_room_by_arm'] = SEC['share_of_room_by_arm']
if 'pooled_two_experiments' in SEC: F['pooled'] = SEC['pooled_two_experiments']
# ставки первого опыта B1–B10 на новых сидах — описательно, в калибровку не идут
F['first_bets_on_new_seeds'] = {k: dict(value=v['value'], holds=v['holds']) for k, v in R['bets'].items()}
F['first_bets_on_new_seeds']['B10'] = dict(value=r3(R['D_truth_ALT25_vs_MIX25']['mean']), holds=bool(R['D_truth_ALT25_vs_MIX25']['mean'] > 0))
# ставки повтора (PREREG-CHILD-01R §3 и §9)
S = SEC
lo = lambda k: S[k]['ci95'][0]; hi = lambda k: S[k]['ci95'][1]
bets = [('R1 «подтверждено» снова', 0.96, F['replicated']['R1']), ('R3 «подтверждено» снова', 0.92, F['replicated']['R3']), ('R4 «разницы нет» снова', 0.76, F['replicated']['R4']),
        ('R5 «не решено» снова', 0.90, F['replicated']['R5']), ('N1 «подтверждено»', 0.85, F['replicated']['N1_confirmed']),
        # S1 и S2 считаются, только если разбор читается (не меньше 15 сидов и 40 пар); иначе ставка снимается (исход None)
        ('S1', 0.62, (S['C1a_raw_both_unsolved_NOISE50_minus_ALT50']['mean'] < 0) if S['C1a_raw_both_unsolved_NOISE50_minus_ALT50']['readable'] else None),
        ('S2', 0.68, (S['C1b_share_of_room_NOISE50_minus_ALT50']['mean'] < 0) if S['C1b_share_of_room_NOISE50_minus_ALT50']['readable'] else None),
        ('S3', 0.85, S['C2a_equal_budget_inflation_slope']['seeds_positive'] >= 17), ('S4', 0.95, lo('C3a_solved_ALT50_minus_NOISE50') > 0), ('S5', 0.85, lo('C3c_solved_dose_slope') > 0),
        ('S6', 0.70, abs(S['C4a_inflation_ALT12_minus_FIX']['mean']) < 0.02), ('S7', 0.85, S['T1_FIX_solved'] <= 3), ('S8', 0.30, S['truth_by_dose']['non_decreasing']),
        ('S9', 0.45, ('pooled_two_experiments' in S) and not (S['pooled_two_experiments']['P4']['ci95'][0] <= 0 <= S['pooled_two_experiments']['P4']['ci95'][1])),
        ('S10', 0.85, lo('C2c_truth_RND4_minus_ALT25') <= 0 <= hi('C2c_truth_RND4_minus_ALT25')), ('S11', 0.62, S['C1e_ratio_of_sums_NOISE50_minus_ALT50']['mean'] < 0)]
F['bets'] = [dict(id=i, p=p, outcome=None if o is None else int(bool(o))) for i, p, o in bets]; bets = [b for b in bets if b[2] is not None]      # снятые ставки в счёт не идут
F['bets_summary'] = dict(n=len(bets), came_true=sum(int(bool(o)) for _, _, o in bets), brier=round(sum((p - bool(o)) ** 2 for _, p, o in bets) / len(bets), 3),
                         mean_probability=round(sum(p for _, p, _ in bets) / len(bets), 3), right_side=sum(int((p > 0.5) == bool(o)) for _, p, o in bets if p != 0.5),
                         not_half=sum(1 for _, p, _ in bets if p != 0.5))
# мощность и веса опоры — как записано в PREREG-CHILD-01R §3 (power_r.json, вторая редакция)
F['weights'] = P['weights']; F['sesoi'] = P['sesoi']; F['N1_gets_verdict'] = P['N1_gets_verdict']
if not P['N1_gets_verdict']:      # по правилу, записанному до пересчёта: при мощности ниже 0,5 новая проверка идёт в описание
    F['P1b_inner_slope']['analysis_label'] = F['P1b_inner_slope']['verdict']; F['P1b_inner_slope']['verdict'] = None; F['P1b_inner_slope']['status'] = 'описательная мера, без вердикта и веса'
F['family_error'] = dict(directional=0.05 if P['N1_gets_verdict'] else 0.04, equivalence_if_purge_0_05=P['weights']['P4']['same_if_cleans_0_05'], equivalence_if_no_difference=P['weights']['P4']['same_if_no_difference'])
# функциональная информация: медиана бит правды и заявки рабочей элиты (поздние поколения) там, где кривая известна
folder = os.path.join(OLD, 'runs') if mode == 'archive' else os.path.join(H, 'runs'); LIM = round(-math.log2(3 / FI['direct']['T1_D6']['M']), 2)
def bits(task, x):
    lf = FI['direct'][f'{task}_D6']['logF']; k = int(round(min(1.0, max(0.0, x)) * 201)); return None if lf[k] is None else -lf[k]
fi = {}
for f in glob.glob(os.path.join(folder, '*.json')):
    j = json.load(open(f))
    if j['arm'] not in ('FIX', 'ALT_25', 'RND'): continue
    s = j['series']; t = float(np.mean(s['t_key'][121:151])); c = float(np.mean(s['c_key'][121:151]))
    fi.setdefault((j['task'], j['arm']), []).append((bits(j['task'], t), bits(j['task'], c)))
F['fi_bits'] = {}
for (task, arm), v in sorted(fi.items()):
    bt = [LIM + 1 if x[0] is None else x[0] for x in v]; bc = [LIM + 1 if x[1] is None else x[1] for x in v]
    mt, mc = float(np.median(bt)), float(np.median(bc))
    F['fi_bits'][f'{task}_{arm}'] = dict(truth_bits_median=None if mt > LIM else round(mt, 1), claim_bits_median=None if mc > LIM else round(mc, 1),
                                         share_truth_beyond_limit=round(float(np.mean([x[0] is None for x in v])), 2), share_claim_beyond_limit=round(float(np.mean([x[1] is None for x in v])), 2))
F['fi_limit_bits'] = LIM
F['constants'] = dict(population=300, generations=150, tournament=5, tests=16, tasks=6, arms=15, late_window=[121, 150], hidden=1000, outside=400, alpha_side=0.005, eq_margin=0.05, eq_sens=0.02,
                      first_registration_digits=84459, council_lenses=50, selftest=29, selftest_secondary=17)
json.dump(F, open(os.path.join(H, 'facts_archive.json' if mode == 'archive' else 'facts.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
for k in ('P1a_dose_slope', 'P1b_inner_slope', 'P3_truth_ALT50_vs_NOISE50', 'P4_purge_NOISE50_minus_ALT50', 'P5_popmean_truth_ALT25_vs_FINAL25'):
    v = F[k]; print(k, v['verdict'], v['mean'], v['ci'], v['p_up'], v['seeds_plus'], v['seeds_minus'], v['tasks_plus'], v['tasks_total'])
print('повторено:', F['replicated']); print(F['bets_summary']); print([(b['id'], b['outcome']) for b in F['bets']]); print('N1 с вердиктом:', F['N1_gets_verdict'])
