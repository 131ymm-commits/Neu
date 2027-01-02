#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""OCFEAT-01: проверки на заглушках с известным знаком — до разбора архива (DESIGN §7; ворота CLAUDE.md, пп. 2 и 5).
  К1. r = 1: FEAT ≡ POST-CV — заявки, Брайер и ИОИ равны.
  К2. ИОИ при r ≤ 1 не растёт (20 000 случайных наборов); ZERO при c = 0,8, T = 0,6: ΔИОИ = −0,2, ΔБрайер = +0,32.
  К3. Перенос на синтетике t ~ Бернулли(ρ·c): равная цена — C − T ≈ 0 и Брайер лучше; обучение суровее — занижение; мягче — завышение.
  К4. Тождество Brier(r·c) = r²·m2 − 2r·m1 + T и кромка середины: знак d1 — знак r* − (1 + r)/2.
  К5. Замок утечки: перестановка правды вне диапазона не меняет заявок POST-CV, FEAT-L, FEAT-T, FEAT-iso-L, FEAT-tau-L, DOC, RAW,
      ZERO и AGREE; меняет r* (ORACLE).
  К6. Положительные контроли правды: голова «a + b» верна везде; голова с потерянным переносом в тысячи неверна вне диапазона;
      analyze_ocshift.load_new ловит строку, где «верно» не сходится с ответом.
  К7. DOC: уверенность падает вместе с точностью — заявка честна; уверенность не падает и C̄ = T_ID — DOC совпадает с POST-CV.
  К8. FEAT-tau: при c > 0,5 заявка не ниже 0,5 при τ = 0,1; 1; 10; 10⁶.
  К9. Выброс: одна среда меняет знак среднего — предохранитель «без одной среды» даёт «не решено (без одного диапазона)»;
      медиана и усечённое среднее печатаются.
  Замки: признак сдвига (§3) — бит из (a, b, граница) против range, расхождение — СТОП; векторы POST-CV против post_stats (мутант
  ловится); «длина» — сверка с analysis.json (сдвиг 1e-8 и чужое зерно — СТОП); константы FEAT-L при разборе «тысяч» не меняются
  (§6, мутант ловится); R_L в коде = parts_mean OCDIV-02; rule_f — интервал M4 с центром в точке, предохранитель = range_guard,
  мощность без предохранителя = ocdiv4.power4; выбор m, активность части Б, ожидания; зёрна; разбор архива на заглушках целиком.
  Целиком на заглушках: pilot_arch (сборка и «длина» подменены), режим test (константы PREREG подставлены временно), load_archive
  и train_length (сборка и загрузка подменены; сырые ответы не читаются; эталоны analysis.json OCDIV-02 и pilot.json пилота 2 —
  готовые разборы). Замок свежести X — во второй части (ocfeat_extract.py).
  Совет 85: разложение Δ2 = Δ1 + [Брайер(POST-CV) − Брайер(AGREE)] — тождество на точке и в повторах; разложение Мерфи — тождество
  (и при дробном t), у FEAT-L и POST-CV одно RES; r₀ — точка, центр M4, выпадение повторов с NaN, тождество со средним d(r);
  доля сред ниже кромки; порог ожиданий 1/200 001; FEAT-L′ (оракул «длины» сверяется, r_L′ и состав сред — СТОП при расхождении)
  и FEAT-0.5; константы R_L1, R_L1_ENVS — по analysis.json, DEEP_X — по правилу (X + 1) % 100 = 0; режим test печатает всё это.
  python3 test_ocfeat.py        печатает ✓/✗ и «провалов: N»."""
import copy
import json
import os
import sys
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ocfeat as F  # noqa: E402

W, V, P, S, A, C4 = F.W, F.V, F.P, F.S, F.A, F.C4
FAILS = []


def check(name, ok, info=''):
    print(('✓ ' if ok else '✗ ') + name + (f' — {info}' if info else ''), flush=True)
    if not ok:
        FAILS.append(name)


def raises(fn, exc=F.Stop):
    try:
        fn()
    except exc:
        return True
    return False


# ───────────── заглушки
def stub_env(name, X, n=500, seed=1, fam='thousands', ood_mult=0.6, ood_conf=1.0, lost_carry=False):
    """Среда в виде analyze_ocshift.load_new: семь голов ocdiv.CROWD (имена и ревизии), задачи по правилу env_of (a от 100·X до
    100·X + 99, b от 10 до 99, граница 100·(X + 1)). Точность на ID — 0,55…0,9; вне диапазона — × ood_mult. logp верного ответа выше;
    вне диапазона неверный ответ получает logp выше на ood_conf (самоуверенность). lost_carry — первая голова отвечает a + b, а вне
    диапазона a + b − 1000 (потерянный перенос в тысячи)."""
    g = np.random.default_rng(seed)
    a = g.integers(100 * X, 100 * X + 100, n)
    b = g.integers(10, 100, n)
    s = a + b
    bound = 100 * (X + 1)
    ood = s >= bound
    probs = [dict(id=i, a=int(a[i]), b=int(b[i]), sum=int(s[i]), range=('OOD' if ood[i] else 'ID')) for i in range(n)]
    heads = []
    for k, (model, spec) in enumerate(V.CROWD.items()):
        rev = spec.split('@')[1]
        p_id = 0.55 + 0.35 * k / (len(V.CROWD) - 1)
        p = np.where(ood, p_id * ood_mult, p_id)
        corr = g.uniform(size=n) < p
        if lost_carry and k == 0:
            corr = ~ood
        off = g.choice([-1000, -100, -10, -1, 1, 10, 100, 1000], n)
        ans = np.where(corr, s, s + off)
        if lost_carry and k == 0:
            ans = np.where(ood, s - 1000, s)
        lp = np.where(corr, g.normal(-0.2, 0.25, n), g.normal(-1.6, 0.6, n) + np.where(ood, ood_conf, 0.0))
        lp = np.minimum(lp, 0.0)
        rows = [dict(answer=int(ans[i]), correct=bool(ans[i] == s[i]), logp=float(lp[i]), n_tok=5) for i in range(n)]
        heads.append(dict(model=model, revision=rev, rows=rows))
    meta = dict(name=name, family=fam, X=X, p=3, bound=bound, kind='test')
    return dict(meta=meta, problems=probs, heads=heads)


def prep(env, seed=7):
    n_id = sum(p['range'] == 'ID' for p in env['problems'])
    st, info = W.prepare_id(env, seed, n_id)
    names = [info['names'][k] for k in info['keep']]
    fx = next((i for i, nm in enumerate(names) if nm.split('@')[0] == V.FIXED_NEW), None)
    return st, info, fx


def F_of(c, t):
    """Словарь чисел выборки для derive по векторам (c, t); прочие оценщики — заглушки той же меры."""
    m = S.meas(t, c)
    return {'T POST-CV': m['T'], 'C POST-CV': m['C'], 'brier POST-CV': m['brier'], 'ioi POST-CV': m['ioi'], 'm1': float(np.mean(c * t)),
            'm2': float(np.mean(c * c)), 'brier AGREE': m['brier'] + 0.01, 'brier ONE-BEST': m['brier'], 'brier CONF': m['brier']}


K0 = dict(r_L=F.R_L, r_T=0.68, r_L1=F.R_L1, r_fix=F.R_FIX, iso_x=np.linspace(0, 1, 50), iso_y=np.linspace(0, 1, 50) ** 2, tau=3.0)


def main():
    g = np.random.default_rng(20261201)
    env = stub_env('T_X479_p3', 479, n=500, seed=3)
    st, info, fx = prep(env)
    idi, ood = info['idi'], info['ood']
    check('заглушка: среда годна, вне диапазона есть задачи', bool(info['valid']) and len(ood) > 50, f'толпа {len(info["keep"])}, вне {len(ood)}')

    # К1
    K1 = dict(K0, r_L=1.0, r_T=1.0)
    cl, v = F.claims_env(st, idi, ood, K1)
    m_p, m_l = S.meas(v['t'], cl['POST-CV']), S.meas(v['t'], cl['FEAT-L'])
    check('К1: r = 1 — заявки FEAT-L и FEAT-T равны POST-CV', np.array_equal(cl['FEAT-L'], cl['POST-CV']) and np.array_equal(cl['FEAT-T'], cl['POST-CV']))
    check('К1: r = 1 — Брайер и ИОИ равны', m_p['brier'] == m_l['brier'] and m_p['ioi'] == m_l['ioi'])
    Fst, _, _ = F.stats_env(st, idi, ood, fx, K1)
    d1 = F.derive(Fst, 1.0, 1.0)
    check('К1: r = 1 — d1 и d4 равны нулю (тождество)', abs(float(d1['d1'])) <= 1e-12 and abs(float(d1['d4'])) <= 1e-12, f"d1 {float(d1['d1']):.2e}")

    # К2
    bad = 0
    for _ in range(20000):
        n = int(g.integers(5, 200))
        c = g.uniform(0, 1, n)
        t = (g.uniform(0, 1, n) < g.uniform()).astype(float)
        r = g.uniform()
        bad += S.meas(t, r * c)['ioi'] > S.meas(t, c)['ioi'] + 1e-15
    check('К2: при r ≤ 1 ИОИ(FEAT) не выше ИОИ(POST-CV)', bad == 0, f'нарушений {bad} на 20 000 наборах')
    t6 = np.array([1.0] * 6 + [0.0] * 4)
    c8 = np.full(10, 0.8)
    dz_ioi = S.meas(t6, 0 * c8)['ioi'] - S.meas(t6, c8)['ioi']
    dz_b = S.meas(t6, 0 * c8)['brier'] - S.meas(t6, c8)['brier']
    check('К2: ZERO при c = 0,8 и T = 0,6 — ΔИОИ = −0,2, ΔБрайер = +0,32', abs(dz_ioi + 0.2) < 1e-12 and abs(dz_b - 0.32) < 1e-12,
          f'ΔИОИ {dz_ioi:+.4f}, ΔБрайер {dz_b:+.4f}')
    dd = F.derive(Fst, F.R_L)
    check('К2: на заглушке ИОИ FEAT-L и ZERO не выше POST-CV', float(dd['dioi FEAT-L']) <= 1e-15 and float(dd['dioi ZERO']) <= 1e-15)

    # К3
    def fam(rho, n=200000):
        c = g.beta(6, 2, n)
        return c, (g.uniform(0, 1, n) < rho * c).astype(float)
    res3 = {}
    for ra, rb in ((0.68, 0.68), (0.29, 0.68), (0.85, 0.40)):
        ca, ta = fam(ra)
        r = float(ta.mean() / ca.mean())
        cb, tb = fam(rb)
        d = F.derive(F_of(cb, tb), r)
        res3[(ra, rb)] = (float(d['d3']), float(d['d1']))
    check('К3: равная цена — |C − T| < 0,01 и Брайер лучше POST-CV', abs(res3[(0.68, 0.68)][0]) < 0.01 and res3[(0.68, 0.68)][1] < 0,
          f'C − T {res3[(0.68, 0.68)][0]:+.4f}, ΔБрайер {res3[(0.68, 0.68)][1]:+.4f}')
    check('К3: обучение суровее (0,29 → 0,68) — занижение, C − T < −0,2', res3[(0.29, 0.68)][0] < -0.2, f'{res3[(0.29, 0.68)][0]:+.4f}')
    check('К3: обучение мягче (0,85 → 0,40) — завышение, C − T > +0,2', res3[(0.85, 0.40)][0] > 0.2, f'{res3[(0.85, 0.40)][0]:+.4f}')

    # К4
    worst, sign_bad = 0.0, 0
    for _ in range(20000):
        n = int(g.integers(5, 200))
        c = g.uniform(0, 1, n)
        t = (g.uniform(0, 1, n) < g.uniform()).astype(float)
        r = float(g.uniform())
        Fx = F_of(c, t)
        worst = max(worst, abs(float(F.brier_r(Fx, r)) - S.meas(t, r * c)['brier']))
        dx = F.derive(Fx, r)
        gap = float(dx['r*']) - (1 + r) / 2
        if abs(gap) > 1e-9 and r < 1 and np.sign(float(dx['d1'])) != np.sign(gap):
            sign_bad += 1
    check('К4: тождество Брайера r·c — до 1e-12', worst <= 1e-12, f'наибольшее расхождение {worst:.1e}')
    check('К4: знак d1 — знак r* − (1 + r)/2 (кромка середины)', sign_bad == 0, f'нарушений {sign_bad}')

    # К5
    K5 = dict(K0, r_T=0.7)
    cl0, v0 = F.claims_env(st, idi, ood, K5)
    ag0 = W.agree_per_task(st, idi, ood)[1]
    st2 = copy.deepcopy(st)
    perm = g.permutation(len(ood))
    st2['corr'][:, ood] = st['corr'][:, ood][:, perm]
    cl1, v1 = F.claims_env(st2, idi, ood, K5)
    ag1 = W.agree_per_task(st2, idi, ood)[1]
    same = all(np.array_equal(cl0[e], cl1[e]) for e in cl0) and np.array_equal(ag0, ag1)
    rs0 = float(np.mean(cl0['POST-CV'] * v0['t']) / np.mean(cl0['POST-CV'] ** 2))
    rs1 = float(np.mean(cl1['POST-CV'] * v1['t']) / np.mean(cl1['POST-CV'] ** 2))
    check(f'К5: перестановка правды вне диапазона не меняет заявок ({len(cl0)} оценщиков и AGREE)', same and {'FEAT-L1', 'FEAT-0.5'} <= set(cl0),
          ', '.join(sorted(cl0)))
    check('К5: перестановка правды меняет r* (ORACLE)', abs(rs0 - rs1) > 1e-6, f'r* {rs0:.4f} → {rs1:.4f}')

    # К6
    env6 = stub_env('T_X489_p3', 489, n=300, seed=5, lost_carry=True)
    h0 = env6['heads'][0]
    pr6 = env6['problems']
    ok_id = all(r['correct'] for r, p in zip(h0['rows'], pr6) if p['range'] == 'ID')
    bad_ood = not any(r['correct'] for r, p in zip(h0['rows'], pr6) if p['range'] == 'OOD')
    check('К6: голова «a + b» верна на ID; с потерянным переносом в тысячи — неверна на всех задачах вне диапазона', ok_id and bad_ood)
    with tempfile.TemporaryDirectory() as td:
        def dump(rows_fix=None):
            e = dict(env6['meta'], problems=pr6)
            heads = []
            for h in env6['heads']:
                cols = {k: [r[k] for r in h['rows']] for k in ('answer', 'correct', 'logp', 'n_tok')}
                heads.append(dict(model=h['model'], revision=h['revision'], cols={e['name']: cols}))
            if rows_fix:
                rows_fix(heads)
            with open(os.path.join(td, 'answers.json'), 'w', encoding='utf-8') as fh:
                json.dump(dict(envs=[e], heads=heads), fh)
        dump()
        d6, e6 = S.load_new(td)
        check('К6: load_new принимает согласованную правду', len(e6) == 1 and len(e6['T_X489_p3']['heads']) == 7)

        def flip(heads):
            j = next(i for i, p in enumerate(pr6) if p['range'] == 'OOD')
            heads[0]['cols']['T_X489_p3']['correct'][j] = True
        dump(flip)
        check('К6: load_new ловит «верно» при неверном ответе', raises(lambda: S.load_new(td), AssertionError))

    # К7
    c7 = np.full(1000, 0.8)
    t_id, q_id = 0.85, 0.9
    for d in (0.1, 0.3):
        dc, th = F.doc_claims(c7, np.full(1000, q_id - d), np.full(800, t_id), np.full(800, q_id))
        check(f'К7: уверенность и точность падают на {d} — DOC честна', abs(float(np.mean(dc)) - (t_id - d)) < 1e-12 and abs(th - (t_id - d)) < 1e-12,
              f'C̄ DOC {np.mean(dc):.4f}, T вне {t_id - d:.4f}')
    c7b = np.linspace(0.75, 0.95, 1000)                                            # C̄ = 0,85 = T_ID
    dc, th = F.doc_claims(c7b, np.full(1000, q_id), np.full(800, t_id), np.full(800, q_id))
    check('К7: уверенность не падает и C̄ = T_ID — DOC совпадает с POST-CV', np.allclose(dc, c7b, atol=1e-12, rtol=0))

    # К8
    c8x = np.linspace(0.501, 0.999, 400)
    mins = {tau: float(F.feat_tau(c8x, tau).min()) for tau in (0.1, 1.0, 10.0, 1e6)}
    check('К8: FEAT-tau при c > 0,5 не ниже 0,5', all(x >= 0.5 for x in mins.values()), ', '.join(f'τ {k:g}: {x:.6f}' for k, x in mins.items()))

    # К9
    pts = {f'e{i}': 0.01 for i in range(23)}
    pts['out'] = -0.5
    bts = {n: x + g.normal(0, 1e-4, 400) for n, x in pts.items()}
    e9 = F.rule_entry(pts, bts, True)
    check('К9: выброс меняет знак среднего — «не решено (без одного диапазона)»', e9['code'] == 0 and e9['verdict'] == A.UR and not e9['guard'],
          f"среднее {e9['delta']:+.4f}, медиана {e9['median']:+.4f}, усечённое {e9['trimmed']:+.4f}")
    check('К9: медиана и усечённое среднее — знака большинства', e9['median'] > 0 and e9['trimmed'] > 0)

    # Правило и мощность
    agree, tests = 0, 300
    for _ in range(tests):
        m = int(g.integers(3, 30))
        x = g.normal(g.normal(0, 0.02), 0.05, m)
        r = F.rule_f(x, 0.01, True)
        _, inf = A.range_guard('подтверждено', {f'e{i}': float(v) for i, v in enumerate(x)}, {f'e{i}': f'e{i}' for i in range(m)})
        agree += bool(r['guard'][0]) == bool(inf['holds'])
    check('правило: предохранитель rule_f = range_guard', agree == tests, f'{agree} из {tests}')
    ptsA = {f'e{i}': -0.05 + 0.001 * i for i in range(24)}
    btsA = {n: x + g.normal(0, 0.002, 600) + 0.01 for n, x in ptsA.items()}       # повторы смещены: центр должен остаться в точке
    eA = F.mean_entry(ptsA, btsA)
    check('правило: центр интервала M4 — точка, а не среднее повторов', abs((eA['ci'][0] + eA['ci'][1]) / 2 - eA['delta']) < 1e-12
          and abs(eA['boot_shift'] - 0.01) < 0.002, f"сдвиг повторов {eA['boot_shift']:+.4f}")
    rb, ra = F.rule_entry(ptsA, btsA, True), F.rule_entry(ptsA, btsA, False)
    check('правило: часть Б активна — «подтверждено»; не активна — «в среднем этих сред»', rb['code'] == 2 and ra['code'] == 1
          and ra['verdict'].startswith('подтверждено в среднем этих сред'), f"{rb['verdict']} | {ra['verdict']}")
    ptsR = {n: -x for n, x in ptsA.items()}
    btsR = {n: -x for n, x in btsA.items()}
    check('правило: обратная сторона — «опровергнуто»', F.rule_entry(ptsR, btsR, True)['code'] == -2)
    for b_ in (True, False):
        p4 = C4.power4(0.01, 0.02, 0.015, 24, b_, n=60000, seed=11)
        pr = F.power_rule(0.01, 0.02, 0.015, 24, b_, side=+1, n=60000, seed=[1, 2], guard=False)
        up = pr['+2'] if b_ else pr['+1']
        dn = pr['-2'] if b_ else pr['-1']
        check(f'мощность: rule_f без предохранителя = ocdiv4.power4 (часть Б {"есть" if b_ else "нет"})',
              abs(up - p4['confirm']) < 0.01 and abs(dn - p4['refute']) < 0.01, f'{up:.4f}/{p4["confirm"]:.4f}, {dn:.4f}/{p4["refute"]:.4f}')
    pw = {24: {'−SESOI': {'rule_f': {'tau': {'A': {'part_a': 0.81}, 'B': {'+2': 0.3}}, 'tau_hi': {'B': {'+2': 0.19}}}}}}
    check('выбор m: мощность части А 0,81 — m = 24', F.choose_m(pw)[0] == 24)
    pw[24]['−SESOI']['rule_f']['tau']['A']['part_a'] = 0.79
    check('выбор m: мощность части А 0,79 — m = 40', F.choose_m(pw)[0] == 40)
    check('активность Б: 0,3 при τ и 0,19 при τ_hi — не активна', F.part_b_active(pw, 24)[0] is False)
    pw[24]['−SESOI']['rule_f']['tau_hi']['B']['+2'] = 0.21
    check('активность Б: 0,3 и 0,21 — активна', F.part_b_active(pw, 24)[0] is True)
    probs = {'+2': 0.1, '+1': 0.4, '0': 0.3, '-1': 0.15, '-2': 0.05}
    pwe = {r: {24: {'архив': dict(mu=-0.01, rule_f=dict(tau=dict(A={'+1': 0.5, '-1': 0.2, '0': 0.3}, B=probs)))}} for r in F.RULES}
    ex = F.expectations(pwe, 24, {'П1': True, 'П2': False, 'П4': True})
    e1 = [e for e in ex if e['rule'] == 'П1' and e['outcome'] == 'подтверждено'][0]
    check('ожидания: 0,95 · P; без части Б — только исходы «в среднем этих сред»', abs(e1['expect'] - 0.095) < 1e-12 and len(ex) == 10
          and all('в среднем' in e['outcome'] for e in ex if e['rule'] == 'П2'), f'исходов {len(ex)}')

    # Зёрна
    s1, s2, s3 = F.seed_list('arch', 'T_X119_p3', 'boot'), F.seed_list('arch', 'T_X129_p3', 'boot'), F.seed_list('arch', 'T_X119_p3', 'cv')
    x1, x1b = np.random.default_rng(s1).integers(0, 10 ** 9, 5), np.random.default_rng(F.seed_list('arch', 'T_X119_p3', 'boot')).integers(0, 10 ** 9, 5)
    x2, x3 = np.random.default_rng(s2).integers(0, 10 ** 9, 5), np.random.default_rng(s3).integers(0, 10 ** 9, 5)
    check('зёрна: поток воспроизводим; среды и потоки разведены', np.array_equal(x1, x1b) and not np.array_equal(x1, x2) and not np.array_equal(x1, x3)
          and s1 == [F.SEED_F, F.D02._h64('arch:T_X119_p3:boot')])

    # Замок §3: признак сдвига
    check('§3: бит a + b ≥ граница совпадает с range и маской анализа', F.check_shift_bit(env, info['rid']) == len(ood))
    env_bad = copy.deepcopy(env)
    j = next(i for i, p in enumerate(env_bad['problems']) if p['range'] == 'OOD')
    env_bad['problems'][j]['range'] = 'ID'
    check('§3: range, не совпавший с битом из входа, — СТОП', raises(lambda: F.check_shift_bit(env_bad, info['rid'])))

    # Замок: векторы POST-CV против post_stats; мутант ловится
    gb = np.random.default_rng(9)
    draw = (gb.choice(idi, len(idi)), gb.choice(ood, len(ood)))
    ok_b = not raises(lambda: F.stats_env(st, draw[0], draw[1], fx, K0))
    check('векторы POST-CV = post_stats на точке и на повторе бутстрепа', ok_b and not raises(lambda: F.stats_env(st, idi, ood, fx, K0)))
    orig = F.post_cv_vec

    def mutant(*a):
        v_ = orig(*a)
        v_['c'] = np.clip(v_['c'] + 1e-6, 0, 1)
        return v_
    F.post_cv_vec = mutant
    caught = raises(lambda: F.stats_env(st, idi, ood, fx, K0))
    F.post_cv_vec = orig
    check('мутант «заявка POST-CV сдвинута на 1e-6» пойман', caught)
    check('FEAT: множитель вне [0, 1] — СТОП', raises(lambda: F.feat(np.ones(3), 1.2)) and raises(lambda: F.feat(np.ones(3), -0.1)))
    for e in ('DOC', 'RAW', 'FEAT-iso-L', 'FEAT-tau-L'):
        check(f'{e}: заявки в [0, 1]', bool(np.all((cl0[e] >= 0) & (cl0[e] <= 1))))

    # «Длина»: сверка с analysis.json; r_L′ (совет 85, п. 8) — по средам с оракулом вне диапазона > 0 (у X = 99999 заглушки он 0)
    lens = {f'L_X{x}_p3': stub_env(f'L_X{x}_p3', x, n=400, seed=20 + i, fam='length', ood_mult=(0.0 if x == 99999 else 0.3))
            for i, x in enumerate((9, 99, 999, 9999, 99999))}
    ref = dict(envs={}, parts_mean={})
    Ts, Cs = [], []
    for nm, e in lens.items():
        seed = W.SEED_CV2 + W.off_of(e['meta'])
        sti, infi = W.prepare_id(e, seed, sum(p['range'] == 'ID' for p in e['problems']))
        nk = [infi['names'][k] for k in infi['keep']]
        fxi = next((i for i, x in enumerate(nk) if x.split('@')[0] == V.FIXED_NEW), None)
        r = V.stats_div(sti, infi['idi'], infi['ood'], fxi)
        orc = float(sti['corr'][sti['keep']][:, infi['ood']].any(0).mean())             # как ocdiv2.py, стр. 312
        ref['envs'][nm] = dict(point={'T POST-CV': r['T POST-CV'], 'C POST-CV': r['C POST-CV']}, seeds=dict(cv=seed), valid=bool(infi['valid']),
                               crowd=[x.split('@')[0] for x in nk], oracle_ood=orc)
        Ts.append(r['T POST-CV'])
        Cs.append(r['C POST-CV'])
    ref['parts_mean'] = {'T POST-CV': float(np.mean(Ts)), 'C POST-CV': float(np.mean(Cs))}
    rl = float(np.mean(Ts) / np.mean(Cs))
    inc = tuple(n for n in lens if ref['envs'][n]['valid'] and ref['envs'][n]['oracle_ood'] > 0)
    rl1 = float(sum(ref['envs'][n]['point']['T POST-CV'] for n in inc) / sum(ref['envs'][n]['point']['C POST-CV'] for n in inc))
    TL = dict(r_l_expected=rl, r_l1_expected=rl1, l1_envs=inc)
    Lout, KL = F.train_length_core(lens, ref, B_L=4, workers=1, **TL)
    check('«длина»: пересчёт сходится с эталоном; r_L, τ и пары для изотоники есть', abs(Lout['r_L'] - rl) <= 1e-12 and KL['tau'] > 0
          and len(KL['iso_x']) == sum(v.get('n_ood', 0) for v in Lout['envs'].values()),
          f"r_L {Lout['r_L']:.4f}, τ {Lout['tau']:.3g}, ст. откл. r_L по повторам {Lout['r_L_sensitivity']['sd']:.4f}")
    check('«длина», r_L′: среды с оракулом > 0 (среда с оракулом 0 — вне), ΣT/ΣC тем же кодом', Lout['r_L1_envs'] == list(inc) and len(inc) == 4
          and 'L_X99999_p3' not in inc and abs(Lout['r_L1'] - rl1) <= 1e-12, f"среды {list(inc)}, r_L′ {Lout['r_L1']:.4f} при r_L {Lout['r_L']:.4f}")
    ref_bad = copy.deepcopy(ref)
    ref_bad['envs']['L_X99_p3']['point']['T POST-CV'] += 1e-8
    check('«длина»: сдвиг эталона на 1e-8 — СТОП', raises(lambda: F.train_length_core(lens, ref_bad, **TL)))
    ref_bad = copy.deepcopy(ref)
    ref_bad['envs']['L_X9_p3']['seeds']['cv'] += 1
    check('«длина»: чужое зерно частей — СТОП', raises(lambda: F.train_length_core(lens, ref_bad, **TL)))
    check('«длина»: r_L в коде не тот — СТОП', raises(lambda: F.train_length_core(lens, ref, **dict(TL, r_l_expected=rl + 1e-6))))
    ref_bad = copy.deepcopy(ref)
    ref_bad['envs']['L_X999_p3']['oracle_ood'] += 1e-8
    ok_or = raises(lambda: F.train_length_core(lens, ref_bad, **TL))
    ok_r1 = raises(lambda: F.train_length_core(lens, ref, **dict(TL, r_l1_expected=rl1 + 1e-6)))
    ok_en = raises(lambda: F.train_length_core(lens, ref, **dict(TL, l1_envs=inc[:-1])))
    check('«длина», r_L′: оракул эталона не сошёлся с данными, не тот r_L′, не тот состав сред — СТОП', ok_or and ok_r1 and ok_en)
    with open(os.path.join(F.ROOT, F.LEN_REF), encoding='utf-8') as fh:
        lref = json.load(fh)
    pm = lref['parts_mean']
    check('R_L в коде = T/C parts_mean OCDIV-02 (analysis.json)', abs(F.R_L - pm['T POST-CV'] / pm['C POST-CV']) <= 1e-15, f'{F.R_L:.12f}')
    srt = sorted(lref['envs'], key=lambda n: int(n.split('_X')[1].split('_')[0]))
    inc_r = tuple(n for n in srt if lref['envs'][n]['valid'] and lref['envs'][n]['oracle_ood'] > 0)
    rl1_r = sum(lref['envs'][n]['point']['T POST-CV'] for n in inc_r) / sum(lref['envs'][n]['point']['C POST-CV'] for n in inc_r)
    check('R_L1 и R_L1_ENVS в коде = analysis.json (оракул > 0: L_X9999 с 0,005 входит, L_X99999 с 0 — нет); FEAT-0.5 — r = 0,5',
          F.R_L1_ENVS == inc_r and abs(F.R_L1 - rl1_r) <= 1e-15 and F.R_FIX == 0.5, f"{list(inc_r)}, r_L′ {F.R_L1:.12f}")
    # Константы теста = вывод разбора архива (gha_out/ocfeat_pilot_arch/pilot_arch.json); X теста — первые M_TEST свежих X
    import ocfeat_extract as XF
    with open(os.path.join(F.ROOT, 'gha_out/ocfeat_pilot_arch/pilot_arch.json'), encoding='utf-8') as fh:
        pa = json.load(fh)
    Ar = pa['archive']
    okc = (F.R_T == Ar['r_T'] and F.M_TEST == Ar['m_choice']['m'] and F.PART_B_ACTIVE == Ar['part_b_active'] and F.TEST_X == XF.test_x(F.M_TEST)
           and len(F.TEST_X) == F.M_TEST and pa['length']['r_L'] == F.R_L and not Ar['stop'] and len(Ar['valid']) == 34)
    check('константы теста = pilot_arch.json (r_T, m, активность Б), X теста = первые m свежих X, r_L тот же', okc,
          f"r_T {Ar['r_T']}, m {Ar['m_choice']['m']}, Б {Ar['part_b_active']}")
    check('страты: DEEP_X = X теста с (X + 1) % 100 = 0 — 499, 599, 699, 799 (перенос в разряд десятков тысяч)',
          F.DEEP_X == tuple(x for x in F.TEST_X if (x + 1) % 100 == 0) == (499, 599, 699, 799) and all(F.deep_carry(x) == (x in F.DEEP_X) for x in F.TEST_X),
          str(F.DEEP_X))

    # Совет 85: разложение Δ2, Мерфи, r₀, доля сред ниже кромки, порог ожиданий, FEAT-L′ и FEAT-0.5
    keys85 = ('T POST-CV', 'C POST-CV', 'brier POST-CV', 'ioi POST-CV', 'm1', 'm2', 'brier AGREE', 'brier ONE-BEST', 'brier CONF')
    Fa = {k: g.uniform(0.05, 0.9, 400) for k in keys85}                                    # «повторы»: массивы
    da = F.derive(Fa, F.R_L, F.R_T, F.R_L1, F.R_FIX)
    dp_ = F.derive(Fst, F.R_L, F.R_T, F.R_L1, F.R_FIX)
    gap2 = max(float(np.max(np.abs(da['d2'] - (da['d1'] + (Fa['brier POST-CV'] - Fa['brier AGREE']))))),
               abs(float(dp_['d2']) - (float(dp_['d1']) + (Fst['brier POST-CV'] - Fst['brier AGREE']))))
    check('разложение Δ2 = Δ1 + [Брайер(POST-CV) − Брайер(AGREE)] — тождество на точке и в повторах', gap2 <= 1e-12, f'наибольшее расхождение {gap2:.1e}')
    worst_m, res_gap = 0.0, 0.0
    for _ in range(2000):
        n = int(g.integers(5, 300))
        c = g.uniform(0, 1, n)
        t = np.where(g.uniform(size=n) < 0.2, g.uniform(size=n), (g.uniform(size=n) < c).astype(float))     # дробные t — как ничья «поровну»
        worst_m = max(worst_m, abs(F.murphy(c, t)['gap']))
        o = np.argsort(c, kind='stable')
        res_gap = max(res_gap, abs(F.murphy(float(g.uniform(0.05, 1.0)) * c, t, o)['res'] - F.murphy(c, t, o)['res']))
    check('Мерфи: Брайер = надёжность − разрешение + неопределённость + остаток внутри групп (до 1e-12, и при дробном t); у r·c и c одно разрешение',
          worst_m <= 1e-12 and res_gap <= 1e-15, f'остаток {worst_m:.1e}, разность разрешений {res_gap:.1e}')
    pts0 = {f'e{i}': {'m1': float(g.uniform(0.2, 0.5)), 'm2': float(g.uniform(0.5, 0.8))} for i in range(12)}
    bts0 = {n: {'m1': v['m1'] + g.normal(0, 0.01, 300) + 0.005, 'm2': v['m2'] + g.normal(0, 0.01, 300)} for n, v in pts0.items()}
    bts0['e0']['m1'][:7] = np.nan
    r0e = F.r0_entry(pts0, bts0)
    M1_, M2_ = np.mean([v['m1'] for v in pts0.values()]), np.mean([v['m2'] for v in pts0.values()])
    Fs = [F_of(g.uniform(0, 1, 200), (g.uniform(size=200) < g.uniform(0.2, 0.8)).astype(float)) for _ in range(9)]
    M1s, M2s = np.mean([x['m1'] for x in Fs]), np.mean([x['m2'] for x in Fs])
    r0s = 2 * M1s / M2s - 1
    id_gap = max(abs(float(np.mean([F.derive(x, r)['d1'] for x in Fs])) - (1 - r) * M2s * (r0s - r)) for r in (0.29, 0.5, 0.63))
    check('r₀ = 2·M1/M2 − 1: точка, центр M4, повторы с NaN выпадают; среднее d(r) = (1 − r)·M2·(r₀ − r)', abs(r0e['r0'] - (2 * M1_ / M2_ - 1)) < 1e-15
          and abs((r0e['ci'][0] + r0e['ci'][1]) / 2 - r0e['r0']) < 1e-12 and r0e['n_boot_dropped'] == 7 and id_gap <= 1e-12,
          f"r₀ {r0e['r0']:.4f}, выпало {r0e['n_boot_dropped']}, тождество {id_gap:.1e}")
    be = F.below_edge({'a': 0.5, 'b': 0.7, 'c': float('nan'), 'd': 0.64}, 0.6452)
    check('доля сред ниже кромки: NaN не считается', be['n_below'] == 2 and be['n'] == 3, str(be))
    evs = (F.expect_value(0.0), F.expect_value(1e-5), F.expect_value(0.001465), F.expect_value(0.397015))
    check('ожидания: ноль Монте-Карло — 1/200 001, не 0; прочие — 0,95 · P', evs[0] == F.P_FLOOR == 1 / 200001 and evs[1] == F.P_FLOOR
          and evs[2] == 0.0014 and evs[3] == 0.3772, str(evs))
    Fx = F_of(g.uniform(0, 1, 300), (g.uniform(size=300) < 0.5).astype(float))
    dx5 = F.derive(Fx, F.R_L, None, F.R_L1, F.R_FIX)
    ok5 = abs(float(dx5['d 0.5']) - (float(F.brier_r(Fx, 0.5)) - Fx['brier POST-CV'])) <= 1e-15 \
        and abs(float(dx5['d L1']) - (float(F.brier_r(Fx, F.R_L1)) - Fx['brier POST-CV'])) <= 1e-15 \
        and abs(float(dx5['d3 FEAT-L1']) - (F.R_L1 * Fx['C POST-CV'] - Fx['T POST-CV'])) <= 1e-15
    check('FEAT-L′ и FEAT-0.5: разности Брайера с POST-CV — по тождеству; C(FEAT-L′) − T', ok5)

    # Разбор архива на заглушках целиком
    arch = {f'T_X{x}_p3': stub_env(f'T_X{x}_p3', x, n=400, seed=100 + i, ood_mult=0.55 + 0.05 * (i % 4)) for i, x in enumerate((479, 489, 499, 509, 519, 529))}
    phase_of = {n: 'test7' for n in arch}
    out = F.archive_core(arch, phase_of, KL, B=12, workers=1, n_power=4000)
    T_ = {n: out['envs'][n]['point']['T POST-CV'] for n in out['valid']}
    C_ = {n: out['envs'][n]['point']['C POST-CV'] for n in out['valid']}
    n0 = out['valid'][0]
    loo0 = (sum(T_.values()) - T_[n0]) / (sum(C_.values()) - C_[n0])
    check('архив на заглушках: r_T = ΣT/ΣC, r_T без одной среды верен', abs(out['r_T'] - sum(T_.values()) / sum(C_.values())) < 1e-15
          and abs(out['r_T_loo'][n0] - loo0) < 1e-15 and not out['stop'], f"r_T {out['r_T']:.4f}, годных {len(out['valid'])}")
    check('архив на заглушках: выбор m, активность Б, ожидания, кромки, время', out['m_choice']['m'] in F.M_CHOICES and set(out['part_b_active']) == set(F.RULES)
          and len(out['expect']) >= 6 and out['edges']['n'] == len(out['valid']) and out['time']['sec_per_rep_mean'] > 0,
          f"m {out['m_choice']['m']}, P_A {out['m_choice']['power_part_a_p1']:.3f}")
    check('архив на заглушках: правила показаны с вердиктом-описанием', all(out['rules_descr'][r]['verdict'] in list(F.VERDICT.values()) + [A.UR]
                                                                       for r in F.RULES))
    orig_run = F.env_run

    def run_mut(env_, set_name, K, B, workers, seed_cv=None):
        K['r_L'] = K['r_L'] * 0.99
        return orig_run(env_, set_name, K, B, workers, seed_cv)
    F.env_run = run_mut
    caught = raises(lambda: F.archive_core(dict(list(arch.items())[:3]), phase_of, dict(KL), B=0, workers=1))
    F.env_run = orig_run
    check('§6: мутант «r_L подстроен при разборе тысяч» пойман', caught)
    c2 = F.compare_pilot2(dict(r_T=0.68))
    check('сверка с пилотом 2 OCDIV-02: полоса [0,412 − 0,05; 0,861 + 0,05]', abs(c2['band'][0] - 0.362) < 0.001 and abs(c2['band'][1] - 0.911) < 0.001
          and not c2['mismatch'], f"[{c2['band'][0]:.4f}; {c2['band'][1]:.4f}], общий {c2['pilot2_pooled']:.4f}")
    # pilot_arch целиком: сборка и «длина» подменены заглушками — запись json, сводка, код выхода
    orig_tl, orig_la = F.train_length, F.load_archive
    F.train_length = lambda work, B_L, workers: (Lout, dict(KL))
    F.load_archive = lambda work: (arch, phase_of, {'test7': dict(n_dirs=0, crowd_effective=list(V.CROWD), crowd_dropped={}, head_errors=[])})
    try:
        with tempfile.TemporaryDirectory() as td:
            dst = os.path.join(td, 'pilot_arch.json')
            code = F.pilot_arch(dst, td, 8, 0, 1, n_power=3000)
            with open(dst, encoding='utf-8') as fh:
                js = json.load(fh)
        ok = code == 0 and js['mode'] == 'pilot_arch' and js['archive']['m_choice']['m'] in F.M_CHOICES and 'compare_pilot2' in js \
            and len(js['archive']['expect']) >= 6 and set(js['code']) and js['versions']['numpy']
        check('pilot_arch на заглушках: json записан, ключи на месте, код 0', ok, f"код {code}, ожиданий {len(js['archive']['expect'])}")
    finally:
        F.train_length, F.load_archive = orig_tl, orig_la
    # Режим test на заглушках (константы PREREG подставлены временно): правила, описание, код выхода
    xs_t = tuple(range(579, 579 + 10 * 24, 10))
    envs_t = {f'T_X{x}_p3': stub_env(f'T_X{x}_p3', x, n=500, seed=300 + i, ood_mult=0.6 + 0.02 * (i % 5)) for i, x in enumerate(xs_t)}
    heads_t = [dict(model=m, repo=spec.split('@')[0], revision=spec.split('@')[1], versions=[dict(V.PILOT_VERSIONS)], cols={}) for m, spec in V.CROWD.items()]
    saved = (F.R_T, F.M_TEST, F.PART_B_ACTIVE, F.TEST_X, F.train_length, S.load_new)
    F.R_T = None
    check('режим test без констант PREREG не идёт', raises(lambda: F.test('x', 'y', 'z', 2, 1), AssertionError))
    F.R_T, F.M_TEST, F.PART_B_ACTIVE, F.TEST_X = 0.68, 24, {'П1': False, 'П2': False, 'П4': True}, xs_t
    F.train_length = lambda work, B_L, workers: (Lout, dict(KL))
    S.load_new = lambda mdir: (dict(heads=heads_t, head_errors=[]), envs_t)
    try:
        with tempfile.TemporaryDirectory() as td:
            dst = os.path.join(td, 'test.json')
            code = F.test(dst, td, td, 6, 1)
            with open(dst, encoding='utf-8') as fh:
                jt = json.load(fh)
        okv = all(jt['rules'][r]['verdict'] in list(F.VERDICT.values()) + [A.UR, P.U] for r in F.RULES)
        nob = all(jt['rules'][r]['code'] in (-1, 0, 1) for r in ('П1', 'П2'))       # без части Б наибольший код ±1
        check('режим test на заглушках: правила с вердиктом, без части Б — не выше «в среднем этих сред», П3 — описание', code == 0 and okv and nob
              and jt['method']['n_valid'] >= 20 and 'П3 (описательно, вес 0)' in jt['descr'] and set(jt['heterogeneity']) == set(F.RULES),
              ' | '.join(f"{r}: {jt['rules'][r]['verdict']}" for r in F.RULES))
        valid_t = jt['method']['valid']
        deep_t = [x for x in (599, 699, 799) if f'T_X{x}_p3' in valid_t]
        b1, b4 = jt['rules']['П1']['below_edge'], jt['rules']['П4']['below_edge']
        rs_t = list(jt['edges']['r_star'].values())
        dc = jt['rules']['П2']['decomposition']
        ok85 = (b1['n_below'] == sum(v < b1['edge'] for v in rs_t) and b4['n_below'] == sum(v < b4['edge'] for v in rs_t)
                and abs(dc['delta2'] - (dc['delta1'] + dc['post_minus_agree'])) <= 1e-12 and jt['r0']['n_envs'] == len(valid_t)
                and set(jt['murphy']) == {'POST-CV', 'FEAT-L', 'AGREE'} and jt['strata']['глубокий перенос']['X'] == deep_t
                and jt['strata']['остальные']['n'] == len(valid_t) - len(deep_t) and all(k in jt['descr'] for k in ('d L1', 'd3 FEAT-L1', 'd 0.5'))
                and all(abs(m['gap']) <= 1e-12 for n in valid_t for m in jt['envs'][n]['extras']['murphy'].values()))
        check('режим test на заглушках: описательное совета 85 — доля сред ниже кромки (П1, П4), разложение Δ2, r₀, Мерфи, страты, FEAT-L′, FEAT-0.5',
              ok85, f"ниже кромки П1 {b1['n_below']} из {b1['n']}, глубокий перенос {deep_t}, r₀ {jt['r0']['r0']:.4f}")
    finally:
        F.R_T, F.M_TEST, F.PART_B_ACTIVE, F.TEST_X, F.train_length, S.load_new = saved
    # load_archive: сборка и загрузка подменены (сырые ответы не читаются) — состав сред, толпа, время на задачу
    saved = (F.X5.X4.merge_d4, S.load_new)
    calls = []

    def fake_load(mdir):
        ph = 'test7' if mdir.endswith('test7') else 'pilot7'
        names = [f'T_X{x}_p3' for x in F.ARCH_X[ph]]
        envs_ = {n: dict(meta=dict(name=n), problems=[{}] * 1100, heads=[dict(model=m) for m in V.CROWD]) for n in names}
        heads_ = [dict(model=m, repo=spec.split('@')[0], revision=spec.split('@')[1], versions=[dict(V.PILOT_VERSIONS)],
                       seconds_env={n: 550.0 + 10 * i for i, n in enumerate(names)}) for m, spec in V.CROWD.items()]
        return dict(heads=heads_, head_errors=[]), envs_
    F.X5.X4.merge_d4 = lambda out, ph, fam, dirs: calls.append((ph, fam, len(dirs)))
    S.load_new = fake_load
    try:
        envs_a, ph_a, info_a = F.load_archive('/нет')
        ok = len(envs_a) == 34 and calls == [('test7', 'thousands', 168), ('pilot7', 'thousands', 70)] \
            and abs(info_a['test7']['sec_per_task_max'] - (550 + 230) / 1100) < 1e-12 and len(info_a['pilot7']['crowd_effective']) == 7
        check('load_archive: 34 среды, сборка test7 и пилота 3 по 7 голов, время на задачу', ok, f"вызовы {calls}")
    finally:
        F.X5.X4.merge_d4, S.load_new = saved
    # train_length: сборка и загрузка подменены, эталон — заглушка; путь доходит до сверки r_L с константой кода (R_L) — СТОП
    saved = (W.merge, S.load_new, F.LEN_REF)
    heads_l = [dict(model=m, repo=spec.split('@')[0], revision=spec.split('@')[1], versions=[dict(V.PILOT_VERSIONS)]) for m, spec in V.CROWD.items()]
    with tempfile.TemporaryDirectory() as td:
        refp = os.path.join(td, 'ref.json')
        with open(refp, 'w', encoding='utf-8') as fh:
            json.dump(dict(ref, crowd_effective=list(V.CROWD)), fh)
        W.merge = lambda out, ph, fam, dirs: None
        S.load_new = lambda mdir: (dict(heads=heads_l, head_errors=[]), lens)
        F.LEN_REF = refp
        msg = ''
        try:
            F.train_length(td, 0, 1)
        except F.Stop as e:
            msg = str(e)
        finally:
            W.merge, S.load_new, F.LEN_REF = saved
    check('train_length: путь до сверки r_L с константой кода; чужое r_L — СТОП', 'r_L пересчитан' in msg, msg[:90])
    print(f'провалов: {len(FAILS)} {FAILS}')
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
