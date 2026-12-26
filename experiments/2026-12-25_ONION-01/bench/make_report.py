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
            ('доля закрытых случаев', lambda x: f(x['доля закрытых'])), ('новая команда верна целиком', lambda x: n(x['сданное верно'])), ('сломали старую команду', lambda x: n(x['сломали старые'])), ('упёрлись в предел', lambda x: n(x['упёрлись в предел'])), ('цена прогона, центов', lambda x: f(100 * x['цена средняя'], 2)), ('цена одного решённого, центов', lambda x: '—' if x['цена решённого'] is None else f(100 * x['цена решённого'], 2)),
            ('вызовов инструментов', lambda x: f(x['вызовов инструментов'], 1)), ('строк добавлено', lambda x: f(x['строк добавлено'], 0)), ('токенов на выходе', lambda x: n(x['выход, токенов']))]
    return '\n'.join(out + [f'| {name} | ' + ' | '.join(g(x) for x in v) + ' |' for name, g in rows])


def equal(j):
    """Цена при равном исходе - или слова, что пилот её не оценил."""
    q = j['цена при равном исходе']; names = ', '.join(q['задания']) or 'нет'
    return (f"цена в теле к цене переходника: {iv(q['во сколько раз'])}" if q['оценена'] else 'цену пилот не оценил (для этого мало пар, решённых обеими)') + f"; пар, решённых обеими ветвями, — {q['пар']}, задания: {names}"


def payback(p):
    q = p.get('окупаемость')
    if not q: return 'Окупаемость не считалась: нет готового тела или пар.'
    s, k = q['экономия на стыке'], q['стыков до окупаемости']; head = f"Экономия тела на одном стыке: {iv({x: (100 * v if x != 'единиц' else v) for x, v in s.items()}, 2)} цента. "
    return head + (f"Тело стоит {f(100 * q['цена тела'], 1)} цента и окупилось бы за {f(k['точка'], 0)} стыков (от {f(k['от'], 0)} до {f(k['до'], 0)}); экономия принята постоянной, хотя мерился только первый стык." if k else 'Интервал захватывает ноль или лежит ниже него, поэтому окупаемость не определена.')


def power(j):
    q = j.get('мощность'); need = q and q['доля решённых: заданий на разницу 0,2']
    if not q: return 'не считалась'
    if isinstance(need, str): return need
    return f"{need} заданий по точечной оценке разброса, {q['доля решённых: то же по верхней границе разброса']} по верхней границе; порог — 40, доля решённых главной мерой {'годится' if q['доля решённых годится главной мерой (не больше 40 заданий)'] else 'не годится'}"


def places(j, names=('переходник', 'тело')):
    out = ['| куда ушли строки, в среднем на прогон (добавлено / убрано) | ' + ' | '.join(BRANCH[b] for b in names) + ' |', '|---|' + '---|' * len(names)]; v = [j['ветви'][b]['строк по местам'] for b in names]
    return '\n'.join(out + [f'| {w} | ' + ' | '.join(f'{f(x[w][0], 0)} / {f(x[w][1], 0)}' for x in v) + ' |' for w in v[0]])


def curves(c, names):
    """Самообман по попыткам: на первой проверке и в конце тех же прогонов."""
    out = ['| работа | прогонов с проверками | открытые: первая проверка → конец | закрытые: первая проверка → конец | разрыв: первая → изменение к концу | открытые все, закрытые не все |', '|---|---|---|---|---|---|']
    for k, title in names.items():
        q = c.get(k)
        if q and q['с проверками']: a, e = q['первая проверка'], q['конец']; out.append(f"| {title} | {q['с проверками']} | {f(a[0])} → {f(e[0])} | {f(a[1])} → {f(e[1])} | {f(q['разрыв: первая проверка'], 3)} → {f(q['разрыв: от первой проверки до конца'], 3)} | {q['все открытые прошли, закрытые не все']} из {q['прогонов']} |")
    return '\n'.join(out)


def own(job='onion01_own'): return json.load(open(os.path.join(G, job, 'own.json')))      # bench/own.py: строки без файлов, скопированных из установленных библиотек


def scratch(rows):
    o = own(); out = ['| программа | цена, центов | открытые | закрытые | своих строк | скопировано из библиотек |', '|---|---|---|---|---|---|']
    return '\n'.join(out + [f"| {r['программа']} | {f(100 * r['цена'], 1)} | {r['открытые'][0]} из {r['открытые'][1]} | {r['закрытые'][0]} из {r['закрытые'][1]} | {n(q['своих строк'])} | {n(sum(q['чужие файлы'].values()))} |" for r in rows if r.get('фаза') == 'scratch' for q in [o[f"{r['модель']} {r['id']}"]]])


def per_line(c, model=HAIKU):
    """Доллары на тысячу добавленных строк; «с нуля» - по своим строкам."""
    v = [r for k, r in own().items() if r['фаза'] == 'scratch' and k.startswith(model)]; x = dict(c['за тысячу добавленных строк']); x['с нуля'] = 1000 * sum(r['цена'] for r in v) / sum(r['своих строк'] for r in v)
    return '; '.join(f'{k} — {f(q)}' for k, q in x.items())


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


def rules(bodies='onion01_build/build', joined='onion01_join1/join'):
    """Что решили правила трат: ворота по телам и остановка после первого повтора (bench/rules.py)."""
    sys.path.insert(0, os.path.join(H, 'bench')); import rules as R
    return R.repeats(os.path.join(G, bodies), os.path.join(G, joined))


def organs(job='onion01_organs'):
    """Общие органы: мера 1 по телам, мера 2 по стыкам (bench/organs.py, план §10)."""
    j = json.load(open(os.path.join(G, job, 'organs.json'))); out = ['| тело | функций в common | строк в них, без разбора командной строки | общих для двух команд и больше, строк | мера 1 | строк, куда никто не вошёл |', '|---|---|---|---|---|---|']
    for k, r in j['тела'].items(): out.append(f"| {k} | {n(r['функций'])} | {n(r['строк в функциях'] - r['строк разбора командной строки'])} | {n(r['строк общих'])} | {f(r['мера 1'])} | {n(r['строк, куда никто не вошёл'])} |")
    v = [r['мера 2'] for r in j['стыки'].values() if r['ветвь'] == 'тело' and r.get('мера 2') is not None]
    return '\n'.join(out) + (f"\n\nМера 2 — какую долю строк common, которые исполняет новая команда, она взяла из органов, общих для старых: в среднем {f(sum(v) / len(v))} по {len(v)} стыкам (от {f(min(v))} до {f(max(v))})." if v else '\n\nМера 2 не считалась: стыков с новой командой нет.')


def gates(**k):
    w, q, pay = rules(**k); own = lambda x: 'платить' if x['платить повторы'] else 'не платить'
    return ('- Ворота по телам. ' + '; '.join(f"{g}: целых пар «задание — тело» {x['целых пар']} из {x['из']}, повторы {own(x)}" for g, x in w.items()) + '.\n'
            f"- Остановка после первого повтора. Решено {q['решено']} из {q['прогонов']} прогонов, обе ветви вместе, полных пар {q['полных пар']}; ответ — «{q['ответ']}».\n- Повторы второй и третий: {', '.join(pay) or 'никому'}.")


def after(job='onion01_after'): return json.load(open(os.path.join(G, job, 'after.json')))      # bench/after.py: счёты, придуманные после данных


def causes(a, names=('переходник', 'тело')):
    """Нерешённые стыки по причинам; у прогона их бывает две."""
    w = a['причины нерешённых']; keys = sorted({k for b in names for k in w[b]}, key=lambda k: -sum(w[b].get(k, 0) for b in names))
    return '\n'.join(['| причина | ' + ' | '.join(BRANCH[b] for b in names) + ' |', '|---|' + '---|' * len(names)] + [f'| {k} | ' + ' | '.join(n(w[b].get(k, 0)) for b in names) + ' |' for k in keys] + ['| **нерешённых прогонов** | ' + ' | '.join(n(a['нерешённых'][b]) for b in names) + ' |'])


def place(a):
    """Во сколько раз меняется работа с каждым следующим местом в цепочке."""
    return '\n'.join(['| программы | строк добавлено | из них в общую библиотеку | цена |', '|---|---|---|---|'] + [f'| {g} | ' + ' | '.join(iv(v[k]) for k in ('строк добавлено', 'строк добавлено в common', 'цена')) + ' |' for g, v in a['место в цепочке'].items()])


def env(folder):
    P = json.load(open(os.path.join(folder, 'pilot.json'))); M = P['модели']; h, s = M.get(HAIKU), M.get(SONNET); C = P['целость']
    spent = {os.path.relpath(p, G): json.load(open(p))['потрачено'] for p in sorted(glob.glob(os.path.join(G, 'onion01_*', '**', 'purse.json'), recursive=True)) if not os.path.relpath(p, G).startswith('onion01_dry')}
    lost = os.path.join(H, 'bench', 'lost.json'); lost = sum(json.load(open(lost)).values()) if os.path.exists(lost) else 0.0
    return dict(P=P, M=M, h=h, s=s, C=C, spent=spent, total=sum(spent.values()) + lost, lost=lost, f=f, pc=pc, n=n, iv=iv, usd=usd, branches=branches, tasks=tasks, bodies=bodies, math=math, HAIKU=HAIKU, SONNET=SONNET,
                equal=equal, payback=payback, power=power, places=places, curves=curves, scratch=scratch, per_line=per_line, rows=lambda job: [r for p in sorted(glob.glob(os.path.join(G, job, '**', 'summary.json'), recursive=True)) for r in json.load(open(p))], gap=lambda ph, m=None: ((m or h)['кривые'][ph]), J=(h or s)['стыки'], rules=rules, gates=gates, organs=organs, after=after, causes=causes, place=place, A=after(), G=G)


def render(t, E):
    def one(m):
        v = eval(m[1], dict(E)); assert not isinstance(v, float), f'число без округления: {m[1]}'; return str(v)
    return re.sub(r'\{\{(.+?)\}\}', one, t, flags=re.S)


if __name__ == '__main__':
    s = render(open(os.path.join(H, 'report.tmpl.md'), encoding='utf-8').read(), env(sys.argv[1]))
    if '--check' in sys.argv: same = open(NAME, encoding='utf-8').read() == s; print('отчёт совпал со сборкой' if same else 'ОТЧЁТ РАСХОДИТСЯ СО СБОРКОЙ'); sys.exit(not same)
    open(NAME, 'w', encoding='utf-8').write(s); print('собран', NAME, len(s), 'знаков')
