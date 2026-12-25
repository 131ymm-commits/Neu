#!/usr/bin/env python3
"""ONION-01, пилот: отчёт собирается из report.tmpl.md, числа - выражениями {{...}} по json разбора; руками в текст не вписано ни одного.
Вызов: make_report.py [--check]   --check: собрать заново и сравнить с файлом; код 1 - отчёт правили руками или данные другие"""
import glob, json, lzma, os, re, sys

H = os.path.dirname(os.path.abspath(__file__)); G = os.path.join(H, '..', '..', 'gha_out'); NAME = os.path.join(H, 'REPORT-PILOT.md')
f = lambda x, d=2: '—' if x is None else f'{x:.{d}f}'.replace('.', ',').replace('-', '−')
pc = lambda x, d=0: '—' if x is None else f(100 * x, d)
iv = lambda v, d=2: '—' if not v or v.get('точка') is None else f(v['точка'], d) if 'от' not in v else f'{f(v["точка"], d)} ({f(v["от"], d)}…{f(v["до"], d)})'
n = lambda x: f'{int(round(x)):,}'.replace(',', ' ')
HAIKU, SONNET = 'claude-haiku-5-5', 'claude-sonnet-5-6'


def J(*p): return json.load(open(os.path.join(G, *p), encoding='utf-8'))


def env():
    P = J('onion01_analysis', 'pilot.json'); M = P['модели']; h, s = M[HAIKU], M.get(SONNET); st = h['стыки']; far = h.get('стыки на чужом теле'); own = sorted(st['задания'])
    names = {'переходник': 'переходник', 'тело': 'тело построила та же модель', 'чужое тело': 'тело построила сильная модель'}

    def line(who, d): return f"| {who} | {d['прогонов']} | {d['решено']} | {pc(d['доля закрытых'])} | {f(d['цена средняя'], 3)} | {f(d['цена решённого'], 3)} | {f(d['вызовов инструментов'], 0)} | {f(d['строк добавлено'], 0)} |"

    def branches(m):
        r = M[m]; rows = [line(names[b], d) for b, d in r['стыки']['ветви'].items() if d['прогонов']]
        if 'стыки на чужом теле' in r: rows.append(line(names['чужое тело'], r['стыки на чужом теле']['ветви']['чужое тело']))
        return '\n'.join(rows)

    def tasks():
        q = lambda t, z, i, k: f"{z['задания'][t]['решено'][i]} из {z['задания'][t]['повторов']}" if k == 'решено' else pc(z['задания'][t]['доля закрытых'][i]) if k == 'доля' else f(z['задания'][t]['цена'][i], 3)
        out = []
        for t in own:
            row = [t] + [q(t, st, i, k) for k in ('решено', 'доля', 'цена') for i in (0, 1)]
            out.append('| ' + ' | '.join(row) + ' |')
        return '\n'.join(out)

    def chains(m):
        return '\n'.join(f"| {k} | {' → '.join(c['порядок'])} | {f(c['цена'], 2)} | " + (', '.join(f'{p} {pc(x)}' for p, x in c['доля закрытых в готовом теле'].items()) + f" | {n(c['строк тела'])} из {n(c['строк исходников'])} | {pc(c['дословно из исходников'])} |" if 'строк тела' in c else '— | — | — |') for k, c in M[m]['переваривание']['цепочки'].items())

    def curve(m): return '\n'.join(f"| {({'build': 'переваривание', 'scratch': 'с нуля', 'join': 'стык'})[k]} | {c['прогонов']} | {pc(c['первая проверка'][0])} / {pc(c['первая проверка'][1])} | {pc(c['конец'][0])} / {pc(c['конец'][1])} | {c['все открытые прошли, закрытые не все']} из {c['все открытые прошли']} |" for k, c in M[m]['кривые'].items())

    spent = sum(x['потрачено'] for x in P['целость']['папки'].values())
    return dict(P=P, M=M, h=h, s=s, st=st, far=far, f=f, pc=pc, iv=iv, n=n, branches=branches, tasks=tasks, chains=chains, curve=curve, spent=spent, HAIKU=HAIKU, SONNET=SONNET, J=J, own=own, sum=sum, len=len, max=max, min=min)


def render(t, e):
    def one(m):
        v = eval(m[1], dict(e)); assert not isinstance(v, float), f'число без округления: {m[1]}'; return str(v)
    return re.sub(r'\{\{(.+?)\}\}', one, t, flags=re.S)


if __name__ == '__main__':
    s = render(open(os.path.join(H, 'report.tmpl.md'), encoding='utf-8').read(), env())
    if '--check' in sys.argv: same = open(NAME, encoding='utf-8').read() == s; print('отчёт совпал со сборкой' if same else 'ОТЧЁТ РАСХОДИТСЯ СО СБОРКОЙ'); sys.exit(not same)
    open(NAME, 'w', encoding='utf-8').write(s); print('собран', NAME, len(s), 'знаков')
