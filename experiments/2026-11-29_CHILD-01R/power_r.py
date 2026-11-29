"""CHILD-01R: мощность проверок повтора — оценка Монте-Карло до прогона. Вторая редакция, после совета 50 (блокирующие правки Б1 и Б2).
Правило проекта с 29.11.2026: мощность — от наименьшего интересного эффекта и разброса из архива. Архив — первый тест CHILD-01 (сиды 100–119).
Что изменено против первой редакции (она в коммите 5e09da6):
  Б1 — вердикт считается той же функцией, что в анализе (child01_analyze.test_dir), значит с правилом «тот же знак не меньше чем в 4 задачах из 5 (в 5 из 6)»;
  Б2 — у R4 интервал считается той же функцией, что в анализе (бутстреп по сидам), а не как 1,96·SE.
Как устроен расчёт: из архива берутся величины проверки по парам (задача, сид); 20 сидов набираются с возвращением; средние по задачам сдвигаются к сценарию;
шум — как в архиве. Два способа сдвига: «по задачам как в архиве» (средние задач умножаются на одно число) и «одинаково по задачам».
Число для правила «новая проверка N1 получает вердикт при мощности не ниже 0,5» — сценарий 0,05, сдвиг «по задачам как в архиве» (так сказал совет; выбрано до расчёта).
  python3 power_r.py → power_r.json"""
import json, math, os
from multiprocessing import Pool
import numpy as np
import child01_analyze as A
import stats01 as S
H = os.path.dirname(os.path.abspath(__file__)); ARCH = os.path.join(os.path.dirname(H), '2026-11-28_CHILD-01', 'runs')
SESOI = 0.05; REPS = 2000; REPS4 = 1000
_real_ci = S.cluster_ci

def cells():
    R = A.load(ARCH, expect_seeds=tuple(range(100, 120))); T5, T6 = A.TASKS_INFL, A.TASKS6
    raw = dict(P1a=A.neg_slope(R, 'W_ind', T5), P1b=A.neg_slope(R, 'W_ind', T5, [(a, q) for a, q in A.DOSES if a in A.INNER]),
               P3=A.diff(R, 'T_ind', 'ALT_50', 'NOISE_50', T6), P4=A.diff(R, 'W_ind', 'NOISE_50', 'ALT_50', T5), P5=A.diff(R, 'mT', 'ALT_25', 'FINAL_25', T6))
    out = {}
    for k, (keys, vals) in raw.items():
        tasks = sorted({t for t, _ in keys}); seeds = sorted({s for _, s in keys}); d = dict(zip(keys, vals))
        out[k] = dict(tasks=tasks, M=[[d[(t, s)] for t in tasks] for s in seeds])          # строки — сиды, столбцы — задачи
    return out

def shifted(M, target, how):
    M = np.asarray(M, float); m = M.mean(0); mu = float(m.mean())
    if how == 'pattern': return M - m + m * (target / mu)        # средние задач умножены на одно число: рисунок по задачам как в архиве
    return M - m + target                                       # одинаковый эффект во всех задачах

def one(args):
    name, tasks, M, target, how, reps, seed = args
    r = np.random.default_rng(seed); X = shifted(M, target, how); n = len(X); c = {}
    if name != 'P4': S.cluster_ci = lambda *a, **k: [0.0, 0.0]   # у направленных проверок интервал в вердикт не входит — не считаем его ради скорости
    else: S.cluster_ci = _real_ci
    for _ in range(reps):
        pick = r.integers(0, n, n); keys = [(t, i) for i in range(n) for t in tasks]; vals = [float(X[pick[i]][j]) for i in range(n) for j in range(len(tasks))]
        d = A.test_dir(keys, vals)
        if name == 'P4':                                         # трёхсторонний исход — те же строки, что в child01_analyze.analyze
            lo, hi = d['ci95']
            v = ('экзамен чистит' if d['p_predicted'] <= S.ALPHA_SIDE else 'обратный эффект' if d['p_opposite'] <= S.ALPHA_SIDE
                 else 'разницы нет' if (-A.EQ < lo and hi < A.EQ) else 'не решено')
        else: v = d['verdict']
        c[v] = c.get(v, 0) + 1
    return name, target, how, {k: round(v / reps, 3) for k, v in sorted(c.items())}

if __name__ == '__main__':
    C = cells(); jobs = []; sid = 0
    scen = {k: (('наименьший интересный эффект 0,05', SESOI), ('как в первом тесте', float(np.mean(C[k]['M']))), ('половина первого теста', float(np.mean(C[k]['M'])) / 2), ('эффекта нет', 0.0)) for k in ('P1a', 'P1b', 'P3', 'P5')}
    scen['P4'] = (('разницы нет', 0.0), ('как в первом тесте', float(np.mean(C['P4']['M']))), ('половина первого теста', float(np.mean(C['P4']['M'])) / 2), ('экзамен чистит на 0,05', 0.05), ('обратный эффект 0,02', -0.02))
    label = {}
    for k in ('P1a', 'P1b', 'P3', 'P5', 'P4'):
        for nm, target in scen[k]:
            for how in (('pattern', 'flat') if k != 'P4' and abs(target) > 1e-12 else ('flat',)):
                sid += 1; jobs.append((k, C[k]['tasks'], C[k]['M'], target, how, REPS4 if k == 'P4' else REPS, 1000 + sid)); label[(k, round(target, 9), how)] = nm
    with Pool(4) as p: res = p.map(one, jobs)
    out = {'_': f'доли исходов; оценка Монте-Карло: {REPS} повторов у направленных проверок, {REPS4} у R4; 0,005 на сторону; сиды набираются из первого теста с возвращением; вердикт — функцией анализа',
           'sesoi': SESOI, 'archive': {k: dict(mean=round(float(np.mean(C[k]['M'])), 5), by_task={t: round(float(m), 5) for t, m in zip(C[k]['tasks'], np.mean(C[k]['M'], 0))}) for k in C}}
    HOW = dict(pattern='по задачам как в архиве', flat='одинаково по задачам')
    for name, target, how, shares in res:
        out.setdefault(name, {}).setdefault(label[(name, round(target, 9), how)], {})[HOW[how]] = shares
    g = lambda k, nm, how, v='подтверждено': out[k][nm][HOW[how]].get(v, 0.0)
    w = {}
    for k, how in (('P1a', 'pattern'), ('P1b', 'pattern'), ('P3', 'pattern'), ('P5', 'flat')):      # у R5 эффекта в архиве не видно — рисунок по задачам там шум, берётся одинаковый сдвиг
        pw = g(k, 'наименьший интересный эффект 0,05', how); fc = g(k, 'эффекта нет', 'flat'); fr = g(k, 'эффекта нет', 'flat', 'обратный эффект')
        a = max(0.005, fc)      # ложный уровень в весе — не меньше номинального 0,005 и не меньше доли ложных «подтверждено» в сценарии «эффекта нет»
        w[k] = dict(power_at_sesoi=pw, shift=HOW[how], false_level_used=a, bits_if_confirmed=round(math.log2(max(pw, 1 / REPS) / a), 2), bits_if_undecided=round(math.log2(max(1 - pw, 1 / REPS) / (1 - a)), 2),
                    power_as_first_test=g(k, 'как в первом тесте', how), false_confirm_if_no_effect=fc, false_reverse_if_no_effect=fr)
    same0 = g('P4', 'разницы нет', 'flat', 'разницы нет'); same5 = g('P4', 'экзамен чистит на 0,05', 'flat', 'разницы нет')
    up5 = g('P4', 'экзамен чистит на 0,05', 'flat', 'экзамен чистит'); up0 = g('P4', 'разницы нет', 'flat', 'экзамен чистит')
    w['P4'] = dict(same_if_no_difference=same0, same_if_cleans_0_05=same5, cleans_if_cleans_0_05=up5, cleans_if_no_difference=up0,
                   bits_no_difference=round(math.log2(same0 / max(same5, 1 / REPS4)), 2), bits_cleans=round(math.log2(up5 / max(up0, 1 / REPS4)), 2))
    out['weights'] = w
    out['family_false_verdicts_if_no_effect'] = dict(nominal=0.05, estimated=round(sum(w[k]['false_confirm_if_no_effect'] + w[k]['false_reverse_if_no_effect'] for k in ('P1a', 'P1b', 'P3', 'P5')) + up0 + g('P4', 'разницы нет', 'flat', 'обратный эффект'), 3),
        note='в сценарии «эффекта нет» средние задач сдвинуты к нулю, а разброс оставлен как в архиве — он несимметричен; при обменности ветвей перестановка знаков точна')
    out['N1_gets_verdict'] = bool(w['P1b']['power_at_sesoi'] >= 0.5); out['N1_power_for_rule'] = w['P1b']['power_at_sesoi']
    json.dump(out, open(os.path.join(H, 'power_r.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    for k in ('P1a', 'P1b', 'P3', 'P5', 'P4'): print(k, json.dumps(out[k], ensure_ascii=False))
    print('веса:', json.dumps(w, ensure_ascii=False)); print('N1 получает вердикт:', out['N1_gets_verdict'], '— мощность', out['N1_power_for_rule'])
