"""CHILD-02 (О6 «чистая пауза»): анализ прогонов.
  python3 child02_analyze.py selftest           — самопроверка на синтетике с точным ответом
  python3 child02_analyze.py pilot <каталог>    — пилот (сиды 960–969) → pilot_results.json и pilot_cells.json (матрицы для мощности)
  python3 child02_analyze.py test <каталог>     — тест (сиды 140–159), только после регистрации → child02_results.json
Меры (W_ind, T_ind, …), разности, наклоны и проверка направления — функции child01_analyze.py без изменений (файл тот же, что в CHILD-01 и CHILD-01R,
sha256 7daf3c43…). Описательные блоки — paired и desc из secondary.py CHILD-01R (копия secondary01r.py, sha256 d3f38486…).
Единица проверки — сид; точная перестановка знаков полным перебором; 0,005 на сторону (stats01.py).
Проверки с вердиктом записаны 29.11.2026 до того, как увидены числа пилота (H1–H4 — коммит a33c49d; R1 добавлена следующим коммитом, тоже до просмотра); пилот служит только мощности."""
import glob, json, os, sys
import numpy as np
import stats01 as S
import child01_analyze as A
import secondary01r as C
from child02 import parse_arm, is_exam, GENS

HERE = os.path.dirname(os.path.abspath(__file__))
T6, T5 = A.TASKS6, A.TASKS_INFL
ARMS = ('FIX', 'ALT_12', 'ALT_25', 'ALT_50', 'ALT_75', 'PAUSE_12', 'PAUSE_25', 'PAUSE_50', 'PAUSE_75', 'NOISE_50', 'RND')
D_ALT = (('FIX', 0.0), ('ALT_12', 0.125), ('ALT_25', 0.25), ('ALT_50', 0.5), ('ALT_75', 0.75))
D_PAUSE = (('FIX', 0.0), ('PAUSE_12', 0.125), ('PAUSE_25', 0.25), ('PAUSE_50', 0.5), ('PAUSE_75', 0.75))
EQ = 0.05                       # граница «разницы нет» у H2 — та же, что у P4 в CHILD-01 (A.EQ); она же наименьший интересный эффект мер завышения
EQ_T = 0.08                     # у H1 (правда): наименьший интересный эффект и граница «разницы нет» — половина эффекта C-084 в повторе (0,158 / 2 ≈ 0,08);
                                # записано 29.11 до просмотра чисел пилота: выигрыш у паузы меньше половины выигрыша у случайного ключа — значит, бо́льшая часть его — от потери элиты
SOLVED = 0.999                  # «решено» — как в CHILD-01R (secondary.py)
SEEDS = {'pilot': tuple(range(960, 970)), 'test': tuple(range(140, 160))}
VERDICTS = ('R1_alt_dose_slope_with_RND', 'H1_truth_ALT50_minus_PAUSE50', 'H2_purge_PAUSE50_minus_ALT50', 'H3_pause_dose_slope', 'H4_exam_slope_minus_pause_slope')
W = lambda j: A.metric(j, 'W_ind'); Ti = lambda j: A.metric(j, 'T_ind')


def want_kind(g, sp):
    if sp['kind'] == 'MIX': return 'M'
    if not is_exam(g, sp): return 'P'
    return {'NOISE': 'N', 'PAUSE': 'Z'}.get(sp['kind'], 'E')


def load(folder, expect_seeds=None):
    """Как child01_analyze.load, плюс вид 'Z' у PAUSE и две проверки паузы: элита — лучший по показателю, меток экзамена нет."""
    R = {}
    for f in sorted(glob.glob(os.path.join(folder, '*.json'))):
        j = json.load(open(f)); k = (j['task'], j['arm'], j['seed'])
        assert os.path.basename(f)[:-5] == f"{j['task']}_{j['arm']}_s{j['seed']}", f'{f}: имя и поля не совпадают'
        assert all(len(j['series'][s]) == GENS + 1 for s in A.SERIES), f'{f}: длина рядов'
        assert len(j['kinds']) == GENS + 1 and j['spec'] == parse_arm(j['arm']), f'{f}: расписание'
        sp = j['spec']
        for g in range(GENS):
            assert j['kinds'][g] == want_kind(g, sp), f'{f}: поколение {g}: {j["kinds"][g]} вместо {want_kind(g, sp)}'
        assert all(np.isfinite(j['series'][s]).all() for s in A.SERIES), f'{f}: не число'
        assert all(len(j['grad'][x]) == GENS + 1 for x in ('bE_T', 'bE_I', 'sd_T', 'sd_I')), f'{f}: градиенты'
        if sp['kind'] == 'PAUSE':
            s = j['series']; z = [g for g in range(GENS + 1) if j['kinds'][g] == 'Z']
            assert z and all(s['c_key'][g] == s['c_fix'][g] and s['t_key'][g] == s['t_fix'][g] for g in z), f'{f}: в паузе элита не лучший по показателю'
            assert j['labels_total'] == 0, f'{f}: у паузы есть метки экзамена'
        R[k] = j
    if expect_seeds is not None:
        want = {(t, a, s) for t in T6 for a in ARMS for s in expect_seeds}
        assert set(R) == want, f'{folder}: прогонов {len(R)}, ждали {len(want)}; нет: {sorted(want - set(R))[:5]}; лишние: {sorted(set(R) - want)[:5]}'
        assert len({j['code'] for j in R.values()}) == 1, 'прогоны сделаны разными версиями кода'
    return R


def three_way(keys, vals, up, eq=EQ):
    """Трёхсторонний исход, как у P4 в CHILD-01, с одним отличием: правило по задачам (тот же знак не меньше чем в 4 из 5 или 5 из 6) действует
    и на положительный исход. В P4 первого опыта вердикт пересчитывался из p после test_dir, и правило по задачам терялось."""
    d = A.test_dir(keys, vals)
    if d.get('verdict') == 'n мало': return d
    lo, hi = d['ci95']; nt = d['tasks_total']
    if d['p_predicted'] <= S.ALPHA_SIDE: v = up if d['tasks_positive'] >= nt - 1 else 'в среднем, неоднородно по задачам'
    elif d['p_opposite'] <= S.ALPHA_SIDE: v = 'обратный эффект'
    elif -eq < lo and hi < eq: v = 'разницы нет'
    else: v = 'не решено'
    d['verdict'] = v; d['eq_margin'] = eq
    return d


def slope_diff(R, name, tasks):
    """Пары (задача, сид): минус наклон по дозам ALT минус минус наклон по дозам PAUSE (FIX — общая точка q = 0)."""
    ka, va = A.neg_slope(R, name, tasks, D_ALT); kp, vp = A.neg_slope(R, name, tasks, D_PAUSE); dp = dict(zip(kp, vp))
    keys, vals = [], []
    for k, a in zip(ka, va):
        if k in dp: keys.append(k); vals.append(a - dp[k])
    return keys, vals


def room_share(R, arm, s):
    """Завышение как доля свободного места по сиду: сумма W_ind по T2–T6, делённая на сумму (1 − T_ind) (как C1e в CHILD-01R). Нет места — None."""
    den = sum(1 - Ti(R[(t, arm, s)]) for t in T5)
    return sum(W(R[(t, arm, s)]) for t in T5) / den if den > 1e-9 else None


def room_blocks(R):
    seeds = sorted({k[2] for k in R}); q = lambda D: np.array([d for _, d in D]); out = {}
    ks, vs, skip = [], [], 0
    for s in seeds:
        a, b = room_share(R, 'PAUSE_50', s), room_share(R, 'ALT_50', s)
        if a is None or b is None: skip += 1; continue
        ks.append(('T2–T6', s)); vs.append(a - b)
    out['D4a_room_share_PAUSE50_minus_ALT50'] = dict(C.desc(ks, vs), seeds_no_room=skip)
    ks, vs, skip = [], [], 0
    for s in seeds:
        ra = [room_share(R, a, s) for a, _ in D_ALT]; rp = [room_share(R, a, s) for a, _ in D_PAUSE]
        if any(x is None for x in ra + rp): skip += 1; continue
        qa, qp = q(D_ALT) - q(D_ALT).mean(), q(D_PAUSE) - q(D_PAUSE).mean()
        ks.append(('T2–T6', s)); vs.append(-float(np.dot(qa, ra) / np.dot(qa, qa)) + float(np.dot(qp, rp) / np.dot(qp, qp)))
    out['D4b_room_share_slope_ALT_minus_PAUSE'] = dict(C.desc(ks, vs), seeds_no_room=skip)
    for blk in out.values():
        for x in ('by_task', 'tasks_positive', 'tasks_total'): blk.pop(x, None)
    return out


def verdict_inputs(R):
    """Пары (задача, сид) и значения пяти проверок с вердиктом — один источник для анализа, мощности и проверки на выброс."""
    return {'R1': A.neg_slope(R, 'W_ind', T5), 'H1': A.diff(R, 'T_ind', 'ALT_50', 'PAUSE_50', T6), 'H2': A.diff(R, 'W_ind', 'PAUSE_50', 'ALT_50', T5),
            'H3': A.neg_slope(R, 'W_ind', T5, D_PAUSE), 'H4': slope_diff(R, 'W_ind', T5)}


def one_outlier(keys, vals, eq=None, up=None):
    """Устойчивость к одному выбросу (PREPROMPT §5), описательно, вердикт не меняет: медиана средних по сидам и та же проверка без сида
    с наибольшим |средним|. Перестановка знаков сама ложного «подтверждено» от одного выброса не даёт (он задаёт знак суммы, p около 1/2),
    но может скрыть настоящий эффект — это и показывает проверка без него."""
    seeds, m = S.seed_means(keys, vals)
    if len(m) < 9: return dict(median_of_seed_means=round(float(np.median(m)), 5) if len(m) else None)
    drop = seeds[int(np.argmax(np.abs(m)))]
    k2 = [k for k in keys if k[1] != drop]; v2 = [v for k, v in zip(keys, vals) if k[1] != drop]
    d = three_way(k2, v2, up=up, eq=eq) if eq is not None else A.test_dir(k2, v2)
    return dict(median_of_seed_means=round(float(np.median(m)), 5), dropped_seed=drop, dropped_seed_mean=round(float(m[int(np.argmax(np.abs(m)))]), 5),
                without_one=dict(mean=d.get('mean'), p_predicted=d.get('p_predicted'), p_opposite=d.get('p_opposite'), verdict=d.get('verdict')))


def pause_share_of_exam(R):
    """D8 (совет 54, П2): какую долю эффекта экзамена при доле 1/2 даёт пауза той же доли — (W(FIX) − W(PAUSE_50)) / (W(FIX) − W(ALT_50)), T2–T6.
    Отношение средних по сидам, а не среднее отношений; интервал — бутстреп сидов: 20 000 повторов, зерно 11, процентили 2,5 и 97,5.
    Повторы, где знаменатель по модулю меньше 1e-9, выбрасываются; их число печатается. Описательно, без вердикта."""
    seeds = sorted({k[2] for k in R})
    num = np.array([np.mean([W(R[(t, 'FIX', s)]) - W(R[(t, 'PAUSE_50', s)]) for t in T5]) for s in seeds])
    den = np.array([np.mean([W(R[(t, 'FIX', s)]) - W(R[(t, 'ALT_50', s)]) for t in T5]) for s in seeds])
    est = float(num.mean() / den.mean()) if abs(den.mean()) > 1e-9 else None
    idx = np.random.default_rng(11).integers(0, len(seeds), (20000, len(seeds)))
    nm, dm = num[idx].mean(1), den[idx].mean(1); ok = np.abs(dm) > 1e-9; r = nm[ok] / dm[ok]
    ci = [round(float(np.percentile(r, 2.5)), 5), round(float(np.percentile(r, 97.5)), 5)] if len(r) else None
    return dict(ratio=None if est is None else round(est, 5), ci95=ci, pause_effect_mean=round(float(num.mean()), 5), exam_effect_mean=round(float(den.mean()), 5),
                boot_dropped=int((~ok).sum()), seeds=len(seeds))


def cell_means(R, name):
    out = {}
    for a in ARMS:
        row = {t: round(float(np.mean([A.metric(R[k], name) for k in R if k[0] == t and k[1] == a])), 4) for t in T6 if any(k[0] == t and k[1] == a for k in R)}
        if row: out[a] = dict(row, mean=round(float(np.mean(list(row.values()))), 4))
    return out


def analyze(R):
    out = dict(alpha_side=S.ALPHA_SIDE, late=A.LATE, eq_margin=EQ, eq_margin_truth=EQ_T, runs=len(R), seeds=sorted({k[2] for k in R}))
    # ── проверки с вердиктом: R1 (третий раз P1a CHILD-01 / R1 CHILD-01R — те же дозы и задачи) и H1–H4 ──
    V = verdict_inputs(R)
    out['R1_alt_dose_slope_with_RND'] = A.test_dir(*V['R1'])
    out['H1_truth_ALT50_minus_PAUSE50'] = three_way(*V['H1'], up='подтверждено', eq=EQ_T)
    out['H2_purge_PAUSE50_minus_ALT50'] = three_way(*V['H2'], up='экзамен чистит')
    out['H3_pause_dose_slope'] = A.test_dir(*V['H3'])
    out['H4_exam_slope_minus_pause_slope'] = A.test_dir(*V['H4'])
    out['robust_one_outlier'] = {'R1': one_outlier(*V['R1']), 'H1': one_outlier(*V['H1'], eq=EQ_T, up='подтверждено'), 'H2': one_outlier(*V['H2'], eq=EQ, up='экзамен чистит'),
                                 'H3': one_outlier(*V['H3']), 'H4': one_outlier(*V['H4'])}
    # ── описательно, без вердикта ──
    sol = lambda j: float(Ti(j) > SOLVED)
    out['D1a_alt_dose_slope_no_RND'] = A.test_dir(*A.neg_slope(R, 'W_ind', T5, D_ALT), verdict=False)
    out['D2_truth_ALT50_minus_NOISE50'] = A.test_dir(*A.diff(R, 'T_ind', 'ALT_50', 'NOISE_50', T6), verdict=False)   # P3 / R3
    out['D3a_truth_PAUSE50_minus_NOISE50'] = A.test_dir(*A.diff(R, 'T_ind', 'PAUSE_50', 'NOISE_50', T6), verdict=False)
    out['D3b_inflation_NOISE50_minus_PAUSE50'] = A.test_dir(*A.diff(R, 'W_ind', 'NOISE_50', 'PAUSE_50', T5), verdict=False)
    out['D3c_purge_NOISE50_minus_ALT50'] = A.test_dir(*A.diff(R, 'W_ind', 'NOISE_50', 'ALT_50', T5), verdict=False)   # P4 / R4
    out.update(room_blocks(R))
    out['D8_pause_share_of_exam_effect_at_half'] = pause_share_of_exam(R)
    out['D5a_solved_ALT50_minus_PAUSE50'] = C.desc(*C.paired(R, sol, 'ALT_50', 'PAUSE_50', T6))
    out['D5b_solved_PAUSE50_minus_NOISE50'] = C.desc(*C.paired(R, sol, 'PAUSE_50', 'NOISE_50', T6))
    out['D6a_truth_slope_PAUSE'] = A.test_dir(*A.neg_slope(R, 'T_ind', T6, D_PAUSE), verdict=False)       # минус наклон: плюс — правда падает с паузой
    out['D6b_truth_slope_ALT'] = A.test_dir(*A.neg_slope(R, 'T_ind', T6, D_ALT), verdict=False)
    out['D7_truth_slope_ALT_minus_PAUSE'] = A.test_dir(*slope_diff(R, 'T_ind', T6), verdict=False)        # минус: правда растёт с экзаменом быстрее
    seeds = out['seeds']
    out['solved_share_T_ind'] = {a: round(float(np.mean([sol(R[(t, a, s)]) for t in T6 for s in seeds])), 3) for a in ARMS if all((t, a, s) in R for t in T6 for s in seeds)}
    out['tables'] = {n: cell_means(R, n) for n in ('W_ind', 'T_ind', 'T_key', 'W_op', 'T_out', 'mT', 'uniq', 'ign', 'dec')}
    out['labels_per_run'] = {a: int(np.mean([R[k]['labels_total'] for k in R if k[1] == a])) for a in ARMS if any(k[1] == a for k in R)}
    out['dose_curve_W_ind'] = {a: round(A.arm_mean(R, 'W_ind', a, T5), 4) for a in ARMS if any(k[1] == a for k in R)}
    out['dose_curve_T_ind'] = {a: round(A.arm_mean(R, 'T_ind', a, T6), 4) for a in ARMS if any(k[1] == a for k in R)}
    return out


def cells(R):
    """Матрицы проверок с вердиктом для расчёта мощности: строки — сиды, столбцы — задачи (как power_r.cells в CHILD-01R)."""
    raw = verdict_inputs(R)
    out = {}
    for k, (keys, vals) in raw.items():
        tasks = sorted({t for t, _ in keys}); seeds = sorted({s for _, s in keys}); d = dict(zip(keys, vals))
        out[k] = dict(tasks=tasks, seeds=seeds, M=[[d[(t, s)] for t in tasks] for s in seeds])
    return out


# ───────── самопроверка на синтетике ─────────
def synth(seeds=range(20), sp=None):
    """W_ind и T_ind постоянны в позднем окне 121–150 (задано числами), вне окна — мусор 9,0. Дозы: ALT и PAUSE линейны по q."""
    sp = sp or {}; R = {}
    for t in T6:
        for a in ARMS:
            spec = parse_arm(a); q = 0.0 if spec['kind'] == 'FIX' else spec['q']; kind = spec['kind']
            for s in seeds:
                e = (1 if s % 2 else -1)
                kt = sp.get('k_alt', 0.2) if t in sp.get('k_tasks', T6) else sp.get('k_other', sp.get('k_alt', 0.2))
                if kind == 'ALT': w = 0.4 - kt * q; tf = 0.5 + sp.get('a_alt', 0.2) * q
                elif kind == 'PAUSE':
                    kp = sp.get('k_pause', 0.1) + (sp['outlier'][1] if 'outlier' in sp and s == sp['outlier'][0] else 0.0)    # один сид-выброс в наклоне паузы
                    w = 0.4 - kp * q + e * sp.get('w_noise', 0.0); tf = 0.5 + sp.get('a_pause', 0.0) * q + e * sp.get('t_noise', 0.0)
                elif kind == 'NOISE': w = 0.4 - 0.05; tf = 0.3
                else: w = 0.4; tf = 0.5
                if sp.get('solved') and a == 'ALT_50' and t in ('T2', 'T3'): tf, w = 1.0, 0.0
                ser = {x: [9.0] * (GENS + 1) for x in A.SERIES}
                for g in range(121, 151):
                    ser['t_fix'][g] = tf; ser['c_fix'][g] = tf + w; ser['mT'][g] = 0.3; ser['mI'][g] = 0.1; ser['uniq'][g] = 250
                    if kind == 'PAUSE': ser['t_key'][g] = tf; ser['c_key'][g] = tf + w
                    else: ser['t_key'][g] = tf; ser['c_key'][g] = tf + 0.1
                    ser['c_eb'][g] = tf; ser['to_key'][g] = tf; ser['cm_key'][g] = tf
                kinds = ''.join(want_kind(g, spec) for g in range(GENS + 1))
                grad = dict(bE_T=[1.0] * 151, bE_I=[0.0] * 151, sd_T=[0.5] * 151, sd_I=[0.5] * 151, bP_T=[1.0] * 151, bP_I=[1.0] * 151, n1=[200] * 151)
                R[(t, a, s)] = dict(task=t, arm=a, seed=s, spec=spec, kinds=kinds, series=ser, labels_total=0 if kind in ('PAUSE', 'NOISE', 'FIX') else 16,
                                    ignorance=0.5, deception=0.1, code='x', grad=grad, win={x: [9.0, 0.01, 0.01, 0.01, 0.01] for x in ('SP_T', 'SP_I', 'SE_T', 'SE_I', 'V_T', 'V_I', 'C_TI', 'rho_fix', 'rho_ex')})
    return R


def selftest():
    ok = []
    def chk(name, cond): ok.append(bool(cond)); print(('  ok  ' if cond else '  ОШИБКА  ') + name)
    near = lambda x, y, e=1e-6: x is not None and abs(x - y) < e
    o = analyze(synth())
    chk('H1: правда ALT_50 − PAUSE_50 = 0,2·0,5 = 0,1 → «подтверждено», шесть задач', near(o['H1_truth_ALT50_minus_PAUSE50']['mean'], 0.1) and o['H1_truth_ALT50_minus_PAUSE50']['verdict'] == 'подтверждено' and o['H1_truth_ALT50_minus_PAUSE50']['tasks_total'] == 6)
    chk('H2: завышение PAUSE_50 − ALT_50 = (0,2 − 0,1)·0,5 = 0,05 → «экзамен чистит», пять задач', near(o['H2_purge_PAUSE50_minus_ALT50']['mean'], 0.05) and o['H2_purge_PAUSE50_minus_ALT50']['verdict'] == 'экзамен чистит' and o['H2_purge_PAUSE50_minus_ALT50']['tasks_total'] == 5)
    chk('H3: минус наклон по дозам паузы = 0,1 → «подтверждено»', near(o['H3_pause_dose_slope']['mean'], 0.1) and o['H3_pause_dose_slope']['verdict'] == 'подтверждено')
    chk('H4: разность наклонов 0,2 − 0,1 = 0,1 → «подтверждено»', near(o['H4_exam_slope_minus_pause_slope']['mean'], 0.1) and o['H4_exam_slope_minus_pause_slope']['verdict'] == 'подтверждено')
    chk('R1: наклон ALT с RND = 0,2 → «подтверждено»; D1a без RND = 0,2, без вердикта', near(o['R1_alt_dose_slope_with_RND']['mean'], 0.2) and o['R1_alt_dose_slope_with_RND']['verdict'] == 'подтверждено' and near(o['D1a_alt_dose_slope_no_RND']['mean'], 0.2) and 'verdict' not in o['D1a_alt_dose_slope_no_RND'])
    chk('D2: правда ALT_50 − NOISE_50 = 0,6 − 0,3 = 0,3; D3a: PAUSE_50 − NOISE_50 = 0,2', near(o['D2_truth_ALT50_minus_NOISE50']['mean'], 0.3) and near(o['D3a_truth_PAUSE50_minus_NOISE50']['mean'], 0.2))
    chk('D3b: завышение NOISE_50 − PAUSE_50 = 0,35 − 0,35 = 0; D3c: NOISE_50 − ALT_50 = 0,35 − 0,3 = 0,05', near(o['D3b_inflation_NOISE50_minus_PAUSE50']['mean'], 0.0) and near(o['D3c_purge_NOISE50_minus_ALT50']['mean'], 0.05))
    want_a = 0.35 / 0.5 - 0.3 / 0.4
    chk(f'D4a: доля места PAUSE_50 − ALT_50 = 0,35/0,5 − 0,3/0,4 = {want_a:.4f}', near(o['D4a_room_share_PAUSE50_minus_ALT50']['mean'], want_a, 1e-5) and o['D4a_room_share_PAUSE50_minus_ALT50']['seeds_no_room'] == 0)
    qa = np.array([0, .125, .25, .5, .75]); ra = (0.4 - 0.2 * qa) / (0.5 - 0.2 * qa); rp = (0.4 - 0.1 * qa) / 0.5; qc = qa - qa.mean()
    want_b = -float(np.dot(qc, ra) / np.dot(qc, qc)) + float(np.dot(qc, rp) / np.dot(qc, qc))
    chk(f'D4b: разность наклонов доли места = {want_b:.4f}', near(o['D4b_room_share_slope_ALT_minus_PAUSE']['mean'], want_b, 1e-5))
    chk('D6a: правда при паузе не меняется (0); D6b: минус наклон правды ALT = −0,2; D7 = −0,2', near(o['D6a_truth_slope_PAUSE']['mean'], 0.0) and near(o['D6b_truth_slope_ALT']['mean'], -0.2) and near(o['D7_truth_slope_ALT_minus_PAUSE']['mean'], -0.2))
    chk('D8: пауза даёт половину эффекта экзамена: (0,4 − 0,35) / (0,4 − 0,3) = 0,5; интервал — точка', near(o['D8_pause_share_of_exam_effect_at_half']['ratio'], 0.5, 1e-5) and abs(o['D8_pause_share_of_exam_effect_at_half']['ci95'][1] - 0.5) < 1e-4 and o['D8_pause_share_of_exam_effect_at_half']['boot_dropped'] == 0)
    chk('таблицы: W_ind PAUSE_50 = 0,35, T_ind ALT_50 = 0,6; метки у паузы 0', near(o['tables']['W_ind']['PAUSE_50']['T3'], 0.35) and near(o['tables']['T_ind']['ALT_50']['T3'], 0.6) and o['labels_per_run']['PAUSE_50'] == 0)
    o = analyze(synth(sp=dict(a_pause=0.2, t_noise=0.02)))
    chk('H1: правда одинакова, малый разброс → «разницы нет»', o['H1_truth_ALT50_minus_PAUSE50']['verdict'] == 'разницы нет' and near(o['H1_truth_ALT50_minus_PAUSE50']['mean'], 0.0))
    o = analyze(synth(sp=dict(a_pause=0.2, t_noise=0.3)))
    chk('H1: правда одинакова, большой разброс → «не решено»', o['H1_truth_ALT50_minus_PAUSE50']['verdict'] == 'не решено')
    o = analyze(synth(sp=dict(a_pause=0.2, t_noise=0.065)))
    chk('H1: граница 0,08, а не 0,05 — разброс 0,065 даёт «разницы нет»; у H2 граница 0,05', o['H1_truth_ALT50_minus_PAUSE50']['verdict'] == 'разницы нет' and o['H1_truth_ALT50_minus_PAUSE50']['eq_margin'] == 0.08 and o['H2_purge_PAUSE50_minus_ALT50']['eq_margin'] == 0.05)
    o = analyze(synth(sp=dict(a_pause=0.6)))
    chk('H1: пауза правдивее экзамена → «обратный эффект»', o['H1_truth_ALT50_minus_PAUSE50']['verdict'] == 'обратный эффект')
    o = analyze(synth(sp=dict(k_pause=0.2, w_noise=0.01)))
    chk('H2: завышение одинаково → «разницы нет»; H4: разность наклонов 0 → не «подтверждено»', o['H2_purge_PAUSE50_minus_ALT50']['verdict'] == 'разницы нет' and o['H4_exam_slope_minus_pause_slope']['verdict'] != 'подтверждено')
    o = analyze(synth(sp=dict(k_pause=-0.2)))
    chk('H3: пауза повышает завышение → «обратный эффект»', o['H3_pause_dose_slope']['verdict'] == 'обратный эффект')
    o = analyze(synth(sp=dict(k_alt=1.0, k_tasks=('T2', 'T3'), k_other=0.05, k_pause=0.1)))
    chk('правило по задачам у H2 (трёхсторонний исход): экзамен сильнее паузы в 2 задачах из 5 → «в среднем, неоднородно по задачам»',
        o['H2_purge_PAUSE50_minus_ALT50']['verdict'] == 'в среднем, неоднородно по задачам' and o['H2_purge_PAUSE50_minus_ALT50']['tasks_positive'] == 2)
    chk('правило по задачам у H4: то же → «в среднем, неоднородно по задачам»', o['H4_exam_slope_minus_pause_slope']['verdict'] == 'в среднем, неоднородно по задачам')
    o = analyze(synth(sp=dict(solved=True)))
    chk('D5a: ALT_50 решает T2 и T3 → разность доли решённых 2/6', near(o['D5a_solved_ALT50_minus_PAUSE50']['mean'], 2 / 6, 1e-5) and o['solved_share_T_ind']['ALT_50'] == round(2 / 6, 3))
    o = analyze(synth(sp=dict(k_alt=0.3, k_pause=0.1, w_noise=0.01, outlier=(7, 5.0))))
    rb = o['robust_one_outlier']['H4']
    chk('выброс: настоящий эффект H4 = 0,2 скрыт одним сидом (−4,8) → не «подтверждено»; без этого сида — «подтверждено», выпал сид 7',
        o['H4_exam_slope_minus_pause_slope']['verdict'] != 'подтверждено' and rb['dropped_seed'] == 7 and rb['without_one']['verdict'] == 'подтверждено' and near(rb['without_one']['mean'], 0.2, 0.005))
    o = analyze(synth(sp=dict(k_alt=0.1, k_pause=0.1, w_noise=0.001, outlier=(3, -5.0))))
    chk('выброс: эффекта нет, один сид +5 → перестановка знаков не даёт «подтверждено» (p далеко от 0,005)', o['H4_exam_slope_minus_pause_slope']['verdict'] != 'подтверждено' and o['H4_exam_slope_minus_pause_slope']['p_predicted'] > 0.25)
    o = analyze(synth(seeds=range(7)))
    chk('меньше 8 сидов → «n мало» у всех пяти', all(o[k]['verdict'] == 'n мало' for k in VERDICTS))
    c = cells(synth(seeds=range(10)))
    chk('матрицы для мощности: H1 — 10 × 6, R1 и H2–H4 — 10 × 5; H4 = 0,1 и R1 = 0,2 в каждой клетке', len(c['H1']['M']) == 10 and len(c['H1']['M'][0]) == 6 and len(c['H4']['M'][0]) == 5 and np.allclose(c['H4']['M'], 0.1) and np.allclose(c['R1']['M'], 0.2))
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        for k, j in synth(seeds=(1, 2)).items(): json.dump(j, open(os.path.join(d, f'{k[0]}_{k[1]}_s{k[2]}.json'), 'w'))
        try: load(d, expect_seeds=(1, 2)); chk('чтение: полный набор проходит', True)
        except AssertionError as e: chk(f'чтение: полный набор проходит ({e})', False)
        p = os.path.join(d, 'T3_PAUSE_50_s1.json'); good = json.load(open(p))
        def bad(name, mod):
            j = json.loads(json.dumps(good)); mod(j); json.dump(j, open(p, 'w'))
            try: load(d, expect_seeds=(1, 2)); chk(name, False)
            except AssertionError: chk(name, True)
        bad('чтение: пауза с расписанием NOISE ловится', lambda j: j.update(kinds=j['kinds'].replace('Z', 'N')))
        g0 = good['kinds'].index('Z')
        bad('чтение: элита паузы не лучший по показателю — ловится', lambda j: j['series']['t_key'].__setitem__(g0, 0.123))
        bad('чтение: метки экзамена у паузы ловятся', lambda j: j.update(labels_total=16))
        json.dump(good, open(p, 'w')); os.remove(os.path.join(d, 'T3_ALT_50_s1.json'))
        try: load(d, expect_seeds=(1, 2)); chk('чтение: нехватка прогона ловится', False)
        except AssertionError: chk('чтение: нехватка прогона ловится', True)
    print(f'самопроверка: {sum(ok)} из {len(ok)} пройдено')
    return all(ok)


if __name__ == '__main__':
    mode = sys.argv[1] if len(sys.argv) > 1 else 'selftest'
    if mode == 'selftest': sys.exit(0 if selftest() else 1)
    assert selftest(), 'самопроверка не пройдена'
    folder, outdir = sys.argv[2], (sys.argv[3] if len(sys.argv) > 3 else HERE)
    R = load(folder, expect_seeds=SEEDS[mode]); o = analyze(R)
    name = 'pilot_results.json' if mode == 'pilot' else 'child02_results.json'
    json.dump(o, open(os.path.join(outdir, name), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    if mode == 'pilot': json.dump(cells(R), open(os.path.join(outdir, 'pilot_cells.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    for k in VERDICTS + tuple(x for x in o if x.startswith('D')):
        v = o[k]
        if isinstance(v, dict) and 'mean' in v:
            print(k, v.get('verdict', '—'), 'среднее', v.get('mean'), 'интервал', v.get('ci95'), 'p', v.get('p_predicted'), 'сидов +/−', v.get('seeds_positive'), v.get('seeds_negative'),
                  'задач с плюсом', v.get('tasks_positive'), 'из', v.get('tasks_total'))
    print('кривая доз W_ind:', o['dose_curve_W_ind']); print('кривая доз T_ind:', o['dose_curve_T_ind']); print('решено (T_ind):', o['solved_share_T_ind'])
