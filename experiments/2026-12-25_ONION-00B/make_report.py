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
    return dict(R=R, a=a, c=c, A=A, C=C, f=f, iv=iv, pc=pc, n=n, top=top, com=com, recs=recs, T=J(G, 'onion00b_analysis', 'programs.json'), rc=J(G, 'onion00b_recount', 'recount.json'), mk=J(G, 'onion00b_marked', 'marked.json'), rd=J(H, 'blind', 'readers.json'), kp=J(H, 'kappa.json'), ex=expect.table(R), Q=('по_наборам', 'по_программам', 'все_вместе'),
                SITES=(2.9 - 1) / (1 - 380 / 936), PAPERS=(1.7 - 1) / (1 - 380 / 936), J=J, G=G, H=H)

def render(t, E):
    def one(m):
        v = eval(m[1], dict(E)); assert not isinstance(v, float), f'число без округления: {m[1]}'; return str(v)
    return re.sub(r'\{\{(.+?)\}\}', one, t, flags=re.S)

if __name__ == '__main__':
    s = render(open(os.path.join(H, 'report.tmpl.md'), encoding='utf-8').read(), env())
    if '--check' in sys.argv: same = open(NAME, encoding='utf-8').read() == s; print('отчёт совпал со сборкой' if same else 'ОТЧЁТ РАСХОДИТСЯ СО СБОРКОЙ'); sys.exit(not same)
    open(NAME, 'w', encoding='utf-8').write(s); print('собран', NAME, len(s), 'знаков')
