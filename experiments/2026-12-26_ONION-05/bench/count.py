"""ONION-05: счёт на раннере (меры и правила чтения - PLAN.md). count.py ПАПКА_РЕЗУЛЬТАТА РАБОЧАЯ_ПАПКА
Чужой код только читается как текст: ничего из него не собирается и не запускается."""
import collections, concurrent.futures as cf, hashlib, io, json, multiprocessing as mp, os, re, shutil, subprocess, sys, tarfile, time, tomllib, traceback, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
import tools as T, words as W

# порядок - по дате первого коммита (разведка); первые семь - Photoshop, Illustrator, Premiere, Lightroom, Acrobat, After Effects, InDesign
APPS = 'photocraft vectorcraft filmcraft lightcraft pdfcraft effectcraft designcraft cadcraft deckcraft gridcraft soundcraft wordcraft craft-launcher figcraft loopcraft texturecraft fontcraft stencilcraft craft-anything materialcraft anicraft boxcraft'.split()
ADOBE = APPS[:7]; LIBS = ['craft-libs', 'craft-ai-integrations']; OWN_LIBS = {'storytold/' + x for x in LIBS}; SAME = ['artcraft-services', 'artcraft', 'artcraftx']
BIG = ['zed-industries/zed', 'rerun-io/rerun', 'bevyengine/bevy', 'servo/servo', 'nushell/nushell', 'GraphiteEditor/Graphite', 'FyroxEngine/Fyrox', 'ruffle-rs/ruffle']   # восемь чужих
PEERS = ['vectorcraft', 'photocraft', 'effectcraft', 'designcraft', 'pdfcraft', 'figcraft', 'filmcraft', 'soundcraft']                                                # восемь своих, ближайших к ним по размеру
ALIEN = BIG + ['typst/typst', 'ironcalc/IronCalc', 'lapce/lapce', 'helix-editor/helix', 'gyroflow/gyroflow', 'flxzt/rnote', 'ricosjp/truck']
CAL, CHK = ALIEN[::2], ALIEN[1::2]   # по одной половине чужих выбирается порог похожести, на другой он проверяется
MARKS = ''   # файл с отпечатками общих кусков клонов: их же ищем в сторонних пакетах
MS = (10, 20, 50, 100, 300); TS = [round(.5 + .05 * i, 2) for i in range(11)]; SIZES = [25_000, 50_000, 100_000, 200_000, 400_000, 800_000, 1_600_000, 3_200_000, 6_400_000]
FOREIGN_OS = re.compile(r'^(windows|winapi|winreg|winresource|embed-resource|objc|core-(foundation|graphics|text|media|video|audio)|coreaudio|cocoa|metal|dispatch|block2?$|icrate|security-framework|mach2?$|system-configuration|android|ndk|jni|web-sys|js-sys|wasm|console_error|gloo|hermit|redox|wasi|wit-|r-efi|fuchsia|clipboard-win|schannel|error-code)')


def fetch(name, sha, d):
    """Снимок программы одним коммитом, без истории; большие файлы (картинки) не берутся."""
    p = os.path.join(d, name.replace('/', '__')); url = name if name.startswith('/') or '://' in name else f'https://github.com/{name if "/" in name else "storytold/" + name}.git'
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
    return {n: dict(файлов=int((c.prog == k).sum()), строк=int(c.lines[k]), слов=int(c.words[k]), слов_в_таблицах=int(c.tab[slice(*c.span[k])].sum()), слов_испытаний=int(sum(f[1] for f in raw[n][0])), порождённых_файлов=sum(f[6] for f in raw[n][0]), файлов_испытаний=len(raw[n][1]), функций=sum(1 for f in c.fn if f[0] == k), слов_в_функциях_от_50=int(sum(f[3] - f[2] for f in c.fn if f[0] == k and f[3] - f[2] >= T.MINW)), длиннее_предела=[int(sum(f[3] - f[2] > T.MAXW for f in c.fn if f[0] == k)), int(sum(f[3] - f[2] for f in c.fn if f[0] == k and f[3] - f[2] > T.MAXW))]) for k, n in enumerate(c.names)}


def covers(c, groups):
    """Доля слов программы внутри точных повторов не короче m, найденных в группе (самой программы в ней нет). Возвращает доли и ряд повторов
    «библиотека и другие клоны»; ряды остальных групп не хранятся: на 120 миллионов слов каждый занимает полгигабайта."""
    a, b, both = 'библиотека', 'другие клоны', 'библиотека и другие клоны'; keep = {}; out = {n: {} for n in c.names}; code = {n: {} for n in c.names}
    def note(g, L):
        for k, n in enumerate(c.names): out[n][g] = {m: c.cover(L, k, m) for m in MS}; code[n][g] = c.cover_code(L, k, 50)
    def one(g):
        L, _ = c.other(np.isin(c.prog, [c.names.index(x) for x in groups[g]])); note(g, L)
        if g in (a, b): keep[g] = L
    note('в себе', c.Ls); T.pmap(one, list(groups), 2); union = None
    if a in keep and b in keep: union = np.maximum(keep.pop(a), keep.pop(b)); note(both, union)
    for n in c.names: out[n]['без таблиц, от 50'] = code[n]
    return out, union


def matrix(c, names, m=50):
    """Доля слов A в повторах от m слов, найденных в B: {B: {A: слов}}"""
    ks = [c.names.index(n) for n in names]
    def one(b): L, _ = c.other(c.prog == b); return {c.names[a]: {q: c.cover(L, a, q) for q in (20, m, 100)} for a in range(c.P) if a != b}
    return dict(zip(names, T.pmap(one, ks, 4)))


def by_size(c, names, rng, draws=2, m=50, sizes=None):
    """Как растёт доля общего с размером второй программы: из B берутся случайные файлы до s слов."""
    jobs = []
    for n in names:
        b = c.names.index(n); fs = np.flatnonzero(c.prog == b)
        for s in sizes or SIZES:
            if s > c.words[b]: break
            for d in range(draws): o = rng.permutation(fs); cs = np.cumsum(c.flen[o]); ok = np.zeros(c.nf, bool); ok[o[:np.searchsorted(cs, s) + 1]] = True; jobs.append((n, b, s, d, ok))
    def one(j):
        n, b, s, d, ok = j; L, _ = c.other(ok); part = lambda q: {c.names[a]: round(c.cover(L, a, q) / max(1, c.words[a]), 6) for a in range(c.P) if a != b}; return dict(B=n, s=s, проба=d, слов=int(c.flen[ok].sum()), доля=part(m), доля20=part(20))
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


def spread(c, ks, L, m=50):
    """Сколько слов клонов лежит в кусках от m слов, которые есть хотя бы у q клонов (q = 1 - кусок общий с одной библиотекой)."""
    g = np.cumsum(c.lcp < m, dtype=np.int32); r = np.flatnonzero(np.isin(c.prog[c.fr], ks) & (L[c.sa] >= m)); pr = c.prog[c.fr[r]]; key = np.unique(g[r].astype(np.int64) * c.P + pr); grp, n = np.unique(key // c.P, return_counts=True); have = np.zeros(c.n, np.int32); have[c.sa[r]] = n[np.searchsorted(grp, g[r])]; del g
    return {q: sum(c.cover(np.where(have >= q, m, 0).astype(np.int32), k, m) for k in ks) for q in range(1, len(ks) + 1)}


def marks(c, ks, L, path=None, found=None, m=50):
    """Отпечатки общих кусков клонов: записать в файл (path) или посчитать, сколько слов клонов покрыто найденными в пакетах (found)."""
    out, got = [], {}
    for k in ks:
        a, b = c.span[k]; t = c.t[a:b]; h = T.grams(np.where(t < c.V, c.uniq[np.minimum(t, c.V - 1)], -1 - t.astype(np.int64)), m); at = np.flatnonzero(L[a:a + len(h)] >= m)
        if found is None: out.append(np.unique(h[at])); continue
        z = np.zeros(c.n, np.int32); z[a + at[np.isin(h[at], found)]] = m; got[c.names[k]] = c.cover(z, k, m)
    if path: np.save(path, np.unique(np.concatenate(out)) if out else np.zeros(0, np.uint64))
    return got


def genes(c, g, rng):
    """Родство функций: есть ли похожая в группе; порог - по чужим программам; взаимно лучшие пары и отличия внутри них."""
    idx = {n: k for k, n in enumerate(c.names)}; grp = np.zeros(g.P, int); lib, app, same, alien = 1, 2, 3, 4
    for names, v in ((LIBS, lib), (APPS, app), (SAME, same), (ALIEN, alien)):
        for n in names:
            if n in idx: grp[idx[n]] = v
    cal = np.zeros(g.P, bool); cal[[idx[n] for n in CAL if n in idx]] = True; G = grp[g.prog]; w = g.size; real = np.arange(len(g.prog)) < g.n; tops = {name: g.top(f) for name, f in {'в себе': lambda b, a: g.prog[b] == g.prog[a], 'библиотека': lambda b, a: (G[b] == lib) & (g.prog[b] != g.prog[a]), 'другие клоны': lambda b, a: (G[b] == app) & (g.prog[b] != g.prog[a]), 'библиотека и другие клоны': lambda b, a: ((G[b] == app) | (G[b] == lib)) & (g.prog[b] != g.prog[a]), 'тот же издатель, другое': lambda b, a: G[b] == same, 'чужие': lambda b, a: (G[b] == alien) & (g.prog[b] != g.prog[a]), 'чужие для порога': lambda b, a: cal[g.prog[b]] & (g.prog[b] != g.prog[a]), 'чужие для проверки': lambda b, a: (G[b] == alien) & ~cal[g.prog[b]] & (g.prog[b] != g.prog[a])}.items()}
    out = dict(слов={c.names[p]: int(w[real & (g.prog == p)].sum()) for p in range(c.P)}, доли={c.names[p]: {n: [round(float(w[real & (g.prog == p) & (t >= x)].sum()) / max(1, int(w[real & (g.prog == p)].sum())), 5) for x in TS] for n, t in tops.items()} for p in range(c.P)})
    m = real & (G == app); fp, chk = ([float(w[m & (tops[q] >= x)].sum() / max(1, w[m].sum())) for x in TS] for q in ('чужие для порога', 'чужие для проверки')); out['ложных у клонов по порогам'] = [round(x, 5) for x in fp]; out['то же на второй половине чужих'] = [round(x, 5) for x in chk]
    t = next((x for x, f in zip(TS, fp) if f <= .01 and x <= .7), .7); out['порог'] = t; out['порог упёрся в 0,7'] = bool(fp[TS.index(t)] > .01); out['длиннее предела'] = [len(g.long), int(sum(g.long))]
    a, b, s = g.mutual(); ok = (a < g.n) & (b < g.n); a, b, s = a[ok], b[ok], s[ok]; al = g.align(a, b) if len(a) else np.zeros((0, 4), np.int32); pairs = []
    key = g.prog[a].astype(np.int64) * g.P + g.prog[b]; order = np.argsort(key, kind='stable'); cut = np.flatnonzero(np.diff(key[order])) + 1
    for q in np.split(order, cut) if len(order) else []:
        A, B = int(g.prog[a[q[0]]]), int(g.prog[b[q[0]]]); row = dict(A=c.names[A], B=c.names[B])
        for x in sorted({t, .7, .5}):
            z = q[(s[q] >= x) & (al[q, 0] >= 0)]
            if len(z): M, X, I, D = (int(v) for v in al[z].sum(0)); row[str(x)] = dict(пар=len(z), слов_A=int(w[a[z]].sum()), слов_B=int(w[b[z]].sum()), совпало=M, заменено=X, вставлено=I, потеряно=D, одинаковых_пар=int((s[z] >= .99999).sum()), слов_A_в_одинаковых=int(w[a[z[s[z] >= .99999]]].sum()))
        pairs.append(row)
    out['взаимно лучшие пары'] = pairs
    # мягче: у функции A есть похожая в B, пусть и не взаимно лучшая (если в программе две одинаковые функции, взаимной окажется одна)
    kk, bb, ss = g.best(); ka = (kk // g.P).astype(np.int64); kp = g.prog[bb]; m = (ss >= t) & (ka < g.n) & (bb < g.n); mat = np.zeros((g.P, g.P)); np.add.at(mat, (g.prog[ka[m]], kp[m]), w[ka[m]]); out['слов с похожей'] = {c.names[p]: {c.names[q]: int(mat[p, q]) for q in range(c.P) if q != p and mat[p, q]} for p in range(c.P)}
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


def namesakes(c, g, tops, rng, take=(60, 20, 20, 20)):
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
    low = list({frozenset(p): p for p in low}.values()); out['разных пар'] = len(low)
    if low: pick += [('тёзки', *low[q]) for q in rng.choice(len(low), min(take[0], len(low)), replace=False)]
    A = np.array([i for i, f in enumerate(g.f) if f[0] in apps and 50 <= g.size[i] <= 1500])
    while len([p for p in pick if p[0] == 'случайные']) < take[1] and len(A) > 1:
        i, j = rng.choice(A, 2, replace=False)
        if g.prog[i] != g.prog[j] and g.f[i][4] != g.f[j][4]: pick.append(('случайные', int(i), int(j)))
    part = collections.defaultdict(list)   # трудный контроль: в именах одно общее слово, тема близкая, а имя другое
    for i, f in enumerate(g.f):
        if f[0] in apps and rel[i] < .5 and GEN.match(f[4]) and g.size[i] <= 1500: [part[x].append(i) for x in set(f[4].split('_')) if len(x) > 3]
    words2 = sorted(x for x, v in part.items() if len({int(g.prog[i]) for i in v}) > 1); near = set()
    for _ in range(4000 if words2 else 0):
        if len(near) >= take[3]: break
        x = words2[rng.integers(len(words2))]; i, j = (int(q) for q in rng.choice(part[x], 2, replace=False))
        if g.prog[i] != g.prog[j] and g.f[i][4] != g.f[j][4] and 1 / 3 < g.size[i] / g.size[j] < 3: near.add((min(i, j), max(i, j)))
    pick += [('одно слово имени', *p) for p in sorted(near)]
    hi = [(a, b) for (a, b), s in best.items() if .75 <= s < .97 and a < b and g.prog[a] != g.prog[b] and int(g.prog[a]) in apps and int(g.prog[b]) in apps]
    if hi: pick += [('похожие', *hi[q]) for q in rng.choice(len(hi), min(take[2], len(hi)), replace=False)]
    return out, [(k, int(i), int(j)) for k, i, j in pick]


def text_of(c, repo, sha, f):
    """Исходный текст функции f=(программа, файл, начало, конец, имя) - по словам, с примечаниями"""
    src = W.read_files(repo, [f'{sha}:{c.paths[f[1]]}'])[0]; toks = [(m.start(1), m.end(1), m[1]) for m in W.RUST.finditer(src + '\n') if m[1] != '\n']; want = f[3] - f[2]
    for i, (_, _, w) in enumerate(toks):
        if w == 'fn' and i + 1 < len(toks) and toks[i + 1][2] == f[4] and i + want <= len(toks) and all((toks[i + q][2] == toks[i + r][2]) == (c.t[f[2] + q] == c.t[f[2] + r]) for q, r in ((0, 1), (want - 1, want - 2), (2, want // 2), (want // 3, want // 2))) and toks[i + want - 1][2] == '}': return src[toks[i][0]:toks[i + want - 1][1]]
    return None


def lock_of(text):
    """[(имя, версия, откуда, ревизия)] из Cargo.lock. Откуда: 'свой', 'crates.io' или хранилище git."""
    out = []
    for p in tomllib.loads(text).get('package', []):
        s = p.get('source', ''); git = s.startswith('git+'); u = re.sub(r'(\.git)?([?#].*)?$', '', s[4:]) if git else ''
        out.append((p['name'], p['version'], 'свой' if not s else u.split('github.com/')[-1] if git else 'crates.io', s.rsplit('#', 1)[-1] if git and '#' in s else ''))
    return out


def crate(a):
    """Пакет crates.io: слов, строк, строк в порождённых файлах (в счёт не входят) - без испытаний - и какие общие куски клонов в нём есть"""
    name, ver = a
    for k in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(f'https://static.crates.io/crates/{name}/{name}-{ver}.crate', headers={'User-Agent': 'package-line-counter/1'}), timeout=60) as r: b = r.read(); break
        except Exception as x:
            if getattr(x, 'code', 0) in (403, 404): return name, ver, None, None
            time.sleep(3 * 2 ** k)
    else: return name, ver, None, None
    with tarfile.open(fileobj=io.BytesIO(b), mode='r:gz') as z: src = [z.extractfile(m).read().decode('utf-8', 'replace') for m in z if m.isfile() and m.name.endswith('.rs') and not W.SKIP.search(m.name.split('/', 1)[-1])]
    return name, ver, *measure(src)


def measure(src):
    """([слов, строк, строк порождённых], отпечатки общих кусков клонов, найденные здесь) по текстам файлов"""
    n = l = made = 0; hit = []; want = np.load(MARKS, mmap_mode='r') if MARKS and os.path.exists(MARKS) else None; seen = {}
    for s in src:
        if W.MADE.search(s[:600]): made += s.count('\n'); continue
        try: t, first, *_ = W.rust(s)
        except RecursionError: continue
        n += len(t); l += int(first.sum())
        if want is not None and len(want) and len(t) >= 50:
            h = np.unique(T.grams(np.fromiter((seen[w] if w in seen else seen.setdefault(w, W.code(w, W.KEYS)) for w in t), np.int64, len(t)))); j = np.searchsorted(want, h); j[j == len(want)] = 0; hit.append(h[want[j] == h])
    return (n, l, made), np.unique(np.concatenate(hit)) if hit else None


def packages(repo, rev, pool):
    """{пакет: (отпечаток содержания, слов, строк, вложенная ли это чужая библиотека)} снимка. Файл относится к ближайшей сверху папке с Cargo.toml."""
    files = W.listing(repo, rev, lambda p: p.endswith('.rs') or p.rsplit('/', 1)[-1] == 'Cargo.toml'); toml = [x for x in files if x[0].endswith('Cargo.toml')]; name = {}
    for (p, _), text in zip(toml, W.read_files(repo, [b for _, b in toml])):
        try: x = tomllib.loads(text).get('package', {}).get('name')
        except tomllib.TOMLDecodeError: x = None
        if isinstance(x, str): name[os.path.dirname(p)] = x
    def home(p):
        while p:
            p = os.path.dirname(p)
            if p in name: return p
    body = collections.defaultdict(hashlib.sha1); n, l = collections.Counter(), collections.Counter(); out = {}
    for p, b in files:
        d = home(p)
        if p.endswith('.rs') and d is not None: body[d].update(f'{p[len(d):]} {b}\n'.encode())
    for p, _, w, first, *_ in W.program(repo, rev, pool, skip=W.NOVENDOR)[0]:
        d = home(p)
        if d is not None: n[d] += len(w); l[d] += int(first.sum())
    for d, x in name.items():
        e = (body[d].hexdigest()[:16] if d in body else 'пусто', n[d], l[d], bool(re.search(r'(^|/)(vendor|third[_-]party)/', d + '/')))
        if x not in out or e[2] > out[x][2]: out[x] = e
    return out


def bodies(repos, pins, pool, gitdir, sizer=crate):
    """Программа целиком по Cargo.lock: своё, пакеты общей библиотеки, пакеты других программ издателя, сторонние пакеты. Одинаковый кусок - пакет
    с тем же содержанием (из git) или той же версии (crates.io). Ревизия берётся та, что закреплена в Cargo.lock."""
    text = {n: show(repos[n], pins[n], 'Cargo.lock') for n in APPS + BIG if n in repos}; locks = {n: lock_of(t) for n, t in text.items() if t}; short = lambda w: w.split('/')[1] if w.startswith('storytold/') else w
    src = sorted({(w, r) for l in locks.values() for _, _, w, r in l if w not in ('свой', 'crates.io')}); lost, where, hits, by_hit = [], {}, [], {}
    def take(w):
        got = {}
        for r in (r for x, r in src if x == w):
            try: got[w, r] = fetch(short(w), r, gitdir)
            except RuntimeError: lost.append(f'{w} {r[:12]}')
        return got
    with cf.ThreadPoolExecutor(8) as ex: [where.update(g) for g in ex.map(take, sorted({w for w, _ in src}))]
    inside = {k: packages(p, k[1], pool) for k, p in where.items()}; own = {n: packages(repos[n], pins[n], pool) for n in locks}; size = {}
    for a, b, v, h in pool.imap_unordered(sizer, sorted({(a, b) for l in locks.values() for a, b, w, _ in l if w == 'crates.io'}), 8):
        size[a, b] = v
        if v is None: lost.append(f'{a} {b}')
        if h is not None and len(h): hits.append(h); by_hit[f'{a} {b}'] = len(h)
    P = {}   # программа -> {(имя, содержание или версия): (часть, слов, строк)}
    for n, l in locks.items():
        P[n] = {}
        for a, b, w, r in l:
            if w == 'crates.io': v = size[a, b] or (0, 0, 0); P[n][a, 'v' + b] = ('пакеты', v[0], v[1]); continue
            e = (own[n] if w == 'свой' else inside.get((w, r), {})).get(a)
            if e is None: lost.append(f'{n}: {a} из {w}'); continue
            P[n][a, e[0]] = ('пакеты' if e[3] and w == 'свой' else 'своё' if w == 'свой' else 'библиотека' if w in OWN_LIBS else 'другие программы издателя' if short(w) in APPS + SAME else 'пакеты', e[1], e[2])
    PARTS = ('своё', 'библиотека', 'другие программы издателя', 'пакеты'); lean = {n: {k: v for k, v in p.items() if v[0] != 'пакеты' or not FOREIGN_OS.match(k[0])} for n, p in P.items()}; total = lambda p, q=None: sum(v[2] for v in p.values() if q in (None, v[0]))
    out = dict(пакетов=len(size), не_найдено=sorted(lost)[:120], строк_в_порождённых=sum(v[2] for v in size.values() if v), ревизии={n: {w: sorted({r[:12] for _, _, x, r in l if x == w}) for w in sorted({x for _, _, x, _ in l} - {'свой', 'crates.io'})} for n, l in locks.items()}, программы={}, пары=[], наборы={})
    for n in P: out['программы'][n] = {tag: {q: [sum(v[0] == q for v in p.values()), sum(v[1] for v in p.values() if v[0] == q), total(p, q)] for q in PARTS} for tag, p in (('все', P[n]), ('своей системы', lean[n]))}
    for i, a in enumerate(P):
        for b in list(P)[i + 1:]:
            row = dict(A=a, B=b)
            for tag, z in (('все', P), ('своей системы', lean)):
                A, B = z[a], z[b]; same = set(A) & set(B); nb = {k[0] for k in B}; near = [k for k in A if k[0] in nb and k not in same]; part = lambda k: A[k][0] if k not in B or A[k][0] == B[k][0] else 'другие программы издателя'
                row[tag] = dict(одинаковых={q: sum(A[k][2] for k in same if part(k) == q) for q in PARTS}, другого_выпуска={q: sum(A[k][2] for k in near if A[k][0] == q) for q in PARTS}, пакетов=[len(same), len(near)], всего_A=total(A), всего_B=total(B))
            out['пары'].append(row)
    for tag, names in (('клоны', APPS), ('семь клонов Adobe', ADOBE), ('восемь чужих', BIG)):   # если бы каждая программа носила всё своё с собой - и если каждый пакет хранить один раз
        have = [n for n in names if n in P]; out['наборы'][tag] = {'программ': len(have), **{q: dict(врозь=sum(total(lean[n], q) for n in have), один_раз=sum({k: v[2] for n in have for k, v in lean[n].items() if v[0] == q}.values()), штук=len({k for n in have for k, v in lean[n].items() if v[0] == q})) for q in PARTS}}
    return out, np.unique(np.concatenate(hits)) if hits else np.zeros(0, np.uint64), by_hit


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
    global MARKS
    t0 = time.time(); log = lambda *a: print(f'{time.time() - t0:7.1f} с', *a, flush=True); os.makedirs(out, exist_ok=True); os.makedirs(tmp, exist_ok=True); rng = np.random.default_rng(5); R = dict(время=time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime()), numpy=np.__version__); MARKS = os.path.join(tmp, 'marks.npy')
    save = lambda: json.dump(R, open(os.path.join(out, 'count.json'), 'w'), ensure_ascii=False, indent=0, default=lambda o: o.item() if hasattr(o, 'item') else str(o))

    def step(name, f):
        """Шаг счёта. Ошибка записывается в результат, следующие шаги идут дальше."""
        try: r = f()
        except Exception: r = None; R.setdefault('ошибки', {})[name] = traceback.format_exc()[-1500:]; print(R['ошибки'][name], flush=True)
        save(); log(name); return r

    put = lambda name, f: step(name, lambda: R.__setitem__(name, f()))
    pins = pinned(); names = LIBS + APPS + SAME + ALIEN; R['снимки'] = {n: pins[n] for n in names}; gitdir = os.path.join(tmp, 'git')
    with cf.ThreadPoolExecutor(8) as ex: repos = dict(zip(names, ex.map(lambda n: fetch(n, pins[n], gitdir), names)))
    log('снимки взяты', len(repos)); lib, ne = T.compile_all(os.path.join(tmp, 'bin'))
    with mp.get_context('fork').Pool(4) as pool:
        put('маленькие', lambda: old_eight(tmp, pool, lib)); raw = {n: W.program(repos[n], pins[n], pool) for n in names}; log('слова разобраны')
        c = T.Corpus([(n, '', raw[n][0]) for n in names]); R['размеры'] = sizes(c, raw); have = {n: {f[0] for f in raw[n][0] if not f[6]} for n in LIBS + APPS + BIG}; del raw; R['слов всего'] = c.n; save(); log('слов', c.n); c.index(lib); log('указатель повторов построен')
        ka = [c.names.index(n) for n in APPS]; files = lambda ns: np.isin(c.prog, [c.names.index(n) for n in ns])

        def shares(): R['доли'], u = covers(c, {'библиотека': LIBS, 'другие клоны': APPS, 'тот же издатель, другое': SAME, 'чужие': ALIEN, 'чужие восемь': BIG, 'свои восемь': PEERS}); return u
        both = step('доли', shares); put('самые длинные общие куски', lambda: longest(c, ka, files(APPS + LIBS))); put('общее чужих', lambda: longest(c, ka, files(ALIEN), 30, 40)); put('где общее', lambda: places(c, ka, both))
        put('у скольких клонов', lambda: spread(c, ka, both)); step('отпечатки', lambda: marks(c, ka, both, path=MARKS)); mask = np.packbits(both >= 50) if both is not None else None; del both
        put('пары точных повторов', lambda: matrix(c, LIBS + APPS + SAME + ALIEN)); put('доли без имён', lambda: covers(c.nameless().index(lib), {'библиотека': LIBS, 'другие клоны': APPS, 'чужие': ALIEN, 'чужие восемь': BIG, 'свои восемь': PEERS})[0])
        put('архив', lambda: {'клоны с библиотекой': archives(c, LIBS + APPS), 'восемь своих': archives(c, PEERS), 'восемь чужих': archives(c, BIG), 'клоны при готовой библиотеке': archives(c, APPS, LIBS)})

        def grow(): R['размер'], jobs = by_size(c, APPS + BIG + SAME, rng); return jobs
        jobs = step('размер', grow); del c.sa, c.lcp, c.fr, c.Ls, c.Ss   # дальше повторы не ищутся, память нужна поиску похожих функций

        def kin():
            """Родство функций и проверка прибора: в счёт вставлены копии 400 функций с известной долей правок."""
            F = [f for f in c.fn if T.MINW <= f[3] - f[2] <= T.MAXW and c.names[f[0]] in ADOBE]; pool_words = c.t[c.t < c.V]; pick = rng.choice(len(F), min(400, len(F)), replace=False); rates = (0, .05, .1, .2, .3, .4, .5); extra = [(f'копия {r}', [T.mutate(rng, c.t[F[i][2]:F[i][3]], r, pool_words) for i in pick]) for r in rates]
            g = T.Genes(c, ne, os.path.join(tmp, 'bin'), extra, K=4); R['поиск похожих'] = g.log; log(g.log.replace('\n', '; ')); pos = {(f[1], f[2]): i for i, f in enumerate(g.f)}; src = np.array([pos[(F[i][1], F[i][2])] for i in pick]); kk, bb, ss = g.best(); ctl = {}
            for r, k in zip(rates, range(c.P, g.P)):
                ids = np.flatnonzero(g.prog == k); key = ids.astype(np.int64) * g.P + g.prog[src]; j = np.searchsorted(kk, key); j[j == len(kk)] = 0; hit = (kk[j] == key) & (ss[j] >= .5); right = hit & (bb[j] == src); M, X, I, D = (int(v) for v in g.align(ids[right], bb[j][right]).sum(0)) if right.any() else (0, 0, 0, 0); ctl[str(r)] = dict(нашлась_похожая=round(float(hit.mean()), 4), нашлась_та_самая=round(float(right.mean()), 4), заменено=round(X / max(1, M + X), 4), вставлено_и_потеряно=round((I + D) / max(1, M + X + I + D), 4), похожесть=round(float(ss[j][right].mean()), 4) if right.any() else None)
            R['вставленные копии'] = ctl; R['функции'], tops, t = genes(c, g, rng); log('порог', t); R['размер, функции'] = genes_by_size(c, g, jobs, t); return g, tops

        def twins(g, tops):
            R['тёзки'], pick = namesakes(c, g, tops, rng); pairs = []
            for kind, i, j in pick:
                A, B = g.f[i], g.f[j]; ta, tb = (text_of(c, repos[c.names[f[0]]], pins[c.names[f[0]]], f) for f in (A, B))
                if ta and tb: pairs.append(dict(вид=kind, A=dict(где=f'{c.names[A[0]]}:{c.paths[A[1]]}', имя=A[4], слов=int(g.size[i]), текст=ta), B=dict(где=f'{c.names[B[0]]}:{c.paths[B[1]]}', имя=B[4], слов=int(g.size[j]), текст=tb)))
            json.dump(pairs, open(os.path.join(out, 'pairs.json'), 'w'), ensure_ascii=False, indent=0); R['тёзки']['текстов взято'] = [len(pick), len(pairs)]
        got = step('функции', kin); step('тёзки', lambda: twins(*got)); del got

        def entire():
            R['целые программы'], found, hits = bodies(repos, pins, pool, gitdir); save(); L = np.where(np.unpackbits(mask)[:c.n] > 0, 50, 0).astype(np.int32); R['общее есть в сторонних пакетах'] = dict(слов=marks(c, ka, L, found=found), пакеты=dict(sorted(hits.items(), key=lambda x: -x[1])[:40]))
        step('целые программы', entire)
    del c   # архиватору нужна память
    put('обычный архиватор', lambda: squeeze(repos, pins, have, {'клоны с библиотекой': LIBS + APPS, 'восемь своих': PEERS, 'восемь чужих': BIG}, tmp)); R['минут'] = round((time.time() - t0) / 60, 1); save(); log('готово, шагов с ошибкой:', len(R.get('ошибки', {}))); return len(R.get('ошибки', {}))


if __name__ == '__main__': sys.exit(1 if main(*sys.argv[1:3]) else 0)
