"""CHILD-02: пересчёт главных чисел другим кодом — без child01_analyze, stats01 и secondary01r (второй способ, правило CLAUDE.md).
Читает прогоны прямо из json, считает меры, разности, наклоны и средние по сидам заново и сверяет со значениями child02_results.json
(или pilot_results.json). Интервалы и p не пересчитываются: здесь сверяются средние, число сидов с плюсом и число задач с плюсом.
  python3 recheck02.py <каталог прогонов> <результаты анализа json> <каталог вывода> → recheck02.json"""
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
        j = json.loads(p.read_text()); s = j['series']
        M[(j['task'], j['arm'], j['seed'])] = dict(W=late_mean([a - b for a, b in zip(s['c_fix'], s['t_fix'])]), T=late_mean(s['t_fix']))
    return M


def slope(pts):
    """Наклон МНК y по q; pts — пары (q, y)."""
    qm = sum(q for q, _ in pts) / len(pts); ym = sum(y for _, y in pts) / len(pts)
    return sum((q - qm) * (y - ym) for q, y in pts) / sum((q - qm) ** 2 for q, _ in pts)


def summarize(vals):
    """vals: {(задача, сид): x} → среднее по сидам средних по задачам, сидов с плюсом, задач с плюсом (по средним задач)."""
    seeds = sorted({s for _, s in vals}); tasks = sorted({t for t, _ in vals})
    sm = [sum(vals[(t, s)] for t in tasks if (t, s) in vals) / sum(1 for t in tasks if (t, s) in vals) for s in seeds]
    tm = {t: sum(vals[(t, s)] for s in seeds if (t, s) in vals) / sum(1 for s in seeds if (t, s) in vals) for t in tasks}
    return dict(mean=sum(sm) / len(sm), seeds_positive=sum(1 for x in sm if x > 1e-12), tasks_positive=sum(1 for x in tm.values() if x > 0))


if __name__ == '__main__':
    M = read(sys.argv[1]); res = json.load(open(sys.argv[2])); outdir = sys.argv[3]
    seeds = sorted({k[2] for k in M})
    calc = {}
    calc['R1_alt_dose_slope_with_RND'] = summarize({(t, s): -slope([(q, M[(t, a, s)]['W']) for a, q in FULL]) for t in T5 for s in seeds})
    calc['H1_truth_ALT50_minus_PAUSE50'] = summarize({(t, s): M[(t, 'ALT_50', s)]['T'] - M[(t, 'PAUSE_50', s)]['T'] for t in T6 for s in seeds})
    calc['H2_purge_PAUSE50_minus_ALT50'] = summarize({(t, s): M[(t, 'PAUSE_50', s)]['W'] - M[(t, 'ALT_50', s)]['W'] for t in T5 for s in seeds})
    calc['H3_pause_dose_slope'] = summarize({(t, s): -slope([(q, M[(t, a, s)]['W']) for a, q in PAU]) for t in T5 for s in seeds})
    calc['H4_exam_slope_minus_pause_slope'] = summarize({(t, s): -slope([(q, M[(t, a, s)]['W']) for a, q in ALT]) + slope([(q, M[(t, a, s)]['W']) for a, q in PAU]) for t in T5 for s in seeds})
    calc['D2_truth_ALT50_minus_NOISE50'] = summarize({(t, s): M[(t, 'ALT_50', s)]['T'] - M[(t, 'NOISE_50', s)]['T'] for t in T6 for s in seeds})
    calc['D3a_truth_PAUSE50_minus_NOISE50'] = summarize({(t, s): M[(t, 'PAUSE_50', s)]['T'] - M[(t, 'NOISE_50', s)]['T'] for t in T6 for s in seeds})
    room = lambda a, s: sum(M[(t, a, s)]['W'] for t in T5) / sum(1 - M[(t, a, s)]['T'] for t in T5)
    calc['D4a_room_share_PAUSE50_minus_ALT50'] = summarize({('T2–T6', s): room('PAUSE_50', s) - room('ALT_50', s) for s in seeds if all(sum(1 - M[(t, a, s)]['T'] for t in T5) > 1e-9 for a in ('PAUSE_50', 'ALT_50'))})
    out = dict(runs=len(M), seeds=seeds, checks={})
    for k, c in calc.items():
        r = res[k]; same = abs(c['mean'] - r['mean']) <= 1e-5 + 1e-9 and c['seeds_positive'] == r['seeds_positive'] and (k.startswith('D4a') or c['tasks_positive'] == r['tasks_positive'])
        out['checks'][k] = dict(recheck=dict(mean=round(c['mean'], 6), seeds_positive=c['seeds_positive'], tasks_positive=c['tasks_positive']),
                                analysis=dict(mean=r['mean'], seeds_positive=r['seeds_positive'], tasks_positive=r.get('tasks_positive')), same=bool(same))
    out['mismatches'] = [k for k, v in out['checks'].items() if not v['same']]
    json.dump(out, open(os.path.join(outdir, 'recheck02.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    for k, v in out['checks'].items(): print(('совпало ' if v['same'] else 'РАСХОЖДЕНИЕ ') + k, v['recheck'], v['analysis'])
    print('расхождений:', len(out['mismatches']))
    sys.exit(1 if out['mismatches'] else 0)
