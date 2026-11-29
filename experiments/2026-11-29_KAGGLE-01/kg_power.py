"""KAGGLE-01: мощность проверок — оценка Монте-Карло до теста. Разброс — из пилота (87 основных соревнований, не входят в тест).
Соревнования набираются из пилота с возвращением (вместе с меткой раздела), среднее сдвигается к сценарию, вердикт выносит та же функция, что в анализе (kg_verdicts.block).
Ради скорости в расчёте мощности перестановка знаков идёт на 4000 раскладов, бутстреп — на 2000 повторов (в анализе — 200 000 и 20 000).
Число соревнований теста N_TEST — оценка: доля пригодных в пилоте, умноженная на число тестовых соревнований основного блока.
  python3 kg_power.py → kg_power.json"""
import json, math, os
from multiprocessing import Pool
import numpy as np
import kg_verdicts as V
H = os.path.dirname(os.path.abspath(__file__)); REPS = 1000
def job(a):
    key, kind, vals, segs, target, n_test, seed = a
    V.MC = 4000; V.BOOT = 2000; r = np.random.default_rng(seed); v = np.asarray(vals, float); v = v - v.mean() + target; c = {}
    for _ in range(REPS):
        pick = r.integers(0, len(v), n_test)
        rows = [dict(segment=segs[i], _x=float(v[i])) for i in pick]; V.MEASURES[key + '_sim'] = lambda rr: rr['_x']; V.MARGIN[key + '_sim'] = V.MARGIN[key]
        d = V.block(rows, key + '_sim', kind); c[d['verdict']] = c.get(d['verdict'], 0) + 1
    return key, target, {k: round(x / REPS, 3) for k, x in sorted(c.items())}
if __name__ == '__main__':
    R = json.load(open(os.path.join(H, 'pilot_results.json'))); S = json.load(open(os.path.join(H, 'competitions_split.json')))
    rows = [r for r in R.values() if r['block'] == 'main' and r.get('usable') and 'K1_median_z' in r]
    n_test = int(round(S['counts']['main_test'] * len(rows) / S['counts']['main_pilot']))
    kinds = dict(K1='dir', K2='dir', K3='three', K4='upper'); jobs = []; names = {}; sid = 0
    out = dict(_=f'доли исходов; оценка Монте-Карло, {REPS} повторов; разброс — из пилота; соревнований в тесте принято {n_test}', n_test=n_test, pilot={})
    for k in ('K1', 'K2', 'K3', 'K4'):
        vals = [V.MEASURES[k](r) for r in rows]; segs = [r['segment'] for r in rows]; ok = [i for i, x in enumerate(vals) if x is not None and x == x]      # K4 при p > 0,5 — None (совет 52)
        vals = [vals[i] for i in ok]; segs = [segs[i] for i in ok]; m = float(np.mean(vals))
        nt = n_test if len(vals) == len(rows) else int(round(n_test * len(vals) / len(rows)))      # K4: в тесте соревнований меньше — без p > 0,5 (совет 52)
        out['pilot'][k] = dict(n=len(vals), mean=round(m, 4), sd=round(float(np.std(vals, ddof=1)), 4), n_test=nt)
        sc = [('эффекта нет', 0.0), ('наименьший интересный эффект', V.MARGIN[k]), ('как в пилоте', m), ('половина пилота', m / 2)]
        if k in ('K3', 'K4'): sc.append(('обратный знак, на величину границы', -V.MARGIN[k]))
        for nm, t in sc: sid += 1; jobs.append((k, kinds[k], vals, segs, t, nt, 500 + sid)); names[(k, round(t, 9))] = nm
    with Pool(os.cpu_count() or 1) as p: res = p.map(job, jobs)      # считается на раннере GitHub Actions; у каждого задания своё зерно, исход от числа процессов не зависит
    for k, t, shares in res: out.setdefault(k, {})[names[(k, round(t, 9))]] = dict(target=round(t, 4), **shares)
    w = {}
    for k in ('K1', 'K2'):
        pw = out[k]['наименьший интересный эффект'].get('подтверждено', 0.0); fa = max(0.005, out[k]['эффекта нет'].get('подтверждено', 0.0))
        w[k] = dict(power_at_sesoi=pw, false_level_used=fa, bits_if_confirmed=round(math.log2(max(pw, 1 / REPS) / fa), 2), bits_if_undecided=round(math.log2(max(1 - pw, 1 / REPS) / (1 - fa)), 2))
    out['weights'] = w
    json.dump(out, open(os.path.join(H, 'kg_power.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    for k in ('K1', 'K2', 'K3', 'K4'): print(k, json.dumps(out[k], ensure_ascii=False))
    print(json.dumps(w, ensure_ascii=False), 'n_test', n_test)
