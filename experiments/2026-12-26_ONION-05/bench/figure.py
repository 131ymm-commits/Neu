"""ONION-05: рисунок «из чего состоит клон». figure.py ANALYSIS.json ИЗ_ЧЕГО.svg   Числа - из analysis.json, раздел «состав», счёт «своей системы»."""
import json, sys
TITLE = dict(photocraft='Photoshop', vectorcraft='Illustrator', filmcraft='Premiere', lightcraft='Lightroom', pdfcraft='Acrobat', effectcraft='After Effects', designcraft='InDesign')
PARTS = (('своё', 'свой код', '#257de0', '#ffffff'), ('библиотека', 'общая библиотека издателя', '#f47230', '#191919'), ('другие программы издателя', 'куски других его программ', '#00b894', '#191919'), ('пакеты', 'пакеты других авторов', '#f2a600', '#191919'))
INK, SOFT, GRID = '#191919', '#666666', '#e4e4e4'
ru = lambda x, d=1: f'{x:.{d}f}'.replace('.', ',')


def svg(rows, title, sub, step=1.0):
    """rows: [(имя, {часть: строк})]; ось - миллионы строк"""
    W, left, right, top, h, pitch = 1080, 210, 150, 132, 18, 26; most = max(sum(v.values()) for _, v in rows) / 1e6; n = int(most / step) + 1; k = (W - left - right) / (n * step); H = top + pitch * len(rows) + 46
    t = lambda x, y, s, size=13, fill=INK, w=400, a='start': f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" font-weight="{w}" text-anchor="{a}">{s}</text>'
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" font-family="system-ui, -apple-system, Segoe UI, Roboto, Arial, sans-serif" role="img" aria-label="{title}"><rect width="{W}" height="{H}" fill="#ffffff"/>', t(24, 36, title, 21, w=600), t(24, 60, sub, 14, SOFT)]
    x = 24
    for key, name, c, _ in PARTS: o += [f'<rect x="{x}" y="80" width="12" height="12" rx="3" fill="{c}"/>', t(x + 18, 91, name, 13)]; x += 34 + 7.6 * len(name)
    for i in range(n + 1): X = left + i * step * k; o += [f'<line x1="{X:.1f}" x2="{X:.1f}" y1="{top - 8}" y2="{top + pitch * len(rows)}" stroke="{GRID}" stroke-width="1"/>', t(X, top + pitch * len(rows) + 18, ru(i * step, 0), 12, SOFT, a='middle')]
    o.append(t(W - right, top + pitch * len(rows) + 38, 'миллионы строк кода', 12, SOFT, a='end'))
    for r, (name, v) in enumerate(rows):
        y = top + r * pitch; X = left; all_ = sum(v.values()); o.append(t(left - 10, y + 14, f'{name} · {TITLE[name]}' if name in TITLE else name, 13, w=600 if name in TITLE else 400, a='end'))
        for key, _, c, ink in PARTS:
            w = v[key] / 1e6 * k
            if w >= 1.5:
                o.append(f'<rect x="{X + 1:.1f}" y="{y}" width="{max(.5, w - 2):.1f}" height="{h}" rx="3" fill="{c}"><title>{name}: {ru(v[key] / 1e6, 2)} млн строк, {ru(100 * v[key] / all_)} %</title></rect>')
                if w >= 40: o.append(t(X + w / 2, y + 13.5, f'{ru(100 * v[key] / all_, 0)} %', 11.5, ink, a='middle'))
            X += w
        o.append(t(X + 8, y + 14, f'{ru(all_ / 1e6)} млн', 12, SOFT))
    return '\n'.join(o + ['</svg>'])


def main(src, out):
    R = json.load(open(src)); rows = [(n, v['своей системы']) for n, v in R['состав'].items() if n in R['клоны']]; rows.sort(key=lambda r: -r[1]['своё']); open(out, 'w').write(svg(rows, 'Своего кода в клоне меньше шестой части, остальное — общие куски', 'строки кода по источникам; пакеты — по списку Cargo.lock, в нём есть и нужные только для сборки', step=1.0) + '\n'); print('строк на рисунке', len(rows))


if __name__ == '__main__': main(*sys.argv[1:3])
