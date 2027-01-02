"""FMM-01 р3 проверяющего: динамика пилота по шагам (не итоговое число). Вход — _tmp/out (копия gha_out/fmm_* из 4511b612).
П3б: ранг по времени у обоих кодов, первое сведение, последнее улучшение, доля бюджета после последнего улучшения;
П1: распределение flip до 23 и доля flip, ушедшая на пути без успеха; П2: уровни пула (время, попытки, доля успехов алг. 1);
П3а: ранг по flip и признак ловушки (flip ≪ итераций, изолированная схема). Вывод — dynamics.json и печать.
Запуск: PYTHONDONTWRITEBYTECODE=1 python3 dynamics.py"""
import glob, itertools, json, os, statistics as st
HERE = os.path.dirname(os.path.abspath(__file__)); O = os.path.join(HERE, '_tmp', 'out'); out = {}
def lines(path, tag): return [l.split() for l in open(path).read().split('\n') if l.startswith(tag + ' ')]
def npairs(sc): return sum(1 for a, b in itertools.combinations(sc, 2) for s in range(3) if a[s] == b[s])
def schemes(path):
    L = open(path).read().split('\n'); S = [l for l in L if l.startswith('S ')][0]; i = L.index(S); b = int(S.split()[1])
    bs = [tuple(int(x, 16) for x in L[i + 1 + k].split()) for k in range(b)]; j = i + 1 + b; c = int(L[j].split()[1])
    return bs, [tuple(int(x, 16) for x in L[j + 1 + k].split()) for k in range(c)]

# --- П3б
p3b = {}
for f in ('444', '445', '555'):
    j = json.load(open(os.path.join(O, f'fmm_p3b_{f}', 'p3b.json'))); R0 = int(f[0]) * int(f[1]) * int(f[2]); recs = []
    for r in j['runs']:
        if r['code'] == 'ours':
            B = [(int(x[1]), float(x[3])) for x in lines(os.path.join(O, f'fmm_p3b_{f}', 'p3b', f"ours_s{r['seed']}.txt"), 'B')]
            S_ = r['summary']; bs, cs = schemes(os.path.join(O, f'fmm_p3b_{f}', 'p3b', f"ours_s{r['seed']}.txt"))
            extra = {'flips': S_['flips'], 'iters': S_['tries'], 'plus': S_['plus'], 'pairs_best': npairs(bs)}
        else:
            B = [(R0, 0.0)] + [(int(a), float(t)) for a, t, _ in r['traj_rank_sec_calls']]; extra = {'calls': r['calls']}
        first = next((t for rk, t in B if rk < R0), None); last = B[-1][1]
        at = {m: min([rk for rk, t in B if t <= 60 * m] or [R0]) for m in (5, 10, 15, 20, 25, 30)}
        recs.append({'code': r['code'], 'seed': r['seed'], 'best': r['best'], 'first_reduction_s': first, 'last_improve_s': last,
                     'share_after_last': round(1 - last / 1800, 3), 'rank_at_min': at, **extra})
    p3b[f] = recs
out['p3b'] = p3b
for f, recs in p3b.items():
    print(f'П3б {f}:')
    for x in recs: print('  ', x)
# KM 3203 (4×4×4): частота вызовов до и после 49
r = [x for x in json.load(open(os.path.join(O, 'fmm_p3b_444', 'p3b.json')))['runs'] if x['code'] == 'KM2023' and x['seed'] == 3203][0]
rk, t49, c49 = r['traj_rank_sec_calls'][-1]
out['km3203'] = {'rank': rk, 't49': t49, 'calls49': c49, 'calls_total': r['calls'], 'rate_before': round(c49 / t49, 2),
                 'rate_after': round((r['calls'] - c49) / (r['wall'] - t49), 1), 'ms_per_call_after': round(1000 * (r['wall'] - t49) / (r['calls'] - c49), 2)}
print('KM 3203:', out['km3203'])
# остальные прогоны KM: средняя длительность вызова
out['km_ms_per_call'] = sorted(round(1000 * x['wall'] / x['calls'], 1) for f in ('444', '445', '555')
                               for x in json.load(open(os.path.join(O, f'fmm_p3b_{f}', 'p3b.json')))['runs'] if x['code'] == 'KM2023')
print('KM мс на вызов (все 12):', out['km_ms_per_call'])

# --- П1
p1 = json.load(open(os.path.join(O, 'fmm_p1', 'p1.json'))); d1 = {}
for w in (1, 0):
    v = [x for x in p1['runs'] if x['walk'] == w]; it = sorted(x['iters_to_23'] for x in v if x['iters_to_23'] is not None)
    fail = [x for x in v if x['iters_to_23'] is None]; tot = sum(x['summary']['flips'] for x in v)
    surv = {c: sum(1 for x in it if x <= c) for c in (10**4, 3 * 10**4, 10**5, 3 * 10**5, 5 * 10**5, 10**6, 3 * 10**6, 10**7)}
    d1[f'walk{w}'] = {'n_ok': len(it), 'fail': [(x['seed'], x['best'], x['summary']['flips']) for x in fail], 'reached_by': surv,
                      'share_flips_on_fail': round(sum(x['summary']['flips'] for x in fail) / tot, 3), 'gap_last_success_to_1e7': max(it)}
    print(f'П1 walk{w}:', d1[f'walk{w}'])
out['p1'] = d1

# --- П2 уровни пула
p2l = {}
for d in ('fmm_p2a', 'fmm_p2b', 'fmm_p2c'):
    for path in sorted(glob.glob(os.path.join(O, d, 'p2', '*.txt'))):
        f = os.path.basename(path)[1:4]; B = lines(path, 'B'); P = lines(path, 'P')
        lv = [{'rank': int(b[1]), 't': float(b[3]), 'pool': int(pp[2]), 'tries': int(pp[3])} for b, pp in zip(B, P)]
        first = lv[1] if len(lv) > 1 else None
        p2l[f] = {'levels': len(lv) - 1, 'first_level_success': f"{first['pool']}/{first['tries']}" if first else None,
                  'last': lv[-1], 'level_times': [round(lv[k]['t'] - lv[k - 1]['t'], 1) for k in range(1, len(lv))]}
        print('П2', f, p2l[f])
out['p2_levels'] = p2l

# --- П3а: ловушка
p3a = json.load(open(os.path.join(O, 'fmm_p3a', 'p3a.json'))); tr = []
for r in p3a['runs']:
    bs, cs = schemes(os.path.join(O, 'fmm_p3a', 'p3a', f"{r['key']}.txt"))
    tr.append({'key': r['key'], 'best': r['best'], 'flips': r['summary']['flips'], 'iters': r['summary']['tries'],
               'flips_at_best': r['traj'][-1][1], 'pairs_best': npairs(bs), 'pairs_cur': npairs(cs), 'cur': len(cs),
               'iters_per_s': round(r['summary']['tries'] / r['summary']['sec'])})
out['p3a_trap'] = tr
for x in tr: print('П3а', x)
json.dump(out, open(os.path.join(HERE, 'dynamics.json'), 'w'), ensure_ascii=False, indent=1)
