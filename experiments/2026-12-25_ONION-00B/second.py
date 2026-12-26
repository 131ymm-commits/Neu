#!/usr/bin/env python3
"""ONION-00B: второй способ. Главные числа замера заново - по PLAN.md и формату записей, без analyze.py и без numpy.
Написал независимый проверяющий кода (отдельный агент) 25.12.2026, до замера; здесь стоит без правок, кроме этой строки.
Вызов: second.py <summary.json от analyze.py> <programs_*.json.xz ...> [sample.json]. Код выхода 1, если хоть одно число не сошлось.

Считается отдельно для каждого рода и для каждого отбора живых («на начало окна» и «к концу»):
- сколько программ в разборе, живых, наборов; доля сбоев; с sample.json - все ли программы списка имеют запись;
- верхнее число в трёх сводках: точки (допуск 1e-6) и интервалы (свой бутстреп, допуск 15 % полуширины);
- «версии» и «версии по шагам» для спутников того же назначения. Вместо случайных семёрок - точная вероятность: у правки,
  чей переход есть у h спутников из m, P = 1 - C(m-h, 7) / C(m, 7); у правки с несколькими подъёмами h - размер объединения;
- правило чтения - по словам плана.
«Тот же переход» здесь, как и в разборе, = промежутки версий [было, стало) по двум первым цифрам пересекаются; рядом - справка при буквальном чтении (те же две версии).
Для пробы (наборы меньше восьми) - те же переменные среды, что у разбора: O00B_MIN_SET и O00B_MATES."""
import datetime, json, lzma, math, os, random, statistics as st, sys

SMALL, BIG_CLI = 500, 20_000                                    # строк собственного кода в начале окна
SET = int(os.environ.get('O00B_MIN_SET', 8))                    # наименьший набор
SEVEN = int(os.environ.get('O00B_MATES', 7))                    # спутников
DRAWS = 100                                                     # случайных семёрок в разборе: нужно только для погрешности
day = lambda *a: datetime.datetime(*a, tzinfo=datetime.timezone.utc).timestamp()
ALIVE_START, ALIVE_END = day(2022, 1, 1), day(2025, 1, 1)       # последняя правка не старше 23 месяцев на начало (конец) окна
TOL_TOP, TOL_SHARE, REPS, BOOT, TOL_WIDTH = 1e-6, 0.02, 200, 2000, 0.15


# ------------------------------------------------------------------ программы
def why_not(p):
    if p.get('err'): return 'сбой' if p['err'].startswith('сбой') else p['err']
    if p.get('окно_лет', 3) != 3: return 'моложе окна'
    own = p['L0'].get('own', 0)
    if own < SMALL: return 'мала'
    if p['kind'] == 'cli' and own > BIG_CLI: return 'велика'
    return ''

def is_alive(p, end):
    if not end: return p['t_base'] >= ALIVE_START
    return bool(p['живая']) if p['kind'] == 'android' else p['t_head'] >= ALIVE_END

def paint_families(ps):
    """номер семьи каждой программы: обход графа «общий владелец или общий корень истории»"""
    who = {}
    for i, p in enumerate(ps):
        host, owner = p['url'].lower().split('//', 1)[1].split('/')[:2]
        for mark in {('владелец', host, owner)} | {('корень', x) for x in p.get('roots') or ()}: who.setdefault(mark, []).append(i)
    near = [set() for _ in ps]
    for group in who.values():
        for i in group: near[i].update(group)
    color = [None] * len(ps)
    for i in range(len(ps)):
        if color[i] is not None: continue
        stack = [i]
        while stack:
            j = stack.pop()
            if color[j] is None: color[j] = i; stack.extend(near[j])
    return color

def build_sets(ps, fam, end):
    """назначение -> живые программы в порядке выборки, по одной от семьи; маленькие наборы не берутся"""
    sets = {}
    for i, p in enumerate(ps):
        if is_alive(p, end):
            for name in p['наборы']: sets.setdefault(name, {}).setdefault(fam[i], i)
    return {k: list(v.values()) for k, v in sorted(sets.items()) if len(v) >= SET}


# ------------------------------------------------------------------ «версии»
def units(p, by_step):
    """единицы счёта: правка (коммит) или шаг главной ветви. {единица: строк}, [(единица, вещь, было, стало)]"""
    where = [c[7] if by_step else n for n, c in enumerate(p['commits'])]; lines = {}
    for u, c in zip(where, p['commits']): lines[u] = lines.get(u, 0) + c[1]
    jumps = [(where[n], thing, tuple(a[:2]), tuple(b[:2])) for n, thing, a, b in p['bumps']]
    return lines, [j for j in jumps if lines[j[0]] > 0]          # подъём без правки своего кода не в счёт

def meets(a, b, c, d, literal): return (a, b) == (c, d) if literal else max(a, c) < min(b, d)

def shared_lines(ps, group, by_step=False, literal=False):
    """ожидаемое число общих строк каждой программы набора и дисперсия одной случайной семёрки"""
    U = {i: units(ps[i], by_step) for i in group}; m = len(group) - 1; out = {}
    index = {}
    for i in group:
        for u, thing, a, b in U[i][1]: index.setdefault(thing, []).append((i, a, b))
    miss = lambda h: math.comb(m - h, SEVEN) / math.comb(m, SEVEN)                 # ни одного из h спутников в семёрке
    for i in group:
        friends = {}                                            # единица -> спутники с тем же переходом (объединение по подъёмам)
        for u, thing, a, b in U[i][1]: friends.setdefault(u, set()).update(j for j, c, d in index[thing] if j != i and meets(a, b, c, d, literal))
        L = U[i][0]; F = [(L[u], f) for u, f in friends.items() if f]
        mean = math.fsum(w * (1 - miss(len(f))) for w, f in F)
        var = math.fsum(w * v * (miss(len(f | g)) - miss(len(f)) * miss(len(g))) for w, f in F for v, g in F)
        out[i] = (mean, max(0.0, var))
    return out


# ------------------------------------------------------------------ сводки и бутстреп
def three(num, den, sets, who, mult):
    """три сводки при кратностях программ mult: по наборам, по программам из who, все из who вместе. num - {набор: {i: строк}} для сумм по наборам и {None: ...} для остальных"""
    a = []
    for k, g in sets.items():
        d = sum(mult[i] * den[i] for i in g)
        if d: a.append(math.fsum(mult[i] * num[k][i] for i in g) / d)
    every = num[None]; r = sorted((every[i] / den[i], mult[i]) for i in who if mult[i]); N = sum(m for _, m in r); mid = []
    for need in ((N - 1) // 2, N // 2):
        c = 0
        for x, m in r:
            c += m
            if c > need: mid.append(x); break
    return st.median(a) if a else math.nan, sum(mid) / 2 if len(mid) == 2 else math.nan, math.fsum(mult[i] * every[i] for i in who) / max(1, sum(mult[i] * den[i] for i in who))

def bounds(point, reps, log):
    x = [r for r in reps if math.isfinite(r)]
    if not x or not math.isfinite(point): return None, None
    if log and point > 0 and min(x) > 0: d = math.exp(1.96 * st.stdev(map(math.log, x))); return point / d, point * d
    d = 1.96 * st.stdev(x); return point - d, point + d

def boot(tasks, alive, n, g):
    """tasks: [(num, den, sets, who, log)] - одни и те же повторы для всех"""
    got = [[[], [], []] for _ in tasks]
    for _ in range(BOOT):
        mult = [0] * n
        for i in g.choices(alive, k=len(alive)): mult[i] += 1
        for t, (num, den, sets, who, _) in zip(got, tasks):
            for box, x in zip(t, three(num, den, sets, who, mult)): box.append(x)
    one = [1] * n; return [[(p, *bounds(p, r, log)) for p, r in zip(three(num, den, sets, who, one), t)] for t, (num, den, sets, who, log) in zip(got, tasks)]


# ------------------------------------------------------------------ сверка
class Report:
    def __init__(s): s.bad = []
    def row(s, name, a, b, tol, note=''):
        """a - разбор, b - второй способ, tol - допуск"""
        ok = a is not None and b is not None and (a == b if isinstance(a, str) else abs(a - b) <= tol or (math.isnan(a) and math.isnan(b)))
        if not ok: s.bad.append(name)
        f = lambda x: 'нет' if x is None else str(x) if isinstance(x, (int, str)) else f'{x:.6g}'
        print(f"  {name:62s} разбор {f(a):>12s} | второй способ {f(b):>12s} | {'сошлось' if ok else 'НЕ СОШЛОСЬ'}{note}")
    def width(s, name, a, b, log):
        """интервалы [точка, низ, верх]: сверяется полуширина"""
        if a is None or a[2] is None or b[2] is None: s.row(name + ': верхний край', None if a is None else a[2], b[2], 0); return
        w = lambda v: math.log(v[2] / v[0]) if log and v[0] > 0 and v[1] > 0 else v[2] - v[0]
        ok = abs(w(a) - w(b)) <= TOL_WIDTH * max(w(b), 1e-9)
        if not ok: s.bad.append(name)
        print(f"  {name + ': интервал':62s} разбор {a[1]:.4g}-{a[2]:.4g} | второй способ {b[1]:.4g}-{b[2]:.4g} | {'сошлось' if ok else 'НЕ СОШЛОСЬ'}")

def dig(x, *keys):
    for k in keys:
        if not isinstance(x, (dict, list)) or (isinstance(x, dict) and k not in x): return None
        x = x[k]
    return x

NAMES = ('по_наборам', 'по_программам', 'все_вместе')
def check(kind, everyone, S, rep, end, label):
    print(f"===== {label}: записей {len(everyone)}"); out = {}; tag = label
    for p in everyone: out[why_not(p)] = out.get(why_not(p), 0) + 1
    ps = sorted((p for p in everyone if not why_not(p)), key=lambda p: p['n']); size = [p['L0']['own'] for p in ps]; added = [sum(c[1] for c in p['commits']) for p in ps]; fails = out.get('сбой', 0); tried = len(everyone) - sum(v for k, v in out.items() if 'нет истории' in k or k == 'моложе окна'); strange = {k: v for k, v in out.items() if k not in ('', 'сбой', 'мала', 'велика', 'моложе окна') and 'нет истории' not in k}
    print('  отсев:', {k or 'в разборе': v for k, v in sorted(out.items())}, f"| сбоев среди программ с историей за три года: {fails} из {tried}" + (f" = {fails / tried:.1%}" if tried else ''))
    if strange: print('  ВНИМАНИЕ: непонятные причины отсева (в сбои не попали):', strange); rep.bad.append(f'{tag}: непонятные причины отсева')
    fam = paint_families(ps); alive = [i for i, p in enumerate(ps) if is_alive(p, end)]; sets = build_sets(ps, fam, end)
    rep.row(f'{tag}: программ в разборе', dig(S, 'в_разборе'), len(ps), 0); rep.row(f'{tag}: живых', dig(S, 'живых'), len(alive), 0); lost = fails / max(1, fails + len(ps))
    if 'доля_сбоев' in S: rep.row(f'{tag}: доля сбоев', S['доля_сбоев'], lost, 1e-9)
    if not alive: return
    rep.row(f'{tag}: наборов', dig(S, 'наборов'), len(sets), 0)
    Top = {k: {i: added[i] for i in g} for k, g in sets.items()} | {None: added}; used = sorted({i for g in sets.values() for i in g}); tasks = [(Top, size, sets, alive, True)]; exact, noise, F = {}, {}, {}
    for measure, by_step in (('версии', False), ('версии по шагам', True)):
        if not sets: break
        if by_step and (any(len(c) < 8 for p in ps for c in p['commits']) or dig(S, 'общее', measure) is None): print(f'  {measure}: в этих записях или в этом разборе меры нет'); continue
        E = F[measure] = {k: shared_lines(ps, g, by_step) for k, g in sets.items()}
        def full(E):
            """ожидаемые строки по наборам; у программы из нескольких наборов вне наборов - среднее"""
            own = [0.0] * len(ps)
            for i in used: own[i] = st.fmean([E[k][i] for k in sets if i in E[k]])
            return dict(E) | {None: own}
        g = random.Random(1); exact[measure] = full({k: {i: e for i, (e, _) in E[k].items()} for k in sets}); one = [1] * len(ps); A = {k: sum(added[i] for i in t) for k, t in sets.items()}
        share = lambda X: st.median([math.fsum(X[k].values()) / A[k] for k in sets if A[k]] or [math.nan]); sums = lambda X: (share(X), *three(X, size, sets, used, one))
        many = [sums(full({k: {i: g.gauss(e, math.sqrt(v / DRAWS)) for i, (e, v) in E[k].items()} for k in sets})) for _ in range(REPS)]; noise[measure] = (sums(exact[measure]), [st.pstdev([x[q] for x in many]) for q in range(4)]); tasks.append((exact[measure], size, sets, used, False))
    B = boot(tasks, alive, len(ps), random.Random(2)); top = B[0]
    for q, v in zip(NAMES, top): a = dig(S, 'верх', 'все', q); rep.row(f'{tag}: верхнее число, {q}', dig(a or [], 0) if a else None, v[0], TOL_TOP * abs(v[0])); rep.width(f'{tag}: верхнее число, {q}', a, v, True)
    if not sets: return
    ratio = lambda g: math.fsum(added[i] for i in g) / math.fsum(size[i] for i in g)
    for name in sorted(set(sets) | set(S.get('наборы') or {})):
        a = dig(S, 'наборы', name)
        if name not in sets or a is None or a['программ'] != len(sets[name]) or abs(a['верх'] - ratio(sets[name])) > TOL_TOP * abs(ratio(sets[name])): rep.row(f'{tag}: набор «{name}», верхнее число', dig(a or {}, 'верх'), ratio(sets[name]) if name in sets else None, 0)
    for (measure, (pts, ses)), mine in zip(noise.items(), B[1:]):
        for q, v, se in zip(('доля', 'размеров', 'размеров_по_программам', 'размеров_все_вместе'), pts, ses): rep.row(f'{tag}: {measure}, {q}', dig(S, 'общее', measure, 'того же назначения', q, 0), v, max(TOL_SHARE if q == 'доля' else 0, 5 * se, 1e-9 * max(1, abs(v))), f' (погрешность семёрок {se:.2g})')
        z = []; E = F[measure]
        for k, g in sets.items():
            t = math.fsum(e for e, _ in E[k].values()); se = math.sqrt(math.fsum(v for _, v in E[k].values()) / DRAWS); a = dig(S, 'наборы', k, measure, 'размеров')
            if a is not None: d = abs(a * sum(size[i] for i in g) - t); z.append((0.0 if d <= 1e-6 * max(1, t) else d / se if se else math.inf, k))
        if z: rep.row(f'{tag}: {measure}, худший набор «{max(z)[1]}», ст. ошибок', max(z)[0], 0.0, 6, ' (допуск 6)')
        lit = {k: {i: e for i, (e, _) in shared_lines(ps, g, measure != 'версии', True).items()} for k, g in sets.items()}; A = {k: sum(added[i] for i in g) for k, g in sets.items()}
        print(f"  справка: при буквальном чтении «тот же переход» (те же две версии) доля {st.median([math.fsum(lit[k].values()) / A[k] for k in sets if A[k]] or [math.nan]):.4f} вместо {pts[0]:.4f}")
        if measure == 'версии': low = mine; print('  ' + f'{tag}: версии в размерах, свои интервалы:', '; '.join(f'{q} {v[0]:.3f} ({v[1]:.3f}-{v[2]:.3f})' for q, v in zip(NAMES, mine)))
    say = lambda pt, hi, lo: 'замер неполный' if lost > .25 else 'закрыт' if all(h is not None and h < 3 for h in hi) else 'правдоподобен' if all(l is not None and l > 13 for l in lo) else 'не хватило точности' if all(x is not None and x < 3 for x in pt) else 'решают цена и доля общего'
    pts3, his = [dig(S, 'верх', 'все', q, 0) for q in NAMES], [dig(S, 'верх', 'все', q, 2) for q in NAMES]; los = [dig(S, 'общее', 'версии', 'того же назначения', q, 1) for q in ('размеров', 'размеров_по_программам', 'размеров_все_вместе')]; got = S.get('правило', '')
    rep.row(f'{tag}: правило по интервалам разбора', got, say(pts3, his, los), 0); mine = say([v[0] for v in top], [v[2] for v in top], [v[1] for v in low]); print(f"  {tag}: правило по своим интервалам - {mine}" + ('' if mine == got else ' (РАЗНОЕ: край у самого порога, смотреть глазами)'))

if __name__ == '__main__':
    lists = [f for f in sys.argv[2:] if f.endswith('.json')]; summary = json.load(open(sys.argv[1])); everyone = [p for f in sys.argv[2:] if f not in lists for p in json.loads(lzma.open(f).read())]; rep = Report()
    for f in lists:                                             # запись должна быть у каждой программы списка: потерянная часть иначе не видна
        want = {(x['род'], x['id']) for x in json.load(open(f))}; have = {(p['kind'], p['id']) for p in everyone}; rep.row('программ списка без записи', len(want - have), 0, 0); rep.row('записей не из списка', len(have - want), 0, 0)
    twice = len(everyone) - len({(p['kind'], p['url'].lower()) for p in everyone}); rep.row('программ, записанных дважды', twice, 0, 0); new = any('t_base' in p for p in everyone)
    for kind in ('android', 'cli'):
        mine = [p for p in everyone if p['kind'] == kind]
        for label, end in (((kind, False), (kind + ' живые к концу', True)) if new else ((kind, True),)):
            if mine or label in summary: check(kind, mine, summary.get(label) or {}, rep, end, label)
    print('ИТОГ:', 'всё сошлось' if not rep.bad else 'НЕ СОШЛОСЬ: ' + '; '.join(rep.bad)); sys.exit(bool(rep.bad))
