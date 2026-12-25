#!/usr/bin/env python3
"""ONION-00: рисунок к документу — слои телефона и сколько в коде приложения общего; доли берутся из per_app.json.
Вызов: make_figure.py <папка с per_app.json> <выход.svg>"""
import json, os, sys
P = [x for x in json.load(open(os.path.join(sys.argv[1], 'per_app.json'))) if x['читаемое']]
INK, INK2, BLUE, ORG, SHELL, BASE = '#191919', '#666666', ('#1757ac', '#257de0', '#6aabf1'), '#f47230', '#e9e9e9', '#cfcfcf'
o = []; A = o.append
def t(x, y, s, size=15, fill=INK, w=400, a='start'): A(f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" font-weight="{w}" text-anchor="{a}">{s}</text>')
A('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 860" width="1080" height="860" font-family="system-ui, -apple-system, Segoe UI, Roboto, Arial, sans-serif" role="img" aria-label="Слои телефона по доверию, основание под ними и доля общего кода в приложениях">')
A('<defs><marker id="h" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0L10 5L0 10z" fill="#191919"/></marker></defs><rect width="1080" height="860" fill="#ffffff"/>')
t(40, 46, 'Телефон как лук: чем глубже, тем больше доверия', 24, w=600)
cx, cy = 280, 330
for rad, c in ((230, SHELL), (174, ORG), (118, BLUE[1]), (60, INK)): A(f'<circle cx="{cx}" cy="{cy}" r="{rad}" fill="{c}" stroke="#ffffff" stroke-width="2"/>')
t(cx, cy - 197, 'оболочка: чужое', 16, w=600, a='middle'); t(cx, cy - 141, 'рецепты', 16, w=600, a='middle'); t(cx, cy - 84, 'органы', 16, '#ffffff', 600, 'middle'); t(cx, cy - 8, 'версии,', 14, '#ffffff', 600, 'middle'); t(cx, cy + 10, 'права,', 14, '#ffffff', 600, 'middle'); t(cx, cy + 28, 'приёмка', 14, '#ffffff', 600, 'middle')
t(40, 92, 'новая программа', 14); t(40, 110, 'входит целиком', 14); A(f'<path d="M72 122L118 186" stroke="{INK}" stroke-width="2.5" fill="none" marker-end="url(#h)"/>')
A(f'<rect x="40" y="572" width="480" height="38" rx="4" fill="{BASE}"/>'); t(cx, 596, 'основание: железо, ядро Linux, драйверы, среда исполнения', 14, w=600, a='middle')
L = ((INK, 'Сердцевина', ('память версий с откатом, права владельца,', 'приёмка: без проверки ничего не входит')), (BLUE[1], 'Органы', ('по одному исполнителю на дело:', 'экран, сеть, хранилище, картинки, звук')), (ORG, 'Рецепты', ('переваренные программы: своя логика', 'поверх общих органов, свои данные и права')),
     (SHELL, 'Оболочка', ('непереваренное: движок браузера, кодеки,', 'банк; работает в клетке, внутрь доступа нет')), (BASE, 'Основание', ('чужое, но права у него полные:', 'на нём стоит всё, поэтому верить приходится')))
for i, (c, name, d) in enumerate(L):
    y = 112 + i * 102; A(f'<rect x="570" y="{y - 14}" width="16" height="16" rx="4" fill="{c}"/>'); t(600, y, name, 18, w=600)
    for j, s in enumerate(d): t(600, y + 24 + j * 21, s, 15, INK2)
# сколько общего: код, найденный у других авторов по имени, и что осталось
y0 = 690; t(40, y0 - 28, 'Сколько в приложении общего кода', 20, w=600); t(40, y0 - 6, f'{len(P)} открытых приложения Android, где имена функций читаются; доли по объёму кода, функции узнаются по полному имени', 14, INK2)
names = ((lambda x: x['повтор_M'], 'та же функция есть у других авторов', BLUE[0], '#ffffff'), (lambda x: x['нет_по_имени']['общие_библиотеки'], 'функции общих библиотек, которых больше ни у кого нет', BLUE[2], INK), (lambda x: x['нет_по_имени']['своё'] + x['нет_по_имени']['редкое'], 'собственный код и редкие библиотеки', ORG, INK))
for r, (nm, f) in enumerate((('несжатые сборки', lambda x: not x['r8']), ('сжатые сборки', lambda x: x['r8']))):
    S = [x for x in P if f(x)]; tot = sum(x['единиц'] for x in S); y = y0 + 16 + r * 38; t(40, y + 19, f'{nm}, {len(S)}', 14); x0 = 210.0; width = 830 - 2 * (len(names) - 1)
    for g, _, c, tc in names:
        v = sum(g(x) for x in S) / tot; w = width * v; A(f'<rect x="{x0:.1f}" y="{y}" width="{w:.1f}" height="28" rx="{min(4, w / 2):.1f}" fill="{c}"/>')
        if w >= 34: t(round(x0 + 6, 1), y + 19, f'{100 * v:.0f} %', 13, tc, 600)
        elif w >= 26: t(round(x0 + w / 2, 1), y + 19, f'{100 * v:.0f} %', 13, tc, 600, 'middle')
        x0 += w + 2
lx = 40
for _, nm, c, _ in names: A(f'<rect x="{lx}" y="{y0 + 104}" width="12" height="12" rx="3" fill="{c}"/>'); t(lx + 18, y0 + 115, nm, 13); lx += 18 + int(len(nm) * 7.0) + 22
t(40, y0 + 146, 'Синее — общие библиотеки: их можно держать в одном экземпляре. Оранжевое придётся переваривать: оно становится рецептом.', 14, INK2)
A('</svg>'); open(sys.argv[2], 'w', encoding='utf-8').write('\n'.join(o) + '\n')
