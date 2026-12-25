#!/usr/bin/env python3
"""ONION-00B: отчёт собирается из report.tmpl.md, числа - выражениями {{...}} по json замера, руками в текст не вписано ни одного.
Вызов: make_report.py            собрать REPORT-ONION-00B.md
       make_report.py --check    собрать заново и сравнить с файлом; код 1 - отчёт правили руками или данные другие"""
import glob, json, lzma, os, re, sys
H = os.path.dirname(os.path.abspath(__file__)); G = os.path.join(H, '..', '..', 'gha_out'); NAME = os.path.join(H, 'REPORT-ONION-00B.md')
def J(*p):
    p = os.path.join(*p); return json.load(open(p)) if os.path.exists(p) else None
f = lambda x, d=2: '—' if x is None or x != x else f'{x:.{d}f}'.replace('.', ',').replace('-', '−')
iv = lambda v, d=2: f'{f(v[0], d)} ({f(v[1], d)}–{f(v[2], d)})'
pc = lambda x, d=0: f(100 * x, d)
n = lambda x: f'{int(round(x)):,}'.replace(',', ' ')
def env():
    R = J(G, 'onion00b_analysis', 'summary.json'); a, c, A, C = R['android'], R['cli'], R['android живые к концу'], R['cli живые к концу']; import expect
    recs = [r for p in sorted(glob.glob(os.path.join(G, 'onion00b_run_*', 'programs_*.json.xz'))) for r in json.loads(lzma.open(p).read())]
    top = lambda x, q='все_вместе', v='все': x['верх'][v][q]; com = lambda x, m='версии', q='доля', who='того же назначения', g='общее': x[g][m][who][q]
    SZ = lambda x: n(sum(v for t, v in x['отсев'].items() if t.startswith(('меньше', 'больше')))); BAD = lambda x: n(sum(v for t, v in x['отсев'].items() if t.startswith('сбой')))
    import analyze
    ans = lambda v: analyze.verdict([v[q] for q in ('по_наборам', 'по_программам', 'все_вместе')], [[None] * 3] * 3); ph, nc = J(G, 'onion00b_posthoc', 'posthoc.json'), J(G, 'onion00b_nocsum', 'noc_study.json'); mk, bg = J(G, 'onion00b_marked', 'marked.json'), J(G, 'onion00b_bigsum', 'big.json'); W1, W2 = J(H, 'blind', 'wave1.json'), J(H, 'blind', 'wave2.json'); nl, nm = J(G, 'onion00b_nolimit', 'nolimit_study.json'), J(G, 'onion00b_nocmarked2', 'nocmarked.json'); rv, WHOLE = J(G, 'onion00b_review', 'review.json'), 'без помеченного: правки сняты целиком'
    UP = lambda k, t='как в замере', v='все': rv['верх'][k][t]['верх'][v]; SH = lambda m, q='размеров_все_вместе', k='android': rv['доли'][k]['меры'][m][q]; edge = lambda v: max(v[q][2] for q in ('по_наборам', 'по_программам', 'все_вместе')); fe = lambda x: f(x, 3 if abs(x - 3) < .005 else 2)      # рядом с границей правила - три знака
    def LOG(name, pat):
        """число из журнала задания"""
        return re.search(pat, open(os.path.join(G, name, 'log.txt'), encoding='utf-8').read())[1]
    plan = dict(re.findall(r'^\| (О\d+) \| (.+?) \| 0,\d+ \|$', open(os.path.join(H, 'PLAN.md'), encoding='utf-8').read(), re.M)); X = expect.table(R); show = lambda v: ' и '.join(map(show, v)) if isinstance(v, list) else f(v, 3) if isinstance(v, float) else str(v)
    hopes = lambda: '\n'.join(f"| {k} | {plan[k]} | {f(p)} | {show(v)} | {'да' if h else 'нет'} |" for k, p, v, h in X); brier = lambda L: f(sum((p - h) ** 2 for _, p, _, h in L) / len(L), 3)
    ways = lambda: '\n'.join(way(*x) for x in rows()); col = {'android': 1, 'cli': 2}; diff = lambda k: [x for x in rows() if x[col[k]] and ans(x[col[k]]) != ans(rows()[0][col[k]])]; changed = lambda k: {1: 'одной', 2: 'двух', 3: 'трёх', 4: 'четырёх', 5: 'пяти'}[len(diff(k))]; changed_names = lambda k: '; '.join('«' + x[0].replace(' †', '').strip('*') + '»' for x in diff(k)); max_edge = lambda k: max(x[col[k]][q][2] for x in rows() if x[col[k]] for q in ('по_наборам', 'по_программам', 'все_вместе'))
    way = lambda name, v, w: f"| {name} | " + ' | '.join('— | —' if x is None else f"{fe(edge(x))} | {ans(x)}" for x in (v, w)) + ' |'
    NAMES = {'новые': 'без переездов и отступов', 'шаги главной ветви': 'слияние — одна правка', 'итоговая разница': 'только итоговая разница за три года', 'без правок больше половины программы': 'без правок крупнее половины программы', 'темп последнего года ×3': 'темп последнего года, умноженный на три', 'с разметкой экранов': 'вместе с разметкой экранов', 'с тестами': 'вместе с тестами', 'вместе со спящими': 'вместе с теми, кто замолчал ещё до окна'}
    def rows():
        """все строки раздела 3: (название, верхние числа Android, верхние числа командной строки)"""
        o = [('**главный счёт**', a['верх']['все'], c['верх']['все'])] + [(t, a['верх'][k], c['верх'][k]) for k, t in NAMES.items()]
        o += [('прежний отбор: живые к концу окна', A['верх']['все'], C['верх']['все']), ('без помеченного чужим или порождённым: у правки снят её крупнейший файл', mk['android']['верх'], mk['cli']['верх']), ('без помеченного: правка снята целиком †', UP('android', WHOLE), UP('cli', WHOLE)), ('без одной правки в 2,4 млн строк †', UP('android', 'без одной правки'), None)]
        o += [('без предела 2 МБ на собственные файлы †', *(rv['без предела 2 МБ'][k]['только собственные длинные файлы']['верх'] for k in ('android', 'cli'))), ('без кода на C и C++ †', nc['верх']['все'], None), ('без кода на C и C++ и без остального помеченного: у правки снят её крупнейший файл †', nm['верх'], None), ('без кода на C и C++ и без остального помеченного: правка снята целиком †', UP('android без C и C++', WHOLE), None)]
        return o + [('без одной самой большой программы †', ph['android']['без_самой_большой'], ph['cli']['без_самой_большой']), ('без десяти самых больших †', ph['android']['без_десяти_самых_больших'], ph['cli']['без_десяти_самых_больших'])]
    LT = re.findall(r'те же две версии\) доля ([\d.]+) вместо ([\d.]+)', open(os.path.join(G, 'onion00b_analysis', 'log.txt'), encoding='utf-8').read())  # справка второго кода: по два числа на отбор (версии, версии по шагам); отборы - Android, он же к концу, командная строка, она же к концу; семёрки у второго кода свои, отсюда допуск 0,0003
    def lit(k):
        u, w = LT[{'android': 0, 'cli': 4}[k]]; assert len(LT) == 8 and abs(float(w) - com({'android': a, 'cli': c}[k])[0]) < 0.0003, (k, w); return f(float(u), 3), f(float(w), 3)
    need = lambda v, d=1, thr=(2.9 - 1) / (1 - 380 / 936): f'{f(thr / v[0], d)} ({f(thr / v[2], d)})'  # сколько не хватает: по точке и по верхнему краю
    prog = J(G, 'onion00b_analysis', 'programs.json'); tu = next(x for x in prog['cli'] if x['id'] == ph['cli']['первые'][0]['id']); al = [w for w in W1 if w['итог'] == 'чужой' and w['род'] == 'android']; cpart = sum(w['путь'].rsplit('.', 1)[-1].lower() in ('c', 'cc', 'cpp', 'cxx', 'h', 'hh', 'hpp') for w in al) / len(al); KB = next(o for o in J(G, 'onion00b_recount', 'recount.json') if o['id'] == 'com.kazumaproject.markdownhelperkeyboard'); rc = J(G, 'onion00b_recount', 'recount.json'); import recount, datetime; good = [o for o in rc if not recount.wrong(o)]; mixed = [o for o in rc if o['чужая']]; bad = {'чужой', 'порождённый'}; none = [w for w in W1 if w['итог'] in bad and w['А'][0] not in bad and w['Б'][0] not in bad]; one = rv['одна_правка']; when = datetime.date(2023, 12, 1) + datetime.timedelta(one['день']); LN = lambda k: rv['длина_правок'][k]['доля_строк']; assert len(nl['изменились']) == 14 + 1 + 2      # разбор по именам файлов - DEVIATIONS.md, пункт 19
    K3 = (('android', a['общее']), ('cli', c['общее']), ('android kotlin и java', a['общее_kotlin_java'])); mx = lambda get, q: max(abs(get(x[m]) - rv['доли'][k]['меры'][m][q][0]) for k, x in K3 for m in x)      # жребий против точной формулы
    GAP = {'того же назначения': max(mx(lambda y: y['того же назначения']['доля'][0], 'доля_по_назначениям'), mx(lambda y: y['того же назначения']['размеров_все_вместе'][0], 'размеров_все_вместе')), 'других назначений': mx(lambda y: y['других назначений']['доля'][0], 'доля_других_назначений'), 'разность': mx(lambda y: y['разность долей'][0], 'разность_долей')}
    ar = J(G, 'onion00b_arbiter', 'arbiter.json'); third = lambda k, t: ar['трети'][k][t]; D3 = [y['разность_долей'] for k, _ in K3 for y in rv['доли'][k]['меры'].values() if any(abs(z) > 1e-12 for z in y['разность_долей'])]; SIGN = (n(len(D3)), {5: 'пяти'}[sum(d[1] > 0 or d[2] < 0 for d in D3)], max(abs(d[0]) for d in D3)); assert {d[0] > 0 for d in D3 if d[1] > 0 or d[2] < 0} == {True, False}
    pp = lambda v: (lambda w: f'{f(100 * w[0], 1)} ({f(100 * w[1], 1 if w[1] > .001 else 3)}–{f(100 * w[2], 1)})')(v if v[0] > 0 else [-v[0], -v[2], -v[1]])      # величина разности в процентных пунктах
    x3 = a['по_годам'][2]['вместе']; y3 = rv['пометка_ИИ']['android']['доля_последнего_года'] * sum(x['добавлено'] for x in prog['android'] if x['живая']); assert one['день'] >= 731      # третий год окна: доля его строк известна, отсюда и сумма
    return dict(LAST=x3 * (1 - one['добавила'] / y3), ar=ar, third=third, SIGN=SIGN, LIB=(5.9 - 1) / 8 / (1 - 522 / 936), pp=pp, LN=LN, GAP=GAP, month={3: 'марте'}[when.month], rv=rv, UP=UP, SH=SH, WHOLE=WHOLE, edge=edge, fe=fe, LOG=LOG, good=good, mixed=mixed, none=none, one=one, when=when, KB=KB, prog=prog, lit=lit, need=need, changed=changed, changed_names=changed_names, max_edge=max_edge, rows=rows, cpart=cpart, tu=tu, bg=bg, nl=nl, nm=nm, W1=W1, W2=W2, hopes=hopes, brier=brier, X=X, SZ=SZ, BAD=BAD, ans=ans, ways=ways, ph=ph, nc=nc, R=R, a=a, c=c, A=A, C=C, f=f, iv=iv, pc=pc, n=n, top=top, com=com, recs=recs, T=J(G, 'onion00b_analysis', 'programs.json'), rc=rc, mk=J(G, 'onion00b_marked', 'marked.json'), rd=J(H, 'blind', 'readers.json'), kp=J(H, 'kappa.json'), ex=expect.table(R), Q=('по_наборам', 'по_программам', 'все_вместе'),
                SITES=(2.9 - 1) / (1 - 380 / 936), PAPERS=(1.7 - 1) / (1 - 380 / 936), J=J, G=G, H=H)

def render(t, E):
    def one(m):
        v = eval(m[1], dict(E)); assert not isinstance(v, float), f'число без округления: {m[1]}'; return str(v)
    return re.sub(r'\{\{(.+?)\}\}', one, t, flags=re.S)

if __name__ == '__main__':
    s = render(open(os.path.join(H, 'report.tmpl.md'), encoding='utf-8').read(), env())
    if '--check' in sys.argv: same = open(NAME, encoding='utf-8').read() == s; print('отчёт совпал со сборкой' if same else 'ОТЧЁТ РАСХОДИТСЯ СО СБОРКОЙ'); sys.exit(not same)
    open(NAME, 'w', encoding='utf-8').write(s); print('собран', NAME, len(s), 'знаков')
