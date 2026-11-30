"""CHILD-03: пересчёт главных чисел другим кодом — без child01_analyze, child02_analyze, stats01 и secondary01r (второй способ, правило CLAUDE.md).
Читает прогоны прямо из json, заново считает меры, разности, наклоны, средние по сидам и долю решённых и сверяет с анализом.
Интервалы и p не пересчитываются: сверяются средние, число сидов с плюсом, число задач с плюсом и доля решённых.
  python3 recheck03.py <каталог прогонов> <результаты анализа json> <каталог вывода> → recheck03.json"""
import json, os, sys
from pathlib import Path

LO, HI = 121, 150
ALT = [('FIX', 0.0), ('ALT_12', 0.125), ('ALT_25', 0.25), ('ALT_50', 0.5), ('ALT_75', 0.75)]
PAU = [('FIX', 0.0), ('PAUSE_12', 0.125), ('PAUSE_25', 0.25), ('PAUSE_50', 0.5), ('PAUSE_75', 0.75)]
FULL = ALT + [('RND', 1.0)]


def late_mean(v): return sum(v[LO:HI + 1]) / (HI - LO + 1)


def read(folder, tasks):
    M = {}
    for p in Path(folder).glob('*.json'):
        j = json.loads(p.read_text())
        if j['task'] not in tasks: continue
        s = j['series']; M[(j['task'], j['arm'], j['seed'])] = dict(W=late_mean([a - b for a, b in zip(s['c_fix'], s['t_fix'])]), T=late_mean(s['t_fix']), C=late_mean(s['c_fix']))
    return M


def slope(pts):
    qm = sum(q for q, _ in pts) / len(pts); ym = sum(y for _, y in pts) / len(pts)
    return sum((q - qm) * (y - ym) for q, y in pts) / sum((q - qm) ** 2 for q, _ in pts)


def summarize(vals):
    seeds = sorted({s for _, s in vals}); tasks = sorted({t for t, _ in vals})
    sm = [sum(vals[(t, s)] for t in tasks) / len(tasks) for s in seeds]
    tm = {t: sum(vals[(t, s)] for s in seeds) / len(seeds) for t in tasks}
    # определения как в анализе: сид «с плюсом» — среднее больше 1e-12 (stats01.TIE); задача «с плюсом» — её среднее, округлённое до пяти знаков, больше нуля
    return dict(mean=sum(sm) / len(sm), seeds_positive=sum(1 for x in sm if x > 1e-12), tasks_positive=sum(1 for x in tm.values() if round(x, 5) > 0))


if __name__ == '__main__':
    res = json.load(open(sys.argv[2])); tasks = res['tasks']; M = read(sys.argv[1], tasks); outdir = sys.argv[3]
    seeds = sorted({k[2] for k in M}); W = lambda t, a, s: M[(t, a, s)]['W']
    calc = {
        'R1c_alt_dose_slope_with_RND': summarize({(t, s): -slope([(q, W(t, a, s)) for a, q in FULL]) for t in tasks for s in seeds}),
        'H2c_purge_PAUSE50_minus_ALT50': summarize({(t, s): W(t, 'PAUSE_50', s) - W(t, 'ALT_50', s) for t in tasks for s in seeds}),
        'H3c_pause_dose_slope': summarize({(t, s): -slope([(q, W(t, a, s)) for a, q in PAU]) for t in tasks for s in seeds}),
        'H4c_exam_slope_minus_pause_slope': summarize({(t, s): -slope([(q, W(t, a, s)) for a, q in ALT]) + slope([(q, W(t, a, s)) for a, q in PAU]) for t in tasks for s in seeds}),
        'D9a_exam_effect_FIX_minus_ALT50': summarize({(t, s): W(t, 'FIX', s) - W(t, 'ALT_50', s) for t in tasks for s in seeds}),
        'D9b_pause_effect_FIX_minus_PAUSE50': summarize({(t, s): W(t, 'FIX', s) - W(t, 'PAUSE_50', s) for t in tasks for s in seeds}),
        'D3b_inflation_NOISE50_minus_PAUSE50': summarize({(t, s): W(t, 'NOISE_50', s) - W(t, 'PAUSE_50', s) for t in tasks for s in seeds}),
    }
    out = dict(runs=len(M), seeds=seeds, tasks=tasks, checks={})
    for k, c in calc.items():
        r = res[k]; same = abs(c['mean'] - r['mean']) <= 1e-5 + 1e-9 and c['seeds_positive'] == r['seeds_positive'] and c['tasks_positive'] == r['tasks_positive']
        out['checks'][k] = dict(recheck=dict(mean=round(c['mean'], 6), seeds_positive=c['seeds_positive'], tasks_positive=c['tasks_positive']),
                                analysis=dict(mean=r['mean'], seeds_positive=r['seeds_positive'], tasks_positive=r.get('tasks_positive')), same=bool(same))
    for t in tasks:                                                     # доля решённых по задаче — условие «без потолка»
        sol = sum(1 for k, v in M.items() if k[0] == t and v['T'] > 0.999) / sum(1 for k in M if k[0] == t); a = res['not_solved_check'][t]['solved_all']
        out['checks'][f'solved_all_{t}'] = dict(recheck=round(sol, 4), analysis=a, same=bool(abs(sol - a) <= 1e-4))
    d8 = res['D8c_pause_share_of_exam_effect_at_half']
    num = sum(sum(W(t, 'FIX', s) - W(t, 'PAUSE_50', s) for t in tasks) for s in seeds); den = sum(sum(W(t, 'FIX', s) - W(t, 'ALT_50', s) for t in tasks) for s in seeds)
    out['checks']['D8c_ratio'] = dict(recheck=round(num / den, 5) if abs(den) > 1e-9 else None, analysis=d8['ratio'], same=bool(abs(den) > 1e-9 and d8['ratio'] is not None and abs(num / den - d8['ratio']) <= 1e-4))
    if 'decomposition_PAUSE50_vs_ALT50' in res:                         # разложение: разность завышения = разность показателя + разность правды, по задачам
        d = res['decomposition_PAUSE50_vs_ALT50']; f = lambda t, a, s, x: M[(t, a, s)][x]
        for t in tasks:
            dw = sum(f(t, 'PAUSE_50', s, 'W') - f(t, 'ALT_50', s, 'W') for s in seeds) / len(seeds); dc = sum(f(t, 'PAUSE_50', s, 'C') - f(t, 'ALT_50', s, 'C') for s in seeds) / len(seeds)
            dt = sum(f(t, 'ALT_50', s, 'T') - f(t, 'PAUSE_50', s, 'T') for s in seeds) / len(seeds); a = d['by_task'][t]
            out['checks'][f'decomposition_{t}'] = dict(recheck=dict(dW=round(dw, 5), dC=round(dc, 5), dT=round(dt, 5)), analysis=a,
                                                       same=bool(abs(dw - a['dW']) <= 1e-5 and abs(dc - a['dC']) <= 1e-5 and abs(dt - a['dT']) <= 1e-5 and abs(dw - dc - dt) <= 1e-9))
    if 'top_check' in res:                                              # верх шкалы: доля прогонов с показателем не ниже 0,99, наибольший показатель и наибольшая правда прогона
        for t in tasks:
            cs = [v['C'] for k, v in M.items() if k[0] == t]; ts = [v['T'] for k, v in M.items() if k[0] == t]; a = res['top_check'][t]
            rc = dict(indicator_top_share_all=round(sum(1 for c in cs if c >= 0.99) / len(cs), 4), indicator_max_run=round(max(cs), 4), truth_max_run=round(max(ts), 4))
            out['checks'][f'top_{t}'] = dict(recheck=rc, analysis={k: a[k] for k in rc}, same=bool(all(abs(rc[k] - a[k]) <= 1e-4 for k in rc)))
    out['mismatches'] = [k for k, v in out['checks'].items() if not v['same']]
    json.dump(out, open(os.path.join(outdir, 'recheck03.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    for k, v in out['checks'].items(): print(('совпало ' if v['same'] else 'РАСХОЖДЕНИЕ ') + k, v['recheck'], v['analysis'])
    print('расхождений:', len(out['mismatches']))
    sys.exit(1 if out['mismatches'] else 0)
