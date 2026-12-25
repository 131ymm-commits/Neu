#!/usr/bin/env python3
"""ONION-00B: мутанты. Каждая строка - одна порча счёта или разбора; проверка обязана её заметить. Вызов: mutants.py. Код 1, если кто-то выжил.
Сняты три порчи, не меняющие ответа на верных данных: --diff-merges при --first-parent git подразумевает сам; сторож строки «+» на верном выводе git молчит; число повторов на живых при отборе по всем меняет только ширину шума."""
import concurrent.futures as cf, os, shutil, subprocess, sys, tempfile
D = os.path.dirname(os.path.abspath(__file__))
H = [("todo += P[x][1:] if x == h else P[x]", "todo += P[x][1:]"), ("todo += P[x][1:] if x == h else P[x]", "pass"), ("f'--before={ts(when) - 1}'", "f'--before={ts(when) + 200000}'"), ("'-1', '--first-parent', f'--before", "'-1', f'--before"), ("'--topo-order', '--no-merges'", "'--topo-order'"), ("'-p', '-U0', '-M',", "'-p', '-U0', '--no-renames',"),
     ("or b'\\0' in body[s][:8000]", ""), ("if lib or any(x in VENDOR for x in d): return 'vendor'", "if lib: return 'vendor'"), ("lib = bool(LIBFILE.match(name))", "lib = False"), ("lib = bool(LIBPKG.match('/'.join(d[d.index(r) + 1:]) + '/'))", "lib = False"), ("if any(x in GEN for x in d) or GENFILE.search(name) or path in gen: return 'gen'", ""), ("or path in gen: return 'gen'", ": return 'gen'"), ("any(TESTDIR.search(x) for x in d) or ", ""), (" or TESTFILE.search(name)", ""),
     ("d = d[:d.index(r)]; break", "break"), ("if any(x in DOCS for x in d): return 'docs'", ""), ("mv = sum(min(v, sr[l]) for l, v in sa.items())", "mv = 0"), ("if b[:2] > a[:2]", "if b > a"), ("if b[:2] > a[:2]", "if b[:2] != a[:2]"), ("if s not in sym0: first", "if True: first"),
     ("hits[i if i in bc else -1, w]", "hits[-1, w]"), ("elif 'version' in n and not OWNVER.match(n)", "elif 'version' in n"), ("k, v = canon(k), vt(v)", "k, v = k, vt(v)"), ("o[k] = max(v, o.get(k, v))", "o[k] = min(v, o.get(k, v))"), ("full = lambda l: bool(l.strip())", "full = lambda l: True"),
     ("AI = re.compile(r'^\\W*(co-", "AI = re.compile(r'.*(co-"), ("not re.search(r'KEY|TOKEN|SECRET|PASSWORD|^GIT_CONFIG', k, re.I)", "not k.startswith('GIT_CONFIG')"), ("[] if root2(n) in inner['pk'] or any(", "[] if any("), ("(c['t'] - ts(t0)) // 86400", "(c['t'] - ts(t0)) // 8640"),
     ("(^gradlew|", "(^gradlewx|"), ("any(GENHEAD.search(x) for x in [x for x in t[:12] if full(x)][:5])", "False"), ("'--first-parent', '--diff-merges=first-parent', '--format='", "'--no-merges', '--format='"),
     ("if abs(ns - allown) > TOL * ns: raise", "if False: raise"), ("расхождение=allown - ns", "расхождение=0"), ("t_base=when(base)", "t_base=when(head)"), ("re.sub(r'\\S*@\\S+', '',", "re.sub(r'x^', '',"), ("if titles and c['own']:", "if titles:"), ("h=e[3][:12]", "h=e[3][20:32]"), ("if p is None: continue", "if p is None: break"), ("lo <= L0.get('own', 0) <= hi", "lo < L0.get('own', 0) < hi"), ("last_before(repo, y)", "head"), ("newin[p].add(s)", "newin['x'].add(s)"), ("n > c['bn']", "n < c['bn']"), ("c['rem'] += sum(map(full, rem))", "c['rem'] += 0"),
     ("if line.startswith(b'\\\\'): line = f.readline()\n            for k", "for k"), ("SDKKEY[m[1].lower()]] = m[2]", "SDKKEY[m[1].lower()]] = '1'"), ("- {'std', 'core', 'alloc'}", ""), ("var.get(q[1], '') if q else v", "v"),
     ("sc[base]['gen'] | sc[head]['gen']", "sc[head]['gen']"), ("sc[base]['extra'] | sc[head]['extra']", "sc[base]['extra']"), ("if not base: raise ValueError", "if False: raise ValueError"), ("w = tuple(sorted({j for q in set(re.findall(r'\\w+', l)) for j in nm.get(q, ())}))", "w = (0,)"), ("any('.'.join(s[:k]) in inner['decl'] for k in range(2, len(s) + bool(m[3])))", "False"), ("inner['decl'] for k in range(2, len(s) + bool(m[3])))", "inner['decl'] for k in range(2, len(s)))"),
     ("'diff.context=0'", "'diff.context=3'"), ("two = f[4][:1] in b'RC'", "two = False"), ("if n > MAX_BLOB for p in allb[s]", "if False for p in allb[s]"), ("for again in (0, 1):", "for again in (0,):"), ("if b is not None and made(", "if False and made("), ("[x for x in t[:12] if full(x)][:5])          #", "t)          #")]
RUN = [("t0=H.YEARS[j], years=H.YEARS[j:]", "t0=H.YEARS[j], years=H.YEARS"), ("t0=H.YEARS[j], years", "t0=H.T0, years"), ("окно_лет=3 - j", "окно_лет=3"), ("            if j == 2: raise\n", "            raise\n")]
A = [("k in ['/'.join(r['url'].lower()", "k in ['/'.join(r['url']"), ("+ (r.get('roots') or [])", ""), ("if s < MIN_S", "if s <= MIN_S"), ("r['kind'] == 'cli' and s > MAX_CLI", "s > MAX_CLI"), ("r['kind'] == 'cli' and s > MAX_CLI", "False"), ("return bool(r['живая']) if r['kind'] == 'android' else r['t_head'] >= LIVE_FROM", "return bool(r['живая'])"),
     ("YEAR_ENDS = [366, 731]", "YEAR_ENDS = [365, 730]"), ("np.maximum(a, x) < np.minimum(b, y)", "np.maximum(a, x) <= np.minimum(b, y)"), ("if own[i][w[c]] > 0: by[k]", "if True: by[k]"), ("lambda r: [c[7] for c in r['commits']]", "lambda r: range(len(r['commits']))"), ("(gs & ~V[:, at])", "gs"), ("(Q | s.had[np.ix_(pool, loc)])", "Q"), ("[:, :MATES]; n = len(own)", "[:, :1]; n = len(own)"),
     ("fam[i] not in seen: seen.add", "True: seen.add"), ("x[2] < LO for x in top", "x[0] < LO for x in top"), ("return 'закрыт'", "return 'решает цена переваривания'"), ("all(x[2] is not None and x[2] < LO", "any(x[2] is not None and x[2] < LO"), ("all(x[1] is not None and x[1] > HI", "any(x[1] is not None and x[1] > HI"), ("LO, HI, Z = 500, 20_000, 8, 7, 100, 2000, 20261225, 3.0, 13.0, 1.96", "LO, HI, Z = 500, 20_000, 8, 7, 100, 2000, 20261225, 3.0, 13.0, 0.5"),
     ("(n - 1) // 2).argmax(1)", "n // 2).argmax(1)"), ("d = Z * np.log(reps).std(ddof=1)", "d = Z * reps.std(ddof=1)"), ("(3 * a[y == 2].sum(), float(L[2]))", "(a[y == 2].sum(), float(L[2]))"), ("a[a <= S / 2].sum()", "a[a <= S].sum()"),
     ("and not set(R[j]['назначения']) & set(R[i]['назначения'])]", "]"), ("o['версии_или_имена'] += ver", "pass"), ("V[:, c] |= v[pool][D].any(1)", "V[:, c] |= v[pool].any()"), ("live[i] and p in R[i]['наборы']", "p in R[i]['наборы']"), ("fams = lambda I: len({fam[i] for i in I if live[i]})", "fams = lambda I: len(I) + 1"), ("(A + C[:, 5].sum(), S + r['L0'].get('layout', 0))", "(A, S + r['L0'].get('layout', 0))"),
     ("a[y == k].sum(), float(L[k])", "a[y == k].sum(), float(L[0])"), ("P = (M @ num) / (M @ den)", "P = (M @ (num / np.where(den > 0, den, 1))) / M.sum(1)"), ("((V | N) @ a).mean()", "(V @ a).mean()"), ("float(np.median(r[ok]))", "float(np.mean(r[ok]))"), ("float(num[ok].sum() / den[ok].sum())", "float(r[ok].mean())"), ("float(m.sum() / den[u].sum())", "float(x.mean())"), ("verdict(list(out['верх']['все'].values()), [", "verdict(list(out['верх']['новые'].values()), ["),
     ("    if not end: return r['t_base'] >= ALIVE0\n", ""), ("return r['t_base'] >= ALIVE0", "return r['t_base'] > ALIVE0"), ("if lost > .25: return", "if False: return"), ("if all(x[0] < LO for x in top) else", "if any(x[0] < LO for x in top) else"), ("if only: sets = ", "if False: sets = "), ("; lv = [i for i in lv if tongue[i] == only]", ""),
     ("bad / max(1, bad + n)", "bad / max(1, len(All3))"), ("x = 3 / y * a / b", "x = a / b"), ("for k in range(2)) > 0]; y1", "for k in range(3)) > 0]; y1"), ("float(3 / y * a.sum() / b.sum())", "float(a.sum() / b.sum())"), ("[c / v[0] if v[0] else None, c / v[2] if v[2] else None]", "[c / v[0] if v[0] else None, c / v[1] if v[1] else None]"), ("dict(K=[c / v[0]", "dict(K=[v[0] / c"),
     ("x['L1'].get('own', 0) - x['L0']['own'] for", "x['L1'].get('own', 0) for"), ("sum(c[3] for c in x['commits'])", "sum(c[1] for c in x['commits'])"), ("len({fam[i] for i in range(n) if live[i] and p in", "len({fam[i] for i in range(n) if p in"), ("r.get('окно_лет', 3) == 3]; st", "True]; st"), ("status(r) is None and r.get('окно_лет', 3) == 3]; C", "True]; C"), ("if status(r) is None and r.get('окно_лет', 3) == 3]; C", "if r.get('окно_лет', 3) == 3 and not r.get('err')]; C"),
     ("(2.9 - 1) / (1 - 380 / 936)", "2.9 / (1 - 380 / 936)"), ("(1.7 - 1) / (1 - 380 / 936)", "1.7 / (1 - 380 / 936)"), ("study(k, X, rng, True)", "study(k, X, rng)")]

def one(m):
    f, t, a, b = m; W = tempfile.mkdtemp(prefix='mut_')
    try:
        for x in ('hist.py', 'analyze.py', 'run_shard.py', 'test_hist.py', 'test_analyze.py'): shutil.copy(os.path.join(D, x), W)
        s = open(os.path.join(W, f)).read()
        if a not in s: return 'нет такого места'
        if a == b: return None
        open(os.path.join(W, f), 'w').write(s.replace(a, b, 1))
        try: r = subprocess.run([sys.executable, os.path.join(W, t)], capture_output=True, timeout=90, env=dict(os.environ, OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1'))
        except subprocess.TimeoutExpired: return 'пойман'
        return 'ВЫЖИЛ' if r.returncode == 0 else 'пойман'
    finally: shutil.rmtree(W, ignore_errors=True)

if __name__ == '__main__':
    L = [('hist.py', 'test_hist.py', a, b) for a, b in H if a != b] + [('run_shard.py', 'test_hist.py', a, b) for a, b in RUN] + [('analyze.py', 'test_analyze.py', a, b) for a, b in A]
    gone = [(f, a) for f, _, a, _ in L if a not in open(os.path.join(D, f)).read()]        # устаревшие порчи видны сразу, до прогона
    if gone: print('нет такого места:', *gone, sep='\n'); sys.exit(2)
    if '--места' in sys.argv: print('все места на месте:', len(L)); sys.exit()
    with cf.ThreadPoolExecutor(os.cpu_count() or 4) as p: R = list(p.map(one, L))
    bad = [(m, r) for m, r in zip(L, R) if r != 'пойман']; print('мутантов', len(L), '| поймано', len(L) - len(bad))
    for (f, _, a, b), r in bad: print(r, '|', f, '|', a, '->', b)
    sys.exit(bool(bad))
