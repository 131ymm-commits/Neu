"""Раунд MAIN 2. Строка «Доля голосов» лестницы судей: какие головы голосовали.
Тот же счёт, что в строке основы (план большинства, хорош — из лучшей половины, лучший — место 1), но по каждому поручению отдельно:
B_blind — без роли, 12 голосов (эти числа стоят в основе); C_N — роль, 5 голосов; D_N — роль и строка «можешь отказаться», 5 голосов.
Брайер: заявка — доля голосов, исход — «план большинства из лучшей половины». Запуск из корня: python3 -B <этот файл>
"""
import collections, json
import numpy as np
for s in ('main', 'rep'):
    tr = json.load(open(f'experiments/2026-10-28_SCORE-01/truth/{s}.json'))['tasks']
    V = {}
    for l in open(f'experiments/2026-10-07_SELECT-01/evals/{s}_eval.jsonl'):
        r = json.loads(l)
        if r['error'] is None and r['task'] in tr:
            V.setdefault(r['arm'], {}).setdefault(r['task'], []).append(r['choice'])
    for arm in ('B_blind', 'C_N', 'D_N'):
        by = V[arm]; full = max(map(len, by.values()))
        sh, best, half, ref = [], [], [], 0
        for t, v in by.items():
            if len(v) != full: continue
            ok = [x for x in v if x is not None and x >= 0]; ref += len(v) - len(ok)
            if not ok: continue
            c = collections.Counter(ok); m = max(c.values()); top = [j for j in c if c[j] == m]
            order = sorted(range(8), key=lambda i: -tr[t]['truth'][i])
            sh.append(m / len(v)); best.append(np.mean([order[0] == j for j in top])); half.append(np.mean([order.index(j) < 4 for j in top]))
        sh, half, best = map(np.array, (sh, half, best)); n = len(sh)
        print('%-4s %-8s задач %3d, голосов %2d: доля голосов %.2f; хорош %.2f ± %.2f; самообман %+.2f; лучший из восьми %.3f ± %.3f (наугад 0,125); Брайер %.3f, у одного числа %.3f' % (
            s, arm, n, full, sh.mean(), half.mean(), 1.96 * half.std() / n ** .5, sh.mean() - half.mean(), best.mean(), 1.96 * best.std() / n ** .5,
            np.mean((sh - half) ** 2), np.mean((half.mean() - half) ** 2)))
