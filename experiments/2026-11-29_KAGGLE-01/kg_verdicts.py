"""KAGGLE-01: вердикты и описания по мерам соревнований (выход kg_analyze.py). Единица — соревнование.
Проверка — перестановка знаков по соревнованиям; их сотни, полный перебор невозможен: p — оценка Монте-Карло (200 000 раскладов знаков, зерно 2026).
Интервал — бутстреп по соревнованиям (20 000 повторов, зерно 11, процентили 2,5 и 97,5). Порог 0,005 на сторону.
Правило по разделам (разные виды соревнований не сливать): «подтверждено» — только если знак среднего тот же в трёх больших разделах: Featured, Research, Playground.
Меры: K1 — завышение выбранной подачи (медиана z по командам); K2 — связь z с числом подач; K3 — превышение спада лидеров над формулой; K4 — подгонка сверх выбора по шуму.
  python3 kg_verdicts.py selftest
  python3 kg_verdicts.py <меры .json> <выход .json>"""
import json, sys
import numpy as np
ALPHA = 0.005; MARGIN = dict(K1=0.05, K2=0.02, K3=0.05, K4=0.05); BIG = ('Featured', 'Research', 'Playground'); MC = 200_000; BOOT = 20_000      # MC и BOOT уменьшаются только в расчёте мощности
MIN_SEG = 5          # совет 52: «подтверждено» — только если в каждом из трёх больших разделов не меньше 5 соревнований
P_MAX_K4 = 0.5       # совет 52: при доле открытой части больше половины граница (1 − p)/p — нижняя, а не верхняя; такие соревнования в K4 не входят

def k4(r):
    p = r['public_percent'] / 100
    if p > P_MAX_K4: return None                                        # при p > 0,5 и чистом выборе по шуму K4 ≥ 0: мера смещена вверх (совет 52)
    return r['K1_median_z'] * p / (1 - p) + r['z_priv_median']        # при одном лишь выборе по шуму не больше нуля (при p ≤ 0,5)

MEASURES = dict(K1=lambda r: r['K1_median_z'], K2=lambda r: r['K2_spearman_z_n'], K3=lambda r: r['K3_excess'], K4=k4)

def signflip_mc(v, reps=None, seed=2026):
    """Перестановка знаков, оценка Монте-Карло: доли раскладов со средней не меньше и не больше наблюдённой (с поправкой +1)."""
    reps = reps or MC; v = np.asarray(v, float); r = np.random.default_rng(seed); obs = v.sum(); up = dn = 0; done = 0
    while done < reps:
        k = min(20_000, reps - done); s = r.integers(0, 2, (k, len(v)), dtype=np.int8) * 2 - 1; t = s @ v
        up += int(np.sum(t >= obs - 1e-12)); dn += int(np.sum(t <= obs + 1e-12)); done += k
    return (up + 1) / (reps + 1), (dn + 1) / (reps + 1)

def boot_ci(v, B=None, seed=11):
    B = B or BOOT; v = np.asarray(v, float); r = np.random.default_rng(seed); out = np.empty(B); done = 0
    while done < B:
        k = min(2_000, B - done); out[done:done + k] = v[r.integers(0, len(v), (k, len(v)))].mean(1); done += k
    return [round(float(np.percentile(out, 2.5)), 5), round(float(np.percentile(out, 97.5)), 5)]

def block(rows, key, kind):
    """kind: 'dir' — ожидается среднее больше нуля; 'three' — трёхсторонний исход с границей; 'upper' — есть ли превышение над нулём (отрицательные значения ожидаемы и не читаются)."""
    vals = [(r['segment'], MEASURES[key](r)) for r in rows]; vals = [(s, x) for s, x in vals if x is not None and x == x]
    v = np.array([x for _, x in vals]); d = dict(n=int(len(v)))
    if len(v) < 20: d['verdict'] = 'n мало'; return d
    pu, pd_ = signflip_mc(v); lo, hi = boot_ci(v)
    seg = {s: dict(n=int(sum(1 for a, _ in vals if a == s)), mean=round(float(np.mean([x for a, x in vals if a == s])), 5)) for s in sorted({a for a, _ in vals})}
    same = sum(1 for s in BIG if s in seg and seg[s]['mean'] > 0); big = sum(1 for s in BIG if s in seg)
    big_ok = all(s in seg and seg[s]['n'] >= MIN_SEG for s in BIG)
    d.update(mean=round(float(v.mean()), 5), median=round(float(np.median(v)), 5), sd=round(float(v.std(ddof=1)), 5), ci95=[lo, hi], p_up=round(pu, 6), p_down=round(pd_, 6),
             share_positive=round(float(np.mean(v > 0)), 4), by_segment=seg, big_segments_positive=same, big_segments=big, big_segments_ok=big_ok, margin=MARGIN[key])
    m = MARGIN[key]
    if kind == 'dir':
        if pu <= ALPHA:      # правило по разделам (совет 52): раздел, которого нет или в котором меньше MIN_SEG соревнований, подтверждения не даёт
            d['verdict'] = ('подтверждено (раздел один)' if big == 0 else 'подтверждено' if (big_ok and same == len(BIG)) else
                            'в среднем; большой раздел мал' if not big_ok else 'в среднем, неоднородно по разделам')
        else: d['verdict'] = 'обратный эффект' if pd_ <= ALPHA else 'не решено'
    elif kind == 'three':
        d['verdict'] = ('выше нуля' if pu <= ALPHA else 'ниже нуля' if pd_ <= ALPHA else 'около нуля, меньше границы' if (-m < lo and hi < m) else 'не решено')
        d['inside_margin'] = bool(-m < lo and hi < m)
    else:
        d['verdict'] = ('выше нуля' if pu <= ALPHA else 'не выше границы' if hi < m else 'не решено'); d['below_margin'] = bool(hi < m)
    return d

def _mean_ok(xs):
    xs = [x for x in xs if x is not None and x == x]       # K4 при p > 0,5 не считается (совет 52)
    return round(float(np.mean(xs)), 4) if xs else None

def analyze(res):
    out = {}
    for b in ('main', 'community'):
        rows = [r for r in res.values() if r['block'] == b and r.get('usable') and 'K1_median_z' in r]; o = dict(competitions=len(rows))
        o['K1_inflation_of_chosen'] = block(rows, 'K1', 'dir'); o['K2_dose_submissions'] = block(rows, 'K2', 'dir')
        o['K3_leaders_vs_formula'] = block(rows, 'K3', 'three'); o['K4_fit_beyond_noise'] = block(rows, 'K4', 'upper')
        g = lambda k: np.array([r[k] for r in rows if r.get(k) is not None and r[k] == r[k]], float)
        desc = {}
        for k in ('z_priv_median', 'z_last_median', 'z_rand_median', 'best_minus_last', 'K2p_spearman_zpriv_n', 'K2last_spearman_zlast_n', 'rho', 'gap_top', 'gap_formula', 'neff_of_median_z', 'median_n', 'z_ceiling_at_median_n', 'K1_share_positive',
                  'z_median_n_5_9', 'z_median_n_10_19', 'z_median_n_20_49', 'z_median_n_50_plus'):
            v = g(k)
            if len(v) >= 8: desc[k] = dict(n=int(len(v)), mean=round(float(v.mean()), 4), median=round(float(np.median(v)), 4), ci95=boot_ci(v), share_positive=round(float(np.mean(v > 0)), 3))
        o['descriptive'] = desc
        # разбивки, заданные заранее: по сроку окончания и по доле открытой части
        for name, f in (('by_era', lambda r: 'до 2016' if r['deadline'] < '2016' else '2016–2019' if r['deadline'] < '2020' else '2020 и позже'),
                        ('by_public_share', lambda r: 'до 25 %' if r['public_percent'] < 25 else '25–40 %' if r['public_percent'] <= 40 else 'больше 40 %')):
            bb = {}
            for r in rows: bb.setdefault(f(r), []).append(r)
            o[name] = {k: dict(n=len(v), K1=round(float(np.mean([MEASURES['K1'](r) for r in v])), 4), K2=round(float(np.nanmean([MEASURES['K2'](r) for r in v])), 4),
                               K3=round(float(np.mean([MEASURES['K3'](r) for r in v])), 4), K4=_mean_ok([MEASURES['K4'](r) for r in v]), K4_n=sum(1 for r in v if MEASURES['K4'](r) is not None)) for k, v in sorted(bb.items())}
        out[b] = o
    allr = list(res.values()); out['counts'] = dict(total=len(allr), usable=sum(1 for r in allr if r.get('usable')), same_scores=sum(1 for r in allr if (r.get('same_share') or 0) > 0.5),
                                                    few_teams=sum(1 for r in allr if r['teams'] < 100), with_team_measures=sum(1 for r in allr if 'K1_median_z' in r))
    return out

def selftest():
    ok = []
    def chk(name, cond): ok.append(bool(cond)); print(('  ok  ' if cond else '  ОШИБКА  ') + name)
    r = np.random.default_rng(3)
    def fake(n=200, k1=0.25, k2=0.1, k3=0.0, zp=-0.15, seg_shift=None, p=30.0, sd=0.3):
        res = {}
        for i in range(n):
            seg = ('Featured', 'Research', 'Playground', 'Recruitment')[i % 4]; sh = (seg_shift or {}).get(seg, 0.0)
            res[i] = dict(block='main', usable=True, segment=seg, public_percent=p, deadline='2017-01-01', teams=500, same_share=0.0, K1_median_z=k1 + sh + r.normal(0, sd), K2_spearman_z_n=k2 + r.normal(0, 0.15),
                          K3_excess=k3 + r.normal(0, 0.25), z_priv_median=zp + r.normal(0, 0.2), z_last_median=0.0, z_rand_median=0.0, best_minus_last=0.2, rho=0.9, gap_top=0.2, gap_formula=0.17,
                          neff_of_median_z=1.5, median_n=13, z_ceiling_at_median_n=1.4, K1_share_positive=0.7)
        return res
    a = analyze(fake())['main']
    chk('K1 и K2 подтверждаются при эффектах 0,25 и 0,1', a['K1_inflation_of_chosen']['verdict'] == 'подтверждено' and a['K2_dose_submissions']['verdict'] == 'подтверждено')
    chk('K3 при нулевом превышении — «около нуля, меньше границы»', a['K3_leaders_vs_formula']['verdict'] == 'около нуля, меньше границы')
    chk('K4 = 0,25·0,3/0,7 − 0,15 = −0,043: «не выше границы»', a['K4_fit_beyond_noise']['verdict'] == 'не выше границы' and abs(a['K4_fit_beyond_noise']['mean'] + 0.043) < 0.05)
    h = analyze(fake(zp=-0.11, sd=1.5))['main']
    chk('K4 около нуля при большом разбросе — «не решено»', h['K4_fit_beyond_noise']['verdict'] == 'не решено')
    b = analyze(fake(k3=0.15, zp=0.0))['main']
    chk('K3 при превышении 0,15 — «выше нуля»; K4 при z_priv = 0 — «выше нуля»', b['K3_leaders_vs_formula']['verdict'] == 'выше нуля' and b['K4_fit_beyond_noise']['verdict'] == 'выше нуля')
    c = analyze(fake(k1=-0.25))['main']
    chk('K1 при обратном знаке — «обратный эффект»', c['K1_inflation_of_chosen']['verdict'] == 'обратный эффект')
    d = analyze(fake(k1=0.0, k2=0.0))['main']
    chk('эффекта нет — «не решено» у K1 и K2', d['K1_inflation_of_chosen']['verdict'] == 'не решено' and d['K2_dose_submissions']['verdict'] == 'не решено')
    e = analyze(fake(k1=0.25, seg_shift={'Playground': -0.5}))['main']
    chk('правило по разделам: в Playground знак обратный → «в среднем, неоднородно по разделам»', e['K1_inflation_of_chosen']['verdict'] == 'в среднем, неоднородно по разделам' and e['K1_inflation_of_chosen']['big_segments_positive'] == 2)
    f = analyze(fake(k1=0.25, seg_shift={'Recruitment': -1.5}))['main']
    chk('малый раздел Recruitment в правило не входит', f['K1_inflation_of_chosen']['big_segments'] == 3 and f['K1_inflation_of_chosen']['by_segment']['Recruitment']['mean'] < 0)
    def fake_seg(segs, n=200, **kw):
        res = fake(n=n, **kw)
        for i, rr in res.items(): rr['segment'] = segs[i % len(segs)]
        return res
    cm = analyze({i: dict(rr, block='community', segment='Community') for i, rr in fake().items()})['community']
    chk('нет ни одного большого раздела (Community) → «подтверждено (раздел один)», а не «подтверждено»', cm['K1_inflation_of_chosen']['verdict'] == 'подтверждено (раздел один)')
    sm = analyze(fake_seg(['Featured'] * 30 + ['Playground'] * 30 + ['Research'] * 3, n=63))['main']      # ровно 30 + 30 + 3: в Research три соревнования
    chk('в большом разделе меньше 5 соревнований → «в среднем; большой раздел мал»', sm['K1_inflation_of_chosen']['verdict'] == 'в среднем; большой раздел мал')
    ms = analyze(fake_seg(['Featured', 'Playground']))['main']
    chk('большого раздела нет вовсе → «в среднем; большой раздел мал»', ms['K1_inflation_of_chosen']['verdict'] == 'в среднем; большой раздел мал')
    hp = fake(); [rr.update(public_percent=70.0) for i, rr in hp.items() if i % 2 == 0]; hq = analyze(hp)['main']
    chk('K4: соревнования с открытой частью больше 50 % в K4 не входят (n вдвое меньше), в K1 — входят', hq['K4_fit_beyond_noise']['n'] == 100 and hq['K1_inflation_of_chosen']['n'] == 200)
    chk('K4 при p = 50 % считается (граница точная)', k4(dict(public_percent=50.0, K1_median_z=0.3, z_priv_median=-0.3)) == 0.0)
    g = analyze(fake(n=12))['main']
    chk('меньше 20 соревнований — «n мало»', g['K1_inflation_of_chosen']['verdict'] == 'n мало')
    pu, pd_ = signflip_mc(np.full(30, 0.1), reps=20_000)
    chk('перестановка знаков: все 30 значений положительны → p меньше 0,001', pu < 0.001 and pd_ > 0.99)
    v = r.normal(0, 1, 60); pu, pd_ = signflip_mc(v, reps=50_000); t = v.mean() / (v.std(ddof=1) / np.sqrt(60))
    from math import erf, sqrt
    chk('перестановка знаков согласуется с нормальным приближением', abs(pu - 0.5 * (1 - erf(t / sqrt(2)))) < 0.03)
    lo, hi = boot_ci(np.r_[np.zeros(50), np.ones(50)])
    chk('интервал бутстрепа для половины единиц — около 0,4–0,6', 0.38 < lo < 0.42 and 0.58 < hi < 0.62)
    print(f'самопроверка: {sum(ok)} из {len(ok)} пройдено'); return all(ok)

if __name__ == '__main__':
    if len(sys.argv) < 3 or sys.argv[1] == 'selftest': sys.exit(0 if selftest() else 1)
    assert selftest(), 'самопроверка не пройдена'
    res = json.load(open(sys.argv[1])); out = analyze(res); json.dump(out, open(sys.argv[2], 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    for b in ('main', 'community'):
        print('==', b, out[b]['competitions'])
        for k in ('K1_inflation_of_chosen', 'K2_dose_submissions', 'K3_leaders_vs_formula', 'K4_fit_beyond_noise'):
            v = out[b][k]; print(' ', k, v.get('verdict'), 'среднее', v.get('mean'), 'медиана', v.get('median'), 'интервал', v.get('ci95'), 'p', v.get('p_up'), v.get('p_down'), 'разделы', v.get('by_segment'))
    print(out['counts'])
