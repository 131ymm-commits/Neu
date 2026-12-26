#!/usr/bin/env python3
"""ONION-00: сколько кода в разных приложениях повторяется. Описательный замер, вердикта нет.
Вызов: analyze.py <рабочая папка> <organs.json> <выход.json> [--dexhash путь] [--perms 200]
Повтор = метод длиной не меньше T единиц байт-кода (единица — 2 байта), чей отпечаток есть хотя бы в одном приложении ДРУГОГО семейства
(семейство — первые два сегмента идентификатора, у io.github.* и подобных — три). Доли — по объёму кода методов не короче T.
Отпечаток B не видит имён (кроме имён платформы), A требует совпадения всех имён. T основное — 16; рядом 8, 32, 64.
Мера «по имени» (M): та же функция — тот же класс, имя и типы; тело может быть другим (другая версия или другая сборка).
Считается только по читаемым приложениям, где переименовано меньше 10 % кода."""
import argparse, collections, json, os, random, subprocess, sys
import numpy as np

REC = np.dtype([('c', '<u4'), ('n', '<u4'), ('a', '<u8'), ('b', '<u8'), ('m', '<u8')])
T0, TS = 16, (8, 16, 32, 64)
HOST = {'github', 'gitlab', 'codeberg', 'bitbucket', 'sourceforge', 'gitea', 'googlecode', 'fdroid'}
SINGLE = {'kotlin', 'okhttp3', 'okio', 'retrofit2', 'retrofit', 'coil', 'coil3', 'timber', 'dagger', 'rx', 'bolts', 'toothpick', 'zxingcpp', 'j$'}
ROOT3 = {'com.google', 'com.squareup', 'com.facebook', 'com.github', 'io.github', 'org.apache', 'org.jetbrains', 'com.mikepenz', 'com.airbnb', 'com.android', 'com.jakewharton',
         'com.fasterxml', 'com.alibaba', 'org.codehaus', 'com.beust', 'com.nostra13', 'com.j256', 'app.cash', 'org.greenrobot', 'com.badlogic', 'com.eclipsesource', 'org.intellij', 'com.google.android'}
LIB, OWN, REN = 0, 1, 2

def family(app_id):
    s = app_id.lower().split('.')
    return '.'.join(s[:3] if len(s) >= 3 and s[1] in HOST else s[:2])

def place(desc, fam):
    """корень пакета и вид: 0 — читаемое не своё, 1 — своё (пакет начинается с семейства), 2 — переименованное обфускатором"""
    s = desc.lstrip('[')[1:].rstrip(';').split('/'); pkg, name = s[:-1], s[-1]
    if not pkg: return ('(без пакета)', REN if len(name) <= 4 else LIB)
    low = [x.lower() for x in pkg]
    if low[:len(fam.split('.'))] == fam.split('.'): return ('(своё)', OWN)
    if pkg[0] in SINGLE: return (pkg[0], LIB)
    if all(len(x) <= 2 for x in pkg): return ('(переименовано)', REN)
    two = '.'.join(pkg[:2])
    if two == 'com.google' and len(pkg) > 2 and pkg[2] == 'android': return ('.'.join(pkg[:4]), LIB)
    return ('.'.join(pkg[:3]) if two in ROOT3 else two, LIB)

def load_all(wd, apps):
    roots, rid = [], {}; A = collections.defaultdict(list)
    for k, r in enumerate(apps):
        rec = np.fromfile(os.path.join(wd, 'h', f"{r['n']}.bin"), REC)
        cls = open(os.path.join(wd, 'h', f"{r['n']}.cls"), encoding='utf-8', errors='replace').read().split('\n')[:-1]
        fam = family(r['id']); cache = {}; cr = np.empty(len(cls), 'u4'); ck = np.empty(len(cls), 'u1')
        for i, d in enumerate(cls):
            key = d.rpartition('/')[0] or d
            if key not in cache:
                ro, kd = place(d, fam)
                if ro not in rid: rid[ro] = len(roots); roots.append(ro)
                cache[key] = (rid[ro], kd)
            cr[i], ck[i] = cache[key]
        A['app'].append(np.full(len(rec), k, 'u2')); A['root'].append(cr[rec['c']]); A['kind'].append(ck[rec['c']]); A['n'].append(rec['n']); A['a'].append(rec['a']); A['b'].append(rec['b']); A['m'].append(rec['m'])
    return {k: np.concatenate(v) for k, v in A.items()}, roots

def groups(h):
    o = np.argsort(h, kind='stable'); hs = h[o]; new = np.ones(len(h), bool); new[1:] = hs[1:] != hs[:-1]
    st = np.flatnonzero(new); g = np.empty(len(h), 'i8'); g[o] = np.cumsum(new) - 1
    return o, st, g

def multi_flag(o, st, fam_row):
    f = fam_row[o]; return np.minimum.reduceat(f, st) != np.maximum.reduceat(f, st)

def share(app, n, flag, N):
    d = np.bincount(app, n, N); return np.divide(np.bincount(app, n * flag, N), d, out=np.full(N, np.nan), where=d > 0)

def q(x):
    x = np.asarray(x, float); x = x[~np.isnan(x)]
    return dict(медиана=round(float(np.median(x)), 4), кв25=round(float(np.quantile(x, .25)), 4), кв75=round(float(np.quantile(x, .75)), 4), мин=round(float(x.min()), 4), макс=round(float(x.max()), 4), n=len(x))

def curve(g, app, n, N, perms, seed, grp=None):
    """доля нового кода у k-го приложения в случайном порядке; внутри приложения каждый метод считается один раз"""
    key, ix = np.unique(g * N + app, return_index=True); ug, ua, un = key // N, (key % N).astype('i8'), n[ix]; new_g = np.r_[True, ug[1:] != ug[:-1]]; st = np.flatnonzero(new_g); gi = np.cumsum(new_g) - 1
    size = np.bincount(ua, un, N); rng = np.random.default_rng(seed); new = np.zeros((perms, N)); siz = np.zeros((perms, N)); beta = []; at = np.zeros((perms, N), bool)
    for p in range(perms):
        order = rng.permutation(N); rank = np.empty(N, 'i8'); rank[order] = np.arange(N); r = rank[ua]; f = r == np.minimum.reduceat(r, st)[gi]
        new[p] = np.bincount(r[f], un[f], N); siz[p] = size[order]
        if grp is not None: at[p] = grp[order]
        V, S = np.cumsum(new[p]), np.cumsum(siz[p]); k0 = min(19, N // 2)
        if N - k0 >= 3: beta.append(np.polyfit(np.log(S[k0:]), np.log(V[k0:]), 1)[0])
    def points(w):
        P = {}
        for lo, hi in ((1, 1), (2, 2), (5, 5), (9, 11), (18, 22), (45, 55), (90, 110), (180, 220), (N - 40, N)):
            if 1 <= lo <= hi <= N and (z := (siz * w)[:, lo - 1:hi].sum()) > 0: P[f'{lo}' if lo == hi else f'{lo}–{hi}'] = round(float((new * w)[:, lo - 1:hi].sum() / z), 4)
        return P
    pts = points(1); by = {} if grp is None else dict(доля_нового_R8=points(at), доля_нового_без_R8=points(~at))
    return dict(доля_нового=pts, показатель_степени=dict(среднее=round(float(np.mean(beta)), 4), sd_по_порядкам=round(float(np.std(beta)), 4)) if beta else None,
                уникальное_к_сумме=round(float(new.sum() / siz.sum()), 4), порядков=perms, **by)

def named(A, T, fam_id, clear, perms, min_fam, r8=None):
    """та же функция по полному имени, только читаемые приложения; сколько у неё разных тел"""
    ids = np.flatnonzero(clear); K = len(ids); to = np.full(len(clear), -1, 'i8'); to[ids] = np.arange(K); s = (A['n'] >= T) & clear[A['app']]
    app, n, body, fam = to[A['app'][s]], A['n'][s].astype(float), A['b'][s], fam_id[ids]; o, st, g = groups(A['m'][s]); dup = multi_flag(o, st, fam[app])[g]
    R = dict(приложений=K, единиц=int(n.sum()), доля_повтора_в_приложении=q(share(app, n, dup, K)), доля_повтора_всего=round(float((n * dup).sum() / n.sum()), 4), кривая_усвоения=curve(g, app, n, K, perms, 20261225, None if r8 is None else r8[ids]))
    _, ix = np.unique(g * K + app, return_index=True); G = len(st); pg, pn, pb = g[ix], n[ix], np.unique(body[ix], return_inverse=True)[1].astype('i8'); nb = int(pb.max()) + 1
    F = int(fam_id.max()) + 1; fams = np.bincount(np.unique(pg * F + fam[app[ix]]) // F, minlength=G)
    gb, cnt = np.unique(pg * nb + pb, return_counts=True); gb //= nb; c = np.bincount(pg, minlength=G); bodies = np.bincount(gb, minlength=G); same = np.bincount(gb, cnt * (cnt - 1), G); w = np.bincount(pg, pn, G) / np.maximum(c, 1)
    k = fams >= min_fam
    R['разные_тела'] = dict(функций=int(k.sum()), в_семействах_не_меньше=min_fam, приложений_на_функцию=q(c[k]), тел_на_функцию=q(bodies[k]), два_приложения_одно_тело=round(float((w[k] * same[k] / (c[k] * (c[k] - 1))).sum() / w[k].sum()), 4)) if k.any() else None
    return R

def level(A, h, T, fam_id, N, roots, organs, full, perms, r8=None):
    s = A['n'] >= T; app, n, root, kind = A['app'][s].astype('i8'), A['n'][s].astype(float), A['root'][s].astype('i8'), A['kind'][s]
    o, st, g = groups(A[h][s]); multi = multi_flag(o, st, fam_id[app]); dup = multi[g]; n_g = n[o][st]
    R = dict(методов=int(s.sum()), единиц=int(n.sum()), доля_повтора_в_приложении=q(share(app, n, dup, N)), доля_повтора_всего=round(float((n * dup).sum() / n.sum()), 4),
             уникального_всего=round(float(n_g.sum() / n.sum()), 4), доля_кода_короче_T=round(float(1 - n.sum() / A['n'].sum()), 4))
    if not full: return R
    R['кривая_усвоения'] = curve(g, app, n, N, perms, 20261225, r8)
    # чьё это: переименованному коду корень даёт самый частый читаемый (не свой) тёзка по отпечатку
    M = len(roots); rd = kind == LIB; key, cnt = np.unique(g[rd] * M + root[rd], return_counts=True); kg, kr = key // M, key % M
    oo = np.lexsort((kr, -cnt, kg)); first = np.r_[True, kg[oo][1:] != kg[oo][:-1]] if len(oo) else np.zeros(0, bool)
    attr = np.full(len(st), -1, 'i8'); attr[kg[oo][first]] = kr[oo][first]; nroots = np.bincount(kg, minlength=len(st))
    fin = np.where(kind == LIB, root, np.where(kind == REN, attr[g], -2))
    # семейства корня считаются только по читаемым строкам: одна короткая совпавшая функция чужой переименованной программы не делает пакет общим
    rf = np.unique(root[rd] * N + fam_id[app[rd]]); nfam = np.bincount(rf // N, minlength=M); common = nfam >= 3
    lib = (fin >= 0) & common[np.maximum(fin, 0)]; rare = (fin >= 0) & ~lib; own = fin == -2; unk = fin == -1
    KINDS = (('общие библиотеки', lib), ('своё', own), ('редкое', rare), ('неопознанное переименованное', unk))
    R['состав'] = {k: dict(всего=round(float((n * f).sum() / n.sum()), 4), в_приложении=q(share(app, n, f, N))) for k, f in KINDS}
    ren = share(app, n, kind == REN, N); clear = ren < .1; ca = clear[app]
    R['состав_читаемых'] = {k: dict(всего=round(float((n * (f & ca)).sum() / (n * ca).sum()), 4), в_приложении=q(share(app, n, f, N)[clear])) for k, f in KINDS} if clear.any() else None
    R['переименовано_в_приложении'] = q(ren); R['читаемых_приложений'] = int(clear.sum())
    on = np.bincount(app, n * own, N); od = np.bincount(app, n * (own & dup), N); has = clear & (on > 0)
    R['своё_в_читаемых'] = dict(приложений=int(has.sum()), доля_своего=q((on / np.bincount(app, n, N))[has]), повтор_своего=q((od / np.maximum(on, 1))[has]), повтор_своего_всего=round(float(od[has].sum() / on[has].sum()), 4)) if has.any() else None
    R['повтор_по_видам'] = {k: round(float((n * (f & dup)).sum() / max((n * f).sum(), 1)), 4) for k, f in (('общие библиотеки', lib), ('своё', own), ('редкое', rare), ('неопознанное переименованное', unk))}
    R['разные_корни_у_одного_отпечатка'] = round(float((n * (dup & (nroots[g] >= 2))).sum() / max((n * dup).sum(), 1)), 4)
    ru = np.bincount(fin[fin >= 0], n[fin >= 0], M); ra = np.unique(fin[fin >= 0] * N + app[fin >= 0]); apps_r = np.bincount(ra // N, minlength=M)
    top = [i for i in np.argsort(-ru)[:40] if ru[i] > 0]
    R['крупнейшие_корни'] = [dict(корень=roots[i], доля_всего_кода=round(float(ru[i] / n.sum()), 4), приложений=int(apps_r[i]), семейств=int(nfam[i])) for i in top]
    U = np.zeros((N, M)); np.add.at(U, (app[fin >= 0], fin[fin >= 0]), n[fin >= 0]); R['органы'] = {}
    for organ, var in organs.items():
        if organ.startswith('_'): continue
        P = {v: U[:, [i for i, r in enumerate(roots) if any(r == p or r.startswith(p + '.') for p in ps)]].sum(1) >= 300 for v, ps in var.items()}
        c = sum(x.astype(int) for x in P.values())
        R['органы'][organ] = dict(реализаций_встретилось=sum(bool(x.any()) for x in P.values()), доля_приложений_хоть_одна=round(float((c >= 1).mean()), 4), доля_приложений_две_и_больше=round(float((c >= 2).mean()), 4),
                                  по_реализациям={v: int(x.sum()) for v, x in sorted(P.items(), key=lambda t: -t[1].sum()) if x.any()})
    R['_для_примеров'] = dict(clear=clear, ren=ren, n=n, dup=dup, lib=lib, rare=rare, unk=unk, mine=own, g=g, app=app, own=own & dup, two=dup & (nroots[g] >= 2), st=st, o=o, hash=A[h][s])
    return R

def steps(A, E, T, fam_id, N, r8):
    """добавлено после данных: из чего складывается повтор (ступени), сколько своего кода в единицах, сборки с R8 и без"""
    app, n, clear, dup = E['app'], E['n'], E['clear'], E['dup']; ca = clear[app]; m = A['m'][A['n'] >= T][ca]; o, st, g = groups(m)
    same = np.zeros(len(app), bool); same[ca] = multi_flag(o, st, fam_id[app[ca]])[g]; left = ~dup & ~same
    L = (('точная копия есть у других', dup), ('та же функция у других, тело другое', ~dup & same), ('общая библиотека, повтора нет', left & E['lib']), ('своё, повтора нет', left & E['mine']), ('прочее', left & ~E['lib'] & ~E['mine']))
    vol = lambda f: np.bincount(app, n * f, N); tot = vol(np.ones(len(app))); kinds = dict(общие_библиотеки=E['lib'], своё=E['mine'], редкое=E['rare'], неопознанное=E['unk']); V = {k: vol(f) for k, f in kinds.items()}; Vd, Vm = vol(dup), vol(same)
    own_m = np.bincount(app, E['mine'], N); R = dict(ступени_в_читаемых={k: dict(всего=round(float((n * (f & ca)).sum() / (n * ca).sum()), 4), в_приложении=q((vol(f) / tot)[clear])) for k, f in L})
    lone = {k: vol(f & ca & ~same) for k, f in kinds.items()}; R['нет_по_имени'] = {}
    for nm, k in (('все', clear), ('R8', clear & r8), ('без R8', clear & ~r8)):
        if k.any(): R['нет_по_имени'][nm] = dict(приложений=int(k.sum()), доля=q((1 - Vm / tot)[k]), всего=round(float((tot - Vm)[k].sum() / tot[k].sum()), 4), единиц=q((tot - Vm)[k]), своё_и_редкое=q(((V['своё'] + V['редкое']) / tot)[k]), **{x: q((v / tot)[k]) for x, v in lone.items()})
    R['своё_в_единицах'] = dict(единиц=q(V['своё'][clear]), методов=q(own_m[clear])); R['по_сборке'] = {}
    for nm, k in (('R8', r8), ('без R8', ~r8), ('R8, читаемые', r8 & clear), ('без R8, читаемые', ~r8 & clear)):
        if k.sum() > 1: R['по_сборке'][nm] = dict(приложений=int(k.sum()), единиц=q(tot[k]), повтор_B=q((Vd / tot)[k]), переименовано=q(E['ren'][k]), **{x: q((v / tot)[k]) for x, v in V.items()}, своё_в_единицах=q(V['своё'][k]))
    rows = [dict(единиц=int(tot[i]), **{x: int(v[i]) for x, v in V.items()}, повтор_B=int(Vd[i]), повтор_M=int(Vm[i]) if clear[i] else None, нет_по_имени={x: int(v[i]) for x, v in lone.items()} if clear[i] else None, методов_своих=int(own_m[i]), переименовано=round(float(E['ren'][i]), 4), читаемое=bool(clear[i]), r8=bool(r8[i])) for i in range(N)]
    return R, rows

def native(apps, fam_id):
    so = collections.defaultdict(set); names = collections.defaultdict(lambda: [0, 0])
    for k, r in enumerate(apps):
        for nm, sz, crc in r['native']: so[(sz, crc)].add(int(fam_id[k])); names[nm][0] += 1; names[nm][1] += sz
    tot = [sum(x[1] for x in r['native']) for r in apps]; dup = [sum(sz for _, sz, crc in r['native'] if len(so[(sz, crc)]) > 1) for r in apps]; h = [i for i, t in enumerate(tot) if t]
    return dict(приложений_с_машинным_кодом=len(h), доля_машинного_в_коде=q([t / (t + r['dex_bytes']) for t, r in zip(tot, apps)]), байт_всего=sum(tot), байт_dex_всего=sum(r['dex_bytes'] for r in apps),
                точный_повтор_файлов=round(sum(dup) / max(sum(tot), 1), 4), частые_имена=[dict(имя=k, приложений=v[0], МБ=round(v[1] / 1e6, 1)) for k, v in sorted(names.items(), key=lambda t: -t[1][1])[:25]])

def examples(R, wd, apps, dx, seed, k=40):
    E = R['_для_примеров']; rng = random.Random(seed); out = {}
    for name, flag in (('повтор_своего_кода', E['own']), ('разные_корни', E['two'])):
        gs = sorted(set(np.unique(E['g'][flag]).tolist())); pickd = rng.sample(gs, min(k, len(gs))); L = {}
        need = collections.defaultdict(list)
        for g in pickd:
            rows = E['o'][E['st'][g]:(E['st'][g + 1] if g + 1 < len(E['st']) else len(E['o']))]; h = f"{int(E['hash'][rows[0]]):016x}"; L[h] = dict(приложений=len(set(E['app'][rows].tolist())), где=[])
            aa = sorted(set(E['app'][rows].tolist())); own_first = sorted(aa, key=lambda a: a not in set(E['app'][rows][flag[rows]].tolist()))
            for a in own_first[:3]: need[a].append(h)
        for a, hs in need.items():
            d = os.path.join(wd, 'dex', str(apps[a]['n'])); f = os.path.join(wd, 'want.txt'); open(f, 'w').write('\n'.join(hs))
            r = subprocess.run([dx, '--find', f] + sorted(os.path.join(d, x) for x in os.listdir(d)), capture_output=True, text=True, errors='replace', check=True)
            best = {}; fam = family(apps[a]['id'])
            for l in r.stdout.splitlines():
                h, nm, u = l.split('\t'); own = place(nm.split('->')[0], fam)[1] == OWN
                if h in L and (h not in best or own > best[h][0]): best[h] = (own, nm, int(u))
            for h, (_, nm, u) in best.items(): L[h]['где'].append(f"{apps[a]['id']}: {nm}"); L[h]['единиц'] = u
        out[name] = list(L.values())
    return out

def run(wd, organs, dx=None, perms=200, min_fam=10):
    allapps = json.load(open(os.path.join(wd, 'apps.json'))); apps = [r for r in allapps if r['ok']]; N = len(apps)
    fams = [family(r['id']) for r in apps]; fi = {f: i for i, f in enumerate(sorted(set(fams)))}; fam_id = np.array([fi[f] for f in fams])
    A, roots = load_all(wd, apps); assert sum(d['methods'] for r in apps for d in r['dex_parsed']) == len(A['n']) and sum(d['units'] for r in apps for d in r['dex_parsed']) == int(A['n'].sum()), 'записи не сошлись с разборщиком'
    out = dict(приложений_взято=len(allapps), приложений_разобрано=N, семейств=len(fi), сбои=[dict(id=r['id'], error=r['error']) for r in allapps if not r['ok']], методов=len(A['n']), единиц=int(A['n'].sum()), T=T0)
    r8 = np.array([r['r8'] for r in apps]) if all('r8' in r for r in apps) else None
    main = level(A, 'b', T0, fam_id, N, roots, organs, True, perms, r8)
    ex = examples(main, wd, apps, dx, 20261225) if dx else None; E = main.pop('_для_примеров'); clear = E['clear']
    out['B'] = main; strict = level(A, 'a', T0, fam_id, N, roots, organs, True, perms); strict.pop('_для_примеров'); out['A'] = {k: strict[k] for k in ('доля_повтора_в_приложении', 'доля_повтора_всего', 'уникального_всего', 'кривая_усвоения')}
    out['по_имени'] = named(A, T0, fam_id, clear, perms, min_fam, r8) if clear.sum() > 1 else None
    if clear.sum() > 1 and r8 is not None:
        out['ступени'], rows = steps(A, E, T0, fam_id, N, r8); out['_по_приложениям'] = [dict(id=r['id'], **x) for r, x in zip(apps, rows)]
    out['чувствительность'] = {f'{h.upper()}, T={T}': level(A, h, T, fam_id, N, roots, organs, False, perms) for h in 'ba' for T in TS if T != T0}
    out['машинный_код'] = native(apps, fam_id)
    out['размеры_МБ'] = {k: q([r[f] / 1e6 for r in apps]) for k, f in (('APK', 'apk_bytes'), ('dex', 'dex_bytes'), ('ресурсы', 'res_bytes'), ('assets', 'assets_bytes'), ('прочее', 'other_bytes'))}
    out['лицензии_выборки'] = dict(collections.Counter(r['license'] or '(нет)' for r in apps).most_common()); out['примеры'] = ex
    return out

if __name__ == '__main__':
    p = argparse.ArgumentParser(); p.add_argument('wd'); p.add_argument('organs'); p.add_argument('out'); p.add_argument('--dexhash'); p.add_argument('--perms', type=int, default=200); a = p.parse_args()
    r = run(a.wd, json.load(open(a.organs)), a.dexhash, a.perms); rows = r.pop('_по_приложениям', None)
    if rows: open(os.path.join(os.path.dirname(os.path.abspath(a.out)), 'per_app.json'), 'w').write('[\n' + ',\n'.join(json.dumps(x, ensure_ascii=False) for x in rows) + '\n]\n')
    json.dump(r, open(a.out, 'w'), ensure_ascii=False, indent=1)
    b = r['B']; print(json.dumps({k: b[k] for k in ('доля_повтора_в_приложении', 'доля_повтора_всего', 'уникального_всего', 'кривая_усвоения', 'состав_читаемых', 'своё_в_читаемых')} | dict(по_имени=r['по_имени']), ensure_ascii=False, indent=1))
