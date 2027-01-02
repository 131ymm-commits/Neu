#!/usr/bin/env python3
"""Пересчёт чисел находок раунда MAIN_1 по готовым json. Запуск из корня: python3 -B reviewer/rounds/2027-01-02_MAIN_1/stub_numbers.py"""
import json
from math import comb, pi, sqrt

P = json.load(open('gha_out/judge00b/posthoc.json'))
G, A = P['groups'], P['ask']
other = {'main': 'rep', 'rep': 'main'}

print('1. Стянутая заявка против одного числа (доля верных другой сотни), Брайер выбранного из 8')
for g in A:
    s, m = g.split('|')
    for mode in ('1+0', '3+0', '4+0', '6+0'):
        a, b = A[g].get(mode + ' стянутая'), A[other[s] + '|' + m].get(mode)
        if not a or not b:
            continue
        h, q = a['hit'][0], b['hit'][0]
        print('  %-11s %s: стянутая %.4f, одно число %.4f (q = %.3f), сырая %.4f' % (
            g, mode, a['brier'], h * (1 - q) ** 2 + (1 - h) * q ** 2, q, A[g][mode]['brier']))

print('2. Сбывшаяся доля обещанного при k = 8 и наклон')
for g, v in G.items():
    k = v['k']['8']
    print('  %-11s обещано %.3f, сбылось %.3f: доля %.0f %%; наклон %.0f %%' % (
        g, k['promised'], k['real'], 100 * k['real'] / k['promised'], 100 * v['slope']))

print('3. Ошибка формулы с наклоном своих задач и другой сотни')
for g, v in G.items():
    out = []
    for n in ('2', '4', '8'):
        k = v['k'][n]
        sd = k.get('sd', k.get('self_deception'))
        sd = sd[0] if isinstance(sd, list) else sd
        if sd is None:
            sd = k['promised'] - k['real'] + v['shift']
        out.append('k=%s: своя %+.3f, чужая %+.3f' % (n, k['formula_own'] - sd, k['formula_far'] - sd))
    print('  %-11s %s' % (g, '; '.join(out)))

print('4. Наклон 1 и средний сдвиг 0, а выбранный завышен')
c = [.2, .5, .8]
for t in ([.1, .7, .7], [.3, .3, .9]):
    mc, mt = sum(c) / 3, sum(t) / 3
    b = sum((x - mc) * (y - mt) for x, y in zip(c, t)) / sum((x - mc) ** 2 for x in c)
    print('  правда %s: сдвиг %.3f, наклон %.3f, самообман выбранного %+.2f' % (t, mc - mt, b, c[2] - t[2]))
print('   прибавка к средней заявке при k = 64 по формуле:', {g: round(2.34 * v['sigma'], 3) for g, v in G.items()})

print('5. Две ветви, ответы всегда разошлись, качество равное: завышение лучшей и граница 1/√(2πn)')
for n in (1, 2, 3, 5, 11, 31, 101):
    e = sum(comb(n, b) / 2 ** n * abs(b / n - .5) for b in range(n + 1))
    print('  n = %3d: %.5f против %.5f' % (n, e, 1 / sqrt(2 * pi * n)))

print('6. ORBIT-01, K1 при соседних порогах')
K = json.load(open('gha_out/orbit01_edges2/edges.json'))['checks']['K1']
for t in ('T_minus_50', 'T', 'T_plus_50'):
    r, f = K[t]['registered'], K[t]['fragility']
    print('  %-10s %s, p = %.5f (уровень 0,00625), %s; прогонов до смены %d → %s' % (
        t, r['ci_tost'], r['p_mcnemar_exact'], r['verdict'], f['runs_to_change'], f['verdicts_after']))
