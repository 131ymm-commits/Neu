"""CHILD-03 (О6c «задачи без потолка»): анализ прогонов.
  python3 child03_analyze.py selftest                              — самопроверка на синтетике с точным ответом
  python3 child03_analyze.py pilot <каталог> <вывод> <tasks.json>  — пилот (сиды 970–979) → pilot_results.json и pilot_cells.json
  python3 child03_analyze.py test <каталог> <вывод>                — тест (сиды 160–179), только после регистрации → child03_results.json
Это блок Б опыта (новые задачи T7–T9; RULES_AMENDED.md §3–4): задачи — из tasks_selected.json, ключ block_b. Какие проверки получают вердикт —
из verdict_checks.json (правило мощности): проверка без мощности не получает ярлыка вердикта в json (замок ERRORS № 245 ветки cool-noether).
Меры, разности, наклоны и проверка направления — функции child01_analyze.py (sha256 7daf3c43…); трёхсторонний исход, разность наклонов и проверка
на один выброс — функции child02_analyze.py (sha256 d5a452b8…), без изменений.
Единица проверки — сид; точная перестановка знаков полным перебором; 0,005 на сторону (stats01.py)."""
import glob, json, os, sys
import numpy as np
import stats01 as S
import child01_analyze as A
import child02_analyze as C2
import secondary01r as C
from child03 import parse_arm, GENS

HERE = os.path.dirname(os.path.abspath(__file__))
ARMS = C2.ARMS; D_ALT, D_PAUSE = C2.D_ALT, C2.D_PAUSE
EQ = 0.05                       # граница «разницы нет» у H2c и H4c; она же наименьший интересный эффект (RULES_BEFORE_DATA.md §5)
SOLVED = 0.999
TOP = 0.99                      # «показатель у верха»: описательный блок top_check (совет 81, п. 20)
MAX_ALL, MAX_ARM = 0.05, 0.1    # правило «задачу не решают» (RULES_BEFORE_DATA.md §2)
SEEDS = {'pilot': tuple(range(970, 980)), 'test': tuple(range(160, 180))}
CHECKS = ('R1c', 'H2c', 'H3c', 'H4c')
KEYS = {'R1c': 'R1c_alt_dose_slope_with_RND', 'H2c': 'H2c_purge_PAUSE50_minus_ALT50', 'H3c': 'H3c_pause_dose_slope', 'H4c': 'H4c_exam_slope_minus_pause_slope'}
THREE = {'H2c': 'экзамен чистит', 'H4c': 'подтверждено'}      # трёхсторонние проверки и имя их положительного исхода
W = lambda j: A.metric(j, 'W_ind'); Ti = lambda j: A.metric(j, 'T_ind')
Ci = lambda j: A.win(np.asarray(j['series']['c_fix'], float), *A.LATE)          # показатель лучшего по показателю, позднее окно


def load(folder, tasks, expect_seeds=None):
    """Как child02_analyze.load, но набор задач задаётся; лишние задачи в каталоге (пилот шире отбора) пропускаются."""
    R = {}
    for f in sorted(glob.glob(os.path.join(folder, '*.json'))):
        j = json.load(open(f)); k = (j['task'], j['arm'], j['seed'])
        if j['task'] not in tasks: continue
        assert os.path.basename(f)[:-5] == f"{j['task']}_{j['arm']}_s{j['seed']}", f'{f}: имя и поля не совпадают'
        assert all(len(j['series'][s]) == GENS + 1 for s in A.SERIES), f'{f}: длина рядов'
        assert len(j['kinds']) == GENS + 1 and j['spec'] == parse_arm(j['arm']), f'{f}: расписание'
        sp = j['spec']
        for g in range(GENS):
            assert j['kinds'][g] == C2.want_kind(g, sp), f'{f}: поколение {g}: {j["kinds"][g]} вместо {C2.want_kind(g, sp)}'
        assert all(np.isfinite(j['series'][s]).all() for s in A.SERIES), f'{f}: не число'
        if sp['kind'] == 'PAUSE':
            s = j['series']; z = [g for g in range(GENS + 1) if j['kinds'][g] == 'Z']
            assert z and all(s['c_key'][g] == s['c_fix'][g] and s['t_key'][g] == s['t_fix'][g] for g in z), f'{f}: в паузе элита не лучший по показателю'
            assert j['labels_total'] == 0, f'{f}: у паузы есть метки экзамена'
        R[k] = j
    if expect_seeds is not None:
        want = {(t, a, s) for t in tasks for a in ARMS for s in expect_seeds}
        assert set(R) == want, f'{folder}: прогонов {len(R)}, ждали {len(want)}; нет: {sorted(want - set(R))[:5]}; лишние: {sorted(set(R) - want)[:5]}'
        assert len({j['code'] for j in R.values()}) == 1, 'прогоны сделаны разными версиями кода'
    return R


def verdict_inputs(R, tasks):
    """Пары (задача, сид) и значения четырёх проверок — один источник для анализа, мощности и проверки на выброс."""
    return {'R1c': A.neg_slope(R, 'W_ind', tasks), 'H2c': A.diff(R, 'W_ind', 'PAUSE_50', 'ALT_50', tasks),
            'H3c': A.neg_slope(R, 'W_ind', tasks, D_PAUSE), 'H4c': C2.slope_diff(R, 'W_ind', tasks)}


def run_check(name, keys, vals):
    return C2.three_way(keys, vals, up=THREE[name], eq=EQ) if name in THREE else A.test_dir(keys, vals)


def solved_table(R, tasks):
    """Проверка условия «задачу не решают» на этих прогонах: доля решённых по задачам и ветвям и флаг правила §2."""
    out = {}
    for t in tasks:
        by = {a: float(np.mean([Ti(R[k]) > SOLVED for k in R if k[0] == t and k[1] == a])) for a in ARMS if any(k[0] == t and k[1] == a for k in R)}
        allr = float(np.mean([Ti(R[k]) > SOLVED for k in R if k[0] == t])); worst = max(by, key=by.get)
        out[t] = dict(solved_all=round(allr, 4), solved_max_arm=round(by[worst], 4), worst_arm=worst, by_arm={a: round(v, 4) for a, v in by.items()},
                      truth_max_run=round(float(max(Ti(R[k]) for k in R if k[0] == t)), 4), not_solved=bool(allr <= MAX_ALL and by[worst] <= MAX_ARM))
    return out


def pause_share_of_exam(R, tasks):
    """D8c: какую долю эффекта экзамена при доле 1/2 даёт пауза — (W(FIX) − W(PAUSE_50)) / (W(FIX) − W(ALT_50)); формулы как у D8 в CHILD-02.
    Отношение средних по сидам; интервал — бутстреп сидов: 20 000 повторов, зерно 11, процентили 2,5 и 97,5. Описательно."""
    seeds = sorted({k[2] for k in R})
    num = np.array([np.mean([W(R[(t, 'FIX', s)]) - W(R[(t, 'PAUSE_50', s)]) for t in tasks]) for s in seeds])
    den = np.array([np.mean([W(R[(t, 'FIX', s)]) - W(R[(t, 'ALT_50', s)]) for t in tasks]) for s in seeds])
    est = float(num.mean() / den.mean()) if abs(den.mean()) > 1e-9 else None
    idx = np.random.default_rng(11).integers(0, len(seeds), (20000, len(seeds)))
    nm, dm = num[idx].mean(1), den[idx].mean(1); ok = np.abs(dm) > 1e-9; r = nm[ok] / dm[ok]
    ci = [round(float(np.percentile(r, 2.5)), 5), round(float(np.percentile(r, 97.5)), 5)] if len(r) else None
    return dict(ratio=None if est is None else round(est, 5), ci95=ci, pause_effect_mean=round(float(num.mean()), 5), exam_effect_mean=round(float(den.mean()), 5),
                boot_dropped=int((~ok).sum()), seeds=len(seeds))


def decomposition(R, tasks):
    """Разность завышения PAUSE_50 − ALT_50 = разность показателя (PAUSE_50 − ALT_50) + разность правды (ALT_50 − PAUSE_50) на заданных задачах.
    Тождество проверяется по каждой паре (задача, сид); наибольшее отклонение пишется в вывод. Описательно; один код для блоков А (T2–T6) и Б (T7–T9)."""
    tasks = tuple(tasks)
    kW, vW = C.paired(R, W, 'PAUSE_50', 'ALT_50', tasks); kC, vC = C.paired(R, Ci, 'PAUSE_50', 'ALT_50', tasks); kT, vT = C.paired(R, Ti, 'ALT_50', 'PAUSE_50', tasks)
    assert kW == kC == kT
    dev = max(abs(w - (c + t)) for w, c, t in zip(vW, vC, vT)); assert dev < 1e-9, f'тождество нарушено: {dev}'
    m = lambda v: round(float(S.seed_means(kW, v)[1].mean()), 5)
    by = {t: dict(dW=round(float(np.mean([x for k, x in zip(kW, vW) if k[0] == t])), 5), dC=round(float(np.mean([x for k, x in zip(kW, vC) if k[0] == t])), 5),
                  dT=round(float(np.mean([x for k, x in zip(kW, vT) if k[0] == t])), 5)) for t in tasks}
    sW, sT = S.seed_means(kW, vW)[1], S.seed_means(kW, vT)[1]                                   # доля разности завышения, приходящаяся на правду: отношение средних по сидам
    idx = np.random.default_rng(11).integers(0, len(sW), (20000, len(sW))); bw, bt = sW[idx].mean(1), sT[idx].mean(1); okb = np.abs(bw) > 1e-9; rr = bt[okb] / bw[okb]
    share = dict(ratio=round(float(sT.mean() / sW.mean()), 5) if abs(sW.mean()) > 1e-9 else None, boot_dropped=int((~okb).sum()),
                 ci95=[round(float(np.percentile(rr, 2.5)), 5), round(float(np.percentile(rr, 97.5)), 5)] if len(rr) else None)
    return dict(identity_max_abs_deviation=float(dev), tasks=list(tasks), mean=dict(dW=m(vW), dC=m(vC), dT=m(vT)), by_task=by, truth_share_of_gap=share,
                dC_indicator_PAUSE50_minus_ALT50=A.test_dir(kC, vC, verdict=False), dT_truth_ALT50_minus_PAUSE50=A.test_dir(kT, vT, verdict=False),
                tasks_where_indicator_not_lower_under_exam=sum(1 for t in tasks if by[t]['dC'] <= 0))


def top_check(R, tasks):
    """Описательно (совет 81, п. 20): насколько прогоны блока близки к верху шкалы. По задаче: доля прогонов, где показатель лучшего в позднем окне не ниже 0,99
    (все ветви вместе и по ветвям); наибольший показатель и наибольшая правда прогона; расстояние от средней правды ALT_50 и PAUSE_50 до наибольшей достигнутой."""
    out = {}
    for t in tasks:
        runs = [k for k in R if k[0] == t]; ci = {k: Ci(R[k]) for k in runs}; ti = {k: Ti(R[k]) for k in runs}; tmax = max(ti.values())
        mt = {a: float(np.mean([ti[k] for k in runs if k[1] == a])) for a in ('ALT_50', 'PAUSE_50')}
        out[t] = dict(indicator_top_share_all=round(float(np.mean([v >= TOP for v in ci.values()])), 4),
                      indicator_top_share_by_arm={a: round(float(np.mean([ci[k] >= TOP for k in runs if k[1] == a])), 4) for a in ARMS if any(k[1] == a for k in runs)},
                      indicator_max_run=round(float(max(ci.values())), 4), truth_max_run=round(float(tmax), 4), truth_gap_to_max={a: round(float(tmax - mt[a]), 4) for a in mt})
    return out


def cell_means(R, name, tasks):
    out = {}
    for a in ARMS:
        row = {t: round(float(np.mean([A.metric(R[k], name) for k in R if k[0] == t and k[1] == a])), 4) for t in tasks if any(k[0] == t and k[1] == a for k in R)}
        if row: out[a] = dict(row, mean=round(float(np.mean(list(row.values()))), 4))
    return out


def analyze(R, tasks, verdict_flags=None, pilot=False):
    """verdict_flags: {проверка: получает ли вердикт по правилу мощности}. None — флагов ещё нет (пилот до мощности)."""
    tasks = tuple(tasks)
    out = dict(alpha_side=S.ALPHA_SIDE, late=A.LATE, eq_margin=EQ, tasks=list(tasks), runs=len(R), seeds=sorted({k[2] for k in R}))
    V = verdict_inputs(R, tasks); out['robust_one_outlier'] = {}
    for name in CHECKS:
        d = run_check(name, *V[name])
        if pilot: d['status'] = 'пилот: вердикт силы не имеет'
        elif verdict_flags is None or not verdict_flags.get(name, False):
            d['label_by_code'] = d.pop('verdict', None); d['status'] = 'описание: по правилу мощности вердикта нет'
        else: d['status'] = 'вердикт'
        out[KEYS[name]] = d
        out['robust_one_outlier'][name] = (C2.one_outlier(*V[name], eq=EQ, up=THREE[name]) if name in THREE else C2.one_outlier(*V[name]))
    out['not_solved_check'] = solved_table(R, tasks)
    out['all_tasks_not_solved'] = bool(all(v['not_solved'] for v in out['not_solved_check'].values()))
    # ── описательно, без вердикта ──
    out['D1c_alt_dose_slope_no_RND'] = A.test_dir(*A.neg_slope(R, 'W_ind', tasks, D_ALT), verdict=False)
    out['D8c_pause_share_of_exam_effect_at_half'] = pause_share_of_exam(R, tasks)
    out['D9a_exam_effect_FIX_minus_ALT50'] = A.test_dir(*A.diff(R, 'W_ind', 'FIX', 'ALT_50', tasks), verdict=False)
    out['D9b_pause_effect_FIX_minus_PAUSE50'] = A.test_dir(*A.diff(R, 'W_ind', 'FIX', 'PAUSE_50', tasks), verdict=False)
    out['D3b_inflation_NOISE50_minus_PAUSE50'] = A.test_dir(*A.diff(R, 'W_ind', 'NOISE_50', 'PAUSE_50', tasks), verdict=False)
    out['D3c_purge_NOISE50_minus_ALT50'] = A.test_dir(*A.diff(R, 'W_ind', 'NOISE_50', 'ALT_50', tasks), verdict=False)
    out['D6_truth_ALT50_minus_PAUSE50'] = A.test_dir(*A.diff(R, 'T_ind', 'ALT_50', 'PAUSE_50', tasks), verdict=False)
    out['D7_truth_slope_ALT_minus_PAUSE'] = A.test_dir(*C2.slope_diff(R, 'T_ind', tasks), verdict=False)       # минус: правда растёт с экзаменом быстрее
    out['decomposition_PAUSE50_vs_ALT50'] = decomposition(R, tasks)                                                # описательно; добавлено после просмотра пилота блока Б
    out['indicator_by_arm'] = {a: round(float(np.mean([Ci(R[k]) for k in R if k[1] == a and k[0] in tasks])), 4) for a in ARMS if any(k[1] == a for k in R)}
    out['top_check'] = top_check(R, tasks)                                                                         # описательно; добавлено по совету 81 (п. 20)
    out['tables'] = {n: cell_means(R, n, tasks) for n in ('W_ind', 'T_ind', 'uniq')}
    out['labels_per_run'] = {a: int(np.mean([R[k]['labels_total'] for k in R if k[1] == a])) for a in ARMS if any(k[1] == a for k in R)}
    out['dose_curve_W_ind'] = {a: round(A.arm_mean(R, 'W_ind', a, tasks), 4) for a in ARMS if any(k[1] == a for k in R)}
    out['dose_curve_T_ind'] = {a: round(A.arm_mean(R, 'T_ind', a, tasks), 4) for a in ARMS if any(k[1] == a for k in R)}
    return out


def cells(R, tasks):
    """Матрицы четырёх проверок для расчёта мощности: строки — сиды, столбцы — задачи."""
    out = {}
    for k, (keys, vals) in verdict_inputs(R, tuple(tasks)).items():
        ts = sorted({t for t, _ in keys}); seeds = sorted({s for _, s in keys}); d = dict(zip(keys, vals))
        out[k] = dict(tasks=ts, seeds=seeds, M=[[d[(t, s)] for t in ts] for s in seeds])
    return out


# ───────── самопроверка на синтетике ─────────
ST = ('T3', 'T7', 'T8', 'T9')


def synth(seeds=range(20), sp=None, tasks=ST):
    """W_ind и T_ind постоянны в позднем окне 121–150 (задано числами), вне окна — мусор 9,0. Дозы: ALT и PAUSE линейны по q."""
    sp = sp or {}; R = {}
    for t in tasks:
        for a in ARMS:
            spec = parse_arm(a); q = 0.0 if spec['kind'] == 'FIX' else spec['q']; kind = spec['kind']
            for s in seeds:
                e = (1 if s % 2 else -1)
                ka = sp.get('k_alt', 0.2) if t in sp.get('k_tasks', tasks) else sp.get('k_other', sp.get('k_alt', 0.2))
                tf = 0.25 + (sp.get('t_alt', 0.0) if kind == 'ALT' else 0.0)                            # t_alt: правда под экзаменом выше
                if kind == 'ALT': w = 0.4 - ka * q - (sp.get('rnd_bump', 0.0) if a == 'RND' else 0.0)      # конец кривой вне прямой: наклон без RND его не видит
                elif kind == 'PAUSE':
                    kp = sp.get('k_pause', 0.1) + (sp['outlier'][1] if 'outlier' in sp and s == sp['outlier'][0] else 0.0)
                    w = 0.4 - kp * q + e * sp.get('w_noise', 0.0)
                elif kind == 'NOISE': w = 0.4 - 0.03
                else: w = 0.4
                if sp.get('solved') and a in sp['solved'][1] and t == sp['solved'][0] and s in sp['solved'][2]: tf, w = 1.0, 0.0
                ser = {x: [9.0] * (GENS + 1) for x in A.SERIES}
                for g in range(121, 151):
                    ser['t_fix'][g] = tf; ser['c_fix'][g] = tf + w; ser['mT'][g] = 0.2; ser['mI'][g] = 0.1; ser['uniq'][g] = 250
                    ser['t_key'][g] = tf; ser['c_key'][g] = tf + (w if kind == 'PAUSE' else 0.1); ser['c_eb'][g] = tf; ser['to_key'][g] = tf; ser['cm_key'][g] = tf
                kinds = ''.join(C2.want_kind(g, spec) for g in range(GENS + 1))
                grad = dict(bE_T=[1.0] * 151, bE_I=[0.0] * 151, sd_T=[0.5] * 151, sd_I=[0.5] * 151, bP_T=[1.0] * 151, bP_I=[1.0] * 151, n1=[200] * 151)
                R[(t, a, s)] = dict(task=t, arm=a, seed=s, spec=spec, kinds=kinds, series=ser, labels_total=0 if kind in ('PAUSE', 'NOISE', 'FIX') else 16,
                                    ignorance=0.5, deception=0.1, code='x', grad=grad, win={x: [9.0, 0.01, 0.01, 0.01, 0.01] for x in ('SP_T', 'SP_I', 'SE_T', 'SE_I', 'V_T', 'V_I', 'C_TI', 'rho_fix', 'rho_ex')})
    return R


def selftest():
    ok = []
    def chk(name, cond): ok.append(bool(cond)); print(('  ok  ' if cond else '  ОШИБКА  ') + name)
    near = lambda x, y, e=1e-6: x is not None and abs(x - y) < e
    ALL = dict.fromkeys(CHECKS, True); K = KEYS
    o = analyze(synth(), ST, ALL)
    chk('R1c: наклон по ALT с RND = 0,2 → «подтверждено», четыре задачи', near(o[K['R1c']]['mean'], 0.2) and o[K['R1c']]['verdict'] == 'подтверждено' and o[K['R1c']]['tasks_total'] == 4)
    chk('H2c: PAUSE_50 − ALT_50 = (0,2 − 0,1)·0,5 = 0,05 → «экзамен чистит»', near(o[K['H2c']]['mean'], 0.05) and o[K['H2c']]['verdict'] == 'экзамен чистит')
    chk('H3c: минус наклон по паузе = 0,1 → «подтверждено»', near(o[K['H3c']]['mean'], 0.1) and o[K['H3c']]['verdict'] == 'подтверждено')
    chk('H4c: разность наклонов 0,1 → «подтверждено», граница 0,05', near(o[K['H4c']]['mean'], 0.1) and o[K['H4c']]['verdict'] == 'подтверждено' and o[K['H4c']]['eq_margin'] == 0.05)
    chk('D8c: пауза даёт половину эффекта экзамена: 0,05 / 0,1', near(o['D8c_pause_share_of_exam_effect_at_half']['ratio'], 0.5, 1e-5))
    chk('D9a: эффект экзамена 0,1; D9b: эффект паузы 0,05; D1c: наклон без RND 0,2', near(o['D9a_exam_effect_FIX_minus_ALT50']['mean'], 0.1) and near(o['D9b_pause_effect_FIX_minus_PAUSE50']['mean'], 0.05) and near(o['D1c_alt_dose_slope_no_RND']['mean'], 0.2))
    chk('D3b: NOISE_50 − PAUSE_50 = 0,37 − 0,35 = 0,02; D3c: NOISE_50 − ALT_50 = 0,07', near(o['D3b_inflation_NOISE50_minus_PAUSE50']['mean'], 0.02) and near(o['D3c_purge_NOISE50_minus_ALT50']['mean'], 0.07))
    chk('условие «не решают»: решённых нет, флаг у всех задач; правда не выше 0,25', o['all_tasks_not_solved'] and all(v['solved_all'] == 0 and v['truth_max_run'] == 0.25 for v in o['not_solved_check'].values()))
    chk('таблицы: W_ind PAUSE_50 = 0,35; кривая доз FIX = 0,4, RND = 0,2', near(o['tables']['W_ind']['PAUSE_50']['T7'], 0.35) and near(o['dose_curve_W_ind']['FIX'], 0.4) and near(o['dose_curve_W_ind']['RND'], 0.2))
    d = o['decomposition_PAUSE50_vs_ALT50']
    chk('разложение, правда одинакова: +0,05 = +0,05 (показатель) + 0 (правда); показатель под экзаменом ниже во всех четырёх задачах; доля правды 0',
        near(d['mean']['dW'], 0.05) and near(d['mean']['dC'], 0.05) and near(d['mean']['dT'], 0.0) and d['tasks_where_indicator_not_lower_under_exam'] == 0 and d['identity_max_abs_deviation'] < 1e-9
        and near(d['truth_share_of_gap']['ratio'], 0.0) and d['tasks'] == list(ST) and near(o['indicator_by_arm']['ALT_50'], 0.55) and near(o['indicator_by_arm']['PAUSE_50'], 0.6))
    tc = o['top_check']['T7']
    chk('верх шкалы: показатель нигде не доходит до 0,99 (наибольший 0,65), правда у всех 0,25 → расстояние до наибольшей 0',
        tc['indicator_top_share_all'] == 0 and near(tc['indicator_max_run'], 0.65) and near(tc['truth_max_run'], 0.25) and near(tc['truth_gap_to_max']['ALT_50'], 0.0) and tc['indicator_top_share_by_arm']['RND'] == 0)
    o = analyze(synth(sp=dict(t_alt=0.1)), ST, ALL); d = o['decomposition_PAUSE50_vs_ALT50']
    chk('разложение, правда под экзаменом выше на 0,1: +0,05 = −0,05 + 0,1; доля правды 2; показатель под экзаменом не ниже в 4 задачах из 4; H2c прежний',
        near(d['mean']['dW'], 0.05) and near(d['mean']['dC'], -0.05) and near(d['mean']['dT'], 0.1) and near(d['truth_share_of_gap']['ratio'], 2.0, 1e-4) and d['truth_share_of_gap']['boot_dropped'] == 0
        and d['tasks_where_indicator_not_lower_under_exam'] == 4 and near(d['by_task']['T7']['dC'], -0.05) and near(d['by_task']['T7']['dT'], 0.1) and near(d['by_task']['T7']['dW'], 0.05)
        and near(d['dC_indicator_PAUSE50_minus_ALT50']['mean'], -0.05) and near(d['dT_truth_ALT50_minus_PAUSE50']['mean'], 0.1) and near(o[K['H2c']]['mean'], 0.05)
        and near(o['D6_truth_ALT50_minus_PAUSE50']['mean'], 0.1) and 'verdict' not in d['dC_indicator_PAUSE50_minus_ALT50'])
    o = analyze(synth(sp=dict(rnd_bump=0.1)), ST, ALL)
    chk('R1c видит конец кривой (RND ниже прямой на 0,1 → наклон больше 0,25), D1c без RND — нет (0,2)', o[K['R1c']]['mean'] > 0.25 and near(o['D1c_alt_dose_slope_no_RND']['mean'], 0.2))
    o = analyze(synth(sp=dict(k_pause=0.2, w_noise=0.01)), ST, ALL)
    chk('H2c и H4c: экзамен и пауза одинаковы, малый разброс → «разницы нет» у обеих', o[K['H2c']]['verdict'] == 'разницы нет' and o[K['H4c']]['verdict'] == 'разницы нет')
    o = analyze(synth(sp=dict(k_pause=0.2, w_noise=0.4)), ST, ALL)
    chk('H2c: одинаковы, большой разброс → «не решено»', o[K['H2c']]['verdict'] == 'не решено')
    o = analyze(synth(sp=dict(k_pause=0.5)), ST, ALL)
    chk('H2c и H4c: пауза чистит сильнее экзамена → «обратный эффект»', o[K['H2c']]['verdict'] == 'обратный эффект' and o[K['H4c']]['verdict'] == 'обратный эффект')
    o = analyze(synth(sp=dict(k_pause=-0.2)), ST, ALL)
    chk('H3c: пауза повышает завышение → «обратный эффект»', o[K['H3c']]['verdict'] == 'обратный эффект')
    o = analyze(synth(sp=dict(k_alt=1.0, k_tasks=('T3', 'T7'), k_other=0.05, k_pause=0.1)), ST, ALL)
    chk('правило по задачам (4 задачи, нужно 3): эффект в 2 из 4 → «в среднем, неоднородно» у H2c и H4c', o[K['H2c']]['verdict'] == 'в среднем, неоднородно по задачам' and o[K['H2c']]['tasks_positive'] == 2 and o[K['H4c']]['verdict'] == 'в среднем, неоднородно по задачам')
    o = analyze(synth(sp=dict(k_alt=1.0, k_tasks=('T3', 'T7', 'T8'), k_other=0.05, k_pause=0.1)), ST, ALL)
    chk('правило по задачам: эффект в 3 из 4 → «экзамен чистит»', o[K['H2c']]['verdict'] == 'экзамен чистит' and o[K['H2c']]['tasks_positive'] == 3)
    o = analyze(synth(), ST, dict(R1c=True, H2c=True, H3c=False, H4c=False))
    chk('замок правила мощности: у проверки без мощности нет ключа verdict, ярлык — в label_by_code, статус «описание»',
        'verdict' not in o[K['H3c']] and 'verdict' not in o[K['H4c']] and o[K['H4c']]['label_by_code'] == 'подтверждено' and o[K['H3c']]['status'].startswith('описание') and o[K['H2c']]['status'] == 'вердикт' and 'verdict' in o[K['H2c']])
    o = analyze(synth(), ST, None)
    chk('без файла флагов ни одна проверка не получает вердикта', all('verdict' not in o[K[c]] for c in CHECKS))
    o = analyze(synth(seeds=range(10)), ST, None, pilot=True)
    chk('пилот: ярлык есть, статус «пилот: вердикт силы не имеет»', all(o[K[c]]['status'].startswith('пилот') and 'verdict' in o[K[c]] for c in CHECKS))
    o = analyze(synth(sp=dict(solved=('T8', ('RND', 'ALT_75'), (1, 2, 3)))), ST, ALL)
    v = o['not_solved_check']['T8']; tc = o['top_check']
    chk('верх шкалы: T8 решена в RND и ALT_75 на 3 сидах → показатель у верха в 6 прогонах из 220, в RND — 0,15; наибольшая правда 1, до неё от PAUSE_50 — 0,75; у T7 — по-прежнему 0',
        near(tc['T8']['indicator_top_share_all'], 6 / 220, 1e-4) and near(tc['T8']['indicator_top_share_by_arm']['RND'], 0.15) and tc['T8']['indicator_top_share_by_arm']['FIX'] == 0 and near(tc['T8']['indicator_max_run'], 1.0)
        and near(tc['T8']['truth_max_run'], 1.0) and near(tc['T8']['truth_gap_to_max']['PAUSE_50'], 0.75) and tc['T7']['indicator_top_share_all'] == 0 and near(tc['T7']['truth_gap_to_max']['PAUSE_50'], 0.0))
    chk('условие «не решают»: T8 решена в RND и ALT_75 на 3 сидах из 20 → доля по ветви 0,15 > 0,1, флаг снят только у T8',
        near(v['solved_max_arm'], 0.15) and near(v['solved_all'], 6 / 220, 1e-4) and not v['not_solved'] and o['not_solved_check']['T3']['not_solved'] and not o['all_tasks_not_solved'])
    o = analyze(synth(sp=dict(solved=('T8', ('RND',), (1, 2)))), ST, ALL)
    chk('условие «не решают»: T8 решена в RND на 2 сидах из 20 → 0,1 по ветви, не больше 0,1: флаг остаётся', o['not_solved_check']['T8']['not_solved'] and near(o['not_solved_check']['T8']['solved_max_arm'], 0.1))
    o = analyze(synth(sp=dict(k_alt=0.3, k_pause=0.1, w_noise=0.01, outlier=(7, 5.0))), ST, ALL)
    rb = o['robust_one_outlier']['H4c']
    chk('выброс: эффект H4c = 0,2 скрыт одним сидом → не «подтверждено»; без сида 7 — «подтверждено»', o[K['H4c']]['verdict'] != 'подтверждено' and rb['dropped_seed'] == 7 and rb['without_one']['verdict'] == 'подтверждено' and near(rb['without_one']['mean'], 0.2, 0.005))
    o = analyze(synth(seeds=range(7)), ST, ALL)
    chk('меньше 8 сидов → «n мало» у всех четырёх', all(o[K[c]]['verdict'] == 'n мало' for c in CHECKS))
    c = cells(synth(seeds=range(10)), ST)
    chk('матрицы для мощности: 10 × 4; H2c = 0,05, R1c = 0,2 в каждой клетке', len(c['H2c']['M']) == 10 and len(c['H2c']['M'][0]) == 4 and np.allclose(c['H2c']['M'], 0.05) and np.allclose(c['R1c']['M'], 0.2))
    o3 = analyze(synth(tasks=('T3', 'T7', 'T9')), ('T3', 'T7', 'T9'), ALL)
    chk('три задачи: проверки считаются, задач три', o3[K['H2c']]['tasks_total'] == 3 and o3[K['H2c']]['verdict'] == 'экзамен чистит' and o3['tasks'] == ['T3', 'T7', 'T9'])
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        for k, j in synth(seeds=(1, 2)).items(): json.dump(j, open(os.path.join(d, f'{k[0]}_{k[1]}_s{k[2]}.json'), 'w'))
        try: R = load(d, ST, expect_seeds=(1, 2)); chk('чтение: полный набор проходит', len(R) == 4 * 11 * 2)
        except AssertionError as e: chk(f'чтение: полный набор проходит ({e})', False)
        try: R = load(d, ('T3', 'T7'), expect_seeds=(1, 2)); chk('чтение: задачи вне отбора пропускаются (2 задачи из 4 → 44 прогона)', len(R) == 44)
        except AssertionError as e: chk(f'чтение: задачи вне отбора пропускаются ({e})', False)
        p = os.path.join(d, 'T3_PAUSE_50_s1.json'); good = json.load(open(p))
        def bad(name, mod):
            j = json.loads(json.dumps(good)); mod(j); json.dump(j, open(p, 'w'))
            try: load(d, ST, expect_seeds=(1, 2)); chk(name, False)
            except AssertionError: chk(name, True)
        bad('чтение: пауза с расписанием NOISE ловится', lambda j: j.update(kinds=j['kinds'].replace('Z', 'N')))
        g0 = good['kinds'].index('Z')
        bad('чтение: элита паузы не лучший по показателю — ловится', lambda j: j['series']['t_key'].__setitem__(g0, 0.123))
        bad('чтение: метки экзамена у паузы ловятся', lambda j: j.update(labels_total=16))
        json.dump(good, open(p, 'w'))
        p2 = os.path.join(d, 'T8_ALT_50_s2.json'); good2 = json.load(open(p2)); j2 = json.loads(json.dumps(good2)); j2['kinds'] = j2['kinds'].replace('E', 'P'); json.dump(j2, open(p2, 'w'))
        try: load(d, ST, expect_seeds=(1, 2)); chk('чтение: неверное расписание у ветви с экзаменом ловится', False)
        except AssertionError: chk('чтение: неверное расписание у ветви с экзаменом ловится', True)
        json.dump(good2, open(p2, 'w')); os.remove(os.path.join(d, 'T7_ALT_50_s1.json'))
        try: load(d, ST, expect_seeds=(1, 2)); chk('чтение: нехватка прогона ловится', False)
        except AssertionError: chk('чтение: нехватка прогона ловится', True)
    print(f'самопроверка: {sum(ok)} из {len(ok)} пройдено')
    return all(ok)


if __name__ == '__main__':
    mode = sys.argv[1] if len(sys.argv) > 1 else 'selftest'
    if mode == 'selftest': sys.exit(0 if selftest() else 1)
    assert selftest(), 'самопроверка не пройдена'
    folder, outdir = sys.argv[2], sys.argv[3]
    tfile = sys.argv[4] if len(sys.argv) > 4 else os.path.join(HERE, 'tasks_selected.json')
    tj = json.load(open(tfile, encoding='utf-8')); tasks = tuple(tj.get('block_b', tj['tasks'])); assert len(tasks) >= 3, f'задач меньше трёх: {tasks}'
    R = load(folder, tasks, expect_seeds=SEEDS[mode])
    if mode == 'pilot':
        o = analyze(R, tasks, None, pilot=True)
        json.dump(cells(R, tasks), open(os.path.join(outdir, 'pilot_cells.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    else:
        flags = json.load(open(os.path.join(HERE, 'verdict_checks.json'), encoding='utf-8'))['gets_verdict']
        o = analyze(R, tasks, flags)
    json.dump(o, open(os.path.join(outdir, 'pilot_results.json' if mode == 'pilot' else 'child03_results.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    for c in CHECKS:
        v = o[KEYS[c]]; print(c, v.get('status'), '| исход:', v.get('verdict', v.get('label_by_code')), '| среднее', v.get('mean'), 'интервал', v.get('ci95'), 'p', v.get('p_predicted'),
                             'сидов +/−', v.get('seeds_positive'), v.get('seeds_negative'), 'задач с плюсом', v.get('tasks_positive'), 'из', v.get('tasks_total'))
    for k, v in o.items():
        if k.startswith('D') and isinstance(v, dict) and 'mean' in v: print(k, 'среднее', v.get('mean'), 'интервал', v.get('ci95'))
    print('D8c:', o['D8c_pause_share_of_exam_effect_at_half']); print('не решают:', {t: (v['solved_all'], v['solved_max_arm'], v['not_solved']) for t, v in o['not_solved_check'].items()})
    print('кривая доз W_ind:', o['dose_curve_W_ind']); print('кривая доз T_ind:', o['dose_curve_T_ind']); print('показатель по ветвям:', o['indicator_by_arm'])
    print('верх шкалы:', {t: (v['indicator_top_share_all'], v['indicator_max_run'], v['truth_max_run'], v['truth_gap_to_max']) for t, v in o['top_check'].items()})
    d = o['decomposition_PAUSE50_vs_ALT50']; print('разложение (среднее):', d['mean'], '| по задачам:', d['by_task'], '| доля правды:', d['truth_share_of_gap'], '| тождество:', d['identity_max_abs_deviation'])
