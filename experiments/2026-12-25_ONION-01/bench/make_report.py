"""ONION-01, пилот: отчёт собирается из report.tmpl.md; числа - выражениями {{...}} по json прогонов, руками в текст не вписано ни одного.
Вызов: make_report.py ПАПКА_РАЗБОРА            собрать REPORT-PILOT.md
       make_report.py ПАПКА_РАЗБОРА --check    собрать заново и сравнить с файлом; код 1 - отчёт правили руками или данные другие"""
import glob, json, math, os, re, sys

H = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); G = os.path.join(os.path.dirname(os.path.dirname(H)), 'gha_out'); NAME = os.path.join(H, 'REPORT-PILOT.md')
HAIKU, SONNET = 'claude-haiku-5-5', 'claude-sonnet-5-6'
BRANCH = {'переходник': 'переходник', 'тело': 'общее тело', 'чужое тело': 'тело от Sonnet'}


def f(x, d=2): return '—' if x is None or x != x else f'{x:.{d}f}'.replace('.', ',').replace('-', '−')
def pc(x, d=0): return '—' if x is None else f(100 * x, d)
def n(x): return '—' if x is None else f'{int(round(x)):,}'.replace(',', ' ')
def iv(s, d=2): return f'{f(s["точка"], d)} (от {f(s["от"], d)} до {f(s["до"], d)})' if 'от' in s else f(s['точка'], d)
def usd(x): return '—' if x is None else f(x, 3 if abs(x) < 1 else 2)


def branches(j, names=('переходник', 'тело')):
    """Таблица ветвей: полные пары."""
    out = ['| мера | ' + ' | '.join(BRANCH[b] for b in names) + ' |', '|---|' + '---|' * len(names)]; v = [j['ветви'][b] for b in names]
    rows = [('прогонов в парах', lambda x: n(x['прогонов'])), ('решено', lambda x: f"{x['решено']} ({pc(x['решено'] / x['прогонов'])} %)"), ('прошли все открытые случаи', lambda x: n(x['открытые все'])), ('прошли все закрытые случаи', lambda x: n(x['закрытые все'])),
            ('доля закрытых случаев', lambda x: f(x['доля закрытых'])), ('сломали старую команду', lambda x: n(x['сломали старые'])), ('цена прогона, центов', lambda x: f(100 * x['цена средняя'], 2)), ('цена одного решённого, центов', lambda x: '—' if x['цена решённого'] is None else f(100 * x['цена решённого'], 2)),
            ('вызовов инструментов', lambda x: f(x['вызовов инструментов'], 1)), ('строк добавлено', lambda x: f(x['строк добавлено'], 0)), ('токенов на выходе', lambda x: n(x['выход, токенов']))]
    return '\n'.join(out + [f'| {name} | ' + ' | '.join(g(x) for x in v) + ' |' for name, g in rows])


def tasks(j, other='тело'):
    out = [f'| задание | решено: переходник | решено: {BRANCH[other]} | доля закрытых: переходник | {BRANCH[other]} | цена, центов: переходник | {BRANCH[other]} |', '|---|---|---|---|---|---|---|']
    for t, v in j['задания'].items(): a, b = v['решено']; k = v['повторов']; out.append(f"| {t} | {a} из {k} | {b} из {k} | " + ' | '.join(f(x) for x in v['доля закрытых']) + ' | ' + ' | '.join(f(100 * x, 1) for x in v['цена']) + ' |')
    return '\n'.join(out)


def bodies(b):
    out = ['| тело | порядок | цена, центов | строк тела / исходников | дословно | доля закрытых у четырёх команд |', '|---|---|---|---|---|---|']
    for k, v in b['цепочки'].items():
        w = v.get('доля закрытых в готовом теле')
        out.append(f"| {k} | {', '.join(v['порядок'])} | {f(100 * v['цена'], 1)} | " + (f"{n(v['строк тела'])} / {n(v['строк исходников'])} | {pc(v['дословно из исходников'])} % | " + ', '.join(f'{p} {f(x)}' for p, x in w.items()) if w else f"не закончено, шагов {v['шагов']} | — | —") + ' |')
    return '\n'.join(out)


def env(folder):
    P = json.load(open(os.path.join(folder, 'pilot.json'))); M = P['модели']; h, s = M.get(HAIKU), M.get(SONNET); C = P['целость']
    spent = {os.path.relpath(p, G): json.load(open(p))['потрачено'] for p in sorted(glob.glob(os.path.join(G, 'onion01_*', '**', 'purse.json'), recursive=True)) if not os.path.relpath(p, G).startswith('onion01_dry')}
    lost = os.path.join(H, 'bench', 'lost.json'); lost = sum(json.load(open(lost)).values()) if os.path.exists(lost) else 0.0
    return dict(P=P, M=M, h=h, s=s, C=C, spent=spent, total=sum(spent.values()) + lost, lost=lost, f=f, pc=pc, n=n, iv=iv, usd=usd, branches=branches, tasks=tasks, bodies=bodies, math=math, HAIKU=HAIKU, SONNET=SONNET,
                gap=lambda ph, m=None: ((m or h)['кривые'][ph]), J=(h or s)['стыки'])


def render(t, E):
    def one(m):
        v = eval(m[1], dict(E)); assert not isinstance(v, float), f'число без округления: {m[1]}'; return str(v)
    return re.sub(r'\{\{(.+?)\}\}', one, t, flags=re.S)


if __name__ == '__main__':
    s = render(open(os.path.join(H, 'report.tmpl.md'), encoding='utf-8').read(), env(sys.argv[1]))
    if '--check' in sys.argv: same = open(NAME, encoding='utf-8').read() == s; print('отчёт совпал со сборкой' if same else 'ОТЧЁТ РАСХОДИТСЯ СО СБОРКОЙ'); sys.exit(not same)
    open(NAME, 'w', encoding='utf-8').write(s); print('собран', NAME, len(s), 'знаков')
