"""ONION-01B, шаг 1, после второй проверки (†): четыре числа, о которых спросил независимый проверяющий. Пишет labels/extra.json.
1. Докуда можно дойти: доля общих строк общей библиотеки, если каждое общее дело сделать один раз - только из того, что уже в библиотеке, или вместе с общими делами из файлов команд.
2. Сколько строк общих библиотечных функций Python исполняет, просто загружая стандартные модули: их импортирует пустой Python той же версии, чужой код не участвует.
3. Насколько плохо известен порог окупаемости: случайная подмена тел и программ, по которым взяты цены (способ «по программе, написанной с нуля»).
4. Сколько перемен и программ в группах, которые приняли проверяющие.
Запуск: python3 extra.py"""
import collections, json, lzma, os, random, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, '../../2026-12-25_ONION-01/bench')]
import count as C, make_report as M, saving as S, strict_read as R, texts as T     # noqa: E402

G = os.path.join(HERE, '../../../gha_out'); TRACE = f'{G}/onion01b_trace/trace.json.xz'; LIB = '/usr/local/lib/python3.13/'; mean = lambda v: sum(v) / len(v)


def once(v, jobs, goes):
    """Строк в кусках v с делами jobs, если каждое дело сделать один раз."""
    s = [x for x in v if x['дело'] in jobs]; return C.size(s) - sum(C.vanish(s, jobs, lambda x: goes[x['файл'], x['строка']]).values())


def reach(tr):
    out = collections.defaultdict(list); keys = json.load(open(os.path.join(C.PILOT, 'review', 'by_hand.json')))['разбор ключей без argparse']
    for n, (g, _, files) in T.bodies().items():
        if not n.startswith('haiku-yaml'): continue
        k = n.split('-')[2]; v = C.pieces(files); fs = T.functions(files); goes = collections.defaultdict(set); extra = keys.get(f'claude-haiku-5-5 {g} {k[1:]}', [])
        parse = {('common/' + q[0], q[1]) for q, x in C.O.functions(files)[0].items() if x['разбор'] or q[0] in extra or f'{q[0]}:{x["имя"]}' in extra}
        for p, c in tr['тела'][f'claude-haiku-5-5 yaml-{k}']['команды'].items():
            for f, a, _ in c['вошла']: goes[f[len(C.BODY):], a].add(p)
        for who in 'AB':
            d = C.named(fs, json.load(open(f'{T.HOME}/labels/functions/{who}/{n}.json')))
            for x in v: x['дело'] = d[x['файл'], x['внешняя']]
            lib = [x for x in v if x['файл'].startswith('common/') and (x['файл'], x['строка']) not in parse]; jobs = C.shared(g, 'строго') - {'args'}; own = C.size([x for x in lib if x['дело'] not in jobs])
            for name, pool in (('в библиотеке', lib), ('и из файлов команд', v)): m = once(pool, jobs, goes); out[name + ' ' + who].append(m / (own + m))
    assert all(len(v) == 3 for v in out.values()); return {k: mean(v) for k, v in out.items()}


WATCH = '''import sys, os, json
m = sys.monitoring; seen = set(); root = os.path.dirname(os.__file__) + "/"
def start(code, _):
    if code.co_flags & 1 and code.co_filename.startswith(root): seen.add((code.co_filename[len(root):], code.co_firstlineno, code.co_qualname))
    return m.DISABLE
m.use_tool_id(3, "import"); m.register_callback(3, m.events.PY_START, start); m.set_events(3, m.events.PY_START); lost = []
for name in sys.argv[1:]:
    try: __import__(name)
    except Exception as e: lost.append(name)
m.set_events(3, 0); print(json.dumps([sorted(seen), lost]))'''


def loading(tr):
    who, lines = collections.defaultdict(set), {}
    for p in T.JOBS['кому нужно']['yaml']['программы']:
        for f, a, q, n in tr['исходные'][p]['команды'][p]['библиотеки']:
            if not f.endswith('/runpy.py'): who[f, a, q].add(p); lines[f, a, q] = n
    both = [x for x in who if len(who[x]) >= 2]; std = [x for x in both if '/site-packages/' not in x[0]]; mods = sorted({x[0][len(LIB):-3].replace('/', '.').removesuffix('.__init__') for x in std if x[0].endswith('.py')})
    seen, lost = json.loads(subprocess.run([sys.executable, '-I', '-c', WATCH, *mods], capture_output=True, text=True, check=True).stdout); seen = {tuple(x) for x in seen}; gone = sum(lines[x] for x in std if (x[0][len(LIB):], x[1], x[2]) in seen)
    return {'всего': sum(lines[x] for x in both), 'при загрузке стандартных модулей': gone, 'остаток': sum(lines[x] for x in both) - gone, 'python': sys.version.split()[0], 'модулей': len(mods), 'не загрузились': lost}


def rough(n=20000):
    h = json.load(open(os.path.join(M.G, 'onion01_an/pilot.json')))['модели'][M.HAIKU]; own = M.own(); rng = random.Random('ONION-01B/порог'); out = {}
    for g, _, size in R.SETS:
        ch = {k: x for k, x in h['переваривание']['цепочки'].items() if k.startswith(g + '-')}; cost = [x['цена'] for x in ch.values()]; four = ch[g + '-1']['порядок']; q = [r for k, r in own.items() if r['фаза'] == 'scratch' and k.startswith(M.HAIKU) and r['программа'] in four]; assert (len(cost), len(q)) == (3, 4)
        need = lambda c, r: mean(c) / (sum(x['цена'] for x in r) / sum(x['своих строк'] for x in r)) / size; v = sorted(need([rng.choice(cost) for _ in cost], [rng.choice(q) for _ in q]) for _ in range(n)); out[g] = {'точка': need(cost, q), 'края 90 %': [v[n // 20], v[-n // 20]]}
        assert min(abs(out[g]['точка'] - x) for x in S.edges()[g]['сбережено']) < 1e-9, 'точка не та, что в saving.py'
    return out


def groups():
    n = collections.Counter(); two = 0; big = []
    for _, s, _ in R.SETS:
        for r in 'AB':
            for g in S.needs(f'{r}-{s}'):
                by = collections.Counter(); ch = {x.split('.')[0] for x in g}
                for x, k in g.items(): by[R.ix[x.split('.')[0]][1]] += k
                n[len(by)] += 1
                if len(by) == 2: two += len(ch) == 2; big.append(max(by.values()) / sum(by.values()))
    return {'групп': sum(n.values()), 'из двух программ': n[2], 'из них ровно две перемены': two, 'доля большей программы, средняя': mean(big)}


if __name__ == '__main__':
    tr = json.loads(lzma.open(TRACE).read()); out = {'докуда дойти': reach(tr), 'библиотеки': loading(tr), 'порог': rough(), 'группы': groups()}; print(json.dumps(out, ensure_ascii=False, indent=1)); json.dump(out, open(R.L + 'extra.json', 'w'), ensure_ascii=False, indent=1)
