"""ONION-05: отчёт. Числа и таблицы - из analysis.json и count.json в шаблон report.tmpl.md; имя в фигурных скобках без значения - ошибка.
report.py [--check]   Разбор с датами и метками - results/analysis.json, сырой счёт - gha_out/onion05_count/count.json, переезд общего - gha_out/onion05_moved/moved.json."""
import json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); HOME = os.path.dirname(HERE)
ru = lambda x, d=1: '—' if x is None else f'{x:.{d}f}'.replace('.', ','); pc = lambda x, d=1: '—' if x is None else ru(100 * x, d); big = lambda x: '—' if x is None else f'{round(x):,}'.replace(',', ' ')
TITLE = dict(photocraft='Photoshop', vectorcraft='Illustrator', filmcraft='Premiere', lightcraft='Lightroom', pdfcraft='Acrobat', effectcraft='After Effects', designcraft='InDesign'); BOTH = 'библиотека и другие клоны'


def table(head, rows): return '\n'.join(['| ' + ' | '.join(head) + ' |', '|' + '---|' * len(head)] + ['| ' + ' | '.join(str(x) for x in r) + ' |' for r in rows])


def tables(R, C):
    T = {}; K = R['клоны']; name = lambda n: f'{n} ({TITLE[n]})' if n in TITLE else n
    T['т_клоны'] = table(['программа', 'строк кода', 'в себе, %', 'в библиотеке, %', 'в других клонах, %', 'в библиотеке или клонах, %', 'в 15 чужих, %', 'таблицы, % слов'], [[name(n), big(k['строк']), *(pc(k[f'{g}, от 50']) for g in ('в себе', 'библиотека', 'другие клоны', BOTH)), pc(k['чужие, от 50'], 2), pc(k['таблиц'])] for n, k in sorted(K.items(), key=lambda x: -x[1]['строк'])])
    T['т_длины'] = table(['где искали', 'от 10 слов', 'от 20', 'от 50', 'от 100', 'от 300'], [[g, *(pc(R['медианы'][f'{g}, от {m}'], 1) for m in (10, 20, 50, 100, 300))] for g in ('в себе', 'библиотека', 'другие клоны', BOTH, 'тот же издатель, другое', 'чужие')])
    G = R['рост']['повторы']; F = R['рост']['функции']; S = sorted(int(s) for s in G['клон в клоне']['по_размеру']); cell = lambda g, k, s: pc(g[k]['по_размеру'].get(str(s), {}).get('все'), 2)
    T['т_рост'] = table(['что ищем → где ищем', *(f'{big(s)}' for s in S)], [[k, *(cell(G, k, s) for s in S)] for k in G]); T['т_рост_функции'] = table(['что ищем → где ищем', *(f'{big(s)}' for s in S)], [[k, *(cell(F, k, s) for s in S)] for k in F])
    A = R['правило 5']; T['т_архив'] = table(['набор', 'строк', 'куски от', 'отдельно остаётся, %', 'вместе остаётся, %', 'выигрыш единой базы, % строк'], [[k, big(v['строк']), m, pc(v[m]['отдельно']), pc(v[m]['вместе']), pc(v[m]['выигрыш'])] for k, v in A.items() for m in ('10', '20', '50') if m in v])
    T['т_уровни'] = table(['набор', 'куски 10–19 слов', '20–49', '50–99', '100–299', '300–999', 'от 1000', 'всего снято', 'за ссылки заплачено'], [[k, *(pc(x) for x in v['снято по длине куска']), pc(sum(v['снято по длине куска'])), pc(v['10']['вместе'] - 1 + sum(v['снято по длине куска']))] for k, v in A.items()])
    P = R['правило 4']; T['т_пары'] = table(['набор', 'пар программ', 'есть похожая, медиана, %', 'есть взаимно лучшая пара, медиана, %', 'от и до, %', 'одинаковых функций, %', 'замен внутри, %', 'слов только у одной, %'], [[t, P[k]['пар_программ'], pc(P[k]['с_похожей_медиана']), pc(P[k]['сопоставимо_медиана']), ' – '.join(pc(x) for x in P[k]['сопоставимо_край']), pc(P[k]['одинаковых_медиана']), pc(P[k]['замен_медиана']), pc(P[k]['вставок_медиана'])] for k, t in (('семь_adobe', 'семь клонов Adobe'), ('клоны', 'все клоны'), ('восемь_чужих', 'восемь чужих'))])
    T['т_близкие'] = table(['пара', 'есть взаимно лучшая пара, % слов', 'замен внутри, %', 'пар функций'], [[f"{o['A']} — {o['B']}", pc(o['сопоставимо']), pc(o['замен']), big(o['пар'])] for o in P['клоны']['самые_близкие']])
    W = R['целые программы']; Q = ('библиотека', 'другие программы издателя', 'пакеты'); T['т_целые'] = table(['набор', 'одинаковых строк, медиана, %', 'край, %', 'из них библиотека', 'программы издателя', 'сторонние пакеты', 'тот же пакет другого выпуска, %'], [[k, pc(v['одинаковых']), ' – '.join(pc(x) for x in v['край']) if v['край'] else '—', *(pc(v['по_частям'].get(q)) for q in Q), pc(v['другого_выпуска'])] for k, v in W.items()])
    T['т_состав'] = table(['программа', 'своё, строк', 'библиотека издателя', 'другие его программы', 'сторонние пакеты', 'своего, %'], [[name(n), *(big(v['своей системы'][q]) for q in ('своё', *Q)), pc(v['своей системы']['своё'] / max(1, sum(v['своей системы'].values())))] for n, v in sorted(R['состав'].items(), key=lambda x: -x[1]['своей системы']['своё']) if n in K])
    if R.get('у скольких клонов'): u = R['у скольких клонов']; T['т_скольких'] = table(['кусок от 50 слов есть хотя бы у', *(f'{q}' for q in u if u[q] > 0)], [['% слов клонов', *(pc(x, 2) for x in u.values() if x > 0)]])
    N = R['наборы']; T['т_наборы'] = table(['набор', 'часть', 'строк, если у каждой программы своё', 'строк, если хранить один раз', 'во сколько раз меньше'], [[k, p, big(v[p]['врозь']), big(v[p]['один_раз']), ru(v[p]['врозь'] / v[p]['один_раз']) if v[p]['один_раз'] else '—'] for k, v in N.items() for p in ('своё', 'библиотека', 'другие программы издателя', 'пакеты')])
    T['т_семьи'] = table(['программа', 'функций от 50 слов', 'новых', 'слов новых, %'], [[n, big(v['функций']), big(v['новых']), pc(v['доля_новых'])] for n, v in R['семьи'].items()])
    if 'по датам' in R: T['т_даты'] = table(['дата', 'клонов', 'строк клонов', 'строк библиотеки', 'слов клонов есть в других клонах, %', 'в библиотеке, %', 'в случайных 100 тыс. слов другого клона, %', 'то же, одни и те же клоны, %', 'выигрыш единой базы, % строк'], [[d, v['клонов'], big(v['строк']), big(v['строк_библиотеки']), pc(v['в_клонах']), pc(v['в_библиотеке']), *(pc(next(iter(v['равный_размер'].values()), {}).get(q), 2) for q in ('клон_в_клоне', 'те_же_клоны')), pc(v['архив']['10']['выигрыш'])] for d, v in R['по датам'].items()])
    T['т_куски'] = table(['слов', 'где', 'где ещё'], [[x['слов'], x['где'], x['эталон']] for x in R['самые длинные общие куски'][:12]]); T['т_куски_чужие'] = table(['слов', 'где', 'где ещё'], [[x['слов'], x['где'], x['эталон']] for x in R['общее с чужими'][:12]])
    T['т_копии'] = table(['доля правок', 'нашлась та самая, %', 'похожесть'], [[ru(float(r), 2), pc(v['нашлась_та_самая']), ru(v['похожесть'], 2)] for r, v in R['копии прибора'].items()])
    return T


def main(check=False):
    out = os.path.join(HOME, '..', '..', 'gha_out'); R, C, M = (json.load(open(f)) for f in (os.path.join(HOME, 'results', 'analysis.json'), os.path.join(out, 'onion05_count', 'count.json'), os.path.join(out, 'onion05_moved', 'moved.json'))); V = tables(R, C); sys.path.insert(0, HERE); import values; V.update(values.values(R, C, ru, pc, big)); V.update(values.moved(M, ru, pc, big)); V.update(values.after(R, C, json.load(open(os.path.join(out, 'onion05_time', 'dates.json'))), ru, pc, big)); bad = 0
    for src, out in (('report.tmpl.md', 'REPORT.md'), ('tables.tmpl.md', 'TABLES.md')):
        text = open(os.path.join(HOME, src)).read(); lost = sorted({m for m in re.findall(r'\{(\w+)\}', text) if m not in V})
        if lost: sys.exit(f'{src}: нет значений {lost}')
        new = re.sub(r'\{(\w+)\}', lambda m: str(V[m[1]]), text); f = os.path.join(HOME, out)
        if check: ok = open(f).read() == new; bad += not ok; print(out, 'совпал с файлом' if ok else 'РАЗОШЁЛСЯ С ФАЙЛОМ')
        else: open(f, 'w').write(new); print(out, 'вставлено', len(re.findall(r'\{\w+\}', text)))
    sys.exit(bad)


if __name__ == '__main__': main('--check' in sys.argv)
