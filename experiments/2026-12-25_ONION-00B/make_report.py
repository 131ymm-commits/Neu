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
    ans = lambda v: analyze.verdict([v[q] for q in ('по_наборам', 'по_программам', 'все_вместе')], [[None] * 3] * 3); ph, nc = J(G, 'onion00b_posthoc', 'posthoc.json'), J(G, 'onion00b_nocsum', 'noc_study.json'); mk, bg = J(G, 'onion00b_marked', 'marked.json'), J(G, 'onion00b_bigsum', 'big.json'); W1, W2 = J(H, 'blind', 'wave1.json'), J(H, 'blind', 'wave2.json')
    plan = dict(re.findall(r'^\| (О\d+) \| (.+?) \| 0,\d+ \|$', open(os.path.join(H, 'PLAN.md'), encoding='utf-8').read(), re.M)); X = expect.table(R); show = lambda v: ' и '.join(map(show, v)) if isinstance(v, list) else f(v, 3) if isinstance(v, float) else str(v)
    hopes = lambda: '\n'.join(f"| {k} | {plan[k]} | {f(p)} | {show(v)} | {'да' if h else 'нет'} |" for k, p, v, h in X); brier = lambda L: f(sum((p - h) ** 2 for _, p, _, h in L) / len(L), 3)
    way = lambda name, v, w: f"| {name} | " + ' | '.join('— | —' if x is None else f"{f(max(x[q][2] for q in ('по_наборам', 'по_программам', 'все_вместе')))} | {ans(x)}" for x in (v, w)) + ' |'
    NAMES = {'новые': 'без переездов и отступов', 'шаги главной ветви': 'слияние — одна правка', 'итоговая разница': 'только итоговая разница за три года', 'без правок больше половины программы': 'без правок крупнее половины программы', 'темп последнего года ×3': 'темп последнего года, умноженный на три', 'с разметкой экранов': 'вместе с разметкой экранов', 'с тестами': 'вместе с тестами', 'вместе со спящими': 'вместе с теми, кто замолчал ещё до окна'}
    ways = lambda: '\n'.join([way('**главный счёт**', a['верх']['все'], c['верх']['все'])] + [way(t, a['верх'][k], c['верх'][k]) for k, t in NAMES.items()] + [way('прежний отбор: живые к концу окна', A['верх']['все'], C['верх']['все']), way('без файлов, которые читатели сочли чужими или порождёнными', mk['android']['верх'], mk['cli']['верх']),
                              way('с файлами длиннее 2 МБ и без переездов †', bg['android']['верх'] if bg else None, bg['cli']['верх'] if bg else None), way('без кода на C и C++ †', nc['верх']['все'] if nc else None, None), way('без одной самой большой программы †', ph['android']['без_самой_большой'], ph['cli']['без_самой_большой']), way('без десяти самых больших †', ph['android']['без_десяти_самых_больших'], ph['cli']['без_десяти_самых_больших'])])
    return dict(bg=bg, W1=W1, W2=W2, hopes=hopes, brier=brier, X=X, SZ=SZ, BAD=BAD, ans=ans, ways=ways, ph=ph, nc=nc, R=R, a=a, c=c, A=A, C=C, f=f, iv=iv, pc=pc, n=n, top=top, com=com, recs=recs, T=J(G, 'onion00b_analysis', 'programs.json'), rc=J(G, 'onion00b_recount', 'recount.json'), mk=J(G, 'onion00b_marked', 'marked.json'), rd=J(H, 'blind', 'readers.json'), kp=J(H, 'kappa.json'), ex=expect.table(R), Q=('по_наборам', 'по_программам', 'все_вместе'),
                SITES=(2.9 - 1) / (1 - 380 / 936), PAPERS=(1.7 - 1) / (1 - 380 / 936), J=J, G=G, H=H)

def render(t, E):
    def one(m):
        v = eval(m[1], dict(E)); assert not isinstance(v, float), f'число без округления: {m[1]}'; return str(v)
    return re.sub(r'\{\{(.+?)\}\}', one, t, flags=re.S)

if __name__ == '__main__':
    s = render(open(os.path.join(H, 'report.tmpl.md'), encoding='utf-8').read(), env())
    if '--check' in sys.argv: same = open(NAME, encoding='utf-8').read() == s; print('отчёт совпал со сборкой' if same else 'ОТЧЁТ РАСХОДИТСЯ СО СБОРКОЙ'); sys.exit(not same)
    open(NAME, 'w', encoding='utf-8').write(s); print('собран', NAME, len(s), 'знаков')
