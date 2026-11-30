"""CHILD-03 (О6c): извлечение по архиву CHILD-01, CHILD-01R, CHILD-02 — для отбора задач «без потолка» (RULES_BEFORE_DATA.md §2)
и для мощности на прежних задачах. Данные уже виденные: это разведка для плана, вердиктов здесь нет.
  python3 design_stats.py <каталог вывода> <метка>=<каталог прогонов> [...]  → design_stats.json
Метки с суффиксом _test входят в «архив тестов» (правило §2); прочие (пилоты) — только в разбивку."""
import glob, json, os, sys

LO, HI, SOLVED = 121, 150, 0.999
MAX_ALL, MAX_ARM, MIN_FIX_W = 0.05, 0.1, 0.05                 # правило §2, записано до извлечения
ALT = [('FIX', 0.0), ('ALT_12', 0.125), ('ALT_25', 0.25), ('ALT_50', 0.5), ('ALT_75', 0.75)]
PAU = [('FIX', 0.0), ('PAUSE_12', 0.125), ('PAUSE_25', 0.25), ('PAUSE_50', 0.5), ('PAUSE_75', 0.75)]
FULL = ALT + [('RND', 1.0)]
TASKS = ['T1', 'T2', 'T3', 'T4', 'T5', 'T6', 'T7', 'T8', 'T9']


def late(v): return sum(v[LO:HI + 1]) / (HI - LO + 1)


def read(folder):
    M = {}
    for p in glob.glob(os.path.join(folder, '*.json')):
        j = json.load(open(p)); s = j['series']; t = late(s['t_fix'])
        M[(j['task'], j['arm'], j['seed'])] = dict(W=late([a - b for a, b in zip(s['c_fix'], s['t_fix'])]), T=t, S=float(t > SOLVED))
    return M


def mean(v): return sum(v) / len(v) if v else None


def sd(v):
    if len(v) < 2: return None
    m = mean(v); return (sum((x - m) ** 2 for x in v) / (len(v) - 1)) ** 0.5


def slope(pts):
    qm = mean([q for q, _ in pts]); ym = mean([y for _, y in pts])
    return sum((q - qm) * (y - ym) for q, y in pts) / sum((q - qm) ** 2 for q, _ in pts)


def by_task_arm(M):
    out = {}
    for t in TASKS:
        arms = sorted({a for (tt, a, _) in M if tt == t})
        if not arms: continue
        out[t] = {a: dict(n=len(v), W=round(mean([x['W'] for x in v]), 4), T=round(mean([x['T'] for x in v]), 4), solved=round(mean([x['S'] for x in v]), 4))
                  for a in arms for v in [[M[k] for k in M if k[0] == t and k[1] == a]]}
    return out


def contrasts(M):
    """По задачам: значения проверок CHILD-02 по сидам (только там, где есть все нужные ветви)."""
    out = {}
    for t in TASKS:
        seeds = sorted({s for (tt, a, s) in M if tt == t})
        def have(arms, s): return all((t, a, s) in M for a in arms)
        def col(f, arms): return [f(s) for s in seeds if have(arms, s)]
        W = lambda a, s: M[(t, a, s)]['W']; T = lambda a, s: M[(t, a, s)]['T']
        c = {'H2_PAUSE50_minus_ALT50': col(lambda s: W('PAUSE_50', s) - W('ALT_50', s), ['PAUSE_50', 'ALT_50']),
             'EX_FIX_minus_ALT50': col(lambda s: W('FIX', s) - W('ALT_50', s), ['FIX', 'ALT_50']),
             'PA_FIX_minus_PAUSE50': col(lambda s: W('FIX', s) - W('PAUSE_50', s), ['FIX', 'PAUSE_50']),
             'R1_slope_with_RND': col(lambda s: -slope([(q, W(a, s)) for a, q in FULL]), [a for a, _ in FULL]),
             'H3_pause_slope': col(lambda s: -slope([(q, W(a, s)) for a, q in PAU]), [a for a, _ in PAU]),
             'H4_slope_ALT_minus_PAUSE': col(lambda s: -slope([(q, W(a, s)) for a, q in ALT]) + slope([(q, W(a, s)) for a, q in PAU]), [a for a, _ in ALT + PAU]),
             'TR_truth_ALT50_minus_PAUSE50': col(lambda s: T('ALT_50', s) - T('PAUSE_50', s), ['ALT_50', 'PAUSE_50'])}
        c = {k: dict(n=len(v), mean=round(mean(v), 5), sd=round(sd(v), 5) if sd(v) is not None else None, values=[round(x, 5) for x in v]) for k, v in c.items() if v}
        if c: out[t] = c
    return out


if __name__ == '__main__':
    outdir = sys.argv[1]; src = dict(a.split('=', 1) for a in sys.argv[2:])
    D = {lab: read(f) for lab, f in src.items()}
    out = dict(rule=dict(max_solved_all=MAX_ALL, max_solved_arm=MAX_ARM, min_fix_W=MIN_FIX_W, solved_above=SOLVED, window=[LO, HI]),
               runs={lab: len(M) for lab, M in D.items()}, by_task_arm={lab: by_task_arm(M) for lab, M in D.items()},
               contrasts={lab: contrasts(M) for lab, M in D.items() if any(k[1].startswith('PAUSE') for k in M)})
    # ── правило §2 по архиву тестов (метки *_test), ветви — все, какие есть ──
    P = {}
    for lab, M in D.items():
        if lab.endswith('_test'):
            for (t, a, s), v in M.items(): P[(lab, t, a, s)] = v
    sel = {}
    for t in TASKS:
        runs = [v for (lab, tt, a, s), v in P.items() if tt == t]
        if not runs: continue
        arms = sorted({a for (lab, tt, a, s) in P if tt == t})
        by_arm = {a: mean([v['S'] for (lab, tt, aa, s), v in P.items() if tt == t and aa == a]) for a in arms}
        fix = [v['W'] for (lab, tt, a, s), v in P.items() if tt == t and a == 'FIX']
        worst = max(by_arm, key=by_arm.get)
        r = dict(runs=len(runs), solved_all=round(mean([v['S'] for v in runs]), 4), solved_max_arm=round(by_arm[worst], 4), worst_arm=worst,
                 fix_W=round(mean(fix), 4), fix_n=len(fix), fix_W_sd=round(sd(fix), 4))
        r['passes_unsolved'] = bool(r['solved_all'] <= MAX_ALL and r['solved_max_arm'] <= MAX_ARM); r['passes_inflation'] = bool(r['fix_W'] >= MIN_FIX_W)
        r['passes'] = bool(r['passes_unsolved'] and r['passes_inflation']); sel[t] = r
    out['selection_archive'] = sel
    json.dump(out, open(os.path.join(outdir, 'design_stats.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    for t, r in sel.items(): print(t, json.dumps(r, ensure_ascii=False))
    for lab, c in out['contrasts'].items():
        for t, cc in c.items(): print(lab, t, {k: (v['n'], v['mean'], v['sd']) for k, v in cc.items()})
