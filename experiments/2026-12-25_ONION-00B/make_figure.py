#!/usr/bin/env python3
"""ONION-00B: рисунок к отчёту. Сверху - сколько набрано за три года против порога, снизу - как программы распределены. Числа берутся из summary.json и programs.json.
Вид рисунка выбран на пробе, до чтения чисел замера; после них ось продлена до 4 (иначе обрезался бы один интервал) и добавлена широкая мера общего. Вызов: make_figure.py <папка разбора> <выход.svg>"""
import json, os, sys
D, OUT = sys.argv[1:3]; R = json.load(open(os.path.join(D, 'summary.json'))); T = json.load(open(os.path.join(D, 'programs.json')))
INK, INK2, BLUE, MID, PALE, GRID, MARK = '#191919', '#666666', '#257de0', '#6fa9ea', '#a9cdf6', '#e4e4e4', '#f47230'
SITES, PAPERS = (2.9 - 1) / (1 - 380 / 936), (1.7 - 1) / (1 - 380 / 936); RU = {'android': 'Приложения Android', 'cli': 'Программы командной строки'}
f = lambda x, d=2: f'{x:.{d}f}'.replace('.', ','); o = []; A = o.append; W, H = 1080, 760
def t(x, y, s, size=15, fill=INK, w=400, a='start'): A(f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" font-weight="{w}" text-anchor="{a}">{s}</text>')
def bar(x, y, w, h, c): A(f'<path d="M{x:.1f} {y:.1f}h{max(w - 4, 0):.1f}q4 0 4 4v{h - 8:.1f}q0 4 -4 4h-{max(w - 4, 0):.1f}z" fill="{c}"/>' if w > 5 else f'<rect x="{x:.1f}" y="{y:.1f}" width="{max(w, 1.5):.1f}" height="{h}" fill="{c}"/>')
A(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" font-family="system-ui, -apple-system, Segoe UI, Roboto, Arial, sans-serif" role="img" aria-label="Сколько кода программы дописали за три года в сравнении с порогом окупаемости и как программы распределены"><rect width="{W}" height="{H}" fill="#ffffff"/>')
t(40, 44, 'Сколько перемен программы набрали за три года', 24, w=600); t(40, 68, 'добавленные строки собственного кода, в размерах самой программы; все программы вместе, усы — интервал 95 %', 14, INK2)
x0, px, END = 330, 165, 4; top = 96                             # ось: 0 … 4 размера
for v in range(END + 1): A(f'<line x1="{x0 + v * px}" y1="{top}" x2="{x0 + v * px}" y2="{top + 284}" stroke="{GRID}"/>'); t(x0 + v * px, top + 302, str(v), 13, INK2, a='middle')
y = top + 8
for k in RU:
    t(40, y + 15, RU[k], 15, w=600); a = R[k]['верх']['все']['все_вместе']; b, w = (R[k]['общее'][m]['того же назначения']['размеров_все_вместе'] for m in ('версии', 'широко'))
    for name, v, c in (('все перемены', a, BLUE), ('из них общие, широкая мера', w, MID), ('общие, узкая мера («версии»)', b, PALE)):
        y += 24; t(x0 - 12, y + 15, name, 14, INK2, a='end'); bar(x0, y, v[0] * px, 20, c); hi = v[2]; lo = max(v[1], 0); assert hi < END, 'интервал не помещается на ось'
        A(f'<path d="M{x0 + lo * px:.1f} {y + 10}H{x0 + hi * px:.1f}M{x0 + lo * px:.1f} {y + 5}v10M{x0 + hi * px:.1f} {y + 5}v10" stroke="{INK}" stroke-width="1.5" fill="none"/>'); t(x0 + hi * px + 9, y + 15, f(v[0]), 14, w=600)
    y += 34
t(40, y + 15, 'Сколько общих перемен нужно, чтобы окупилось', 15, w=600)
for name, v in (('постройка за 1,7 обычной цены', PAPERS), ('постройка за 2,9 обычной цены', SITES)): y += 24; t(x0 - 12, y + 15, name, 14, INK2, a='end'); bar(x0, y, v * px, 20, MARK); t(x0 + v * px + 9, y + 15, f(v), 14, w=600)
# распределение: корзины с границей на пороге сайтов
E = [0, .03, .1, .3, 1, SITES, 13, 1e9]; N = ['ни строки', 'до 0,03', '0,03–0,1', '0,1–0,3', '0,3–1', f'1–{f(SITES, 1)}', f'{f(SITES, 1)}–13', 'больше 13']; y0 = 452
t(40, y0, 'Как распределены программы', 20, w=600); t(40, y0 + 22, 'доля программ, живых на начало окна, по объёму всех набранных перемен', 14, INK2)
for j, k in enumerate(RU):
    V = [p['добавлено'] / p['размер'] for p in T[k] if p['живая']]; C = [sum(v == 0 for v in V)] + [sum(a < v <= b for v in V) for a, b in zip(E, E[1:])]; assert sum(C) == len(V); gx = 40 + j * 520; base = y0 + 234; step, wide = 60, 52; scale = 130 / max(.2, max(C) / len(V)); t(gx, y0 + 58, f'{RU[k]}: {len(V)}', 15, w=600)
    for i, c in enumerate(C):
        h = c / len(V) * scale; x = gx + i * step; A(f'<path d="M{x} {base}v-{max(h - 4, 0):.1f}q0 -4 4 -4h{wide - 8}q4 0 4 4v{max(h - 4, 0):.1f}z" fill="{MARK if i >= 6 else BLUE}"/>' if h > 5 else f'<rect x="{x}" y="{base - max(h, 1.5):.1f}" width="{wide}" height="{max(h, 1.5):.1f}" fill="{MARK if i >= 6 else BLUE}"/>')
        t(x + wide / 2, base - h - 7, f'{100 * c / len(V):.0f} %', 13, w=600, a='middle'); t(x + wide / 2, base + 18, N[i], 11, INK2, a='middle')
    A(f'<line x1="{gx}" y1="{base}" x2="{gx + 8 * step - 8}" y2="{base}" stroke="{INK2}"/>')
A(f'<rect x="40" y="{H - 34}" width="14" height="14" rx="3" fill="{MARK}"/>'); t(62, H - 22, f'набрали больше {f(SITES, 1)} размера, считая и необщие перемены; нужно столько общих', 14); t(W - 40, H - 22, 'ONION-00B, счёт по истории правок', 13, INK2, a='end'); A('</svg>'); open(OUT, 'w').write('\n'.join(o) + '\n')
