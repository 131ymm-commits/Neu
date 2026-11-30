"""CHILD-03: мощность проверок R1c, H2c, H3c, H4c — оценка Монте-Карло до прогона, по пилоту (10 сидов 970–979, отобранные задачи).
Устроено как power02.py CHILD-02: величины проверок по парам (задача, сид) из пилота; 20 сидов набираются с возвращением; средние задач сдвигаются
к сценарию, разброс — как в пилоте; вердикт — той же функцией, что в анализе (child03_analyze.run_check).
Сдвиги: «по задачам как в пилоте» (средние задач умножены на одно число; только если среднее пилота не меньше 0,01 и цель положительна) и «одинаково по задачам».
Правило мощности (RULES_AMENDED.md §4): R1c и H2c — вердикт при мощности на 0,05 не ниже 0,5, из двух схем — меньшая; H3c и H4c — описание при любой мощности
(до совета 81 флаги здесь считались по первому правилу, где вердикт могли получить все четыре; расхождение с PREREG нашёл совет, п. 10).
Действующие флаги всего опыта собирает make_verdict_checks.py; здесь — черновик флагов блока Б и ложный уровень серии по проверкам блока с вердиктом.
  python3 power03.py <pilot_cells.json> <каталог вывода> → power03.json, verdict_checks.json"""
import json, math, os, sys
from multiprocessing import Pool
import numpy as np
import child03_analyze as C3
import stats01 as S
SESOI = 0.05; N_TEST = 20; REPS = 2000; REPS3 = 1000; MIN_POWER = 0.5
ELIGIBLE = ('R1c', 'H2c')         # вердикт возможен только у них; H3c и H4c — описание по плану (RULES_AMENDED.md §4)
UP = {'R1c': 'подтверждено', 'H2c': 'экзамен чистит', 'H3c': 'подтверждено', 'H4c': 'подтверждено'}
_real_ci = S.cluster_ci


def shifted(M, target, how):
    M = np.asarray(M, float); m = M.mean(0); mu = float(m.mean())
    if how == 'pattern': return M - m + m * (target / mu)
    return M - m + target


def one(args):
    name, nm, tasks, M, target, how, reps, seed = args
    r = np.random.default_rng(seed); X = shifted(M, target, how); n = len(X); c = {}
    S.cluster_ci = _real_ci if name in C3.THREE else (lambda *a, **k: [0.0, 0.0])      # у направленных проверок интервал в вердикт не входит
    for _ in range(reps):
        pick = r.integers(0, n, N_TEST); keys = [(t, i) for i in range(N_TEST) for t in tasks]
        vals = [float(X[pick[i]][j]) for i in range(N_TEST) for j in range(len(tasks))]
        v = C3.run_check(name, keys, vals)['verdict']; c[v] = c.get(v, 0) + 1
    return name, nm, how, {k: round(v / reps, 4) for k, v in sorted(c.items())}


if __name__ == '__main__':
    cells = json.load(open(sys.argv[1])); outdir = sys.argv[2]; jobs, sid = [], 0
    pm = {k: float(np.mean(cells[k]['M'])) for k in cells}
    for k in C3.CHECKS:
        sc = [('эффекта нет', 0.0), ('наименьший интересный эффект', SESOI), ('как в пилоте', pm[k]), ('половина пилота', pm[k] / 2)]
        if k in C3.THREE: sc.append(('обратный на наименьший интересный', -SESOI))
        for nm, tg in sc:
            hows = ['flat'] + (['pattern'] if abs(tg) > 1e-12 and pm[k] >= 0.01 and tg > 0 else [])
            for how in hows:
                sid += 1; jobs.append((k, nm, cells[k]['tasks'], cells[k]['M'], tg, how, REPS3 if k in C3.THREE else REPS, 3000 + sid))
    with Pool(len(os.sched_getaffinity(0))) as p: res = p.map(one, jobs)
    HOW = dict(pattern='по задачам как в пилоте', flat='одинаково по задачам')
    out = {'_': f'доли исходов; оценка Монте-Карло: {REPS} повторов у направленных проверок, {REPS3} у трёхсторонних; {N_TEST} сидов набираются из {len(cells["R1c"]["M"])} сидов пилота с возвращением; 0,005 на сторону',
           'sesoi': SESOI, 'n_test': N_TEST, 'tasks': cells['R1c']['tasks'],
           'pilot': {k: dict(mean=round(pm[k], 5), by_task={t: round(float(m), 5) for t, m in zip(cells[k]['tasks'], np.mean(cells[k]['M'], 0))},
                             seed_sd=round(float(np.std(np.mean(cells[k]['M'], 1), ddof=1)), 5)) for k in cells}}
    for name, nm, how, shares in res: out.setdefault(name, {}).setdefault(nm, {})[HOW[how]] = shares      # сценарии — по имени: цели могут совпасть
    g = lambda k, nm, how, v: out[k].get(nm, {}).get(HOW[how], {}).get(v, 0.0)
    w = {}
    for k in C3.CHECKS:
        hows = [h for h in ('pattern', 'flat') if HOW[h] in out[k]['наименьший интересный эффект']]; up = UP[k]
        pw = min(g(k, 'наименьший интересный эффект', h, up) for h in hows); fc = g(k, 'эффекта нет', 'flat', up); fr = g(k, 'эффекта нет', 'flat', 'обратный эффект'); a = max(0.005, fc)
        w[k] = dict(power_at_sesoi=pw, shifts=[HOW[h] for h in hows], false_level_used=a, bits_if_confirmed=round(math.log2(max(pw, 1 / REPS3) / a), 2),
                    false_confirm_if_no_effect=fc, false_reverse_if_no_effect=fr, power_as_pilot=min(g(k, 'как в пилоте', h, up) for h in hows), gets_verdict=bool(k in ELIGIBLE and pw >= MIN_POWER))
        if k in C3.THREE:
            same0 = g(k, 'эффекта нет', 'flat', 'разницы нет'); same5 = max(g(k, 'наименьший интересный эффект', h, 'разницы нет') for h in hows)
            w[k].update(same_if_no_effect=same0, same_if_sesoi=same5,
                        bits_if_no_difference=round(math.log2(max(same0, 1 / REPS3) / max(same5, 3 / REPS3)), 2))      # ноль из REPS3 — верхняя граница по правилу трёх (совет 54, П5)
        else:
            w[k]['bits_if_undecided'] = round(math.log2(max(1 - pw, 1 / REPS) / (1 - a)), 2)
    out['weights'] = w
    withv = [k for k in C3.CHECKS if w[k]['gets_verdict']]
    out['family_false_verdicts_if_no_effect'] = dict(checks=withv, nominal=round(len(withv) * 2 * S.ALPHA_SIDE, 3),
        estimated=round(sum(w[k]['false_confirm_if_no_effect'] + w[k]['false_reverse_if_no_effect'] for k in withv), 4), note='сценарий «эффекта нет»: средние задач сдвинуты к нулю, разброс — как в пилоте')
    json.dump(out, open(os.path.join(outdir, 'power03.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    json.dump(dict(gets_verdict={k: w[k]['gets_verdict'] for k in C3.CHECKS}, power_at_sesoi={k: w[k]['power_at_sesoi'] for k in C3.CHECKS}, min_power=MIN_POWER,
                   rule='RULES_AMENDED.md §4: R1c и H2c — вердикт при мощности на 0,05 не ниже 0,5 (из двух схем сдвига — меньшая); H3c и H4c — описание при любой мощности'),
              open(os.path.join(outdir, 'verdict_checks.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    for k in C3.CHECKS: print(k, json.dumps(out[k], ensure_ascii=False))
    print('веса:', json.dumps(w, ensure_ascii=False)); print('с вердиктом:', withv, '| ложный уровень серии:', out['family_false_verdicts_if_no_effect'])
