"""Раунд MAIN 2. Что таблица периодов не показывает: коммиты без линии («журналы, инструменты, прочее»).
Счёт автора (count_work.py) вызывается как библиотека; файлы не пишутся. Запуск из корня репозитория: python3 -B <этот файл>"""
import collections, re, runpy, sys
sys.argv = ['x']
m = runpy.run_path('docs/2027-01-02_course/count_work.py', run_name='lib')
com = [c for c in m['read']() if c['d'] <= '2026-12-31' and not m['MACHINE'].search(c['t'])]
REST, PER = m['REST'], [p for p in m['PERIODS']]
NAMES = [('«Основание» 1.3 и 1.4 (разбор 22–23.12)', r'2026-12-22_foundation|2026-12-23_foundation|foundation_'),
         ('«Пять дверей» (docs/2026-12-23_own_project)', r'own_project'),
         ('19.10: повесть, статья для Хабра, прогноз 2046, сообщество, лицензия', None)]
print('период | коммитов работы | без линии | доля')
ta = tb = 0
for a, b in PER:
    if b > '2026-12-31': b = '2026-12-31'
    C = [c for c in com if a <= c['d'] <= b]
    if not C: continue
    R = [c for c in C if m['lines_of'](c['f'])[0] == {REST}]
    if (a, b) != (PER[-1][0], '2026-12-31') or len(PER) == 7: ta += len(C); tb += len(R)
    print(a, b, '|', len(C), '|', len(R), '| %.0f %%' % (100 * len(R) / len(C)))
R = [c for c in com if m['lines_of'](c['f'])[0] == {REST}]
print('всего |', len(com), '|', len(R), '| %.0f %%' % (100 * len(R) / len(com)))
print()
print('Названные внутри «без линии» темы:')
for n, rx in NAMES[:2]:
    h = [c for c in R if any(re.search(rx, f) for f in c['f'])]
    print('  %-46s %3d коммитов, дни %s' % (n, len(h), sorted({c['d'] for c in h})))
h = [c for c in R if c['d'] == '2026-10-19']
print('  %-46s %3d коммитов за 19.10; темы:' % (NAMES[2][0], len(h)))
for c in h: print('     -', c['t'][:110])
