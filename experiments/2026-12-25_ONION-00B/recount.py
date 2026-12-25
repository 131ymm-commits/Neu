#!/usr/bin/env python3
"""ONION-00B: сверка счёта на настоящих программах другим способом. Вызов: recount.py <папка вывода> <programs_*.json.xz ...>
Берутся 120 случайных программ из сосчитанных за три года и по 40 с наибольшим числом добавленных строк каждого рода: они сильнее всего двигают суммы.
Хранилище скачивается заново. Отдельно от hist.py считаются:
- границы окна - простым правилом: последний коммит главной ветви с датой раньше границы (у программ со сбитыми датами не сверяется);
- размер в начале окна - перечнем файлов и их содержимым;
- добавленные строки - правка за правкой через git diff-tree, без отбора по путям: так видно, не пропустил ли git log какую-нибудь ветвь.
От hist.py берётся только решение, какой файл собственный (kind). Программы с влитой чужой историей печатаются отдельно: простой счёт её не отличает.
Способ счёта по одной правке - независимого проверяющего (REVIEW.md). Код выхода 1, если что-то не сошлось.
Вторая сторона: что kind не счёл собственным кодом (чужое, порождённое, примеры, тесты) - сколько там строк и какие файлы крупнейшие. Ошибка в эту сторону занижала бы число."""
import collections, functools, json, lzma, multiprocessing as mp, os, random, re, shutil, subprocess, sys, tempfile
import hist as H
OUT = ('vendor', 'gen', 'docs', 'test')                        # код, который в счёт не идёт

def raw(repo, *a, data=None): return subprocess.run(['git', '-C', repo, '-c', 'core.quotePath=false', '-c', 'diff.renameLimit=3000', *a], input=data, capture_output=True, env=H.env(), check=True, timeout=1500).stdout

def name(q):
    """имя файла из заголовка разницы: в кавычках git пишет имена с кавычкой, обратной чертой и управляющими знаками"""
    q = q.rstrip(b'\t')
    if q.startswith(b'"'): q = q[1:-1].decode('unicode_escape', 'surrogateescape').encode('latin-1', 'ignore') if b'\\' in q and not any(c > 127 for c in q) else re.sub(rb'\\(.)', rb'\1', q[1:-1])
    return q.decode('utf-8', 'replace')

def added(repo, h):
    """непустые строки, добавленные одной правкой: {файл: строк}"""
    p = raw(repo, 'diff-tree', '-r', '--root', '-M', '-U0', '-p', '--no-commit-id', '--no-ext-diff', '--no-textconv', '--no-color', h).split(b'\n'); n = collections.Counter(); i = 0; path = None
    while i < len(p):
        l = p[i]
        if l.startswith(b'+++ '): path = name(l[4:])[2:]           # у удалённого файла добавленных строк нет
        elif m := re.match(rb'^@@ -\d+(?:,(\d+))? \+\d+(?:,(\d+))? @@', l):
            r, d = (1 if x is None else int(x) for x in m.groups()); i += 1 + r
            if i < len(p) and p[i].startswith(b'\\'): i += 1
            n[path] += sum(bool(x[1:].decode('utf-8', 'replace').strip()) for x in p[i:i + d])
            i += d
            continue
        i += 1
    return n

def size(repo, rev, use):
    """непустые строки файлов дерева, которые выбрала use: {файл: строк}"""
    F = {}
    for l in raw(repo, 'ls-tree', '-r', '-z', rev).split(b'\0'):
        if not l: continue
        meta, path = l.split(b'\t', 1); mode, what, h = meta.decode().split(); path = path.decode('utf-8', 'replace')
        if what == 'blob' and mode != '120000' and use(path): F[path] = h
    out, b, k = {}, raw(repo, 'cat-file', '--batch', data=''.join(h + '\n' for h in F.values()).encode()), 0
    for path in F:
        e = b.index(b'\n', k); n = int(b[k:e].split()[2]); out[path] = sum(bool(x.strip()) for x in b[e + 1:e + 1 + n].decode('utf-8', 'replace').split('\n')); k = e + 2 + n
    return out

def edge(repo, when):
    c = [l.split() for l in raw(repo, 'log', '--first-parent', '--format=%H %ct', 'HEAD').decode().splitlines()]
    return next((h for h, t in c if int(t) < H.ts(when)), None)

def one(r, W, src=None):
    d = os.path.join(W, f"{r['kind']}_{r['n']}"); o = dict(kind=r['kind'], id=r['id'], размер=r['L0']['own'], строк=sum(c[1] for c in r['commits']), правок=len([c for c in r['commits'] if c[1]]), чужая=r['чужая_история'], сбитых=r['сбитых_дат'])
    try:
        H.clone(src or r['url'], d); b, h = r['base'], r['head']; sc = {x: H.scan(d, x) for x in {b, h}}; gen = sc[b]['gen'] | sc[h]['gen']; extra = sc[b]['extra'] | sc[h]['extra']; P, far, joins, strange = H.graph(d, b, h)
        gen |= H.born(d, [f'{b}..{h}', *('^' + x for x in far)], joins) if b != h else set(); K = functools.lru_cache(None)(lambda p: H.kind(p, gen, extra)); own = lambda p: K(p) == 'own'; code = lambda p: K(p) in ('own', *OUT)
        A = [added(d, c) for c in raw(d, 'rev-list', '--no-merges', f'{b}..{h}').decode().split()]; v = [sum(n for p, n in a.items() if own(p)) for a in A]; Z = size(d, b, code); T = sum(A, collections.Counter())
        o.update(размер2=sum(n for p, n in Z.items() if own(p)), строк2=sum(v), правок2=len([x for x in v if x]), границы=(edge(d, H.T0) == b, edge(d, H.T1) == h))
        o['вне'] = {k: [sum(n for p, n in Z.items() if K(p) == k), sum(n for p, n in T.items() if K(p) == k)] for k in OUT}; o['крупнейшее_вне'] = [[K(p), p, Z.get(p, 0), T.get(p, 0)] for p in sorted((p for p in {*Z, *T} if K(p) in ('vendor', 'gen', 'docs')), key=lambda p: (-max(Z.get(p, 0), T.get(p, 0)), p))[:8]]
    except Exception as e: o['err'] = type(e).__name__ + ': ' + re.sub(r'\s+', ' ', str(e))[:160]
    shutil.rmtree(d, ignore_errors=True); return o

def wrong(o):
    """что не сошлось"""
    if o.get('err'): return ['не пересчитана']
    return [k for k, bad in (('размер', abs(o['размер'] - o['размер2']) > .005 * o['размер']), ('строки', not o['чужая'] and abs(o['строк'] - o['строк2']) > .005 * max(o['строк'], o['строк2'])), ('границы', not o['сбитых'] and not all(o['границы']))) if bad]

def choose(R):
    C = sorted((r for r in R if r.get('commits') is not None and r.get('окно_лет') == 3), key=lambda r: (r['kind'], r['n'])); pick = {(r['kind'], r['id']): r for r in random.Random(20261225).sample(C, min(120, len(C)))}
    for k in ('android', 'cli'): pick.update({(r['kind'], r['id']): r for r in sorted((r for r in C if r['kind'] == k), key=lambda r: -sum(c[1] for c in r['commits']))[:40]})
    return list(pick.values())

if __name__ == '__main__':
    X = choose([r for f in sys.argv[2:] for r in json.loads(lzma.open(f).read())]); W = tempfile.mkdtemp(prefix='o00b_')
    with mp.Pool(4, maxtasksperchild=1) as pool: O = sorted(pool.imap_unordered(functools.partial(one, W=W), X, chunksize=1), key=lambda o: (o['kind'], o['id']))
    json.dump(O, open(os.path.join(sys.argv[1], 'recount.json'), 'w'), ensure_ascii=False, indent=0); bad = [(o, w) for o in O if (w := wrong(o))]
    ok = [o for o in O if not o.get('err')]; print('пересчитано программ', len(ok), 'из', len(X), '| с чужой историей', sum(o['чужая'] > 0 for o in ok), '| строк по записям', sum(o['строк'] for o in ok if not o['чужая']), '| вторым способом', sum(o['строк2'] for o in ok if not o['чужая']))
    print('строка в строку: размер', sum(o['размер'] == o['размер2'] for o in ok), '| добавлено', sum(o['строк'] == o['строк2'] for o in ok if not o['чужая']), '| число правок', sum(o['правок'] == o['правок2'] for o in ok if not o['чужая']))
    for k in ('android', 'cli'):
        q = [o for o in ok if o['kind'] == k and not o['чужая']]; S = lambda j: ' '.join(f"{t} {sum(o['вне'][t][j] for o in q)}" for t in OUT); print(k, '| свой код: было', sum(o['размер2'] for o in q), 'добавлено', sum(o['строк2'] for o in q), '| вне счёта было:', S(0), '| добавлено:', S(1))
    for o in ok:
        if o['чужая']: print('чужая история:', o)
    for o, w in bad: print('НЕ СОШЛОСЬ', w, o)
    sys.exit(bool(bad))
