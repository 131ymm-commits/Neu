#!/usr/bin/env python3
"""ONION-00B: две тихие черты моего счёта, найденные сверкой (DEVIATIONS.md, пункт 11), - по всем программам разбора.
1) Файл длиннее 2 МБ hist.py кодом не считает, а в плане этого нет. Сколько таких файлов, сколько в них строк в начале окна и сколько добавлено за окно.
2) Файл, переехавший из не-кода в код (rapidfuzz: fuzz.impl -> fuzz_impl.hpp), hist.py считает написанным заново. Сколько строк это прибавило.
Вызов: big.py часть <папка вывода> <номер> <частей> <programs_*.json.xz ...>
       big.py итог <папка вывода> <список.json> <папка с big_*.json> <programs_*.json.xz ...>"""
import collections, functools, glob, json, lzma, multiprocessing as mp, os, re, shutil, sys, tempfile
import hist as H, recount as C
LIMIT = H.MAX_BLOB

def one(r, W):
    d = os.path.join(W, f"{r['kind']}_{r['n']}"); o = dict(kind=r['kind'], id=r['id'], большие=[], переезды=[])
    try:
        H.clone(r['url'] if 'src' not in r else r['src'], d); b, h = r['base'], r['head']; code = lambda p: H.kind(p) == 'own'
        def text(s):
            t = H.git(d, 'cat-file', 'blob', s); return None if b'\0' in t[:8000] else t.decode('utf-8', 'replace').split('\n')
        at0 = {p: s for p, s, n in H.tree(d, b) if n > LIMIT and code(p)}; paths = dict.fromkeys(at0)
        if b != h:                                             # тяжёлые файлы, появившиеся внутри окна
            q = [l.split(' ', 1) for l in H.git(d, 'rev-list', '--objects', f'{b}..{h}').decode('utf-8', 'replace').split('\n') if ' ' in l]; q = [(s, p) for s, p in q if code(p)]
            for l, (s, p) in zip(H.git(d, 'cat-file', '--batch-check', data=('\n'.join(s for s, _ in q) + '\n').encode()).decode().split('\n'), q) if q else ():
                x = l.split()
                if len(x) == 3 and x[1] == 'blob' and int(x[2]) > LIMIT: paths.setdefault(p); paths[p] = paths[p] or s
        for p in paths:
            s = at0.get(p) or paths[p]; t = text(s)
            if t is None: continue                             # двоичный
            add = 0
            if b != h:
                for c in H.git(d, 'log', '--no-merges', '--format=%H', f'{b}..{h}', '--', ':(literal)' + p).decode().split(): add += C.added(d, c).get(p, 0)
            o['большие'].append([p, sum(map(H.full, t)) if p in at0 else 0, add, bool(H.made(t))])
        if b != h:                                             # переезды из не-кода в код
            z = H.git(d, 'log', '--no-merges', '-M', '--diff-filter=R', '--raw', '--no-abbrev', '-z', '--format=%x01%H', f'{b}..{h}').decode('utf-8', 'replace').split('\0'); c, i = None, 0
            while i < len(z):
                e = z[i].strip()
                if e.startswith('\x01'): c = e[1:].split()[0]; e = e.split('\n')[-1].strip() if '\n' in e else ''
                if e.startswith(':'):
                    x, y = z[i + 1], z[i + 2]; i += 2
                    if code(y) and H.kind(x) is None and (t := text(e.split()[3])) is not None and not H.made(t): o['переезды'].append([c[:12], x, y, sum(map(H.full, t)) - C.added(d, c).get(y, 0)])
                i += 1
    except Exception as e: o['err'] = type(e).__name__ + ': ' + re.sub(r'\s+', ' ', str(e))[:200]
    shutil.rmtree(d, ignore_errors=True); return o

def load(files): return [r for f in files for r in json.loads(lzma.open(f).read())]
def chosen(R):
    import analyze as Z
    return sorted((r for r in R if r.get('окно_лет', 3) == 3 and Z.status(r) is None), key=lambda r: (r['kind'], r['n']))

if __name__ == '__main__':
    if sys.argv[1] == 'часть':
        O, k, K = sys.argv[2], int(sys.argv[3]), int(sys.argv[4]); X = chosen(load(sys.argv[5:]))[k::K]; W = tempfile.mkdtemp(prefix='o00b_'); out = []
        with mp.Pool(4, maxtasksperchild=1) as pool:
            for o in pool.imap_unordered(functools.partial(one, W=W), X, chunksize=1): out.append(o); print(len(out), 'из', len(X), o['kind'], o['id'], o.get('err', ''), flush=True)
        json.dump(sorted(out, key=lambda o: (o['kind'], o['id'])), open(os.path.join(O, f'big_{k:02d}.json'), 'w'), ensure_ascii=False, indent=0); print('сбоев', sum('err' in o for o in out))
    else:
        import numpy as np, analyze as Z
        O, lst, D = sys.argv[2], json.load(open(sys.argv[3])), sys.argv[4]; R = Z.complete(load(sys.argv[5:]), lst); B = {(o['kind'], o['id']): o for f in sorted(glob.glob(os.path.join(D, '**', 'big_*.json'), recursive=True)) for o in json.load(open(f))}; res = {}
        for kind in ('android', 'cli'):
            X = [r for r in chosen(R) if r['kind'] == kind]; miss = [r['id'] for r in X if (kind, r['id']) not in B]; assert not miss, f'нет записи: {miss[:5]}'; bs = [B[kind, r['id']] for r in X]; own = [[x for x in o['большие'] if not x[3]] for o in bs]
            num = np.array([sum(c[1] for c in r['commits']) + sum(x[2] for x in v) - sum(x[3] for x in o['переезды']) for r, v, o in zip(X, own, bs)], float); den = np.array([r['L0']['own'] + sum(x[1] for x in v) for r, v in zip(X, own)], float)
            fam = Z.families(X); live = [Z.alive(r) for r in X]; lv = np.flatnonzero(live); n = len(X); S = list(Z.sets_of(X, fam, range(n), sorted({p for r in X for p in r['наборы']}), live).values()); rng = np.random.default_rng(Z.SEED)
            W = np.zeros((Z.BOOT, n)); W[:, lv] = rng.multinomial(len(lv), np.full(len(lv), 1 / len(lv)), Z.BOOT); a, b, t, _ = Z.summaries(num, den * np.array(live, float), S, W); top = dict(по_наборам=Z.interval(*a), по_программам=Z.interval(*b), все_вместе=Z.interval(*t))
            res[kind] = dict(программ=n, не_пересчитано=[o['id'] for o in bs if 'err' in o], с_большими=sum(bool(v) for v in own), с_большими_порождёнными=sum(any(x[3] for x in o['большие']) for o in bs), строк_в_больших=int(sum(x[1] for v in own for x in v)), добавлено_в_большие=int(sum(x[2] for v in own for x in v)), с_переездами=sum(bool(o['переезды']) for o in bs), строк_переездов=int(sum(x[3] for o in bs for x in o['переезды'])),
                             размер=int(sum(r['L0']['own'] for r in X)), добавлено=int(sum(c[1] for r in X for c in r['commits'])), верх=top, правило=Z.verdict(list(top.values()), [[None] * 3] * 3), крупнейшие=sorted(([o['id'], *x] for o, v in zip(bs, own) for x in v), key=lambda x: -max(x[2], x[3]))[:25], крупнейшие_переезды=sorted(([o['id'], *x] for o in bs for x in o['переезды']), key=lambda x: -x[4])[:15])
        json.dump(res, open(os.path.join(O, 'big.json'), 'w'), ensure_ascii=False, indent=1); print(json.dumps(res, ensure_ascii=False, indent=1))
