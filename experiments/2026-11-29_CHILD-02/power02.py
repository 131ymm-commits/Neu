"""CHILD-02: мощность проверок R1 и H1–H4 — оценка Монте-Карло до прогона, по пилоту (10 сидов 960–969; архива для ветвей PAUSE нет, правило CLAUDE.md).
Устроено как power_r.py CHILD-01R: величины проверки по парам (задача, сид) из пилота; 20 сидов набираются с возвращением; средние задач сдвигаются
к сценарию, разброс — как в пилоте; вердикт — той же функцией, что в анализе (child02_analyze.three_way и child01_analyze.test_dir).
Сдвиги: «по задачам как в пилоте» (средние задач умножены на одно число; только если знак среднего пилота предсказанный и |среднее| ≥ 0,01) и «одинаково по задачам».
Вес опоры — по меньшей из мощностей двух сдвигов (осторожно).
  python3 power02.py <pilot_cells.json> <каталог вывода> → power02.json"""
import json, math, os, sys
from multiprocessing import Pool
import numpy as np
import child01_analyze as A
import child02_analyze as C2
import stats01 as S
SESOI = {'R1': 0.05, 'H1': 0.08, 'H2': 0.05, 'H3': 0.05, 'H4': 0.05}; N_TEST = 20; REPS = 2000; REPS3 = 1000   # у H1 — C2.EQ_T
THREE = ('H1', 'H2'); UP = {'R1': 'подтверждено', 'H1': 'подтверждено', 'H2': 'экзамен чистит', 'H3': 'подтверждено', 'H4': 'подтверждено'}
DIRS = ('R1', 'H3', 'H4')        # у R1 вес по правилу — от архива (power_r.json CHILD-01R, P1a); здесь — пилотная оценка для сравнения
_real_ci = S.cluster_ci


def shifted(M, target, how):
    M = np.asarray(M, float); m = M.mean(0); mu = float(m.mean())
    if how == 'pattern': return M - m + m * (target / mu)
    return M - m + target


def one(args):
    name, nm, tasks, M, target, how, reps, seed = args
    r = np.random.default_rng(seed); X = shifted(M, target, how); n = len(X); c = {}
    S.cluster_ci = _real_ci if name in THREE else (lambda *a, **k: [0.0, 0.0])      # у направленных проверок интервал в вердикт не входит
    for _ in range(reps):
        pick = r.integers(0, n, N_TEST); keys = [(t, i) for i in range(N_TEST) for t in tasks]
        vals = [float(X[pick[i]][j]) for i in range(N_TEST) for j in range(len(tasks))]
        d = C2.three_way(keys, vals, up=UP[name], eq=SESOI[name]) if name in THREE else A.test_dir(keys, vals)
        c[d['verdict']] = c.get(d['verdict'], 0) + 1
    return name, nm, how, {k: round(v / reps, 4) for k, v in sorted(c.items())}


if __name__ == '__main__':
    cells = json.load(open(sys.argv[1])); outdir = sys.argv[2]
    jobs, sid = [], 0
    pm = {k: float(np.mean(cells[k]['M'])) for k in cells}
    for k in ('R1', 'H1', 'H2', 'H3', 'H4'):
        sc = [('эффекта нет', 0.0), ('наименьший интересный эффект', SESOI[k]), ('как в пилоте', pm[k]), ('половина пилота', pm[k] / 2)]
        if k in THREE: sc.append(('обратный на наименьший интересный', -SESOI[k]))
        for nm, tg in sc:
            hows = ['flat']
            if abs(tg) > 1e-12 and pm[k] >= 0.01 and tg > 0: hows.append('pattern')
            for how in hows:
                sid += 1; jobs.append((k, nm, cells[k]['tasks'], cells[k]['M'], tg, how, REPS3 if k in THREE else REPS, 2000 + sid))
    with Pool(len(os.sched_getaffinity(0))) as p: res = p.map(one, jobs)
    HOW = dict(pattern='по задачам как в пилоте', flat='одинаково по задачам')
    out = {'_': f'доли исходов; оценка Монте-Карло: {REPS} повторов у направленных проверок, {REPS3} у трёхсторонних; {N_TEST} сидов набираются из 10 сидов пилота с возвращением; 0,005 на сторону',
           'sesoi': SESOI, 'n_test': N_TEST,
           'pilot': {k: dict(mean=round(pm[k], 5), by_task={t: round(float(m), 5) for t, m in zip(cells[k]['tasks'], np.mean(cells[k]['M'], 0))},
                             seed_sd=round(float(np.std(np.mean(cells[k]['M'], 1), ddof=1)), 5)) for k in cells}}
    for name, nm, how, shares in res: out.setdefault(name, {}).setdefault(nm, {})[HOW[how]] = shares      # сценарии — по имени: цели могут совпасть
    g = lambda k, nm, how, v: out[k].get(nm, {}).get(HOW[how], {}).get(v, 0.0)
    w = {}
    for k in DIRS:
        hows = [h for h in ('pattern', 'flat') if HOW[h] in out[k]['наименьший интересный эффект']]
        pw = min(g(k, 'наименьший интересный эффект', h, 'подтверждено') for h in hows)
        fc = g(k, 'эффекта нет', 'flat', 'подтверждено'); fr = g(k, 'эффекта нет', 'flat', 'обратный эффект'); a = max(0.005, fc)
        w[k] = dict(power_at_sesoi=pw, shifts=[HOW[h] for h in hows], false_level_used=a, bits_if_confirmed=round(math.log2(max(pw, 1 / REPS) / a), 2),
                    bits_if_undecided=round(math.log2(max(1 - pw, 1 / REPS) / (1 - a)), 2), false_confirm_if_no_effect=fc, false_reverse_if_no_effect=fr)
    for k in THREE:
        up = UP[k]; hows = [h for h in ('pattern', 'flat') if HOW[h] in out[k]['наименьший интересный эффект']]
        up5 = min(g(k, 'наименьший интересный эффект', h, up) for h in hows); up0 = g(k, 'эффекта нет', 'flat', up)
        same0 = g(k, 'эффекта нет', 'flat', 'разницы нет'); same5 = max(g(k, 'наименьший интересный эффект', h, 'разницы нет') for h in hows)
        rev0 = g(k, 'эффекта нет', 'flat', 'обратный эффект')
        w[k] = dict(confirm_if_sesoi=up5, confirm_if_no_effect=up0, same_if_no_effect=same0, same_if_sesoi=same5, reverse_if_no_effect=rev0,
                    bits_if_confirmed=round(math.log2(max(up5, 1 / REPS3) / max(up0, 0.005)), 2),
                    bits_if_no_difference=round(math.log2(max(same0, 1 / REPS3) / max(same5, 1 / REPS3)), 2))
    for k in w: w[k]['sesoi'] = SESOI[k]; w[k]['gets_verdict'] = True if k == 'R1' else bool((w[k]['power_at_sesoi'] if k in DIRS else w[k]['confirm_if_sesoi']) >= 0.5)
    out['weights'] = w
    out['family_false_verdicts_if_no_effect'] = dict(nominal=round(5 * 2 * S.ALPHA_SIDE, 3), estimated=round(
        sum(w[k]['false_confirm_if_no_effect'] + w[k]['false_reverse_if_no_effect'] for k in DIRS) + sum(w[k]['confirm_if_no_effect'] + w[k]['reverse_if_no_effect'] for k in THREE), 4),
        note='сценарий «эффекта нет»: средние задач сдвинуты к нулю, разброс — как в пилоте')
    json.dump(out, open(os.path.join(outdir, 'power02.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    for k in ('R1', 'H1', 'H2', 'H3', 'H4'): print(k, json.dumps(out[k], ensure_ascii=False))
    print('веса:', json.dumps(w, ensure_ascii=False)); print('общий ложный уровень серии:', out['family_false_verdicts_if_no_effect'])
