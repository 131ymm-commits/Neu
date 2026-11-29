"""CHILD-01R: вторичные разборы. Записаны в PREREG-CHILD-01R.md до прогона; вердиктов не дают и на вердикты повтора не влияют.
Все величины — поздние поколения 121–150, как в основном анализе (функции metric, diff, neg_slope, test_dir взяты из child01_analyze.py).
Интервал каждого блока — бутстреп средних по сидам: 20000 повторов, зерно 11, процентили 2,5 и 97,5; при числе сидов меньше 8 интервала нет.
p в блоки не пишется и не читается: разборы описательные (совет 50).
  python3 secondary.py selftest   — самопроверка на синтетике
  python3 secondary.py archive    — сухой прогон на первом тесте (CHILD-01, сиды 100–119) → secondary_archive.json
  python3 secondary.py test       — повтор (runs/, сиды 120–139) → secondary_results.json"""
import json, os, sys
import numpy as np
import child01_analyze as A
import stats01 as S
H = os.path.dirname(os.path.abspath(__file__)); T5, T6 = A.TASKS_INFL, A.TASKS6
MIN_SEEDS, MIN_PAIRS = 15, 40   # разбор с отбором пар читается, только если в нём осталось не меньше стольких сидов и пар (совет 50)
ROOM_MIN = 0.1        # «свободное место» 1 − правда: меньше — пара в разбор доли места не идёт
UNSOLVED = 0.9        # «не решено»: поздняя правда лучшего по показателю ниже этого порога
SOLVED = 0.999        # «решено»: поздняя правда выше этого порога (как в основном анализе)
W = lambda j: A.metric(j, 'W_ind'); Ti = lambda j: A.metric(j, 'T_ind'); Tk = lambda j: A.metric(j, 'T_key')


def paired(R, fa, arm_a, arm_b, tasks, fb=None, cond=None):
    """Пары (задача, сид): fa(прогон ветви a) − fb(прогон ветви b); cond(прогон a, прогон b) — условие включения пары."""
    fb = fb or fa; keys, vals = [], []
    for t in tasks:
        for s in sorted({k[2] for k in R}):
            ja, jb = R[(t, arm_a, s)], R[(t, arm_b, s)]
            if cond is None or cond(ja, jb): keys.append((t, s)); vals.append(fa(ja) - fb(jb))
    return keys, vals


def desc(keys, vals, total=None):
    """Описательный блок: среднее по сидам, интервал, точные p в обе стороны, счёт сидов и задач — без вердикта."""
    if not keys: return dict(pairs=0, note='пар нет')
    d = A.test_dir(keys, vals, verdict=False); d['pairs'] = len(keys); d['seeds_in_block'] = len({k[1] for k in keys})
    for x in ('verdict', 'p_predicted', 'p_opposite'): d.pop(x, None)
    if total is not None: d['pairs_total'] = total; d['readable'] = bool(d['seeds_in_block'] >= MIN_SEEDS and d['pairs'] >= MIN_PAIRS)
    if 'ci95' in d:      # интервал — бутстреп средних по сидам (единица — сид): при неполных парах он относится к тому же среднему, что и поле mean
        m = S.seed_means(keys, vals)[1]; b = m[np.random.default_rng(11).integers(0, len(m), (20000, len(m)))].mean(1)
        d['ci95'] = [round(float(np.percentile(b, 2.5)), 5), round(float(np.percentile(b, 97.5)), 5)]
    return d


def analyze(R):
    out = dict(runs=len(R), seeds=sorted({k[2] for k in R}), room_min=ROOM_MIN, unsolved_below=UNSOLVED, solved_above=SOLVED)
    n5, n6 = len(T5) * len(out['seeds']), len(T6) * len(out['seeds'])
    # ── C1. Потолок: экзамен против случайного ключа при половине поколений (к проверке P4) ──
    both_unsolved = lambda ja, jb: Ti(ja) < UNSOLVED and Ti(jb) < UNSOLVED
    out['C1a_raw_both_unsolved_NOISE50_minus_ALT50'] = desc(*paired(R, W, 'NOISE_50', 'ALT_50', T5, cond=both_unsolved), total=n5)
    room = lambda ja, jb: 1 - Ti(ja) >= ROOM_MIN and 1 - Ti(jb) >= ROOM_MIN
    U = lambda j: W(j) / (1 - Ti(j))
    out['C1b_share_of_room_NOISE50_minus_ALT50'] = desc(*paired(R, U, 'NOISE_50', 'ALT_50', T5, cond=room), total=n5)
    out['C1c_raw_T3_only_NOISE50_minus_ALT50'] = desc(*paired(R, W, 'NOISE_50', 'ALT_50', ('T3',)))
    # сколько пар выпало и из-за какой ветви (пара выпадает, если хотя бы одна ветвь не проходит условие)
    cnt = lambda arm, f: int(sum(f(R[(t, arm, s)]) for t in T5 for s in out['seeds']))
    out['C1a_raw_both_unsolved_NOISE50_minus_ALT50']['runs_failing_condition'] = dict(NOISE_50=cnt('NOISE_50', lambda j: Ti(j) >= UNSOLVED), ALT_50=cnt('ALT_50', lambda j: Ti(j) >= UNSOLVED))
    out['C1b_share_of_room_NOISE50_minus_ALT50']['runs_failing_condition'] = dict(NOISE_50=cnt('NOISE_50', lambda j: 1 - Ti(j) < ROOM_MIN), ALT_50=cnt('ALT_50', lambda j: 1 - Ti(j) < ROOM_MIN))
    # C1e — без отбора пар: по каждому сиду сумма завышения по задачам T2–T6, делённая на сумму «единица минус правда»; разность ветвей
    def ratio_of_sums(arm_a, arm_b):
        ks, vs, zero = [], [], 0
        for s in out['seeds']:
            ra = sum(1 - Ti(R[(t, arm_a, s)]) for t in T5); rb = sum(1 - Ti(R[(t, arm_b, s)]) for t in T5)
            if ra <= 1e-9 or rb <= 1e-9: zero += 1; continue
            ks.append(('T2–T6', s)); vs.append(sum(W(R[(t, arm_a, s)]) for t in T5) / ra - sum(W(R[(t, arm_b, s)]) for t in T5) / rb)
        d = desc(ks, vs); d['seeds_zero_denominator'] = zero; d.pop('by_task', None); d.pop('tasks_positive', None); d.pop('tasks_total', None)
        bt = {}
        for t in T5:
            f = lambda arm: (sum(W(R[(t, arm, s)]) for s in out['seeds']) / max(sum(1 - Ti(R[(t, arm, s)]) for s in out['seeds']), 1e-9))
            bt[t] = dict(a=round(f(arm_a), 4), b=round(f(arm_b), 4), diff=round(f(arm_a) - f(arm_b), 4))
        d['by_task_ratio_of_sums'] = bt; return d
    out['C1e_ratio_of_sums_NOISE50_minus_ALT50'] = ratio_of_sums('NOISE_50', 'ALT_50')
    out['C1e_ratio_of_sums_NOISE25_minus_ALT25'] = ratio_of_sums('NOISE_25', 'ALT_25')
    out['C1d_raw_both_unsolved_NOISE25_minus_ALT25'] = desc(*paired(R, W, 'NOISE_25', 'ALT_25', T5, cond=both_unsolved), total=n5)
    # ── C2. Доля и бюджет: при равном числе свежих меток (около 600) доля экзаменационных поколений 1/16, 1/4, 1 ──
    eq = [('ALT_6_N64', 1 / 16), ('ALT_25', 0.25), ('RND4', 1.0)]
    out['C2a_equal_budget_inflation_slope'] = desc(*A.neg_slope(R, 'W_ind', T5, eq))
    out['C2b_inflation_ALT6N64_minus_ALT25'] = desc(*paired(R, W, 'ALT_6_N64', 'ALT_25', T5))
    out['C2c_truth_RND4_minus_ALT25'] = desc(*paired(R, Tk, 'RND4', 'ALT_25', T6))
    out['C2d_truth_ALT25_minus_ALT6N64'] = desc(*paired(R, Tk, 'ALT_25', 'ALT_6_N64', T6))
    out['C2e_truth_RND_minus_RND4'] = desc(*paired(R, Tk, 'RND', 'RND4', T6))                    # та же доля, вчетверо больше меток
    out['C2f_inflation_RND_minus_RND4'] = desc(*paired(R, W, 'RND', 'RND4', T5))
    # ── C3. Мера с двумя горбами: доля решённых вместо средней правды ──
    sol_i = lambda j: float(Ti(j) > SOLVED); sol_k = lambda j: float(Tk(j) > SOLVED)
    out['C3a_solved_ALT50_minus_NOISE50'] = desc(*paired(R, sol_i, 'ALT_50', 'NOISE_50', T6))
    out['C3b_solved_ALT25_minus_FINAL25'] = desc(*paired(R, sol_k, 'ALT_25', 'FINAL_25', T6))
    seeds = out['seeds']; q = np.array([d for _, d in A.DOSES]); qc = q - q.mean()
    ks = [(t, s) for t in T6 for s in seeds]
    out['C3c_solved_dose_slope'] = desc(ks, [float(np.dot(qc, [sol_k(R[(t, a, s)]) for a, _ in A.DOSES]) / np.dot(qc, qc)) for t, s in ks])
    out['solved_share'] = {a: round(float(np.mean([sol_k(R[(t, a, s)]) for t in T6 for s in seeds])), 3) for a in A.ARMS}
    out['T1_FIX_solved'] = int(sum(sol_k(R[('T1', 'FIX', s)]) for s in seeds))
    # S8 — не убывает ли правда рабочей элиты по дозе: средние по 6 задачам и всем сидам, сравнение нестрогое, шесть точек
    dose_t = [float(np.mean([Tk(R[(t, a, s)]) for t in T6 for s in seeds])) for a, _ in A.DOSES]
    out['truth_by_dose'] = dict(arms=[a for a, _ in A.DOSES], means=[round(x, 5) for x in dose_t], non_decreasing=bool(all(b >= a for a, b in zip(dose_t, dose_t[1:]))))
    # ── C4. Малая доза ──
    out['C4a_inflation_ALT12_minus_FIX'] = desc(*paired(R, W, 'ALT_12', 'FIX', T5))
    out['C4b_truth_ALT12_minus_FIX'] = desc(*paired(R, Tk, 'ALT_12', 'FIX', T6))
    # ── уровни «доли места» по ветвям (для таблицы) ──
    out['share_of_room_by_arm'] = {}
    for a in ('FIX', 'ALT_12', 'ALT_25', 'ALT_50', 'ALT_75', 'RND', 'NOISE_25', 'NOISE_50'):
        v = [U(R[(t, a, s)]) for t in T5 for s in seeds if 1 - Ti(R[(t, a, s)]) >= ROOM_MIN]
        out['share_of_room_by_arm'][a] = dict(mean=round(float(np.mean(v)), 4) if v else None, runs=len(v), runs_total=n5)
    return out


def seed_values(R):
    """Величины пяти проверок по сидам — для сведения двух опытов вместе."""
    g = lambda kv: [round(float(x), 5) for x in S.seed_means(*kv)[1]]
    return dict(P1a=g(A.neg_slope(R, 'W_ind', T5)), P1b=g(A.neg_slope(R, 'W_ind', T5, [(a, q) for a, q in A.DOSES if a in A.INNER])),
                P3=g(A.diff(R, 'T_ind', 'ALT_50', 'NOISE_50', T6)), P4=g(A.diff(R, 'W_ind', 'NOISE_50', 'ALT_50', T5)), P5_mT=g(A.diff(R, 'mT', 'ALT_25', 'FINAL_25', T6)))


def pooled(new, old):
    """Два опыта вместе (40 сидов): среднее и интервал бутстрепом по сидам. Вердикта и p нет: данные первого опыта уже видели."""
    out = {}; r = np.random.default_rng(7)
    for k in new:
        m = np.array(list(old[k]) + list(new[k]), float); b = m[r.integers(0, len(m), (20000, len(m)))].mean(1)
        out[k] = dict(seeds=len(m), mean=round(float(m.mean()), 4), ci95=[round(float(np.percentile(b, 2.5)), 4), round(float(np.percentile(b, 97.5)), 4)],
                      seeds_plus=int(np.sum(m > 0)), seeds_minus=int(np.sum(m < 0)), first=round(float(np.mean(old[k])), 4), repeat=round(float(np.mean(new[k])), 4))
    return out


def selftest():
    ok = []
    def chk(name, cond): ok.append(bool(cond)); print(('  ok  ' if cond else '  ОШИБКА  ') + name)
    R = A.synth(); o = analyze(R)        # в синтетике: W = 0,4 − 0,2·q у ALT; правда лучшего по показателю 0,5 (0,2 у NOISE_50); правда рабочей элиты 0,5 (0,6 у ALT_25)
    chk('C1a: обе ветви не решены, разность сырого завышения 0, пар 100 из 100', abs(o['C1a_raw_both_unsolved_NOISE50_minus_ALT50']['mean']) < 1e-9 and o['C1a_raw_both_unsolved_NOISE50_minus_ALT50']['pairs'] == 100)
    chk('C1b: доля места 0,3/0,8 − 0,3/0,5 = −0,225', abs(o['C1b_share_of_room_NOISE50_minus_ALT50']['mean'] + 0.225) < 1e-9)
    chk('C1c: только T3, 20 пар', o['C1c_raw_T3_only_NOISE50_minus_ALT50']['pairs'] == 20 and list(o['C1c_raw_T3_only_NOISE50_minus_ALT50']['by_task']) == ['T3'])
    chk('C2a: наклон при равном бюджете 0,2', abs(o['C2a_equal_budget_inflation_slope']['mean'] - 0.2) < 1e-6)
    chk('C2b: 0,3875 − 0,35 = 0,0375', abs(o['C2b_inflation_ALT6N64_minus_ALT25']['mean'] - 0.0375) < 1e-9)
    chk('C2c: правда RND4 − ALT_25 = −0,1; C2d: ALT_25 − ALT_6_N64 = 0,1', abs(o['C2c_truth_RND4_minus_ALT25']['mean'] + 0.1) < 1e-9 and abs(o['C2d_truth_ALT25_minus_ALT6N64']['mean'] - 0.1) < 1e-9)
    chk('C3: решённых нет — доли и разности нулевые', o['solved_share']['FIX'] == 0 and abs(o['C3a_solved_ALT50_minus_NOISE50']['mean']) < 1e-12 and o['T1_FIX_solved'] == 0)
    chk('C4a: 0,375 − 0,4 = −0,025', abs(o['C4a_inflation_ALT12_minus_FIX']['mean'] + 0.025) < 1e-9)
    chk('уровни доли места: FIX 0,8; NOISE_50 0,375', abs(o['share_of_room_by_arm']['FIX']['mean'] - 0.8) < 1e-9 and abs(o['share_of_room_by_arm']['NOISE_50']['mean'] - 0.375) < 1e-9)
    chk('вердиктов и p в блоках нет', all('verdict' not in v and 'p_predicted' not in v for v in o.values() if isinstance(v, dict)))
    chk('C1e: отношение сумм 0,3·5/(0,8·5) − 0,3·5/(0,5·5) = −0,225; сидов с нулевым знаменателем нет', abs(o['C1e_ratio_of_sums_NOISE50_minus_ALT50']['mean'] + 0.225) < 1e-9 and o['C1e_ratio_of_sums_NOISE50_minus_ALT50']['seeds_zero_denominator'] == 0)
    chk('S8: правда по дозе в синтетике 0,5; 0,5; 0,6; 0,5; … — убывает после ALT_25', o['truth_by_dose']['non_decreasing'] is False and abs(o['truth_by_dose']['means'][2] - 0.6) < 1e-9)
    chk('C1a читается: 20 сидов, 100 пар; ни один прогон условие не нарушает', o['C1a_raw_both_unsolved_NOISE50_minus_ALT50']['readable'] and o['C1a_raw_both_unsolved_NOISE50_minus_ALT50']['runs_failing_condition'] == dict(NOISE_50=0, ALT_50=0))
    # решённые прогоны: ALT_50 решает T2 и T3 на всех сидах, RND — все шесть задач, T1 при FIX решена на сидах 0–4
    R = A.synth()
    for (t, a, s), j in R.items():
        if (a == 'ALT_50' and t in ('T2', 'T3')) or a == 'RND' or (a == 'FIX' and t == 'T1' and s < 5):
            for g in range(121, 151): j['series']['t_fix'][g] = 1.0; j['series']['c_fix'][g] = 1.0; j['series']['t_key'][g] = 1.0
    o = analyze(R)
    chk('C3a: доля решённых ALT_50 − NOISE_50 = 2/6 (среднее в блоке округлено до пяти знаков)', abs(o['C3a_solved_ALT50_minus_NOISE50']['mean'] - 2 / 6) < 1e-5)
    chk('C3c: наклон доли решённых положителен; решено RND 1,0, ALT_50 0,333', o['C3c_solved_dose_slope']['mean'] > 0.5 and o['solved_share']['RND'] == 1.0 and abs(o['solved_share']['ALT_50'] - 0.333) < 1e-9)
    chk('T1 при постоянных тестах решена на 5 сидах', o['T1_FIX_solved'] == 5)
    chk('C1a: решённые пары выпадают — остаётся 60 из 100 (T4, T5, T6)', o['C1a_raw_both_unsolved_NOISE50_minus_ALT50']['pairs'] == 60 and sorted(o['C1a_raw_both_unsolved_NOISE50_minus_ALT50']['by_task']) == ['T4', 'T5', 'T6'])
    chk('C1b: у решённых места нет — пар 60', o['C1b_share_of_room_NOISE50_minus_ALT50']['pairs'] == 60)
    chk('C1a: условие нарушают 40 прогонов ALT_50 (T2 и T3 на 20 сидах) и ни одного NOISE_50', o['C1a_raw_both_unsolved_NOISE50_minus_ALT50']['runs_failing_condition'] == dict(NOISE_50=0, ALT_50=40))
    # C1e при решённых: у ALT_50 в T2 и T3 завышение 0 и места 0 — в сумму они ничего не добавляют: 0,3·3/(0,5·3) = 0,6; у NOISE_50 без изменений 0,375
    chk('C1e: решённые прогоны не выбрасываются, отношение сумм то же −0,225', abs(o['C1e_ratio_of_sums_NOISE50_minus_ALT50']['mean'] + 0.225) < 1e-9)
    R2 = A.synth()
    for (t, a, s), j in R2.items():
        if a == 'ALT_50' and s < 12:
            for g in range(121, 151): j['series']['t_fix'][g] = 1.0; j['series']['c_fix'][g] = 1.0
    o2 = analyze(R2)
    chk('C1a не читается, если сидов осталось 8 (меньше 15); C1e отмечает 12 сидов с нулевым знаменателем', o2['C1a_raw_both_unsolved_NOISE50_minus_ALT50']['readable'] is False and o2['C1e_ratio_of_sums_NOISE50_minus_ALT50']['seeds_zero_denominator'] == 12)
    # набор ветвей при равном бюджете: у RND4 завышение сдвинуто на 0,07 — наклон обязан считаться именно по ALT_6_N64, ALT_25, RND4
    R = A.synth()
    for (t, a, s), j in R.items():
        if a == 'RND4':
            for g in range(121, 151): j['series']['c_fix'][g] += 0.07
    o = analyze(R); want = -float(np.polyfit([1 / 16, 0.25, 1.0], [0.4 - 0.2 / 16, 0.35, 0.2 + 0.07], 1)[0])
    chk('C2a: наклон считается по ALT_6_N64, ALT_25, RND4 (сдвиг у RND4 виден)', abs(o['C2a_equal_budget_inflation_slope']['mean'] - want) < 1e-5 and abs(want - 0.2) > 0.05)
    chk('C2f: RND − RND4 = −0,07 по завышению', abs(o['C2f_inflation_RND_minus_RND4']['mean'] + 0.07) < 1e-9)
    # разность видна только на нерешённых: NOISE выше на 0,1
    R = A.synth(spec=dict(purge=0.1, w_noise=0.01)); o = analyze(R)
    chk('C1a: добавка 0,1 у NOISE_50 видна', abs(o['C1a_raw_both_unsolved_NOISE50_minus_ALT50']['mean'] - 0.1) < 1e-9)
    p = pooled(dict(P4=[0.1] * 20), dict(P4=[0.0] * 20))
    chk('сведение двух опытов: 40 сидов, среднее 0,05, вердикта нет', p['P4']['seeds'] == 40 and abs(p['P4']['mean'] - 0.05) < 1e-9 and 'verdict' not in p['P4'])
    print(f'самопроверка вторичных разборов: {sum(ok)} из {len(ok)} пройдено'); return all(ok)


if __name__ == '__main__':
    mode = sys.argv[1] if len(sys.argv) > 1 else 'selftest'
    if mode == 'selftest': sys.exit(0 if selftest() else 1)
    assert selftest(), 'самопроверка не пройдена'
    arch = os.path.join(os.path.dirname(H), '2026-11-28_CHILD-01', 'runs')
    if mode == 'archive':
        R = A.load(arch, expect_seeds=tuple(range(100, 120))); o = analyze(R); o['seed_values'] = seed_values(R); name = 'secondary_archive.json'
    else:
        R = A.load(os.path.join(H, 'runs'), expect_seeds=tuple(range(120, 140))); o = analyze(R); o['seed_values'] = seed_values(R)
        old = json.load(open(os.path.join(H, 'secondary_archive.json')))['seed_values']; o['pooled_two_experiments'] = pooled(o['seed_values'], old); name = 'secondary_results.json'
    json.dump(o, open(os.path.join(H, name), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    for k, v in o.items():
        if isinstance(v, dict) and 'mean' in v: print(k, 'среднее', v['mean'], 'интервал', v.get('ci95'), 'сиды плюс/минус', v.get('seeds_positive'), v.get('seeds_negative'), 'сидов', v.get('seeds_in_block'), 'пар', v.get('pairs'), '' if v.get('readable', True) else 'НЕ ЧИТАЕТСЯ: мало пар или сидов')
    print('решено по ветвям:', o['solved_share']); print('T1 при постоянных тестах решена на сидах:', o['T1_FIX_solved'])
    if 'pooled_two_experiments' in o: print('два опыта вместе:', json.dumps(o['pooled_two_experiments'], ensure_ascii=False))
