"""CHILD-03, блок А: мощность проверок по архиву CHILD-02 (30 сидов: тест 140–159 и пилот 960–969) — оценка Монте-Карло до прогона.
R1, H2, H3 — повтор: вердикт при любой мощности, мощность нужна для веса. H4, Ht, Hc — новые: вердикт при мощности на наименьшем интересном эффекте не ниже 0,5
(RULES_AMENDED.md §4; у Ht он 0,12 по поправке 2, у прочих 0,05).
Устроено как power02.py: 20 сидов набираются из архива с возвращением; средние задач сдвигаются к сценарию, разброс — как в архиве; вердикт — функцией анализа.
Сдвиги: «по задачам как в архиве» (только если среднее архива не меньше 0,01 и цель положительна) и «одинаково по задачам»; в правило идёт меньшая мощность.
Для доли решённых (Ht) сдвиг средних — приближение: клетки там равны −1, 0 или 1.
  python3 power03a.py <archive_cells.json> <каталог вывода> → power03a.json"""
import json, math, os, sys
from multiprocessing import Pool
import numpy as np
import child01_analyze as A
import child02_analyze as C2
import child03a_analyze as CA
import stats01 as S
SESOI = 0.05; N_TEST = 20; REPS = 2000; REPS3 = 1000; MIN_POWER = 0.5
SES = {'Ht': 0.12}              # наименьший интересный эффект доли решённых — половина выигрыша экзамена у случайного ключа (RULES_AMENDED.md, поправка 2); у прочих — 0,05
CHECKS = CA.REPL + CA.NEW; THREE = ('H2', 'Hc')
_real_ci = S.cluster_ci


def verdict(name, keys, vals):
    if name in THREE: return C2.three_way(keys, vals, up=CA.UP[name], eq=CA.EQ)['verdict']
    if name == 'Ht': return CA.dir_neg_rule(keys, vals)['verdict']
    return A.test_dir(keys, vals)['verdict']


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
        v = verdict(name, keys, vals); c[v] = c.get(v, 0) + 1
    return name, nm, how, {k: round(v / reps, 4) for k, v in sorted(c.items())}


if __name__ == '__main__':
    cells = json.load(open(sys.argv[1])); outdir = sys.argv[2]; jobs, sid = [], 0
    pm = {k: float(np.mean(cells[k]['M'])) for k in CHECKS}
    for k in CHECKS:
        sc = [('эффекта нет', 0.0), ('наименьший интересный эффект', SES.get(k, SESOI)), ('как в архиве', pm[k]), ('половина архива', pm[k] / 2)]
        if k in SES: sc.append(('прежний порог 0,05', SESOI))
        if k in THREE: sc.append(('обратный на наименьший интересный', -SESOI))
        for nm, tg in sc:
            hows = ['flat'] + (['pattern'] if abs(tg) > 1e-12 and pm[k] >= 0.01 and tg > 0 else [])
            for how in hows:
                sid += 1; jobs.append((k, nm, cells[k]['tasks'], cells[k]['M'], tg, how, REPS3 if k in THREE else REPS, 4000 + sid))
    with Pool(len(os.sched_getaffinity(0))) as p: res = p.map(one, jobs)
    HOW = dict(pattern='по задачам как в архиве', flat='одинаково по задачам')
    out = {'_': f'доли исходов; оценка Монте-Карло: {REPS} повторов у направленных проверок, {REPS3} у трёхсторонних; {N_TEST} сидов набираются из {len(cells["R1"]["M"])} сидов архива CHILD-02 с возвращением; 0,005 на сторону',
           'sesoi': {k: SES.get(k, SESOI) for k in CHECKS}, 'n_test': N_TEST, 'archive_seeds': cells['R1']['seeds'],
           'archive': {k: dict(mean=round(pm[k], 5), by_task={t: round(float(m), 5) for t, m in zip(cells[k]['tasks'], np.mean(cells[k]['M'], 0))},
                               seed_sd=round(float(np.std(np.mean(cells[k]['M'], 1), ddof=1)), 5)) for k in CHECKS}}
    for name, nm, how, shares in res: out.setdefault(name, {}).setdefault(nm, {})[HOW[how]] = shares
    g = lambda k, nm, how, v: out[k].get(nm, {}).get(HOW[how], {}).get(v, 0.0)
    w = {}
    for k in CHECKS:
        up = CA.UP[k]; hows = [h for h in ('pattern', 'flat') if HOW[h] in out[k]['наименьший интересный эффект']]
        pw = min(g(k, 'наименьший интересный эффект', h, up) for h in hows); fc = g(k, 'эффекта нет', 'flat', up); fr = g(k, 'эффекта нет', 'flat', 'обратный эффект'); a = max(0.005, fc)
        w[k] = dict(power_at_sesoi=pw, shifts=[HOW[h] for h in hows], false_level_used=a, bits_if_confirmed=round(math.log2(max(pw, 1 / REPS3) / a), 2),
                    false_confirm_if_no_effect=fc, false_reverse_if_no_effect=fr, power_as_archive=min([g(k, 'как в архиве', h, up) for h in ('pattern', 'flat') if HOW[h] in out[k]['как в архиве']]),
                    sesoi=SES.get(k, SESOI), replication=bool(k in CA.REPL), gets_verdict=bool(k in CA.REPL or pw >= MIN_POWER))
        if k in SES: w[k]['power_at_old_sesoi_0_05'] = min(g(k, 'прежний порог 0,05', h, up) for h in ('pattern', 'flat') if HOW[h] in out[k]['прежний порог 0,05'])
        if k in THREE:
            same0 = g(k, 'эффекта нет', 'flat', 'разницы нет'); same5 = max(g(k, 'наименьший интересный эффект', h, 'разницы нет') for h in hows)
            samem = g(k, 'обратный на наименьший интересный', 'flat', 'разницы нет'); revm = g(k, 'обратный на наименьший интересный', 'flat', 'обратный эффект')
            w[k].update(same_if_no_effect=same0, same_if_sesoi=same5, same_if_reverse_sesoi=samem, reverse_if_reverse_sesoi=revm,
                        bits_if_no_difference=round(math.log2(max(same0, 1 / REPS3) / max(same5, samem, 3 / REPS3)), 2),      # ноль из REPS3 — граница по правилу трёх
                        bits_if_reverse=round(math.log2(max(revm, 1 / REPS3) / max(fr, 0.005)), 2))
        else:
            w[k]['bits_if_undecided'] = round(math.log2(max(1 - pw, 1 / REPS) / (1 - a)), 2)
    out['weights'] = w
    withv = [k for k in CHECKS if w[k]['gets_verdict']]
    out['family_false_verdicts_if_no_effect'] = dict(checks=withv, nominal=round(len(withv) * 2 * S.ALPHA_SIDE, 3),
        estimated=round(sum(w[k]['false_confirm_if_no_effect'] + w[k]['false_reverse_if_no_effect'] for k in withv), 4), note='сценарий «эффекта нет»: средние задач сдвинуты к нулю, разброс — как в архиве')
    json.dump(out, open(os.path.join(outdir, 'power03a.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    for k in CHECKS: print(k, json.dumps(out[k], ensure_ascii=False))
    print('веса:', json.dumps(w, ensure_ascii=False)); print('с вердиктом:', withv, '| ложный уровень серии:', out['family_false_verdicts_if_no_effect'])
