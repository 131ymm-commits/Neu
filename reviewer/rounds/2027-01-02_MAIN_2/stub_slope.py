"""Раунд MAIN 2. «Наклон не перенёсся» — у какой модели? Данные — gha_out/judge00b/posthoc.json (две сотни задач, по две модели).
Соперник формулы — «то же завышение, что в другой сотне»: без него нельзя сказать, что помогла именно формула.
Файлов не пишет. Запуск из корня репозитория: python3 -B <этот файл>"""
import json
P = json.load(open('gha_out/judge00b/posthoc.json'))
G = P['groups']
sd = lambda s, m, n: G[s + '|' + m]['k'][n]['self_deception'][0]
print('Наклоны двух сотен и их разность (json автора):')
for m in ('haiku', 'opus'):
    d = P['pair'][m]
    print('  %-5s %.2f и %.2f; разность %.2f, ст. ошибка %.2f' % (m, G['main|' + m]['slope'], G['rep|' + m]['slope'], d['slope_diff'], d['se']))
print('Завышение у выбранного: настоящее; по формуле с наклоном ДРУГОЙ сотни; соперник — завышение другой сотни как есть')
top = {}
for m in ('haiku', 'opus'):
    for s, o in (('main', 'rep'), ('rep', 'main')):
        for n in ('2', '4', '8'):
            t, f, r = sd(s, m, n), G[s + '|' + m]['k'][n]['formula_far'], sd(o, m, n)
            top.setdefault(m, []).append((abs(f - t), abs(r - t), n))
            print('  %-5s %-4s k=%s: %.3f; формула %.3f (промах %.3f); соперник %.3f (промах %.3f)' % (m, s, n, t, f, abs(f - t), r, abs(r - t)))
for m, v in top.items():
    print('  наибольший промах, %-5s: формула %.3f, соперник %.3f' % (m, max(x[0] for x in v), max(x[1] for x in v)))
    k8 = [x[0] for x in v if x[2] == '8']
    print('     порог плана Б5 (0,06 при k = 8): %s' % ('пройден в обеих сотнях' if max(k8) <= .06 else 'не пройден: %s' % ', '.join('%.3f' % x for x in k8)))
