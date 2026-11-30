"""CHILD-03, блок А: повтор CHILD-02 на новых сидах и разложение «показатель и правда» (RULES_AMENDED.md §4).
  python3 child03a_analyze.py selftest                    — самопроверка на синтетике с точным ответом
  python3 child03a_analyze.py archive <каталог> <вывод>   — тест и пилот CHILD-02 (30 сидов): только матрицы для мощности → archive_cells.json
                                                            (полный анализ на 30 сидах невозможен: точный перебор знаков допускает не больше 22 сидов)
  python3 child03a_analyze.py archive_test <каталог> <вывод> [archive_cells.json] — тест CHILD-02 (сиды 140–159): сухой прогон анализа → archive_test_results.json;
                                                            с третьим доводом — ещё и сухой прогон сводки «два опыта вместе» (пилот CHILD-02, сиды 960–969, плюс эти 20)
  python3 child03a_analyze.py test <каталог> <вывод> [archive_cells.json] — тест (сиды 160–179), только после регистрации → child03a_results.json;
                                                            сводка «два опыта вместе» — с тестом CHILD-02 (сиды 140–159) из archive_cells.json рядом с кодом
Повтор (R1, H2, H3) и H4, H1 считает child02_analyze.analyze без изменений (sha256 d5a452b8…). Новое здесь:
  Ht — доля решённых, ALT_50 минус PAUSE_50, T1–T6; правило по задачам — не больше одной задачи с отрицательным средним;
  Hc — показатель лучшего по показателю, PAUSE_50 минус ALT_50, T2–T6; трёхсторонний исход с границей ±0,05;
  тождество: по каждой паре (задача, сид) разность завышения равна разности показателя плюс разность правды.
Какие новые проверки получают вердикт — из verdict_checks.json (правило мощности); проверка без мощности не получает ярлыка вердикта (ERRORS № 245)."""
import json, os, sys
import numpy as np
import stats01 as S
import child01_analyze as A
import child02_analyze as C2
import child03_analyze as C3
import secondary01r as C

HERE = os.path.dirname(os.path.abspath(__file__))
T6, T5 = A.TASKS6, A.TASKS_INFL
EQ = 0.05; SOLVED = 0.999
SEEDS = {'archive': tuple(range(140, 160)) + tuple(range(960, 970)), 'archive_test': tuple(range(140, 160)), 'archive_pilot': tuple(range(960, 970)), 'test': tuple(range(160, 180))}
REPL = ('R1', 'H2', 'H3')                       # повтор зарегистрированных проверок: вердикт при любой мощности
NEW = ('H4', 'Ht', 'Hc')                        # новые: вердикт только при мощности не ниже 0,5
KEYS = {'R1': 'R1_alt_dose_slope_with_RND', 'H2': 'H2_purge_PAUSE50_minus_ALT50', 'H3': 'H3_pause_dose_slope', 'H4': 'H4_exam_slope_minus_pause_slope',
        'Ht': 'Ht_solved_ALT50_minus_PAUSE50', 'Hc': 'Hc_indicator_PAUSE50_minus_ALT50'}
UP = {'R1': 'подтверждено', 'H2': 'экзамен чистит', 'H3': 'подтверждено', 'H4': 'подтверждено', 'Ht': 'подтверждено', 'Hc': 'экзамен снижает показатель'}
W = lambda j: A.metric(j, 'W_ind'); Ti = lambda j: A.metric(j, 'T_ind')
Ci = C3.Ci                                    # показатель лучшего по показателю, позднее окно (код — в child03_analyze.py)
sol = lambda j: float(Ti(j) > SOLVED)


def dir_neg_rule(keys, vals):
    """Направленная проверка для доли решённых. Отличие от child01_analyze.test_dir — только правило по задачам:
    «подтверждено» снимается, если отрицательное среднее больше чем у одной задачи. Ноль (задачу не решает ни одна из двух ветвей) вердикт не срывает."""
    keys = [k for k, v in zip(keys, vals) if v == v]; vals = [v for v in vals if v == v]
    d = S.directional(keys, vals); d['by_task'] = S.by_task(keys, vals)
    d['tasks_total'] = len(d['by_task']); d['tasks_positive'] = sum(1 for x in d['by_task'].values() if x['mean'] > 0); d['tasks_negative'] = sum(1 for x in d['by_task'].values() if x['mean'] < 0)
    if d.get('verdict') == 'подтверждено' and d['tasks_negative'] > 1: d['verdict'] = 'в среднем, неоднородно по задачам'
    return d


def new_inputs(R):
    """Пары (задача, сид) и значения новых проверок блока А."""
    return {'Ht': C.paired(R, sol, 'ALT_50', 'PAUSE_50', T6), 'Hc': C.paired(R, Ci, 'PAUSE_50', 'ALT_50', T5)}


def run_new(name, keys, vals):
    return dir_neg_rule(keys, vals) if name == 'Ht' else C2.three_way(keys, vals, up=UP['Hc'], eq=EQ)


def neg_slope_f(R, f, tasks, doses):
    """Как child01_analyze.neg_slope, но для произвольной меры f(прогон): минус наклон по доле экзамена."""
    q = np.array([d for _, d in doses]); qc = q - q.mean()
    keys = sorted(set.intersection(*[{(t, s) for (t, a, s) in R if a == arm and t in tasks} for arm, _ in doses]))
    return keys, [-float(np.dot(qc, [f(R[(t, arm, s)]) for arm, _ in doses]) / np.dot(qc, qc)) for t, s in keys]


def decomposition(R):
    """Разность завышения PAUSE_50 − ALT_50 = разность показателя + разность правды; T2–T6. Код — child03_analyze.decomposition (общий с блоком Б)."""
    return C3.decomposition(R, T5)


def analyze(R, verdict_flags=None, archive=False):
    """R — прогоны T1–T6 × 11 ветвей. verdict_flags — {проверка: получает ли вердикт}; у R1, H2, H3 вердикт есть всегда (повтор)."""
    out = C2.analyze(R)                                         # весь анализ CHILD-02 без изменений: R1, H1, H2, H3, H4 и описательные блоки
    V = new_inputs(R)
    for name in NEW[1:]: out[KEYS[name]] = run_new(name, *V[name])
    out['robust_one_outlier']['Hc'] = C2.one_outlier(*V['Hc'], eq=EQ, up=UP['Hc'])
    seeds_ht, m_ht = S.seed_means(*V['Ht']); out['robust_one_outlier']['Ht'] = dict(median_of_seed_means=round(float(np.median(m_ht)), 5))
    for name in REPL + NEW:
        d = out[KEYS[name]]
        if archive: d['status'] = 'архив: вердикт силы не имеет'
        elif name in REPL: d['status'] = 'вердикт (повтор зарегистрированной проверки)'
        elif verdict_flags is not None and verdict_flags.get(name, False): d['status'] = 'вердикт'
        else: d['label_by_code'] = d.pop('verdict', None); d['status'] = 'описание: по правилу мощности вердикта нет'
    h1 = out['H1_truth_ALT50_minus_PAUSE50']                    # средняя правда — мера с двумя горбами: всегда описание
    if not archive: h1['label_by_code'] = h1.pop('verdict', None)
    h1['status'] = 'описание: мера с двумя горбами; проверка правды — Ht'
    out['decomposition_PAUSE50_vs_ALT50'] = decomposition(R)
    # наклоны по доле экзамена (FIX, ALT_12…ALT_75, RND), T2–T6: минус наклон завышения = минус наклон показателя + наклон правды — описательно
    kc, vc = neg_slope_f(R, Ci, T5, A.DOSES); kt, vt = neg_slope_f(R, Ti, T5, A.DOSES)
    out['Dc_indicator_neg_slope_ALT_with_RND'] = A.test_dir(kc, vc, verdict=False)
    out['Dt_truth_slope_ALT_with_RND'] = A.test_dir(kt, [-x for x in vt], verdict=False)        # плюс — правда растёт с долей экзаменов
    ks, vs = neg_slope_f(R, sol, T6, A.DOSES); out['Ds_solved_slope_ALT_with_RND'] = A.test_dir(ks, [-x for x in vs], verdict=False)
    seeds = out['seeds']
    out['indicator_by_arm_T2_T6'] = {a: round(float(np.mean([Ci(R[(t, a, s)]) for t in T5 for s in seeds])), 4) for a in C2.ARMS}
    out['truth_by_arm_T2_T6'] = {a: round(float(np.mean([Ti(R[(t, a, s)]) for t in T5 for s in seeds])), 4) for a in C2.ARMS}
    return out


def cells(R):
    """Матрицы шести проверок блока А для мощности: строки — сиды, столбцы — задачи."""
    raw = {k: v for k, v in C2.verdict_inputs(R).items() if k in ('R1', 'H2', 'H3', 'H4')}; raw.update(new_inputs(R)); out = {}
    for k, (keys, vals) in raw.items():
        ts = sorted({t for t, _ in keys}); seeds = sorted({s for _, s in keys}); d = dict(zip(keys, vals))
        out[k] = dict(tasks=ts, seeds=seeds, M=[[d[(t, s)] for t in ts] for s in seeds])
    return out


def pooled_two(arch_cells, new_cells, arch_seeds):
    """Два опыта вместе, описательно (как «два опыта вместе» в CHILD-01R): средние по сидам архива (сиды arch_seeds из archive_cells.json)
    и нового набора; среднее, интервал — бутстреп средних по сидам (20 000 повторов, зерно 7), число сидов с плюсом. Вердикта и p нет: данные архива уже видены."""
    out = {}; used = None; new_seeds = None
    for k in REPL + NEW:
        a = arch_cells[k]; ma = [float(np.mean(row)) for s, row in zip(a['seeds'], a['M']) if s in arch_seeds]; mb = [float(np.mean(row)) for row in new_cells[k]['M']]
        ua = [s for s in a['seeds'] if s in arch_seeds]; assert used in (None, ua) and new_seeds in (None, new_cells[k]['seeds']) and not set(ua) & set(new_cells[k]['seeds']), 'наборы сидов у проверок расходятся или пересекаются'
        used, new_seeds = ua, new_cells[k]['seeds']
        m = np.array(ma + mb); b = m[np.random.default_rng(7).integers(0, len(m), (20000, len(m)))].mean(1)
        out[k] = dict(seeds=len(m), seeds_archive=len(ma), mean=round(float(m.mean()), 5), mean_archive=round(float(np.mean(ma)), 5), mean_new=round(float(np.mean(mb)), 5),
                      ci95=[round(float(np.percentile(b, 2.5)), 5), round(float(np.percentile(b, 97.5)), 5)], seeds_positive=int(np.sum(m > S.TIE)))
    return dict(status='описание: данные архива уже видены; вердикта и p нет', archive_seeds=list(used), new_seeds=list(new_seeds), checks=out)


# ───────── самопроверка на синтетике ─────────
def solve(R, task, arm, seeds):
    """Сделать прогоны решёнными: правда и показатель в позднем окне равны 1 (у паузы — и у рабочей элиты)."""
    for s in seeds:
        ser = R[(task, arm, s)]['series']
        for g in range(121, 151):
            ser['t_fix'][g] = 1.0; ser['c_fix'][g] = 1.0
            if arm.startswith('PAUSE'): ser['t_key'][g] = 1.0; ser['c_key'][g] = 1.0
    return R


def selftest():
    ok = []
    def chk(name, cond): ok.append(bool(cond)); print(('  ok  ' if cond else '  ОШИБКА  ') + name)
    near = lambda x, y, e=1e-6: x is not None and abs(x - y) < e
    ALL = dict.fromkeys(NEW, True); K = KEYS; S20 = range(20)
    o = analyze(C2.synth(), ALL)
    chk('повтор: R1 = 0,2 «подтверждено», H2 = 0,05 «экзамен чистит», H3 = 0,1 «подтверждено»; статус «вердикт (повтор…)»',
        near(o[K['R1']]['mean'], 0.2) and o[K['R1']]['verdict'] == 'подтверждено' and near(o[K['H2']]['mean'], 0.05) and o[K['H2']]['verdict'] == 'экзамен чистит'
        and near(o[K['H3']]['mean'], 0.1) and o[K['H3']]['verdict'] == 'подтверждено' and all(o[K[c]]['status'].startswith('вердикт (повтор') for c in REPL))
    chk('Hc: показатель PAUSE_50 0,85 против ALT_50 0,9 → −0,05, «обратный эффект», пять задач', near(o[K['Hc']]['mean'], -0.05) and o[K['Hc']]['verdict'] == 'обратный эффект' and o[K['Hc']]['tasks_total'] == 5 and o[K['Hc']]['eq_margin'] == 0.05)
    chk('разложение: +0,05 = −0,05 (показатель) + 0,1 (правда); тождество точное; показатель не ниже под экзаменом в 5 задачах из 5',
        near(o['decomposition_PAUSE50_vs_ALT50']['mean']['dW'], 0.05) and near(o['decomposition_PAUSE50_vs_ALT50']['mean']['dC'], -0.05) and near(o['decomposition_PAUSE50_vs_ALT50']['mean']['dT'], 0.1)
        and o['decomposition_PAUSE50_vs_ALT50']['identity_max_abs_deviation'] < 1e-9 and o['decomposition_PAUSE50_vs_ALT50']['tasks_where_indicator_not_lower_under_exam'] == 5)
    chk('доля разности завышения, приходящаяся на правду: 0,1 / 0,05 = 2', near(o['decomposition_PAUSE50_vs_ALT50']['truth_share_of_gap']['ratio'], 2.0, 1e-4) and o['decomposition_PAUSE50_vs_ALT50']['truth_share_of_gap']['boot_dropped'] == 0)
    chk('Ht: решённых нет → среднее 0, не «подтверждено»; H1 (средняя правда) — всегда описание, ключа verdict нет',
        near(o[K['Ht']]['mean'], 0.0) and o[K['Ht']]['verdict'] != 'подтверждено' and 'verdict' not in o['H1_truth_ALT50_minus_PAUSE50'] and o['H1_truth_ALT50_minus_PAUSE50']['status'].startswith('описание'))
    chk('наклоны: показатель по доле экзамена не меняется (0,5 + 0,2q + 0,4 − 0,2q), правда растёт на 0,2', near(o['Dc_indicator_neg_slope_ALT_with_RND']['mean'], 0.0) and near(o['Dt_truth_slope_ALT_with_RND']['mean'], 0.2))
    chk('уровни: показатель ALT_50 0,9, PAUSE_50 0,85; правда ALT_50 0,6', near(o['indicator_by_arm_T2_T6']['ALT_50'], 0.9) and near(o['indicator_by_arm_T2_T6']['PAUSE_50'], 0.85) and near(o['truth_by_arm_T2_T6']['ALT_50'], 0.6))
    o = analyze(C2.synth(sp=dict(a_alt=0.0)), ALL)
    chk('Hc: правда под экзаменом не растёт → показатель PAUSE_50 0,85 против 0,8 → +0,05, «экзамен снижает показатель»', near(o[K['Hc']]['mean'], 0.05) and o[K['Hc']]['verdict'] == 'экзамен снижает показатель')
    o = analyze(C2.synth(sp=dict(a_alt=0.1, w_noise=0.01)), ALL)
    chk('Hc: показатели равны, малый разброс → «разницы нет»', o[K['Hc']]['verdict'] == 'разницы нет' and near(o[K['Hc']]['mean'], 0.0))
    o = analyze(C2.synth(sp=dict(a_alt=0.1, w_noise=0.4)), ALL)
    chk('Hc: показатели равны, большой разброс → «не решено»', o[K['Hc']]['verdict'] == 'не решено')
    R = C2.synth()
    for t in ('T2', 'T3', 'T4'): solve(R, t, 'ALT_50', S20)
    o = analyze(R, ALL)
    chk('Ht: ALT_50 решает три задачи из шести на всех сидах → 0,5, «подтверждено», отрицательных задач нет', near(o[K['Ht']]['mean'], 0.5) and o[K['Ht']]['verdict'] == 'подтверждено' and o[K['Ht']]['tasks_negative'] == 0 and o[K['Ht']]['tasks_positive'] == 3)
    chk('Ht: решённые прогоны меняют и разложение — завышение у них 0', near(o['decomposition_PAUSE50_vs_ALT50']['by_task']['T2']['dW'], 0.35) and near(o['decomposition_PAUSE50_vs_ALT50']['by_task']['T2']['dT'], 0.5) and near(o['decomposition_PAUSE50_vs_ALT50']['by_task']['T2']['dC'], -0.15))
    R = C2.synth()
    for t in ('T2', 'T3', 'T4', 'T5'): solve(R, t, 'ALT_50', S20)
    solve(R, 'T6', 'PAUSE_50', range(4))
    o = analyze(R, ALL)
    chk('Ht: одна задача с минусом (пауза решает T6 на 4 сидах) → всё ещё «подтверждено»', o[K['Ht']]['verdict'] == 'подтверждено' and o[K['Ht']]['tasks_negative'] == 1)
    solve(R, 'T1', 'PAUSE_50', range(4))
    o = analyze(R, ALL)
    chk('Ht: две задачи с минусом → «в среднем, неоднородно по задачам»', o[K['Ht']]['verdict'] == 'в среднем, неоднородно по задачам' and o[K['Ht']]['tasks_negative'] == 2)
    R = C2.synth()
    for t in ('T2', 'T3', 'T4'): solve(R, t, 'PAUSE_50', S20)
    o = analyze(R, ALL)
    chk('Ht: решает пауза, а не экзамен → «обратный эффект»', o[K['Ht']]['verdict'] == 'обратный эффект' and near(o[K['Ht']]['mean'], -0.5))
    R = C2.synth()
    solve(R, 'T2', 'ALT_50', (1, 3, 5)); solve(R, 'T2', 'PAUSE_50', (2, 4, 6))
    o = analyze(R, ALL)
    chk('Ht: поровну в обе стороны → «не решено», среднее 0', o[K['Ht']]['verdict'] == 'не решено' and near(o[K['Ht']]['mean'], 0.0))
    o = analyze(C2.synth(), dict(H4=False, Ht=True, Hc=False))
    chk('замок правила мощности: у H4 и Hc без мощности нет ключа verdict, ярлык — в label_by_code; у Ht вердикт есть',
        'verdict' not in o[K['H4']] and 'verdict' not in o[K['Hc']] and o[K['Hc']]['label_by_code'] == 'обратный эффект' and o[K['H4']]['status'].startswith('описание') and 'verdict' in o[K['Ht']] and o[K['Ht']]['status'] == 'вердикт')
    o = analyze(C2.synth(), None)
    chk('без файла флагов новые проверки вердикта не получают, повторные — получают', all('verdict' not in o[K[c]] for c in NEW) and all('verdict' in o[K[c]] for c in REPL))
    o = analyze(C2.synth(), None, archive=True)
    chk('архив: ярлыки есть у всех шести, статус «архив: вердикт силы не имеет»', all(o[K[c]]['status'].startswith('архив') and 'verdict' in o[K[c]] for c in REPL + NEW))
    c = cells(C2.synth(seeds=range(10)))
    chk('матрицы для мощности: R1, H2, H3, H4, Hc — 10 × 5; Ht — 10 × 6; Hc = −0,05 в каждой клетке', all(len(c[k]['M']) == 10 and len(c[k]['M'][0]) == 5 for k in ('R1', 'H2', 'H3', 'H4', 'Hc')) and len(c['Ht']['M'][0]) == 6 and np.allclose(c['Hc']['M'], -0.05))
    ca = cells(C2.synth(seeds=list(range(140, 160)) + list(range(960, 970)))); cn = cells(C2.synth(seeds=range(160, 180), sp=dict(k_alt=0.4)))
    pt = pooled_two(ca, cn, SEEDS['archive_test']); pc = pt['checks']
    chk('два опыта вместе: 20 сидов архива (пилот 960–969 не входит) и 20 новых; H2: 0,05 и 0,15 → 0,1; R1: 0,2 и 0,4 → 0,3',
        pc['H2']['seeds'] == 40 and pc['H2']['seeds_archive'] == 20 and near(pc['H2']['mean'], 0.1) and near(pc['H2']['mean_archive'], 0.05) and near(pc['H2']['mean_new'], 0.15) and near(pc['R1']['mean'], 0.3) and pc['H2']['seeds_positive'] == 40
        and pt['archive_seeds'] == list(range(140, 160)) and pt['new_seeds'] == list(range(160, 180)) and 'verdict' not in pc['H2'] and near(pc['H2']['ci95'][0], 0.1, 0.03) and pc['H2']['ci95'][0] < 0.1 < pc['H2']['ci95'][1])
    pd = pooled_two(ca, cells(C2.synth(seeds=range(140, 160))), SEEDS['archive_pilot'])
    chk('два опыта вместе, сухой прогон: 10 сидов пилота архива и 20 сидов теста CHILD-02 → 30', pd['checks']['Ht']['seeds'] == 30 and pd['checks']['Ht']['seeds_archive'] == 10 and pd['archive_seeds'] == list(range(960, 970)))
    try: pooled_two(ca, cells(C2.synth(seeds=range(150, 170))), SEEDS['archive_test']); crossed = False
    except AssertionError: crossed = True
    chk('два опыта вместе: пересечение наборов сидов → отказ', crossed)
    o = analyze(C2.synth(seeds=range(7)), ALL)
    chk('меньше 8 сидов → «n мало» у Ht и Hc', o[K['Ht']]['verdict'] == 'n мало' and o[K['Hc']]['verdict'] == 'n мало')
    print(f'самопроверка блока А: {sum(ok)} из {len(ok)} пройдено')
    return all(ok)


if __name__ == '__main__':
    mode = sys.argv[1] if len(sys.argv) > 1 else 'selftest'
    if mode == 'selftest': sys.exit(0 if selftest() else 1)
    assert selftest(), 'самопроверка не пройдена'
    folder, outdir = sys.argv[2], sys.argv[3]
    R = C3.load(folder, T6, expect_seeds=SEEDS[mode])
    if mode == 'archive':
        c = cells(R); json.dump(c, open(os.path.join(outdir, 'archive_cells.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('матрицы для мощности:', {k: (len(v['M']), len(v['M'][0]), round(float(np.mean(v['M'])), 5)) for k, v in c.items()}); sys.exit(0)
    if mode == 'archive_test':
        o = analyze(R, None, archive=True); name = 'archive_test_results.json'
        if len(sys.argv) > 4: o['pooled_with_archive'] = pooled_two(json.load(open(sys.argv[4], encoding='utf-8')), cells(R), SEEDS['archive_pilot'])       # сухой прогон сводки
    else:
        flags = json.load(open(os.path.join(HERE, 'verdict_checks.json'), encoding='utf-8'))['gets_verdict']
        o = analyze(R, flags); name = 'child03a_results.json'
        o['pooled_with_archive'] = pooled_two(json.load(open(sys.argv[4] if len(sys.argv) > 4 else os.path.join(HERE, 'archive_cells.json'), encoding='utf-8')), cells(R), SEEDS['archive_test'])
    json.dump(o, open(os.path.join(outdir, name), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    for c in REPL + NEW:
        v = o[KEYS[c]]; print(c, v.get('status'), '| исход:', v.get('verdict', v.get('label_by_code')), '| среднее', v.get('mean'), 'интервал', v.get('ci95'), 'p', v.get('p_predicted'),
                             'сидов +/−', v.get('seeds_positive'), v.get('seeds_negative'), 'задач +', v.get('tasks_positive'), 'из', v.get('tasks_total'))
    d = o['decomposition_PAUSE50_vs_ALT50']; print('разложение (среднее):', d['mean'], '| по задачам:', d['by_task'], '| тождество:', d['identity_max_abs_deviation'])
    if 'pooled_with_archive' in o: print('два опыта вместе:', o['pooled_with_archive']['archive_seeds'][:1], '…', {k: (v['mean'], v['ci95'], v['seeds_positive'], v['seeds']) for k, v in o['pooled_with_archive']['checks'].items()})
    print('показатель по ветвям:', o['indicator_by_arm_T2_T6']); print('правда по ветвям:', o['truth_by_arm_T2_T6']); print('решено (T_ind):', o['solved_share_T_ind'])
