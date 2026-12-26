"""ONION-01B, шаг 1: счёт по меткам функций (план, §2, §4 и §5). Меток не меняет, модель не вызывается. Написан до того, как метки открыты.
Кусок - функция, в которой строка стоит непосредственно, как в мере 1 пилота; дело куска - дело внешней функции, которую и видел читатель.
Запуск: python3 count.py ВЫХОД.json ПАПКА_МЕТОК trace.json.xz"""
import ast, collections, json, lzma, os, sys

import texts as T
from check_labels import code

PILOT = os.path.join(os.path.dirname(T.HOME), '2026-12-25_ONION-01'); sys.path.insert(0, os.path.join(PILOT, 'bench'))
import organs as O                                             # noqa: E402

BODY, SITE = '/work/body/', '/usr/local/lib/python3.13/site-packages/'; mean = lambda v: sum(v) / len(v); NEED = 8      # пунктов: второй шаг замечает прибавку примерно от стольких


def pieces(files):
    """[{файл, строка, имя, строк, внешняя}]: строка файла принадлежит самой внутренней функции, метка - самой внешней."""
    out = []
    for path in sorted(files):
        if not path.endswith('.py'): continue
        span = lambda n: (min([n.lineno, *[d.lineno for d in n.decorator_list]]), n.end_lineno)
        defs = sorted((span(n) + (n.name,) for n in ast.walk(ast.parse(files[path])) if isinstance(n, T.FUNC)), key=lambda s: (s[0], -s[1])); rows = {s[:1]: {'файл': path, 'строка': s[0], 'имя': s[2], 'строк': 0} for s in defs}
        for i, x in enumerate(files[path].split('\n'), 1):
            at = [s for s in defs if s[0] <= i <= s[1]]
            if x.strip() and at: rows[at[-1][:1]]['строк'] += 1
        for s in defs: rows[s[:1]]['внешняя'] = next(d[0] for d in defs if d[0] <= s[0] and s[1] <= d[1])
        out += rows.values()
    return out


def shared(group, kind):
    v = T.JOBS['кому нужно'][group]; return {j for j, p in {**v['строго'], **(v['щедро'] if kind == 'щедро' else {})}.items() if len(p) >= 2}


def named(fs, labels): return {(x['файл'], x['строка']): code(labels[x['id']]) for x in fs}


size = lambda v: sum(x['строк'] for x in v)
def share(v, jobs): return size([x for x in v if x['дело'] in jobs]) / size(v)


def vanish(v, jobs, who):
    """Сколько строк уйдёт, если каждое дело из jobs сделать один раз: остаётся самая длинная из нынешних реализаций. who(кусок) - кому он служит."""
    gone = {}
    for j in jobs:
        mine = [x for x in v if x['дело'] == j]; each = collections.Counter()
        for x in mine:
            for p in who(x): each[p] += x['строк']
        gone[j] = size(mine) - max(each.values(), default=0)
    return gone


def kappa(rows):
    """[(метка А, метка Б, строк)] -> доля согласия и каппа, взвешенные строками."""
    n = sum(w for *_, w in rows); a, b = collections.Counter(), collections.Counter()
    for x, y, w in rows: a[x] += w; b[y] += w
    po = sum(w for x, y, w in rows if x == y) / n; pe = sum(a[j] * b[j] for j in a) / n ** 2; return {'согласие': po, 'каппа': (po - pe) / (1 - pe), 'строк': n}


def truth(fs, lab):
    """Доля верных строк в файлах, у которых дело одно (список записан до разметки)."""
    rows = [(x['строк'], T.JOBS['правда по файлу'].get(f'{x["файл"]}:{x["имя"]}') or T.JOBS['правда по файлу'].get(x['файл']), lab[x['файл'], x['строка']]) for x in fs]; rows = [r for r in rows if r[1]]
    return {'строк': sum(r[0] for r in rows), 'верно': sum(n for n, t, g in rows if t == g) / sum(r[0] for r in rows), 'мимо': collections.Counter(f'{t} -> {g}' for n, t, g in rows for _ in range(n) if t != g).most_common()}


def by_lines(j, v):
    """Второй счёт того же: исполнимые строки, а не функции. j - запись наблюдения за телом, v - куски, которые считаем."""
    cut = lambda f: f[len(BODY):] if f.startswith(BODY) else f; keep = {(x['файл'], x['строка']) for x in v}; files = {x['файл'] for x in v}; own = {}
    for f, rows in j['функции'].items():
        f = cut(f)
        if f not in files: continue
        for a, q, lines in sorted(rows, key=lambda r: r[0]):
            for n in lines: own[f, n] = max([s for g, s in j['куски'] if g == f and s <= n <= j['куски'][g, s]], default=None)
    lines = {k for k, a in own.items() if (k[0], a) in keep}; seen = {p: {(cut(f), n) for f, n in c['строки']} for p, c in j['команды'].items()}; many = {k for k in lines if sum(k in s for s in seen.values()) >= 2}
    return {'исполнимых': len(lines), 'исполняют две и больше': len(many), 'доля': len(many) / len(lines), 'не исполнил никто': sum(not any(k in s for s in seen.values()) for k in lines)}


def spans(files):
    out = {}
    for path, text in files.items():
        for n in ast.walk(ast.parse(text)) if path.endswith('.py') else []:
            if isinstance(n, T.FUNC): out[path, min([n.lineno, *[d.lineno for d in n.decorator_list]])] = n.end_lineno
    return out


def library(j, four):
    """Строки функций чужих библиотек, в которые входят исходные программы; runpy - это наш способ запуска."""
    who = collections.defaultdict(set); lines = {}
    for p in four:
        for f, a, q, n in j[p]['команды'][p]['библиотеки']:
            if not f.endswith('/runpy.py'): who[f, a, q].add(p); lines[f, a, q] = n
    out = {}
    for name, ok in (('стандартная', lambda f: '/site-packages/' not in f), ('сторонние', lambda f: '/site-packages/' in f)): k = [x for x in who if ok(x[0])]; out[name] = {'строк': sum(lines[x] for x in k), 'работают на две и больше': sum(lines[x] for x in k if len(who[x]) >= 2)}
    return out


def body(name, group, order, files, labels, tr, keys):
    """Числа одного тела. labels: читатель -> метки, keys - функции разбора ключей из пилота (файл common или файл:функция)."""
    fs = T.functions(files); v = pieces(files); parse = {('common/' + k[0], k[1]) for k, x in O.functions(files)[0].items() if x['разбор'] or k[0] in keys or f'{k[0]}:{x["имя"]}' in keys}
    goes = collections.defaultdict(set)
    for p, c in tr['команды'].items():
        for f, a, _ in c['вошла']: goes[f[len(BODY):], a].add(p)
    lib = [x for x in v if x['файл'].startswith('common/') and (x['файл'], x['строка']) not in parse]; tr = {**tr, 'куски': spans(files)}
    r = {'строк в функциях': size(v), 'строк общей библиотеки без разбора ключей': size(lib), 'есть сейчас, мера 1': size([x for x in lib if len(goes[x['файл'], x['строка']]) >= 2]) / size(lib), 'есть сейчас, по строкам': by_lines(tr, lib), 'по строкам, всё тело': by_lines(tr, v), 'верно': {p: c['верно'] for p, c in tr['команды'].items()}, 'читатели': {}}
    for who, lab in labels.items():
        d = named(fs, lab)
        for x in v: x['дело'] = d[x['файл'], x['внешняя']]
        q = r['читатели'][who] = {'дела': dict(collections.Counter({j: size([x for x in v if x['дело'] == j]) for j in {x['дело'] for x in v}}).most_common()), 'дела общей библиотеки': dict(collections.Counter({j: size([x for x in lib if x['дело'] == j]) for j in {x['дело'] for x in lib}}).most_common())}
        for kind in ('строго', 'щедро'):
            s = shared(group, kind); gone = vanish(v, s, lambda x: goes[x['файл'], x['строка']]); less = vanish(lib, s, lambda x: goes[x['файл'], x['строка']])
            q[kind] = {'потолок библиотеки': share(lib, s), 'потолок без args': share([x for x in lib if x['дело'] != 'args'], s), 'потолок тела': share(v, s), 'исчезнет, строк': sum(gone.values()), 'исчезнет, доля тела': sum(gone.values()) / size(v), 'исчезнет, доля библиотеки': sum(less.values()) / size(lib), 'исчезнет по делам': gone}
    r['читатели между собой'] = kappa([(named(fs, labels['A'])[x['файл'], x['строка']], named(fs, labels['B'])[x['файл'], x['строка']], x['строк']) for x in fs]); return r


def origins(group, files, labels, tr):
    """Исходные программы набора: files - все их файлы вместе, владелец куска - программа."""
    fs = T.functions(files); v = pieces(files); four = T.JOBS['кому нужно'][group]['программы']; r = {'строк в функциях': size(v), 'по программам': {p: size([x for x in v if T.owner(x['файл']) == p]) for p in four}, 'библиотеки': library(tr, four), 'читатели': {}}
    for who, lab in labels.items():
        d = named(fs, lab)
        for x in v: x['дело'] = d[x['файл'], x['внешняя']]
        q = r['читатели'][who] = {'правда по файлу': truth(fs, d) if group == 'yaml' else None, 'дела': {j: {p: size([x for x in v if x['дело'] == j and T.owner(x['файл']) == p]) for p in four} for j in sorted({x['дело'] for x in v}, key=lambda j: -size([x for x in v if x['дело'] == j]))}}
        for kind in ('строго', 'щедро'):
            s = shared(group, kind); gone = vanish(v, s, lambda x: [T.owner(x['файл'])]); q[kind] = {'строк с общим делом': share(v, s), 'по программам': {p: share([x for x in v if T.owner(x['файл']) == p], s) for p in four}, 'исчезнет, строк': sum(gone.values()), 'исчезнет, доля': sum(gone.values()) / size(v), 'исчезнет по делам': gone}
    r['читатели между собой'] = kappa([(named(fs, labels['A'])[x['файл'], x['строка']], named(fs, labels['B'])[x['файл'], x['строка']], x['строк']) for x in fs]); return r


def rule(bodies):
    """План, §5: самый низкий потолок общей библиотеки (два читателя, строгая таблица), среднее по трём телам Haiku YAML, минус нынешнее."""
    three = [b for n, b in bodies.items() if n.startswith('haiku-yaml')]; low = min(mean([b['читатели'][r]['строго']['потолок библиотеки'] for b in three]) for r in 'AB'); now = mean([b['есть сейчас, мера 1'] for b in three]); return {'тел': len(three), 'потолок': low, 'есть сейчас': now, 'разница, пунктов': 100 * (low - now), 'тратить': 100 * (low - now) >= NEED}


def main(out, labels, trace):
    tr = json.loads(lzma.open(trace).read()); lab = lambda n: {r: json.load(open(f'{labels}/{r}/{n}.json')) for r in 'AB'}; keys = json.load(open(os.path.join(PILOT, 'review', 'by_hand.json')))['разбор ключей без argparse']; was = json.load(open(os.path.join(T.G, 'onion01_after', 'after.json')))['мера 1 без разбора ключей']
    res = {'тела': {}, 'исходные': {}}
    for n, (g, order, files) in T.bodies().items():
        who, s, k = n.split('-'); full = {'haiku': 'claude-haiku-5-5', 'sonnet': 'claude-sonnet-5-6'}[who]; res['тела'][n] = b = body(n, g, order, files, lab(n), tr['тела'][f'{full} {s}-{k}-4'], keys.get(f'{full} {g} {k[1:]}', []))
        old = was[f'{full} {g} {k[1:]}']; assert (old['строк'], round(old['мера 1'], 9)) == (b['строк общей библиотеки без разбора ключей'], round(b['есть сейчас, мера 1'], 9)), (n, old, b['строк общей библиотеки без разбора ключей'], b['есть сейчас, мера 1'])
    for g, v in T.JOBS['кому нужно'].items(): files = {k: x for p in v['программы'] for k, x in T.original(p).items()}; res['исходные'][g] = origins(g, files, lab('originals-' + ('yaml' if g == 'yaml' else 'mixed')), tr['исходные'])
    res['правило'] = rule(res['тела']); json.dump(res, open(out, 'w'), ensure_ascii=False, indent=1); pc = lambda x: f'{100 * x:.1f}'
    for n, b in res['тела'].items(): print(n, 'мера 1', pc(b['есть сейчас, мера 1']), 'по строкам', pc(b['есть сейчас, по строкам']['доля']), '| потолок библиотеки А/Б строго', *[pc(b['читатели'][r]['строго']['потолок библиотеки']) for r in 'AB'], 'щедро', *[pc(b['читатели'][r]['щедро']['потолок библиотеки']) for r in 'AB'], '| тела строго', *[pc(b['читатели'][r]['строго']['потолок тела']) for r in 'AB'], '| исчезнет строго', *[pc(b['читатели'][r]['строго']['исчезнет, доля тела']) for r in 'AB'], '| каппа', round(b['читатели между собой']['каппа'], 2))
    for g, b in res['исходные'].items(): print('исходные', g, 'с общим делом строго', *[pc(b['читатели'][r]['строго']['строк с общим делом']) for r in 'AB'], 'щедро', *[pc(b['читатели'][r]['щедро']['строк с общим делом']) for r in 'AB'], '| исчезнет строго', *[pc(b['читатели'][r]['строго']['исчезнет, доля']) for r in 'AB'], '| каппа', round(b['читатели между собой']['каппа'], 2), '| правда', *[pc(b['читатели'][r]['правда по файлу']['верно']) for r in 'AB' if b['читатели'][r]['правда по файлу']], '|', b['библиотеки'])
    print('правило', res['правило'])


if __name__ == '__main__': main(*sys.argv[1:])
