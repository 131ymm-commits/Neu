#!/usr/bin/env python3
"""ONION-00: рисунок к документу — слои телефона и состав кода приложения; доли берутся из result.json.
Вызов: make_figure.py <папка с result.json> <выход.svg>"""
import json, os, sys
r = json.load(open(os.path.join(sys.argv[1], 'result.json'))); W = r['ступени']['ступени_в_читаемых']; N = r['B']['читаемых_приложений']
INK, INK2, BLUE, ORG, SHELL = '#191919', '#666666', ('#1757ac', '#257de0', '#6aabf1'), '#f47230', '#e9e9e9'
o = []; A = o.append
def t(x, y, s, size=15, fill=INK, w=400, a='start'): A(f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" font-weight="{w}" text-anchor="{a}">{s}</text>')
A('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 800" width="1080" height="800" font-family="system-ui, -apple-system, Segoe UI, Roboto, Arial, sans-serif" role="img" aria-label="Слои телефона по доверию и состав кода приложения">')
A('<defs><marker id="h" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0L10 5L0 10z" fill="#191919"/></marker></defs><rect width="1080" height="800" fill="#ffffff"/>')
t(40, 46, 'Телефон как лук: чем глубже, тем больше доверия', 24, w=600)
cx, cy = 270, 322
for rad, c in ((238, SHELL), (180, ORG), (122, BLUE[1]), (62, INK)): A(f'<circle cx="{cx}" cy="{cy}" r="{rad}" fill="{c}" stroke="#ffffff" stroke-width="2"/>')
t(cx, cy - 204, 'оболочка: чужое', 16, w=600, a='middle'); t(cx, cy - 146, 'рецепты', 16, w=600, a='middle'); t(cx, cy - 87, 'органы', 16, '#ffffff', 600, 'middle'); t(cx, cy - 4, 'судья,', 15, '#ffffff', 600, 'middle'); t(cx, cy + 16, 'версии, права', 13, '#ffffff', 600, 'middle')
A(f'<path d="M{cx} {cy + 262}L{cx} {cy + 158}" stroke="{INK}" stroke-width="2.5" fill="none" marker-end="url(#h)"/>'); t(cx, cy + 282, 'новая программа входит целиком и переваривается по частям', 14, a='middle')
L = ((INK, 'Сердцевина', ('судья сверяет с исходной программой,', 'память версий умеет откатить, права у владельца')), (BLUE[1], 'Органы', ('по одному исполнителю на дело:', 'экран, сеть, хранилище, картинки, текст, звук')), (ORG, 'Рецепты', ('переваренные программы: своя логика', 'поверх общих органов')), (SHELL, 'Оболочка', ('непереваренные программы, браузер, кодеки,', 'закрытые драйверы; внутрь доступа нет')))
for i, (c, name, d) in enumerate(L):
    y = 134 + i * 104; A(f'<rect x="560" y="{y - 14}" width="16" height="16" rx="4" fill="{c}"/>'); t(590, y, name, 18, w=600)
    for j, s in enumerate(d): t(590, y + 24 + j * 21, s, 15, INK2)
# состав кода
y0 = 700; t(40, y0 - 38, f'Из чего состоит код приложения', 20, w=600); t(40, y0 - 14, f'{N} открытых приложения Android, где имена функций читаются; доли по объёму байт-кода', 14, INK2)
names = (('точная копия есть у других', 'точная копия есть в чужих программах', BLUE[0], '#ffffff'), ('та же функция у других, тело другое', 'та же функция, тело другое', BLUE[1], '#ffffff'), ('общая библиотека, повтора нет', 'библиотека без повтора', BLUE[2], INK), ('своё, повтора нет', 'своё', ORG, INK), ('прочее', 'прочее', '#b9b9b9', INK))
tot = sum(W[k]['всего'] for k, *_ in names); x = 40.0; width = 1000 - 2 * (len(names) - 1); lx = 40
for k, nm, c, tc in names:
    v = W[k]['всего']; w = width * v / tot; p = f'{100 * v:.0f} %'; A(f'<rect x="{x:.1f}" y="{y0}" width="{w:.1f}" height="28" rx="{min(4, w / 2):.1f}" fill="{c}"/>'); inside = w >= 36
    if inside: t(round(x + 6, 1), y0 + 19, p, 13, tc, 600)
    x += w + 2
    A(f'<rect x="{lx}" y="{y0 + 44}" width="12" height="12" rx="3" fill="{c}"/>'); s = nm if inside else f'{nm}, {p}'; t(lx + 18, y0 + 55, s, 13); lx += 18 + int(len(s) * 7.3) + 22
t(40, y0 + 84, 'Синее заменяют общие органы. Оранжевое становится рецептом: это то, что написал сам автор программы.', 14, INK2)
A('</svg>'); open(sys.argv[2], 'w', encoding='utf-8').write('\n'.join(o) + '\n')
