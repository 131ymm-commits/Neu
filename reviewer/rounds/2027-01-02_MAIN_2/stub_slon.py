"""Раунд MAIN 2. Кем считать СЛОНА: «основой» (как в счёте) или «стороной» (как в таблице закрытых линий).
Читает код счёта автора (count_work.py) как библиотеку, меняет в нём одну вещь — линию ELEPHANT. Ничего не пишет.
Запуск из корня репозитория: python3 -B reviewer/rounds/2027-01-02_MAIN_2/stub_slon.py
"""
import collections, re, runpy, sys
sys.argv = ['stub']
M = runpy.run_path('docs/2027-01-02_course/count_work.py', run_name='lib')
MAIN, HEADS, REST, PER, MACH = M['MAIN'], M['HEADS'], M['REST'], M['PERIODS'], M['MACHINE']
COM = [c for c in M['read']() if c['d'] <= '2027-01-02' and not MACH.search(c['t'])]

def is_slon(files):
    return any(re.match(r'experiments/[\d-]+_ELEPHANT', f) or re.match(r'gha_(par|cache|out)/elephant', f) for f in files)

def table(a, b):
    w = collections.Counter(); slon = 0.0; rest = 0
    for c in COM:
        if not a <= c['d'] <= b: continue
        ls, _ = M['lines_of'](c['f'])
        if ls == {REST}: rest += 1; continue
        for ln in ls:
            w[ln] += 1 / len(ls)
            if ln == 'головы вместе' and is_slon(c['f']): slon += 1 / len(ls)
    al = sum(w.values()); m = w[MAIN]; h = sum(w[x] for x in HEADS)
    return al, m, h, slon, rest

print('%-24s %7s %9s %9s %7s %11s %13s %9s' % ('период', 'с линией', 'оценщик', 'основа', 'СЛОН', 'в сторону', 'если СЛОН', 'без линии'))
print('%-24s %7s %9s %9s %7s %11s %13s %9s' % ('', '', '%', '%', '%', '%', 'сторона, %', '% всех'))
for a, b in PER + [(PER[0][0], PER[-1][1]), ('2026-12-01', '2026-12-31'), ('2026-12-20', '2027-01-02'), ('2026-12-19', '2027-01-01')]:
    al, m, h, s, r = table(a, b)
    print('%s … %s %6.0f %8.1f %9.1f %8.1f %10.1f %12.1f %10.0f' % (a, b, al, 100*m/al, 100*(m+h)/al, 100*s/al, 100*(al-m-h)/al, 100*(al-m-h+s)/al, 100*r/(al+r)))
