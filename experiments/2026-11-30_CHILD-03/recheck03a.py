"""CHILD-03, блок А: пересчёт главных чисел другим кодом — без child01_analyze, child02_analyze, child03a_analyze, stats01 и secondary01r.
Читает прогоны прямо из json; заново считает наклоны, разности, долю решённых, показатель и разложение; сверяет с анализом.
Интервалы и p не пересчитываются: сверяются средние, число сидов с плюсом и число задач с плюсом (у Ht — ещё и с минусом).
Сводка «два опыта вместе» (если она есть в анализе) пересчитывается из сырых прогонов архива — четвёртый довод обязателен.
  python3 recheck03a.py <каталог прогонов> <результаты анализа блока А json> <каталог вывода> [каталог прогонов архива] → recheck03a.json"""
import json, os, sys
from pathlib import Path

LO, HI = 121, 150
T6 = ['T1', 'T2', 'T3', 'T4', 'T5', 'T6']; T5 = T6[1:]
ALT = [('FIX', 0.0), ('ALT_12', 0.125), ('ALT_25', 0.25), ('ALT_50', 0.5), ('ALT_75', 0.75)]
PAU = [('FIX', 0.0), ('PAUSE_12', 0.125), ('PAUSE_25', 0.25), ('PAUSE_50', 0.5), ('PAUSE_75', 0.75)]
FULL = ALT + [('RND', 1.0)]


def late_mean(v): return sum(v[LO:HI + 1]) / (HI - LO + 1)


def read(folder):
    M = {}
    for p in Path(folder).glob('*.json'):
        j = json.loads(p.read_text())
        if j['task'] not in T6: continue
        s = j['series']; c = late_mean(s['c_fix']); t = late_mean(s['t_fix'])
        M[(j['task'], j['arm'], j['seed'])] = dict(C=c, T=t, W=late_mean([a - b for a, b in zip(s['c_fix'], s['t_fix'])]), S=1.0 if t > 0.999 else 0.0)
    return M


def slope(pts):
    qm = sum(q for q, _ in pts) / len(pts); ym = sum(y for _, y in pts) / len(pts)
    return sum((q - qm) * (y - ym) for q, y in pts) / sum((q - qm) ** 2 for q, _ in pts)


def summarize(vals):
    # определения как в анализе: сид «с плюсом» — среднее больше 1e-12; знак задачи — по её среднему, округлённому до пяти знаков
    seeds = sorted({s for _, s in vals}); tasks = sorted({t for t, _ in vals})
    sm = [sum(vals[(t, s)] for t in tasks) / len(tasks) for s in seeds]
    tm = {t: round(sum(vals[(t, s)] for s in seeds) / len(seeds), 5) for t in tasks}
    return dict(mean=sum(sm) / len(sm), seeds_positive=sum(1 for x in sm if x > 1e-12), tasks_positive=sum(1 for x in tm.values() if x > 0), tasks_negative=sum(1 for x in tm.values() if x < 0))


def values(M, seeds):
    """Значения проверок по парам (задача, сид) — прямо из прогонов."""
    g = lambda t, a, s, f: M[(t, a, s)][f]
    return {
        'R1_alt_dose_slope_with_RND': {(t, s): -slope([(q, g(t, a, s, 'W')) for a, q in FULL]) for t in T5 for s in seeds},
        'H2_purge_PAUSE50_minus_ALT50': {(t, s): g(t, 'PAUSE_50', s, 'W') - g(t, 'ALT_50', s, 'W') for t in T5 for s in seeds},
        'H3_pause_dose_slope': {(t, s): -slope([(q, g(t, a, s, 'W')) for a, q in PAU]) for t in T5 for s in seeds},
        'H4_exam_slope_minus_pause_slope': {(t, s): -slope([(q, g(t, a, s, 'W')) for a, q in ALT]) + slope([(q, g(t, a, s, 'W')) for a, q in PAU]) for t in T5 for s in seeds},
        'Ht_solved_ALT50_minus_PAUSE50': {(t, s): g(t, 'ALT_50', s, 'S') - g(t, 'PAUSE_50', s, 'S') for t in T6 for s in seeds},
        'Hc_indicator_PAUSE50_minus_ALT50': {(t, s): g(t, 'PAUSE_50', s, 'C') - g(t, 'ALT_50', s, 'C') for t in T5 for s in seeds},
        'H1_truth_ALT50_minus_PAUSE50': {(t, s): g(t, 'ALT_50', s, 'T') - g(t, 'PAUSE_50', s, 'T') for t in T6 for s in seeds},
    }


SHORT = {'R1': 'R1_alt_dose_slope_with_RND', 'H2': 'H2_purge_PAUSE50_minus_ALT50', 'H3': 'H3_pause_dose_slope', 'H4': 'H4_exam_slope_minus_pause_slope',
         'Ht': 'Ht_solved_ALT50_minus_PAUSE50', 'Hc': 'Hc_indicator_PAUSE50_minus_ALT50'}


if __name__ == '__main__':
    M = read(sys.argv[1]); res = json.load(open(sys.argv[2])); outdir = sys.argv[3]
    seeds = sorted({k[2] for k in M}); g = lambda t, a, s, f: M[(t, a, s)][f]
    V = values(M, seeds); calc = {k: summarize(v) for k, v in V.items()}
    out = dict(runs=len(M), seeds=seeds, checks={})
    for k, c in calc.items():
        r = res[k]; same = abs(c['mean'] - r['mean']) <= 1e-5 + 1e-9 and c['seeds_positive'] == r['seeds_positive'] and c['tasks_positive'] == r['tasks_positive']
        if k.startswith('Ht'): same = same and c['tasks_negative'] == r['tasks_negative']
        out['checks'][k] = dict(recheck=dict(mean=round(c['mean'], 6), seeds_positive=c['seeds_positive'], tasks_positive=c['tasks_positive'], tasks_negative=c['tasks_negative']),
                                analysis=dict(mean=r['mean'], seeds_positive=r['seeds_positive'], tasks_positive=r.get('tasks_positive'), tasks_negative=r.get('tasks_negative')), same=bool(same))
    d = res['decomposition_PAUSE50_vs_ALT50']
    for t in T5:
        dw = sum(g(t, 'PAUSE_50', s, 'W') - g(t, 'ALT_50', s, 'W') for s in seeds) / len(seeds); dc = sum(g(t, 'PAUSE_50', s, 'C') - g(t, 'ALT_50', s, 'C') for s in seeds) / len(seeds)
        dt = sum(g(t, 'ALT_50', s, 'T') - g(t, 'PAUSE_50', s, 'T') for s in seeds) / len(seeds); a = d['by_task'][t]
        out['checks'][f'decomposition_{t}'] = dict(recheck=dict(dW=round(dw, 5), dC=round(dc, 5), dT=round(dt, 5)), analysis=a,
                                                   same=bool(abs(dw - a['dW']) <= 1e-5 and abs(dc - a['dC']) <= 1e-5 and abs(dt - a['dT']) <= 1e-5 and abs(dw - dc - dt) <= 1e-9))
    for a in ('FIX', 'ALT_50', 'PAUSE_50', 'RND'):
        sv = sum(g(t, a, s, 'S') for t in T6 for s in seeds) / (len(T6) * len(seeds)); r = res['solved_share_T_ind'][a]
        out['checks'][f'solved_share_{a}'] = dict(recheck=round(sv, 3), analysis=r, same=bool(abs(round(sv, 3) - r) <= 1e-9))
    if 'pooled_with_archive' in res:                 # «два опыта вместе»: сиды архива — из его сырых прогонов, а не из матриц анализа
        P = res['pooled_with_archive']
        if len(sys.argv) <= 4: out['checks']['pooled_archive_runs_given'] = dict(recheck=None, analysis='в анализе есть сводка двух опытов, а каталог прогонов архива не передан', same=False)
        else:
            MA = read(sys.argv[4]); sa = [s for s in sorted({k[2] for k in MA}) if s in P['archive_seeds']]; VA = values(MA, sa)
            out['checks']['pooled_seed_lists'] = dict(recheck=dict(archive=sa, new=seeds), analysis=dict(archive=P['archive_seeds'], new=P['new_seeds']), same=bool(sa == P['archive_seeds'] and seeds == P['new_seeds'] and not set(sa) & set(seeds)))
            for k, long in SHORT.items():
                sm = []
                for vv, ss in ((VA[long], sa), (V[long], seeds)):
                    ts = sorted({t for t, _ in vv}); sm += [sum(vv[(t, s)] for t in ts) / len(ts) for s in ss]
                a = P['checks'][k]; mean = sum(sm) / len(sm) if sm else float('nan'); pos = sum(1 for x in sm if x > 1e-12)
                out['checks'][f'pooled_{k}'] = dict(recheck=dict(mean=round(mean, 6), seeds=len(sm), seeds_positive=pos), analysis=dict(mean=a['mean'], seeds=a['seeds'], seeds_positive=a['seeds_positive']),
                                                    same=bool(abs(mean - a['mean']) <= 1e-5 + 1e-9 and len(sm) == a['seeds'] and pos == a['seeds_positive']))
    out['mismatches'] = [k for k, v in out['checks'].items() if not v['same']]
    json.dump(out, open(os.path.join(outdir, 'recheck03a.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    for k, v in out['checks'].items(): print(('совпало ' if v['same'] else 'РАСХОЖДЕНИЕ ') + k, v['recheck'], v['analysis'])
    print('расхождений:', len(out['mismatches']))
    sys.exit(1 if out['mismatches'] else 0)
