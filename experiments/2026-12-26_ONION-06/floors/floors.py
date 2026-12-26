"""ONION-06: на сколько сокращают базу кусков её этажи - файл, пакет, программа, все вместе - и сокращаются ли сами библиотеки между собой.
floors.py ПАПКА_РЕЗУЛЬТАТА РАБОЧАЯ_ПАПКА   |   floors.py test РАБОЧАЯ_ПАПКА     Правила чтения - PLAN.md, «Дополнение». Чужой код только читается как текст."""
import collections, concurrent.futures as cf, ctypes as C, io, json, multiprocessing as mp, os, re, subprocess, sys, tarfile, time, tomllib, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); BENCH = os.path.join(HERE, '..', '..', '2026-12-26_ONION-05', 'bench'); sys.path.insert(0, BENCH)
import numpy as np
import count as K, tools as T, words as W
MINS = np.array([10, 20, 50], np.int32); ORDERS = 8; SETS = ('пакеты', 'библиотека', 'клоны')


def library(d):
    os.makedirs(d, exist_ok=True); so = os.path.join(d, 'fold.so'); subprocess.run(['g++', '-O3', '-march=native', '-std=c++17', '-shared', '-fPIC', '-I', BENCH, '-o', so, os.path.join(HERE, 'fold.cpp')], check=True); lib = C.CDLL(so); lib.fold.restype = C.c_int; return lib


def fold(lib, t, cuts, upper=-1):
    """Остаток каждого куска [cuts[i], cuts[i+1]) ряда t, когда эталоны ищутся по всему ряду раньше этого места: массив кусков x длин"""
    cuts = np.asarray(cuts, np.int64); out = np.zeros((len(cuts) - 1, len(MINS)), np.int64); e = lib.fold(T.P(t), C.c_int64(len(t)), int(upper), T.P(cuts), len(cuts) - 1, T.P(MINS), len(MINS), T.P(out)); assert e == 0, ('свёртка', e); return out


def newest(v):
    """Ключ порядка версий: обычные выше пробных (0.4.0-rc1)"""
    core, _, pre = v.partition('+')[0].partition('-'); return tuple(int(x) for x in re.findall(r'\d+', core)), pre == '', pre


def crate_files(a):
    """Файлы пакета crates.io по тем же правилам, что у программ: без испытаний, порождённые пусты"""
    name, ver = a
    for k in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(f'https://static.crates.io/crates/{name}/{name}-{ver}.crate', headers={'User-Agent': 'package-line-counter/1'}), timeout=60) as r: b = r.read(); break
        except Exception as x:
            if getattr(x, 'code', 0) in (403, 404): return name, ver, None
            time.sleep(3 * 2 ** k)
    else: return name, ver, None
    with tarfile.open(fileobj=io.BytesIO(b), mode='r:gz') as z: src = [(m.name.split('/', 1)[-1], z.extractfile(m).read().decode('utf-8', 'replace')) for m in z if m.isfile() and m.name.endswith('.rs') and not W.SKIP.search(m.name.split('/', 1)[-1])]
    return name, ver, texts(src)


def texts(src):
    got, dead, dirs, seen = [], set(), [], {}
    for path, s in sorted(src):
        if W.MADE.search(s[:600]): continue
        try: t, first, _, tst, mods = W.rust(s)
        except RecursionError: continue
        for m in mods: f, d = W.children(path, m); dead.add(f); dirs.append(d)
        got.append((path, tst, np.fromiter((seen[w] if w in seen else seen.setdefault(w, W.code(w, W.KEYS)) for w in t), np.int64, len(t)), first, [], [], False))
    return [x for x in got if x[0] not in dead and not (dirs and x[0].startswith(tuple(dirs)))]


def graph(text):
    """Кто кого зовёт по Cargo.lock: сколько сторонних пакетов программа назвала сама, сколько приехало, на каком шаге и сколько пакетов нужны хотя бы двум другим"""
    P = tomllib.loads(text).get('package', []); by = collections.defaultdict(list); [by[p['name']].append(i) for i, p in enumerate(P)]; to = []
    for p in P:
        row = []
        for d in p.get('dependencies', []): x = d.split(' '); row += [i for i in by[x[0]] if len(x) < 2 or P[i]['version'] == x[1]]
        to.append(row)
    own = {i for i, p in enumerate(P) if 'source' not in p}; out = [i for i in range(len(P)) if i not in own and not K.FOREIGN_OS.match(P[i]['name'])]; level = {i: 0 for i in own}; now = list(own)
    while now: now = [j for i in now for j in dict.fromkeys(to[i]) if level.setdefault(j, level[i] + 1) == level[i] + 1 and j not in own]; now = list(dict.fromkeys(now))
    users = collections.Counter(j for i, r in enumerate(to) if i not in own for j in set(r)); far = [level[i] for i in out if i in level]; steps = collections.Counter(far)
    return dict(своих=len(own), названо=steps[1], приехало=len(out), по_шагам={str(k): steps[k] for k in sorted(steps)}, нужны_двум_пакетам=sum(users[i] >= 2 for i in out))


def floors(lib, c, item, prog, kind):
    """Остаток в словах на каждом этаже. item, prog, kind - пакет, программа и набор каждого куска Corpus (кусок = пакет)."""
    upper = c.V + c.nf; span = np.array(c.span, np.int64); fileprog = c.prog; R = {}
    def run(ranges):
        def one(r): a, b, files = r; return fold(lib, c.t[a:b], [0, b - a], upper if b - a > 20_000_000 else -1)[0] - files
        big = sorted(ranges, key=lambda r: r[0] - r[1]); return sum(T.pmap(one, [r for r in big if r[1] - r[0] > 20_000_000], 1) + T.pmap(one, [r for r in big if r[1] - r[0] <= 20_000_000], 4), np.zeros(len(MINS), np.int64))
    files_in = lambda a, b: int(np.searchsorted(c.start, b) - np.searchsorted(c.start, a))
    def merged(keys):
        cut = [i for i in range(len(keys)) if i == 0 or keys[i] != keys[i - 1]] + [len(keys)]; return [(int(span[a][0]), int(span[b - 1][1]), files_in(span[a][0], span[b - 1][1])) for a, b in zip(cut, cut[1:])]
    for s in dict.fromkeys(kind):
        ks = [k for k in range(c.P) if kind[k] == s]; lo, hi = ks[0], ks[-1] + 1; f = np.flatnonzero((fileprog >= lo) & (fileprog < hi)); sub = lambda v: [(a, b, n) for a, b, n in merged(v) if a >= span[lo][0] and b <= span[hi - 1][1] and b > a]
        R[s] = dict(файлов=len(f), пакетов=len(ks), программ=len({prog[k] for k in ks}), слов=int(c.words[lo:hi].sum()), строк=int(c.lines[lo:hi].sum()), остаток={'файл': run([(int(c.start[x]), int(c.start[x + 1]), 1) for x in f]).tolist(), 'пакет': run(sub(list(range(c.P)))).tolist(), 'программа': run(sub([(kind[k], prog[k]) for k in range(c.P)])).tolist(), 'набор': run(sub(list(kind))).tolist()}); print(s, json.dumps(R[s], ensure_ascii=False), flush=True)
    m = merged(list(kind)); z = fold(lib, c.t, [m[0][0]] + [b for _, b, _ in m], upper); R['всё вместе'] = {s: (z[i] - m[i][2]).tolist() for i, s in enumerate(dict.fromkeys(kind))}; print('всё вместе', R['всё вместе'], flush=True); return R


def growth(lib, c, ks, rng):
    """Пакеты складываются в базу в случайном порядке: [слов сложено, слов в базе] после каждого, при повторах от 10, 20, 50 слов"""
    o = rng.permutation(ks); o = [k for k in o if c.span[k][1] > c.span[k][0]]; t = np.concatenate([c.t[slice(*c.span[k])] for k in o]); size = np.array([c.span[k][1] - c.span[k][0] for k in o]); files = np.bincount(c.prog, minlength=c.P)[o]
    left = fold(lib, t, np.r_[0, np.cumsum(size)], c.V + c.nf) - files[:, None]; return np.cumsum(c.words[o]), np.cumsum(left, 0)


def doublings(curves, n=5):
    """Во сколько раз растёт база, когда сложенного стало вдвое больше: последние n удвоений, среднее по порядкам; 2 - ничего не сократилось"""
    out = []
    for x, y in curves: at = x[-1] / 2.0 ** np.arange(n, -1, -1); out.append([[float(np.interp(p, np.r_[0, x], np.r_[0, y[:, j]])) for p in at] for j in range(len(MINS))])
    a = np.array(out); r = a[:, :, 1:] / a[:, :, :-1]; return {str(m): dict(рост=[round(float(v), 4) for v in r[:, j].mean(0)], сбережение=[round(1 - float(v) / 2, 4) for v in r[:, j].mean(0)]) for j, m in enumerate(MINS)}


def verdict(R):
    """Слова PLAN.md, «Дополнение»: этажи.json -> ответы"""
    p = R['этажи']['пакеты']; alone, together = p['остаток']['пакет'][0] / p['слов'], p['остаток']['набор'][0] / p['слов']; g = alone - together; s = R['удвоения']['пакеты']['10']['сбережение'][-4:]
    a = 'большой' if g >= .10 else 'умеренный' if g >= .03 else 'малый'; b = 'почти нет' if sum(s) / 4 < .01 else 'одинаково на каждом удвоении, как фрактал' if min(s) > 0 and max(s) <= 2 * min(s) else 'с ростом базы сильнее' if s[-1] > s[0] else 'с ростом базы слабее'
    return dict(выигрыш_между_библиотеками=round(g, 4), слово=a, сбережение_на_удвоение=s, фрактал=b, назвала_сама=[round(v['названо'] / v['приехало'], 4) for v in R['зависимости'].values()])


def main(out, tmp):
    t0 = time.time(); log = lambda *a: print(f'{time.time() - t0:7.1f} с', *a, flush=True); os.makedirs(out, exist_ok=True); os.makedirs(tmp, exist_ok=True); lib = library(tmp); pins = K.pinned(); names = K.LIBS + K.APPS
    with cf.ThreadPoolExecutor(6) as ex: repos = dict(zip(names, ex.map(lambda n: K.fetch(n, pins[n], os.path.join(tmp, 'git')), names)))
    lock = {n: K.show(repos[n], pins[n], 'Cargo.lock') for n in K.APPS}; dep = {n: graph(x) for n, x in lock.items() if x}; log('списки пакетов', len(dep)); every = collections.defaultdict(set); git = set()
    for x in lock.values():
        for name, ver, where, rev in K.lock_of(x) if x else ():
            if where == 'crates.io' and not K.FOREIGN_OS.match(name): every[name].add(ver)
            elif where not in ('свой', 'crates.io') and where not in K.OWN_LIBS: git.add((where, name))
    want = [(n, max(v, key=newest)) for n, v in sorted(every.items())]; progs, item, prog, kind, lost = [], [], [], [], []
    with mp.get_context('fork').Pool(4) as pool:
        for name, ver, f in pool.imap(crate_files, want, 4):
            if f is None: lost.append(f'{name} {ver}'); continue
            if any(len(x[2]) for x in f): progs.append((name, 0, f)); item.append(name); prog.append(name); kind.append('пакеты')
        log('пакетов', len(progs), 'не нашлось', len(lost))
        for n in names:
            by = collections.defaultdict(list); [by[K.crate_of(x[0])].append(x) for x in W.program(repos[n], pins[n], pool)[0] if len(x[2])]
            for d in sorted(by): progs.append((f'{n}/{d}', 1, by[d])); item.append(f'{n}/{d}'); prog.append(n); kind.append('библиотека' if n in K.LIBS else 'клоны')
    c = T.Corpus(progs); del progs; log('слов', int(c.words.sum()), 'строк', int(c.lines.sum())); R = dict(версии=dict(имён=len(every), выпусков=sum(map(len, every.values())), не_нашлось=lost, пакетов_из_git=len(git)), зависимости=dep, этажи=floors(lib, c, item, prog, kind)); log('этажи')
    save = lambda: json.dump(R, open(os.path.join(out, 'floors.json'), 'w'), ensure_ascii=False, indent=1); save(); R['удвоения'] = {}; R['кривые'] = {}
    for s in SETS:
        ks = [k for k in range(c.P) if kind[k] == s]; cur = T.pmap(lambda i: growth(lib, c, ks, np.random.default_rng(26 + i)), range(ORDERS), 2); R['удвоения'][s] = doublings(cur); x, y = cur[0]; q = np.unique(np.linspace(0, len(x) - 1, 60).astype(int)); R['кривые'][s] = dict(сложено=x[q].tolist(), в_базе=y[q].tolist()); log(s, json.dumps(R['удвоения'][s], ensure_ascii=False)); save()
    R['вывод'] = verdict(R); save(); log(json.dumps(R['вывод'], ensure_ascii=False))


def slow(t, cuts, m):
    """Тот же архив прямым перебором, для проверки"""
    n = len(t); L = [0] * n
    for i in range(n):
        for j in range(i):
            l = 0
            while i + l < n and t[j + l] == t[i + l]: l += 1
            L[i] = max(L[i], l)
    out = []
    for a, b in zip(cuts, cuts[1:]):
        i, r = a, 0
        while i < b:
            l = min(L[i], b - i)
            if l >= m: r += 3; i += l
            else: r += 1; i += 1
        out.append(r)
    return out


def test(tmp):
    lib = library(tmp); rng = np.random.default_rng(1); ok = []
    for q in range(60):   # маленькие ряды с частыми повторами против прямого перебора
        base = rng.integers(0, 40, 60); parts = [base[a:a + rng.integers(8, 40)] if rng.random() < .5 else rng.integers(0, 40, rng.integers(5, 30)) for a in rng.integers(0, 30, 8)]; t = np.concatenate(parts).astype(np.int32); cuts = np.r_[0, np.sort(rng.choice(np.arange(1, len(t)), 2, replace=False)), len(t)]; ok.append(fold(lib, t, cuts)[:, 0].tolist() == slow(t.tolist(), cuts.tolist(), 10)); ok.append((fold(lib, t, cuts, 40) == fold(lib, t, cuts)).all())
    print('перебор', ok.count(False))
    word = lambda n: rng.integers(10, 10 ** 12, n) * 4 + 1; f = lambda *w: ('f.rs', 0, np.concatenate(w).astype(np.int64), np.zeros(sum(map(len, w)), bool), [], [], False)
    a, b, d, e = (word(100) for _ in range(4)); own = lambda: word(300)
    progs = [('p1', 0, [f(own(), a, a)]), ('p2', 0, [f(own(), b), f(own(), b)]), ('p3', 0, [f(own(), d)]), ('p4', 0, [f(own(), d)]), ('l1', 1, [f(own(), e)]), ('k1/x', 1, [f(own(), e)]), ('k1/y', 1, [f(own(), d)]), ('k2/x', 1, [f(own(), e)])]
    c = T.Corpus(progs); r = floors(lib, c, None, ['p1', 'p2', 'p3', 'p4', 'l', 'k1', 'k1', 'k2'], ['пакеты'] * 4 + ['библиотека'] + ['клоны'] * 3); left = lambda s: [r[s]['слов'] - r[s]['остаток'][x][2] for x in ('файл', 'пакет', 'программа', 'набор')]   # каждый снятый кусок в 100 слов стоит ссылки в 3
    ok += [left('пакеты') == [97, 194, 194, 291], left('библиотека') == [0] * 4, left('клоны') == [0, 0, 0, 97], r['всё вместе']['пакеты'][2] == r['пакеты']['остаток']['набор'][2], r['клоны']['слов'] - r['всё вместе']['клоны'][2] == 291]
    same = [(f's{i}', 0, [f(a, b, own())]) for i in range(64)]; c2 = T.Corpus(same); g = doublings([growth(lib, c2, range(64), np.random.default_rng(i)) for i in range(3)])['50']; ok += [abs(g['рост'][-1] - 2) < .05]   # 300 своих слов + две ссылки у каждого: на удвоение ничего не сберегается
    x = np.arange(1, 1025) * 1000; g = doublings([(x, np.repeat((x ** .9)[:, None], 3, 1))]); ok += [all(abs(v - 2 ** .9) < .02 for v in g['10']['рост'])]
    lock = '\n'.join(f'[[package]]\nname = "{n}"\nversion = "1"\n' + (f'source = "registry+x"\n' if n not in ('app', 'app2') else '') + f'dependencies = {json.dumps(d)}\n' for n, d in (('app', ['app2', 'a']), ('app2', ['b 1']), ('a', ['c']), ('b', ['c']), ('c', ['d']), ('d', []), ('windows-sys', [])))
    gr = graph(lock); ok += [gr == dict(своих=2, названо=2, приехало=4, по_шагам={'1': 2, '2': 1, '3': 1}, нужны_двум_пакетам=1), max(['0.9.0', '0.10.1', '0.10.1-rc1', '0.2'], key=newest) == '0.10.1']
    mk = lambda al, to, s: dict(этажи={'пакеты': dict(слов=100, остаток={'пакет': [al], 'набор': [to]})}, удвоения={'пакеты': {'10': dict(сбережение=[0] + s)}}, зависимости={'a': dict(названо=1, приехало=10)}); v = lambda *a: (verdict(mk(*a))['слово'], verdict(mk(*a))['фрактал'])
    ok += [v(80, 60, [.02, .03, .03, .04]) == ('большой', 'одинаково на каждом удвоении, как фрактал'), v(80, 75, [.005] * 4) == ('умеренный', 'почти нет'), v(80, 79, [.01, .02, .03, .05]) == ('малый', 'с ростом базы сильнее'), v(80, 79, [.05, .03, .02, .01]) == ('малый', 'с ростом базы слабее')]
    print('проверок', len(ok), 'не сошлось', ok.count(False), [i for i, x in enumerate(ok) if not x]); return all(ok)


if __name__ == '__main__': sys.exit(0 if test(sys.argv[2]) else 1) if sys.argv[1] == 'test' else main(*sys.argv[1:3])
