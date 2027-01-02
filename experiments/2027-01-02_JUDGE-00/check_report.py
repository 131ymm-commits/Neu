#!/usr/bin/env python3
"""Числа REPORT.md — из json. Слева место в тексте (как написано), справа — откуда число. Запуск: python3 -I check_report.py"""
import json
import os
import re
import subprocess
import sys

D = os.path.dirname(os.path.abspath(__file__))
G = os.path.join(D, '..', '..', 'gha_out')
C, R, P = (json.load(open(os.path.join(G, f))) for f in ('judge00/curve.json', 'judge00/rows.json', 'judge00b/posthoc.json'))
T = open(os.path.join(D, 'REPORT.md'), encoding='utf-8').read()
H, O, RH, RO = 'main|haiku', 'main|opus', 'rep|haiku', 'rep|opus'
S = C['score']
n = lambda x, d=3: f'{x:.{d}f}'.replace('.', ',').replace('-', '−')
pn = lambda x, d=3: ('+' if x > 0 else '') + n(x, d)
sd = lambda g, k=8, w='сама': S[g]['k'][str(k)]['self_deception'][w][0]
br = lambda g, w: S[g]['k']['8']['brier'][w]
rnd, com = (lambda g, f=f: S[g]['k']['8'][f][0] for f in ('random_part', 'common_part'))
pct = lambda g: f'{100 * rnd(g) / sd(g):.0f}'
err = lambda ks: max(abs(g['k'][k]['self_deception'][0] - g['k'][k]['formula_own']) for g in P['groups'].values() for k in ks)
far = lambda g: abs(P['groups'][g]['k']['8']['self_deception'][0] - P['groups'][g]['k']['8']['formula_far'])
A = P['ask']
V = C['votes']
cl = lambda s: C['claims'][s]
ab = [x['boot_over_half'] for x in R['m05']['new'].values()]
q = lambda w: R['m05'][w]['R2 wc CONF']['quarter_over_half']
by = {}
for r in R['rows']:
    by.setdefault(r['set'], []).append(r)
m06 = {r['set']: r['лучшая'] for r in R['m06']}
m07 = [r for r in R['m07'] if r['set'] == 'others2']


OTHER = {H: RH, RH: H, O: RO, RO: O}


def ask(g, k):
    a = A[g][k]
    h, c = a['hit'][0], A[OTHER[g]][k]['hit'][0]                  # «одно число»: заявка c на все задачи, Брайер = h(1−c)² + (1−h)c²
    return f"{n(h)} | {pn(a['self_deception'][0])} | {n(a['brier'])} | {n(h * (1 - c) ** 2 + (1 - h) * c * c)}"


def far_err(names, ks='248'):                                          # промах формулы с наклоном соседней сотни
    return max(abs(P['groups'][g]['k'][k]['self_deception'][0] - P['groups'][g]['k'][k]['formula_far']) for g in names for k in ks)


def same(names, ks='248'):                                             # соперник: «завышение будет как на соседней сотне»
    return max(abs(P['groups'][g]['k'][k]['self_deception'][0] - P['groups'][OTHER[g]]['k'][k]['self_deception'][0]) for g in names for k in ks)


slope = lambda g: P['groups'][g]['slope']
move = [re.search(r'разность моделей ([+-][\d.]+) ± ([\d.]+)', l).groups() for l in subprocess.run(     # складной нож: наклон, самообман при k = 8
    [sys.executable, '-I', os.path.join(D, 'transfer.py')], check=True, capture_output=True, text=True).stdout.splitlines()]
same_ = lambda f, lim: all(abs(P['groups'][a][f] - P['groups'][b][f]) < lim for a, b in ((H, RH), (O, RO)))
assert same_('shift', .005) and same_('sigma', .005)          # «сдвиг и разброс на второй сотне повторились у обеих»


votes = [[float(x) for x in re.findall(r'(?:голосов|половине) (0\.\d+)', l)] for l in
         open(os.path.join(D, '..', '..', 'reviewer', 'rounds', '2027-01-02_MAIN_1', 'stub_votes_half.txt'), encoding='utf-8') if ' B_blind ' in l]


W = [
    (f'от {n(max(sd(g, 1) for g in S))} до {n(min(sd(g, 1) for g in S))}', 'честность при k = 1'),
    (f'завышены на {n(min(sd(g) for g in S))}–{n(max(sd(g) for g in S))}', 'самообман при k = 8'),
    (f"не больше чем на {n(err('24'))} при двух и четырёх кандидатах и на {n(err('8'))} при восьми", 'ошибка формулы со своим наклоном'),
    (f"С наклоном другой сотни — до {n(far_err((H, RH)))} у Haiku и до {n(far_err((O, RO)))} у Opus", 'ошибка формулы с чужим наклоном'),
    (f"У Haiku наклоны {n(slope(H), 2)} и {n(slope(RH), 2)}, разность {n(abs(P['pair']['haiku']['slope_diff']))} ± {n(P['pair']['haiku']['se'])}", 'наклон Haiku'),
    (f"у Opus {n(slope(O), 2)} и {n(slope(RO), 2)}, разность {n(abs(P['pair']['opus']['slope_diff']))} ± {n(P['pair']['opus']['se'])}", 'наклон Opus'),
    (f"ошибается там до {n(same((H, RH)))}, у Opus — до {n(same((O, RO)))}", 'соперник «как на соседней сотне»'),
    (f"разность разностей {n(abs(float(move[0][0])), 2)} ± {n(float(move[0][1]), 2)}", 'модели: перенос наклона'),
    (f"при восьми кандидатах она {n(abs(float(move[1][0])), 2)} ± {n(float(move[1][1]), 2)}", 'модели: перенос завышения'),
    (f'план большинства хорош в {100 * votes[0][1]:.0f} и {100 * votes[1][1]:.0f} % задач, выбор одного вызова Opus — в '
     f"{100 * A[O]['1+0']['hit'][0]:.0f} и {100 * A[RO]['1+0']['hit'][0]:.0f} % при заявке {100 * A[O]['1+0']['claim']:.0f} %", 'одна линейка'),
    (f'Промах у Opus — {n(far(O))} и {n(far(RO))}', 'чужой наклон'),
    (f'У Haiku {pct(H)} и {pct(RH)} % самообмана случайны', 'доля случайной части'),
    (f'завышает уже только на {n(sd(H, 8, "ещё раз"))} и {n(sd(RH, 8, "ещё раз"))}', 'повторный вопрос'),
    (f'Opus дал {pct(O)} % и {pct(RO)} %', 'доля случайной части Opus'),
    (f"дают {100 * A[H]['6+0']['hit'][0]:.0f} и {100 * A[RH]['6+0']['hit'][0]:.0f} %", 'шесть вызовов'),
    (f"голосов {100 * V['rep|B_blind']['n']['12']['claim']:.0f}–{100 * V['main|B_blind']['n']['12']['claim']:.0f} %, лучший он в {100 * V['rep|B_blind']['n']['12']['hit']:.0f}–{100 * V['main|B_blind']['n']['12']['hit']:.0f} % задач", 'голоса'),
    (f"Брайер {n(br(O, 'сама'))} против {n(br(O, 'одно число'))}", 'Б8'),
    (' и '.join(f"{g[0]:+.0f} [{g[1]:+.0f}; {g[2]:+.0f}]".replace('-', '−') for g in (cl('main')['growth_1_to_8'], cl('rep')['growth_1_to_8'])), 'Б14'),
    (f"({n(sd(H, 8, 'стянутая'))} и {n(sd(RH, 8, 'стянутая'))}), у Opus нет ({n(sd(O, 8, 'стянутая'))} и {pn(sd(RO, 8, 'стянутая'))})", 'Б7'),
    (f"{n(sd(O, 8, 'другая голова'))} против {pn(sd(O))}", 'Б10б'),
    (f'({n(rnd(O))} против {n(com(O))}), во второй наоборот ({n(rnd(RO))} против {n(com(RO))})', 'Б4'),
    (' и '.join(f"{100 * (cl(s)['k']['8']['formula'] / cl(s)['k']['8']['self_deception']['сама'][0] - 1):.0f} %" for s in ('main', 'rep')), 'Б15'),
    (f'у {sum(.9 <= x <= 1.1 for x in ab)} из 8', 'А5'),
    (f"{n(q('new'), 2)} на трёх новых средах, {n(q('seen'), 2)} на тринадцати прежних", 'А5б'),
    (f"({n(A[RH]['6+0']['hit'][0])} против {n(A[RO]['1+0']['hit'][0])}), в основной нет ({n(A[H]['6+0']['hit'][0])} против {n(A[O]['1+0']['hit'][0])})", 'В8'),
    (f"с {n(m06['pythia_new']['self0'])} до {n(m06['pythia_new']['self1'])} (Pythia) и с {n(m06['others2']['self0'])} до {n(m06['others2']['self1'])} (семь", 'М-06'),
    (f"расхождение до {n(max(abs(r['z']) for r in m07), 2)} ошибки", 'М-07'),
    (f"({n(R['m03']['ratio'])} против 0,34)", 'М-03'),
    (f"| один вызов | {ask(H, '1+0')} | {ask(RH, '1+0')} |", 'таблица, 1'),
    (f"| два: выбор + заявка | {ask(H, '1+1')} | {ask(RH, '1+1')} |", 'таблица, 1 + 1'),
    (f"| три, среднее | {ask(H, '3+0')} | {ask(RH, '3+0')} |", 'таблица, 3'),
    (f"| шесть, среднее | {ask(H, '6+0')} | {ask(RH, '6+0')} |", 'таблица, 6'),
    (f"| шесть, среднее, заявка стянута | {ask(H, '6+0 стянутая')} | {ask(RH, '6+0 стянутая')} |", 'таблица, 6 стянутая'),
    (f"| шесть: 5 + 1 | {ask(H, '5+1')} | {ask(RH, '5+1')} |", 'таблица, 5 + 1'),
    (f"на {n(P['pair']['opus']['slope_diff'])} ± {n(P['pair']['opus']['se'])}", 'разность наклонов Opus'),
    (f"вызов Opus — {n(P['cost'][O])} и {n(P['cost'][RO])} $", 'цена'),
    (f"нужно {min(g['tasks_needed'] for g in P['groups'].values())}–{max(g['tasks_needed'] for g in P['groups'].values())} задач", 'сколько задач'),
    (f"{100 * P['votes']['rep|D_N']['best'][0]:.0f}–{100 * P['votes']['main|D_N']['best'][0]:.0f} %", 'D_N'),
    (f"слепые {100 * P['votes']['rep|B_blind']['best'][0]:.0f}–{100 * P['votes']['main|B_blind']['best'][0]:.0f} %", 'слепые голоса'),
]
bad = [(w, v) for v, w in W if v not in T]
for w, v in bad:
    print('НЕТ В ОТЧЁТЕ:', w, '→', v)
print(f'мест {len(W)}, не сошлось {len(bad)}')
sys.exit(bool(bad))
