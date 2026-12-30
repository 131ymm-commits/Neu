"""УИА-01: рисунок отчёта — сколько места занимает вид и насколько дольше диска он открывает программу. python3 -B chart.py ОТВЕТ.json КУДА.svg
Числа — из ответа analyse.py и те же, что в правиле: место готового вида наименьшее, среды — наибольшее; задержка — худший из трёх раннеров, у готового вида — в лучшей из двух рук."""
import json, sys
from html import escape
from pathlib import Path
import verdict as V
W, H, LEFT, RIGHT, TOP, BOTTOM = 860, 556, 64, 24, 116, 56
INK, SOFT, GRID, AXIS, PAPER, BLUE, ORANGE = "#191919", "#666666", "#e7e7e7", "#c2c2c2", "#ffffff", "#257de0", "#f47230"          # палитра проверена на различимость при нарушениях цветового зрения
FONT = "system-ui, -apple-system, 'Segoe UI', 'DejaVu Sans', sans-serif"

def points(out):
    """(имя, место в МБ, задержка в мс, своё ли)."""
    go, at = out["запуск"], out["место, байт"]; late = lambda key: None if go.get(key) is None or go[key]["дольше диска, первый, с"] is None or None in go[key]["дольше диска, первый, с"] else 1000 * max(go[key]["дольше диска, первый, с"]); found = []
    for k in V.READY:
        ways = [x for x in (late(f"знакомая, {k}"), late(f"знакомая, {k}{V.RECORD}")) if x is not None]
        if ways: found.append((k, min(at[k]) / 1e6, min(ways), False))
    for s in ("новая", "знакомая", "остывшая"):
        x = late(f"{s}, {V.UIA}")
        if x is not None: found.append((f"среда, {s}", max(at[f"УИА, {s}"]) / 1e6, x, True))
    return found
def steps(lo, hi, by):
    a, b = int(lo // by) * by, -int(-hi // by) * by; return list(range(a, b + 1, by))
def svg(dots):
    xs, ys = steps(min(d[1] for d in dots) - 10, max(d[1] for d in dots) + 10, 50), steps(min(0, min(d[2] for d in dots)), max(110, max(d[2] for d in dots)), 50 if max(d[2] for d in dots) <= 400 else 100)
    X = lambda v: LEFT + (v - xs[0]) / (xs[-1] - xs[0]) * (W - LEFT - RIGHT); Y = lambda v: H - BOTTOM - (v - ys[0]) / (ys[-1] - ys[0]) * (H - TOP - BOTTOM); out = []
    text = lambda x, y, s, size=13, ink=SOFT, anchor="start", weight=400, halo="": out.append(f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{ink}" text-anchor="{anchor}" font-weight="{weight}"{halo}>{escape(s)}</text>')
    line = lambda x1, y1, x2, y2, ink, wide=1, dash="": out.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{ink}" stroke-width="{wide}"{dash}/>')
    text(LEFT, 26, "Место и задержка запуска: восемнадцать программ", 17, INK, weight=600); text(LEFT, 48, "Чем левее и ниже, тем лучше. Задержка — на худшем из трёх раннеров.", 13)
    for x, ink, name in ((LEFT + 5, BLUE, "готовый вид"), (LEFT + 125, ORANGE, "среда")): out.append(f'<circle cx="{x}" cy="70" r="5" fill="{ink}"/>'); text(x + 11, 74.5, name)
    for y in ys: line(LEFT, Y(y), W - RIGHT, Y(y), AXIS if y in (0, ys[0]) else GRID); text(LEFT - 8, Y(y) + 4.5, str(y).replace("-", "−"), anchor="end")
    for x in xs: text(X(x), H - BOTTOM + 20, str(x), anchor="middle")
    text(W - RIGHT, H - 12, "место, МБ", anchor="end"); text(LEFT - 40, TOP - 14, "дольше диска, мс")
    line(LEFT, Y(100), W - RIGHT, Y(100), SOFT, 1.5, ' stroke-dasharray="6 4"')
    taken = [(X(d[1]) - 7, Y(d[2]) - 7, X(d[1]) + 7, Y(d[2]) + 7) for d in dots]; wide = lambda s: 7.3 * len(s)
    edge = "граница: 100 мс"; free = max((W - RIGHT - wide(edge), LEFT + 8), key=lambda x: min(abs(X(d[1]) - x - wide(edge) / 2) + 3 * abs(Y(d[2]) - Y(100)) for d in dots)); text(free, Y(100) - 6, edge); taken.append((free, Y(100) - 18, free + wide(edge), Y(100) + 2))
    for name, mb, ms, own in sorted(dots, key=lambda d: (-d[3], d[1])):          # подпись — в первое свободное место рядом с точкой
        x, y, w = X(mb), Y(ms), wide(name); spots = [(x + 10, y + 4.5), (x - 10 - w, y + 4.5), (x - w / 2, y - 11), (x - w / 2, y + 21), (x + 8, y - 9), (x + 8, y + 18), (x - 8 - w, y - 9), (x - 8 - w, y + 18), *((x + 8, y + 4.5 + s * k) for k in range(30, 120, 15) for s in (-1, 1)), *((x - 8 - w, y + 4.5 + s * k) for k in range(30, 120, 15) for s in (-1, 1))]
        fits = lambda p: LEFT <= p[0] and p[0] + w <= W - RIGHT + 6 and TOP + 8 <= p[1] <= H - BOTTOM - 4 and not p[1] - 12 < Y(100) < p[1] + 5 and not any(p[0] < c and p[0] + w > a and p[1] - 11 < d and p[1] + 4 > b for a, b, c, d in taken)
        at = next(filter(fits, spots), None)
        if at is None: raise SystemExit("подписи не помещаются: " + name)
        if abs(at[1] - 4.5 - y) > 22: line(x, y, at[0] + (0 if at[0] > x else w), at[1] - 4, AXIS)
        taken.append((at[0], at[1] - 11, at[0] + w, at[1] + 4)); text(*at, name, 13, INK, weight=600 if own else 400, halo=f' paint-order="stroke" stroke="{PAPER}" stroke-width="4" stroke-linejoin="round"')
    for name, mb, ms, own in sorted(dots, key=lambda d: d[3]): out.append(f'<circle cx="{X(mb):.1f}" cy="{Y(ms):.1f}" r="6" fill="{ORANGE if own else BLUE}" stroke="{PAPER}" stroke-width="2"><title>{escape(name)}: {mb:.0f} МБ, {ms:+.0f} мс</title></circle>')
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" font-family="{FONT}" role="img" aria-label="Место и задержка запуска по видам">\n<rect width="{W}" height="{H}" fill="{PAPER}"/>\n' + "\n".join(out) + "\n</svg>\n"
if __name__ == "__main__": Path(sys.argv[2]).write_text(svg(points(json.loads(Path(sys.argv[1]).read_text()))))
