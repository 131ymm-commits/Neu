"""ONION-05: счёт на раннере (меры и правила чтения - PLAN.md). count.py ПАПКА_РЕЗУЛЬТАТА РАБОЧАЯ_ПАПКА
Чужой код только читается как текст: ничего из него не собирается и не запускается."""
import collections, concurrent.futures as cf, hashlib, io, json, multiprocessing as mp, os, re, shutil, subprocess, sys, tarfile, time, tomllib, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
import tools as T, words as W

# порядок - по дате первого коммита (разведка); первые семь - Photoshop, Illustrator, Premiere, Lightroom, Acrobat, After Effects, InDesign
APPS = 'photocraft vectorcraft filmcraft lightcraft pdfcraft effectcraft designcraft cadcraft deckcraft gridcraft soundcraft wordcraft craft-launcher figcraft loopcraft texturecraft fontcraft stencilcraft craft-anything materialcraft anicraft boxcraft'.split()
ADOBE = APPS[:7]; LIBS = ['craft-libs', 'craft-ai-integrations']; OWN_LIBS = {'storytold/' + x for x in LIBS}; SAME = ['artcraft-services', 'artcraft', 'artcraftx']
BIG = ['zed-industries/zed', 'rerun-io/rerun', 'bevyengine/bevy', 'servo/servo', 'nushell/nushell', 'GraphiteEditor/Graphite', 'FyroxEngine/Fyrox', 'ruffle-rs/ruffle']   # восемь чужих
PEERS = ['vectorcraft', 'photocraft', 'effectcraft', 'designcraft', 'pdfcraft', 'figcraft', 'filmcraft', 'soundcraft']                                                # восемь своих, ближайших к ним по размеру
ALIEN = BIG + ['typst/typst', 'ironcalc/IronCalc', 'lapce/lapce', 'helix-editor/helix', 'gyroflow/gyroflow', 'flxzt/rnote', 'ricosjp/truck']
MS = (10, 20, 50, 100, 300); TS = [round(.5 + .05 * i, 2) for i in range(11)]; SIZES = [25_000, 50_000, 100_000, 200_000, 400_000, 800_000, 1_600_000, 3_200_000, 6_400_000]
FOREIGN_OS = re.compile(r'^(windows|winapi|winreg|winresource|embed-resource|objc|core-(foundation|graphics|text|media|video|audio)|coreaudio|cocoa|metal|dispatch|block2?$|icrate|security-framework|mach2?$|system-configuration|android|ndk|jni|web-sys|js-sys|wasm|console_error|gloo|hermit|redox|wasi|wit-|r-efi|fuchsia|clipboard-win|schannel|error-code)')


def fetch(name, sha, d):
    """Снимок программы одним коммитом, без истории; большие файлы (картинки) не берутся."""
    p = os.path.join(d, name.replace('/', '__')); url = name if name.startswith('/') else f'https://github.com/{name if "/" in name else "storytold/" + name}.git'
    if not os.path.isdir(p): subprocess.run(['git', 'init', '-q', '--bare', p], check=True); subprocess.run(['git', '-C', p, 'remote', 'add', 'origin', url], check=True)
    for k in range(5):
        r = subprocess.run(['git', '-C', p, 'fetch', '-q', '--depth', '1', '--filter=blob:limit=2m', 'origin', sha], capture_output=True, text=True)
        if r.returncode == 0: return p
        time.sleep(5 * 2 ** k)
    raise RuntimeError(f'{name}: {r.stderr[-300:]}')


def show(repo, sha, path):
    r = subprocess.run(['git', '-C', repo, 'show', f'{sha}:{path}'], capture_output=True); return r.stdout.decode('utf-8', 'replace') if r.returncode == 0 else ''


def crate_of(path):
    m = re.match(r'((?:[^/]+/)*?)(?:src|build)/', path); return (m[1][:-1] if m and m[1] else path.split('/')[0] if '/' in path else '.') or '.'


def sizes(c, raw):
    return {n: dict(файлов=int((c.prog == k).sum()), строк=int(c.lines[k]), слов=int(c.words[k]), слов_в_таблицах=int(c.tab[slice(*c.span[k])].sum()), слов_испытаний=int(sum(f[1] for f in raw[n][0])), порождённых_файлов=sum(f[6] for f in raw[n][0]), файлов_испытаний=len(raw[n][1]), функций=sum(1 for f in c.fn if f[0] == k), слов_в_функциях_от_50=int(sum(f[3] - f[2] for f in c.fn if f[0] == k and f[3] - f[2] >= T.MINW))) for k, n in enumerate(c.names)}


def covers(c, groups):
    """Доля слов программы внутри точных повторов не короче m, найденных в группе (самой программы в ней нет)."""
    G = {g: np.isin(c.prog, [c.names.index(x) for x in names]) for g, names in groups.items()}; Ls = dict(zip(G, T.pmap(lambda ok: c.other(ok)[0], list(G.values()), 3)))
    out = {n: {'в себе': {m: c.cover(c.Ls, k, m) for m in MS}, **{g: {m: c.cover(L, k, m) for m in MS} for g, L in Ls.items()}} for k, n in enumerate(c.names)}
    a, b = 'библиотека', 'другие клоны'; both = None
    if a in Ls and b in Ls:
        both = np.maximum(Ls[a], Ls[b])
        for k, n in enumerate(c.names): out[n]['библиотека и другие клоны'] = {m: c.cover(both, k, m) for m in MS}
    for k, n in enumerate(c.names): out[n]['без таблиц, от 50'] = {'в себе': c.cover_code(c.Ls, k, 50), **{g: c.cover_code(L, k, 50) for g, L in Ls.items()}, **({'библиотека и другие клоны': c.cover_code(both, k, 50)} if both is not None else {})}
    return out, both, Ls


def matrix(c, names, m=50):
    """Доля слов A в повторах от m слов, найденных в B: {B: {A: слов}}"""
    ks = [c.names.index(n) for n in names]
    def one(b): L, _ = c.other(c.prog == b); return {c.names[a]: {q: c.cover(L, a, q) for q in (20, m, 100)} for a in range(c.P) if a != b}
    return dict(zip(names, T.pmap(one, ks, 4)))


def by_size(c, names, rng, draws=2, m=50):
    """Как растёт доля общего с размером второй программы: из B берутся случайные файлы до s слов."""
    jobs = []
    for n in names:
        b = c.names.index(n); fs = np.flatnonzero(c.prog == b)
        for s in SIZES:
            if s > c.words[b]: break
            for d in range(draws): o = rng.permutation(fs); cs = np.cumsum(c.flen[o]); ok = np.zeros(c.nf, bool); ok[o[:np.searchsorted(cs, s) + 1]] = True; jobs.append((n, b, s, d, ok))
    def one(j):
        n, b, s, d, ok = j; L, _ = c.other(ok); return dict(B=n, s=s, проба=d, слов=int(c.flen[ok].sum()), доля={c.names[a]: round(c.cover(L, a, m) / max(1, c.words[a]), 6) for a in range(c.P) if a != b})
    return T.pmap(one, jobs, 4), jobs


def archives(c, order, base=(), ms=(10, 20, 50)):
    """Архив программ по очереди: эталон ищется в базе и в уже сложенных. Для сравнения - каждая сама по себе."""
    done = [c.names.index(x) for x in base]; steps = []
    for n in order: steps.append((n, c.names.index(n), np.isin(c.prog, done))); done.append(steps[-1][1])
    def one(j):
        n, k, ok = j; r = {'сама': {m: c.archive(k, m) for m in ms}}
        if ok.any(): L, S = c.other(ok, src=True); r['с базой'] = {m: c.archive(k, m, L, S) for m in ms}
        else: r['с базой'] = r['сама']
        return n, dict(слов=int(c.words[k]), строк=int(c.lines[k]), **r)
    return dict(T.pmap(one, steps, 3))


def longest(c, ks, ok, top=60, minl=100):
    """Самые длинные общие куски разных программ: (слов, откуда, где ещё)"""
    L, S = c.other(ok, src=True); out = []
    for k in ks:
        a, b = c.span[k]; l = L[a:b]; i = np.flatnonzero(l >= minl); i = i[(i == 0) | (l[np.maximum(i, 1) - 1] <= l[i])]
        for q in i[np.argsort(-l[i], kind='stable')][:top * 3]: out.append((int(l[q]), int(a + q), int(S[a + q])))
    out.sort(key=lambda x: (-x[0], x[1])); got, seen = [], set()
    for l, i, j in out:
        key = (c.file[i], c.file[j])
        if key in seen or key[::-1] in seen: continue
        seen.add(key); got.append(dict(слов=l, где=f'{c.names[c.prog[c.file[i]]]}:{c.paths[c.file[i]]}', эталон=f'{c.names[c.prog[c.file[j]]]}:{c.paths[c.file[j]]}'))
        if len(got) >= top: break
    return got


def places(c, ks, L, m=50):
    """Где внутри программ лежит общее и где своё: по папкам-пакетам"""
    acc = collections.defaultdict(lambda: [0, 0])
    for f in np.flatnonzero(np.isin(c.prog, ks)): a = int(c.start[f]); b = a + int(c.flen[f]); x = acc[c.names[c.prog[f]] + '/' + crate_of(c.paths[f])]; x[0] += b - a; x[1] += int(c.lib.cover(T.P(L), T.N(a), T.N(b), m))
    return {k: v for k, v in sorted(acc.items(), key=lambda x: -x[1][0])}


def genes(c, g, rng):
    """Родство функций: есть ли похожая в группе; порог - по чужим программам; взаимно лучшие пары и отличия внутри них."""
    idx = {n: k for k, n in enumerate(c.names)}; grp = np.zeros(g.P, int); lib, app, same, alien = 1, 2, 3, 4
    for names, v in ((LIBS, lib), (APPS, app), (SAME, same), (ALIEN, alien)):
        for n in names:
            if n in idx: grp[idx[n]] = v
    G = grp[g.prog]; w = g.size; real = np.arange(len(g.prog)) < g.n; tops = {name: g.top(f) for name, f in {'в себе': lambda b, a: g.prog[b] == g.prog[a], 'библиотека': lambda b, a: (G[b] == lib) & (g.prog[b] != g.prog[a]), 'другие клоны': lambda b, a: (G[b] == app) & (g.prog[b] != g.prog[a]), 'библиотека и другие клоны': lambda b, a: ((G[b] == app) | (G[b] == lib)) & (g.prog[b] != g.prog[a]), 'тот же издатель, другое': lambda b, a: G[b] == same, 'чужие': lambda b, a: (G[b] == alien) & (g.prog[b] != g.prog[a])}.items()}
    out = dict(слов={c.names[p]: int(w[real & (g.prog == p)].sum()) for p in range(c.P)}, доли={c.names[p]: {n: [round(float(w[real & (g.prog == p) & (t >= x)].sum()) / max(1, int(w[real & (g.prog == p)].sum())), 5) for x in TS] for n, t in tops.items()} for p in range(c.P)})
    m = real & (G == app); fp = [float(w[m & (tops['чужие'] >= x)].sum() / max(1, w[m].sum())) for x in TS]; out['ложных у клонов по порогам'] = [round(x, 5) for x in fp]
    t = next((x for x, f in zip(TS, fp) if f <= .01), TS[-1]); out['порог'] = t
    a, b, s = g.mutual(); ok = (a < g.n) & (b < g.n); a, b, s = a[ok], b[ok], s[ok]; al = g.align(a, b) if len(a) else np.zeros((0, 4), np.int32); pairs = []
    key = g.prog[a].astype(np.int64) * g.P + g.prog[b]; order = np.argsort(key, kind='stable'); cut = np.flatnonzero(np.diff(key[order])) + 1
    for q in np.split(order, cut) if len(order) else []:
        A, B = int(g.prog[a[q[0]]]), int(g.prog[b[q[0]]]); row = dict(A=c.names[A], B=c.names[B])
        for x in sorted({t, .7, .5}):
            z = q[(s[q] >= x) & (al[q, 0] >= 0)]
            if len(z): M, X, I, D = (int(v) for v in al[z].sum(0)); row[str(x)] = dict(пар=len(z), слов_A=int(w[a[z]].sum()), слов_B=int(w[b[z]].sum()), совпало=M, заменено=X, вставлено=I, потеряно=D, одинаковых_пар=int((s[z] >= .99999).sum()), слов_A_в_одинаковых=int(w[a[z[s[z] >= .99999]]].sum()))
        pairs.append(row)
    out['взаимно лучшие пары'] = pairs
    # семьи: по порядку (библиотека, потом клоны по дате) функция - копия, если раньше уже была похожая; иначе новый эталон
    rank = np.full(g.P, 10 ** 6); [rank.__setitem__(idx[n], i) for i, n in enumerate(LIBS + APPS) if n in idx]; e = g.e[(g.e['s'] >= t) & (rank[g.prog[g.e['a']]] < 10 ** 6) & (rank[g.prog[g.e['b']]] < 10 ** 6)]; ra, rb = rank[g.prog[e['a']]], rank[g.prog[e['b']]]; e = e[(rb < ra) | ((rb == ra) & (e['b'] < e['a']))]; copy = np.zeros(len(g.prog), bool); copy[e['a']] = True
    out['семьи'] = {n: dict(функций=int((real & (g.prog == idx[n])).sum()), новых=int((real & (g.prog == idx[n]) & ~copy).sum()), слов=int(w[real & (g.prog == idx[n])].sum()), слов_новых=int(w[real & (g.prog == idx[n]) & ~copy].sum())) for n in LIBS + APPS if n in idx}
    return out, tops, t


def genes_by_size(c, g, jobs, t):
    """То же, что by_size, но мера - доля слов функций с похожей (похожесть от t) среди взятых файлов B."""
    out = []; e = g.e[(g.e['s'] >= t) & (g.e['a'] < g.n) & (g.e['b'] < g.n)]; tot = np.bincount(g.prog[:g.n], g.size[:g.n], g.P)
    for n, b, s, d, ok in jobs:
        z = e[(g.prog[e['b']] == b)]; z = z[ok[g.file[z['b']]]]; a = np.unique(z['a']); got = np.bincount(g.prog[a], g.size[a], g.P); out.append(dict(B=n, s=s, проба=d, доля={c.names[p]: round(float(got[p] / max(1, tot[p])), 6) for p in range(c.P) if p != b}))
    return out


GEN = re.compile(r'^[a-z0-9]+_[a-z0-9_]*[a-z0-9]$')


def namesakes(c, g, tops, rng, take=(60, 20, 20)):
    """Функции-тёзки (имя из двух и больше слов) разных клонов с непохожим кодом: сколько их и выборка пар для слепой разметки."""
    idx = {n: k for k, n in enumerate(c.names)}; apps = {idx[n] for n in APPS if n in idx}; libs = {idx[n] for n in LIBS if n in idx}; by = collections.defaultdict(list)
    for i, f in enumerate(g.f):
        if (f[0] in apps or f[0] in libs) and GEN.match(f[4]): by[f[4]].append(i)
    best = {}; m = (g.e['a'] < g.n) & (g.e['b'] < g.n)
    for a, b, s in g.e[m]: best[(int(a), int(b))] = float(s)
    low, words = [], 0; tot = int(sum(g.size[i] for i, f in enumerate(g.f) if f[0] in apps)); rel = tops['библиотека и другие клоны']; alone = with_name = 0
    for i, f in enumerate(g.f):
        if f[0] not in apps: continue
        if rel[i] >= .5: continue
        alone += int(g.size[i]); mates = [j for j in by.get(f[4], ()) if g.prog[j] != f[0]]
        if not mates or len({int(g.prog[j]) for j in by[f[4]]}) > 6: continue
        with_name += int(g.size[i]); mates.sort(key=lambda j: abs(np.log(g.size[j] / g.size[i]))); low.append((i, mates[0]))
    out = dict(слов_функций_клонов=tot, слов_без_похожей=alone, слов_без_похожей_но_с_тёзкой=with_name, пар=len(low)); pick = []
    if low: pick += [('тёзки', *low[q]) for q in rng.choice(len(low), min(take[0], len(low)), replace=False)]
    A = np.array([i for i, f in enumerate(g.f) if f[0] in apps and 50 <= g.size[i] <= 1500])
    while len([p for p in pick if p[0] == 'случайные']) < take[1] and len(A) > 1:
        i, j = rng.choice(A, 2, replace=False)
        if g.prog[i] != g.prog[j] and g.f[i][4] != g.f[j][4]: pick.append(('случайные', int(i), int(j)))
    hi = [(a, b) for (a, b), s in best.items() if .75 <= s < .97 and a < b and g.prog[a] != g.prog[b] and int(g.prog[a]) in apps and int(g.prog[b]) in apps]
    if hi: pick += [('похожие', *hi[q]) for q in rng.choice(len(hi), min(take[2], len(hi)), replace=False)]
    return out, [(k, int(i), int(j)) for k, i, j in pick]


def text_of(c, repo, sha, f):
    """Исходный текст функции f=(программа, файл, начало, конец, имя) - по словам, с примечаниями"""
    src = W.read_files(repo, [f'{sha}:{c.paths[f[1]]}'])[0]; toks = [(m.start(1), m.end(1), m[1]) for m in W.RUST.finditer(src) if m[1] != '\n']; want = f[3] - f[2]
    for i, (_, _, w) in enumerate(toks):
        if w == 'fn' and i + 1 < len(toks) and toks[i + 1][2] == f[4] and i + want <= len(toks) and all((toks[i + q][2] == toks[i + r][2]) == (c.t[f[2] + q] == c.t[f[2] + r]) for q, r in ((0, 1), (want - 1, want - 2), (2, want // 2), (want // 3, want // 2))) and toks[i + want - 1][2] == '}': return src[toks[i][0]:toks[i + want - 1][1]]
    return None


def lock_of(text):
    """[(имя, версия, откуда)] из Cargo.lock"""
    out = []
    for p in tomllib.loads(text).get('package', []):
        s = p.get('source', ''); out.append((p['name'], p['version'], 'свой' if not s else 'crates.io' if 'crates.io' in s else re.sub(r'(\.git)?([?#].*)?$', '', s.split('github.com/')[-1])))
    return out


def crate(a):
    """Слов и строк в пакете crates.io (без испытаний)"""
    name, ver = a
    for k in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(f'https://static.crates.io/crates/{name}/{name}-{ver}.crate', headers={'User-Agent': 'package-line-counter/1'}), timeout=60) as r: b = r.read(); break
        except Exception as x:
            if getattr(x, 'code', 0) in (403, 404): return name, ver, None
            time.sleep(3 * 2 ** k)
    else: return name, ver, None
    n = l = 0
    with tarfile.open(fileobj=io.BytesIO(b), mode='r:gz') as z:
        for m in z:
            p = m.name.split('/', 1)[-1]
            if m.isfile() and p.endswith('.rs') and not W.SKIP.search(p):
                try: t, first, *_ = W.rust(z.extractfile(m).read().decode('utf-8', 'replace'))
                except RecursionError: continue
                n += len(t); l += int(first.sum())
    return name, ver, (n, l)


def bodies(c, repos, pins, pool, sizer=crate):
    """Целая программа: своё + пакеты общей библиотеки + сторонние пакеты по Cargo.lock. Сколько у двух программ одного и того же."""
    text = {n: show(repos[n], pins[n], 'Cargo.lock') for n in APPS + BIG if n in repos}; locks = {n: lock_of(t) for n, t in text.items() if t}; rev = {n: set(re.findall(r'craft-libs(?:\.git)?[^#"]*#([0-9a-f]{12})', t)) for n, t in text.items()}; need = sorted({(a, b) for l in locks.values() for a, b, s in l if s != 'свой' and s not in OWN_LIBS}); size = {(a, b): v for a, b, v in pool.imap_unordered(sizer, need, 8)}
    lib = {}
    for L in LIBS:
        if L not in repos: continue
        k = c.names.index(L); by = collections.Counter(); ln = collections.Counter()
        for f in np.flatnonzero(c.prog == k): d = crate_of(c.paths[f]); by[d] += int(c.flen[f]); ln[d] += int(c.line[c.start[f]:c.start[f] + c.flen[f]].sum())
        for path, _ in W.listing(repos[L], pins[L], lambda p: p.endswith('Cargo.toml')):
            m = re.search(r'^\s*\[package\][^\[]*?^\s*name\s*=\s*"([^"]+)"', show(repos[L], pins[L], path), re.M | re.S)
            if m: d = os.path.dirname(path) or '.'; lib[m[1]] = (by[d], ln[d])
    out = dict(пакетов=len(need), не_найдено=sorted(f'{a} {b}' for (a, b), v in size.items() if v is None)[:80], программы={}, пары=[]); parts = {}
    for n, l in locks.items():
        k = c.names.index(n); own = {('своё', n): (int(c.words[k]), int(c.lines[k]))}; L = {('библиотека', a): lib.get(a, (0, 0)) for a, b, s in l if s in OWN_LIBS}; X = {('пакет', a, b): size[(a, b)] or (0, 0) for a, b, s in l if s != 'свой' and s not in OWN_LIBS}; H = {q: v for q, v in X.items() if not FOREIGN_OS.match(q[1])}; parts[n] = (own, L, X, H)
        out['программы'][n] = dict(своё=own[('своё', n)], ревизии_библиотеки=sorted(rev.get(n, ())), библиотека=[len(L), sum(v[0] for v in L.values()), sum(v[1] for v in L.values())], пакеты=[len(X), sum(v[0] for v in X.values()), sum(v[1] for v in X.values())], пакеты_своей_системы=[len(H), sum(v[0] for v in H.values()), sum(v[1] for v in H.values())])
    for i, a in enumerate(parts):
        for b in list(parts)[i + 1:]:
            r = dict(A=a, B=b)
            for tag, z in (('все', 2), ('своей системы', 3)):
                A, B = parts[a][z], parts[b][z]; same = set(A) & set(B); nameA = {q[1] for q in A}; nameB = {q[1] for q in B}; near = [q for q in A if q[1] in nameB and q not in same]; lb = set(parts[a][1]) & set(parts[b][1])
                r[tag] = dict(те_же_пакеты=[len(same), sum(A[q][1] for q in same)], другая_версия=[len(near), sum(A[q][1] for q in near)], библиотека=[len(lb), sum(parts[a][1][q][1] for q in lb)], всего_A=sum(v[1] for p in (parts[a][0], parts[a][1], A) for v in p.values()), всего_B=sum(v[1] for p in (parts[b][0], parts[b][1], B) for v in p.values()))
            out['пары'].append(r)
    out['наборы'] = {}   # если бы каждая программа носила всё своё с собой - и если каждый пакет хранить один раз
    for tag, names in (('клоны', APPS), ('семь клонов Adobe', ADOBE), ('восемь чужих', BIG)):
        have = [n for n in names if n in parts]; out['наборы'][tag] = {'программ': len(have), **{part: dict(врозь=sum(v[1] for n in have for v in parts[n][z].values()), один_раз=sum({q: v[1] for n in have for q, v in parts[n][z].items()}.values()), штук=len({q for n in have for q in parts[n][z]})) for part, z in (('своё', 0), ('библиотека', 1), ('пакеты', 2), ('пакеты своей системы', 3))}}
    return out


def squeeze(repos, pins, have, sets, d):
    """Второй способ: обычный архиватор (zstd, окно 2 Гб) по тем же файлам: каждую программу отдельно и все вместе."""
    if not shutil.which('zstd'): return None
    def pack(names, tag):
        p = os.path.join(d, tag + '.txt')
        with open(p, 'wb') as o:
            for n in names:
                files = [x for x in W.listing(repos[n], pins[n], lambda q: q.endswith('.rs')) if x[0] in have[n]]
                for s in W.read_files(repos[n], [b for _, b in files]): o.write(s.encode())
        a = os.path.getsize(p); subprocess.run(['zstd', '-q', '-f', '-19', '--long=31', '-T4', p, '-o', p + '.zst'], check=True); z = os.path.getsize(p + '.zst'); os.remove(p); os.remove(p + '.zst'); return [a, z]
    one = {}
    for s in sets.values():
        for n in s:
            if n not in one: one[n] = pack([n], 'one')
    return dict(отдельно=one, вместе={k: pack(s, 'all') for k, s in sets.items()})


def old_eight(tmp, pool, lib):
    """Восемь маленьких программ прошлого опыта (Python, ONION-01) тем же прибором."""
    P = json.load(open(os.path.join(HERE, '..', '..', '2026-12-25_ONION-01', 'programs.json')))['программы']; progs = []
    for n, e in P.items():
        d = os.path.join(tmp, 'small', n)
        if not os.path.isdir(d): subprocess.run(['git', 'clone', '-q', '--no-checkout', e['url'], d], check=True)
        progs.append((n, '', W.program(d, e['commit'], pool, lang='py')[0]))
    c = T.Corpus(progs).index(lib); L, _ = c.other(np.ones(c.nf, bool)); return dict(строк=dict(zip(c.names, c.lines)), слов=dict(zip(c.names, c.words)), доли={n: {m: c.cover(L, k, m) for m in MS} for k, n in enumerate(c.names)}, в_себе={n: {m: c.cover(c.Ls, k, m) for m in MS} for k, n in enumerate(c.names)}, архив=archives(c, list(c.names)))


def pinned():
    """Коммиты снимков - те же, что в разведке"""
    sc = json.load(open(os.path.join(HERE, '..', '..', '..', 'gha_out', 'onion05_scout', 'scout.json'))); return {(e['имя'].split('/')[1] if e['имя'].startswith('storytold/') else e['имя']): e['коммит'] for e in sc['издатель'] + sc['другие'] if 'коммит' in e}


def main(out, tmp):
    t0 = time.time(); log = lambda *a: print(f'{time.time() - t0:7.1f} с', *a, flush=True); os.makedirs(out, exist_ok=True); os.makedirs(tmp, exist_ok=True); rng = np.random.default_rng(5); R = dict(время=time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime()), numpy=np.__version__)
    save = lambda: json.dump(R, open(os.path.join(out, 'count.json'), 'w'), ensure_ascii=False, indent=0, default=lambda o: o.item() if hasattr(o, 'item') else str(o))
    pins = pinned()
    names = LIBS + APPS + SAME + ALIEN; R['снимки'] = {n: pins[n] for n in names}
    with cf.ThreadPoolExecutor(8) as ex: repos = dict(zip(names, ex.map(lambda n: fetch(n, pins[n], os.path.join(tmp, 'git')), names)))
    log('снимки взяты', len(repos)); lib, ne = T.compile_all(os.path.join(tmp, 'bin'))
    with mp.get_context('fork').Pool(4) as pool:
        R['маленькие'] = old_eight(tmp, pool, lib); save(); log('маленькие программы')
        raw = {n: W.program(repos[n], pins[n], pool) for n in names}; log('слова разобраны')
        c = T.Corpus([(n, '', raw[n][0]) for n in names]); R['размеры'] = sizes(c, raw); R['слов всего'] = c.n; save(); log('слов', c.n); c.index(lib); log('указатель повторов построен')
        R['доли'], both, Ls = covers(c, {'библиотека': LIBS, 'другие клоны': APPS, 'тот же издатель, другое': SAME, 'чужие': ALIEN, 'чужие восемь': BIG, 'свои восемь': PEERS}); save(); log('доли')
        ka = [c.names.index(n) for n in APPS]; R['самые длинные общие куски'] = longest(c, ka, np.isin(c.prog, ka + [c.names.index(n) for n in LIBS])); R['где общее'] = places(c, ka, both); R['общее чужих'] = longest(c, ka, np.isin(c.prog, [c.names.index(n) for n in ALIEN]), 30, 40); del both, Ls; save(); log('куски и места')
        R['пары точных повторов'] = matrix(c, LIBS + APPS + SAME + ALIEN); save(); log('пары')
        d = c.nameless().index(lib); R['доли без имён'] = covers(d, {'библиотека': LIBS, 'другие клоны': APPS, 'чужие': ALIEN, 'чужие восемь': BIG, 'свои восемь': PEERS})[0]; del d; save(); log('без имён')
        R['архив'] = {'клоны с библиотекой': archives(c, LIBS + APPS), 'восемь своих': archives(c, PEERS), 'восемь чужих': archives(c, BIG), 'клоны при готовой библиотеке': archives(c, APPS, LIBS)}; save(); log('архив')
        R['размер'], jobs = by_size(c, APPS + BIG + SAME, rng); save(); log('размер')
        F = [f for f in c.fn if f[3] - f[2] >= T.MINW and c.names[f[0]] in ADOBE]; pool_words = c.t[c.t < c.V]; pick = rng.choice(len(F), min(400, len(F)), replace=False); rates = (0, .05, .1, .2, .3, .4, .5); extra = [(f'копия {r}', [T.mutate(rng, c.t[F[i][2]:F[i][3]], r, pool_words) for i in pick]) for r in rates]
        g = T.Genes(c, ne, os.path.join(tmp, 'bin'), extra, K=4); R['поиск похожих'] = g.log; log(g.log.replace('\n', '; ')); pos = {(f[1], f[2]): i for i, f in enumerate(g.f)}; src = np.array([pos[(F[i][1], F[i][2])] for i in pick]); kk, bb, ss = g.best(); ctl = {}
        for r, k in zip(rates, range(c.P, g.P)):
            ids = np.flatnonzero(g.prog == k); key = ids.astype(np.int64) * g.P + g.prog[src]; j = np.searchsorted(kk, key); j[j == len(kk)] = 0; hit = (kk[j] == key) & (ss[j] >= .5); right = hit & (bb[j] == src); M, X, I, D = (int(v) for v in g.align(ids[right], bb[j][right]).sum(0)) if right.any() else (0, 0, 0, 0); ctl[str(r)] = dict(нашлась_похожая=round(float(hit.mean()), 4), нашлась_та_самая=round(float(right.mean()), 4), заменено=round(X / max(1, M + X), 4), вставлено_и_потеряно=round((I + D) / max(1, M + X + I + D), 4), похожесть=round(float(ss[j][right].mean()), 4) if right.any() else None)
        R['вставленные копии'] = ctl; R['функции'], tops, t = genes(c, g, rng); save(); log('функции, порог', t); R['размер, функции'] = genes_by_size(c, g, jobs, t); save()
        R['тёзки'], pick = namesakes(c, g, tops, rng); pairs = []
        for kind, i, j in pick:
            A, B = g.f[i], g.f[j]; ta, tb = (text_of(c, repos[c.names[f[0]]], pins[c.names[f[0]]], f) for f in (A, B))
            if ta and tb: pairs.append(dict(вид=kind, A=dict(где=f'{c.names[A[0]]}:{c.paths[A[1]]}', имя=A[4], слов=int(g.size[i]), текст=ta), B=dict(где=f'{c.names[B[0]]}:{c.paths[B[1]]}', имя=B[4], слов=int(g.size[j]), текст=tb)))
        json.dump(pairs, open(os.path.join(out, 'pairs.json'), 'w'), ensure_ascii=False, indent=0); R['тёзки']['текстов взято'] = [len(pick), len(pairs)]; save(); log('тёзки'); del g, tops, c.sa, c.lcp, c.fr
        R['целые программы'] = bodies(c, repos, pins, pool); save(); log('целые программы')
    have = {n: {f[0] for f in raw[n][0] if not f[6]} for n in LIBS + APPS + BIG}; del raw, c   # архиватору нужна память
    R['обычный архиватор'] = squeeze(repos, pins, have, {'клоны с библиотекой': LIBS + APPS, 'восемь своих': PEERS, 'восемь чужих': BIG}, tmp); R['минут'] = round((time.time() - t0) / 60, 1); save(); log('готово')


if __name__ == '__main__': main(*sys.argv[1:3])
