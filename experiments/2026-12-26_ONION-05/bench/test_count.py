"""ONION-05: проверка счёта на заглушках с заранее известным ответом. python -B test_count.py [ПАПКА]"""
import ctypes as C, json, os, random, re, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
import count as K, tools as T, words as W

bad = []; done = 0


def check(name, ok, *info):
    global done
    done += 1
    if not ok: bad.append(name); print('НЕ СОШЛОСЬ', name, *info)


def common(t, i, j):
    k = 0
    while i + k < len(t) and j + k < len(t) and t[i + k] == t[j + k]: k += 1
    return k


def pieces(lib, n=300):
    """Суффиксный массив и меры повторов против прямого перебора."""
    rnd = random.Random(1); P = T.P; N = C.c_int64
    for trial in range(n):
        p = rnd.randint(1, 4); nf = rnd.randint(p, 7); prog = sorted(list(range(p)) + [rnd.randrange(p) for _ in range(nf - p)]); V = rnd.choice([2, 3, 6]); t, file = [], []
        for f in range(nf): k = rnd.randint(0, 14); t += [rnd.randrange(V) for _ in range(k)] + [V + f]; file += [f] * (k + 1)
        n = len(t); a = np.array(t, np.int32); sa, lcp = np.zeros(n, np.int32), np.zeros(n, np.int32); lib.build(P(a), N(n), V + nf, P(sa), P(lcp)); want = sorted(range(n), key=lambda i: t[i:]); good = list(sa) == want and [int(x) for x in lcp] == [0] + [common(t, want[i - 1], want[i]) for i in range(1, n)]
        fr = np.array(file, np.int32)[sa]; pr = np.array(prog, np.int32); ok = np.array([rnd.random() < .6 for _ in range(nf)], np.uint8); m = rnd.randint(1, 3); L, S, A, B = (np.zeros(n, np.int32) for _ in range(4)); lib.other(P(sa), P(lcp), N(n), P(fr), P(pr), P(ok), m, P(L), P(S)); lib.self(P(sa), P(lcp), N(n), P(fr), P(pr), p, m, P(A), P(B)); cov = np.zeros(n, bool)
        for i in range(n):
            w = max([common(t, i, j) for j in range(n) if ok[file[j]] and prog[file[j]] != prog[file[i]]] or [0]); w *= w >= m; good &= w == L[i] and (not w or (common(t, i, int(S[i])) == w and ok[file[S[i]]] and prog[file[S[i]]] != prog[file[i]]))
            w = max([common(t, i, j) for j in range(i) if prog[file[j]] == prog[file[i]]] or [0]); w *= w >= m; good &= w == A[i] and (not w or (B[i] < i and common(t, i, int(B[i])) == w and prog[file[B[i]]] == prog[file[i]])); cov[i:i + L[i]] |= L[i] >= 2
        bins = np.array([1, 2, 4], np.int32); out = np.zeros(9, np.int64); lib.archive(P(a), P(A), P(B), P(L), P(S), N(0), N(n), m, P(bins), 3, P(out)); good &= lib.cover(P(L), N(0), N(n), 2) == cov.sum() and out[5] == 0 and out[0] + out[3] + out[4] == n and out[6:].sum() == out[3] + out[4]
        if not good: check('повторы против перебора', False, trial, t); return
    check('повторы против перебора', True)


def tables(lib):
    """Одинаковые таблицы чисел дают повтор, но не общий код: счёт без таблиц видит только функцию."""
    rnd = random.Random(5); same, own = func(rnd), [func(rnd), func(rnd)]; tab = 'static T: [u8; 120] = [' + ', '.join(['0', '7'] * 60) + '];\n'; progs = []
    for k in range(2): s = own[k] + tab + same; t, first, fs, *_ = W.rust(s); progs.append((f'p{k}', '', [('src/a.rs', 0, np.array([W.code(w, W.KEYS) for w in t], np.int64), first, fs, [], False)]))
    c = T.Corpus(progs).index(lib); L, _ = c.other(np.ones(c.nf, bool)); n = len(W.rust(same)[0]); m = len(W.rust(tab)[0]); q = 5 + 239 + 2   # после u8: ; 120 ] = [ и числа с запятыми, ] ;
    check('таблицы узнаны', [int(c.tab[a:b].sum()) for a, b in c.span] == [q, q], c.tab.sum(), q); check('повтор без таблиц', c.cover(L, 0, 50) in (n + m, n + m + 1) and c.cover_code(L, 0, 50) - n in range(m - q, m - q + 2) and c.cover(c.Ls, 0, 50) > 200 and c.cover_code(c.Ls, 0, 50) == 0, c.cover(L, 0, 50), c.cover_code(L, 0, 50), n, m, q)


def lev(a, b):
    r = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        d, r[0] = r[0], i
        for j, y in enumerate(b, 1): d, r[j] = r[j], min(d + (x != y), r[j] + 1, r[j - 1] + 1)
    return r[-1]


def name(rnd): return ''.join(rnd.choice('bcdfghklmnprstvz') + rnd.choice('aeiou') for _ in range(rnd.randint(2, 4)))


def func(rnd, title=None):
    """Случайная функция Rust: у двух разных нет общих кусков от 20 слов."""
    v = [name(rnd) for _ in range(6)]; s = []
    for _ in range(rnd.randint(8, 25)):
        a, b, c = (rnd.choice(v) for _ in range(3)); s.append(rnd.choice([f'let {name(rnd)} = {a}.{name(rnd)}({b}, {rnd.randint(2, 999)}); // пояснение', f'if {a} > {rnd.randint(2, 999)} {{ {b}.{name(rnd)}(&{c}); }}', f'for {name(rnd)} in {a}.{name(rnd)}() {{ {b} += {rnd.randint(2, 999)}; }}', f'{a}[{rnd.randint(0, 99)}] = "{name(rnd)}".{name(rnd)}();']))
    return f'fn {title or name(rnd) + "_" + name(rnd)}({v[0]}: &{name(rnd).title()}, {v[1]}: u32) -> {name(rnd).title()} {{\n    ' + '\n    '.join(s) + f'\n    {v[2]}\n}}\n'


def lexer():
    s = '//! doc\n#![allow(dead_code)]\nuse a::{b, c}; /* x */\n#[cfg(not(test))]\nfn real<\'a, T: Fn(u32) -> [u8; 3]>(x: &\'a str, c: char) -> Option<T> where T: Copy {\n    let q = \'a\'; let z = b\'\\\'\'; let s = "a\\"b // not"; let r = r#"raw " x"#; // c\n    if x == "1" { return None } let m = 1.max(2) + 1.5e-3;\n    fn inner() {} Some(1)\n}\n#[cfg(test)]\nmod tests { use super::*; #[test] fn t() { assert!(true) } }\n#[cfg(test)]\nmod other;\n#[cfg(any(test, feature = "x"))]\npub fn helper() -> u8 { 1 }\ntrait Q { fn decl(&self); fn with(&self) -> u8 { 2 } }\nstruct S { #[cfg(test)] a: u8, b: u8 }\nimpl S { #[inline] pub fn b(&self) -> u8 { self.b } #[tokio::test] async fn z() { 1; } }\nfn last() {}\n'
    t, first, fs, tst, mods = W.rust(s); check('функции разобраны', [f[0] for f in fs] == ['real', 'with', 'b', 'last'], fs); check('испытания сняты', mods == ['other'] and not {'assert', 'helper', 'async', 'tests'} & set(t) and tst > 40, tst, mods)
    check('границы функций', all(t[a] == 'fn' and t[b - 1] == '}' for _, a, b in fs)); check('строки и знаки целиком', {'"a\\"b // not"', 'r#"raw " x"#', "b'\\''", '1.5e-3', "'a"} <= set(t)); check('строк', int(first.sum()) == 12, int(first.sum())); check('виды слов', [W.code(w, W.KEYS) & 3 for w in ('fn', 'foo', "'a", "'x'", "b'\\n'", '"s"', 'r#"q"#', '1.5e-3', '{', 'r#type', 'self')] == [0, 1, 1, 3, 3, 3, 3, 2, 0, 1, 0])
    t, first, fs, *_ = W.python('import a\n\n# c\ndef f(x):\n    """д"""\n    return x + 1\n\nclass C:\n    def g(self): return 2\n'); check('Python', [f[0] for f in fs] == ['f', 'g'] and t[fs[1][1]:fs[1][2]] == ['def', 'g', '(', 'self', ')', ':', 'return', '2'] and int(first.sum()) == 6, fs, int(first.sum()))


def commit(d, files, when='2026-12-01T00:00:00Z'):
    os.makedirs(d, exist_ok=True)
    if not os.path.isdir(os.path.join(d, '.git')): subprocess.run('git init -q -b main . && git config uploadpack.allowanysha1inwant true && git config uploadpack.allowfilter true', shell=True, check=True, cwd=d)
    for p, s in files.items(): os.makedirs(os.path.dirname(os.path.join(d, p)) or d, exist_ok=True); open(os.path.join(d, p), 'w').write(s)
    env = dict(os.environ, GIT_AUTHOR_DATE=when, GIT_COMMITTER_DATE=when); subprocess.run(['git', 'add', '-A'], check=True, cwd=d); subprocess.run(['git', '-c', 'user.name=x', '-c', 'user.email=x@example.org', 'commit', '-q', '-m', 'x'], check=True, cwd=d, env=env); return subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=d, capture_output=True, text=True, check=True).stdout.strip()


def fake_crate(a): return a[0], a[1], (1000, 100) if a[0] != 'gone' else None


LOCK = '\n'.join('[[package]]\nname = "%s"\nversion = "%s"\n%s' % (n, v, f'source = "{s}"\n' if s else '') for n, v, s in (('app', '0.1.0', ''), ('serde', '1.0.0', 'registry+https://github.com/rust-lang/crates.io-index'), ('windows-sys', '0.6.0', 'registry+https://github.com/rust-lang/crates.io-index'), ('%s', '2.0.0', 'registry+https://github.com/rust-lang/crates.io-index'), ('craft-one', '0.1.0', 'git+https://github.com/storytold/craft-libs?rev=abc#' + 'abc' * 13 + 'a')))


def whole(tmp):
    """Вся цепочка на семи выдуманных программах: известно, сколько и где скопировано."""
    rnd = random.Random(7); shared = [func(rnd) for _ in range(30)]; lib_f = [func(rnd) for _ in range(20)]; mut = [func(rnd) for _ in range(20)]
    def change(s, k):   # каждое восьмое имя в теле другое
        r = random.Random(k); head, body = s.split('{', 1); return head + '{' + re.sub(r'\b[a-z]\w*', lambda m: name(r) if m[0] not in W.KEYS and r.random() < .12 else m[0], body)
    def tree(fs, extra=None): f = {f'crates/x/src/f{i // 5}.rs': ''.join(fs[i:i + 5]) for i in range(0, len(fs), 5)}; f['crates/x/src/lib.rs'] = 'mod f0;\n#[cfg(test)]\nmod hidden;\n'; f['crates/x/src/hidden.rs'] = shared[0] + func(rnd); f['tests/t.rs'] = shared[1]; f['vendor/z/src/lib.rs'] = shared[2]; f['crates/x/src/made.rs'] = '// @generated by tool\n' + shared[3]; f.update(extra or {}); return f
    progs = {'lib': tree(lib_f, {'crates/x/Cargo.toml': '[package]\nname = "craft-one"\n'}), 'a': tree(shared + mut + [func(rnd) for _ in range(50)], {'Cargo.lock': LOCK % 'onlya'}), 'b': tree(shared + [change(s, k) for k, s in enumerate(mut)] + lib_f[:10] + [func(rnd) for _ in range(40)], {'Cargo.lock': LOCK % 'gone'}), 'c': tree([func(rnd) for _ in range(100)]), 'same': tree([func(rnd) for _ in range(30)]), 'x': tree([func(rnd) for _ in range(100)], {'Cargo.lock': LOCK % 'onlyx'}), 'y': tree([func(rnd) for _ in range(60)])}
    pins = {n: commit(os.path.join(tmp, 'src', n), f) for n, f in progs.items()}; K.APPS, K.ADOBE, K.LIBS, K.SAME, K.BIG, K.PEERS, K.ALIEN, K.SIZES = ['a', 'b', 'c'], ['a', 'b'], ['lib'], ['same'], ['x', 'y'], ['a', 'b'], ['x', 'y'], [2000, 8000, 20000]
    real, K.fetch = K.fetch, lambda n, sha, d: real(os.path.join(tmp, 'src', n), sha, d); K.pinned = lambda: pins; K.old_eight = lambda *a: None; K.bodies.__defaults__ = (fake_crate,); lines0 = K.bodies
    twins = [(W.rust(s)[0], W.rust(change(s, k))[0]) for k, s in enumerate(mut)]; runs = subs = 0
    for x, y in twins:
        subs += sum(p != q for p, q in zip(x, y)); n = 0
        for p, q in list(zip(x, y)) + [(0, 1)]: runs, n = (runs, n + 1) if p == q else (runs + n * (n >= 50), 0)
    out = os.path.join(tmp, 'out'); K.main(out, os.path.join(tmp, 'work')); d = json.load(open(os.path.join(out, 'count.json'))); size = {n: v['слов'] for n, v in d['размеры'].items()}; wl = lambda fs: sum(len(W.rust(s)[0]) for s in fs)
    check('испытания, vendor и порождённое не вошли', size['c'] == wl([progs['c'][f'crates/x/src/f{i}.rs'] for i in range(20)]) + 3, size['c']); check('снят модуль испытаний', d['размеры']['c']['файлов_испытаний'] == 1 and d['размеры']['c']['порождённых_файлов'] == 1, d['размеры']['c'])
    got = d['доли']['b']; want = wl(shared); check('точные копии у другого клона', got['другие клоны']['300'] == want and abs(got['другие клоны']['50'] - want - runs) <= .06 * want, got['другие клоны'], want, runs); want = wl(lib_f[:10]); check('точные копии в библиотеке', abs(got['библиотека']['50'] - want) <= .08 * want, got['библиотека'], want); check('у чужих общего нет', all(d['доли'][n]['чужие']['20'] == 0 and d['доли'][n]['тот же издатель, другое']['20'] == 0 for n in 'abc'), d['доли']['b']['чужие']); check('у c общего нет', d['доли']['c']['библиотека и другие клоны']['20'] == 0)
    p = [x for x in d['функции']['взаимно лучшие пары'] if x['A'] == 'a' and x['B'] == 'b'][0]; t = str(d['функции']['порог']); fp = d['функции']['ложных у клонов по порогам']; i = K.TS.index(d['функции']['порог']); check('порог - первый, где ложных не больше сотой', fp[i] <= .01 and all(x > .01 for x in fp[:i]) and i <= 3, fp); check('взаимно лучшие пары', p[t]['пар'] == 50 and p[t]['одинаковых_пар'] == 30, p); z = p[t]; check('замены внутри пар', all(len(x) == len(y) for x, y in twins) and abs(z['заменено'] - subs) <= .03 * subs and z['вставлено'] + z['потеряно'] <= .03 * subs, z, subs)
    s = d['функции']['семьи']; check('семьи', (s['a']['новых'], s['b']['новых'], s['c']['новых']) == (100, 40, 100), s); m = d['пары точных повторов']; check('пары: общее видно только у a и b', m['a']['b']['50'] > 0 and m['c']['b']['50'] == 0 and m['x']['b']['50'] == 0); a = d['архив']['клоны с библиотекой']['b']; alone, both = T.size(a['сама']['20']), T.size(a['с базой']['20']); want = wl(shared) + wl(lib_f[:10]); check('архив снял копии', .95 * want < alone - both < want + wl(mut), alone, both, want)
    q = {n: [np.mean([r['доля']['b'] for r in d['размер'] if r['B'] == n and r['s'] == x]) for x in K.SIZES] for n in 'ac'}; check('доля растёт с размером второй программы', q['a'][0] < q['a'][1] < q['a'][2] and abs(q['a'][2] / (m['a']['b']['50'] / size['b']) - 20000 / size['a']) < .15 and max(q['c']) == 0, q); h = {n: [np.mean([r['доля']['b'] for r in d['размер, функции'] if r['B'] == n and r['s'] == x]) for x in K.SIZES] for n in 'ac'}; check('то же по функциям', h['a'][0] < h['a'][2] and max(h['c']) < .03, h); w = d['целые программы']; pr = w['пары'][0]; check('библиотека в целой программе', w['программы']['a']['библиотека'] == [1, size['lib'], d['размеры']['lib']['строк']] and w['программы']['a']['ревизии_библиотеки'] == ['abcabcabcabc'] and w['программы']['x']['библиотека'][0] == 1 and pr['все']['библиотека'] == [1, d['размеры']['lib']['строк']], w['программы']); check('целые программы', w['не_найдено'] == ['gone 2.0.0'] and w['программы']['a']['пакеты'][0] == 3 and w['программы']['a']['пакеты_своей_системы'][0] == 2 and pr['все']['те_же_пакеты'] == [2, 200] and pr['своей системы']['те_же_пакеты'] == [1, 100] and w['наборы']['семь клонов Adobe']['пакеты'] == dict(врозь=500, один_раз=300, штук=4), w)
    n0 = d['доли без имён']['b']; check('без имён совпадает не меньше', n0['другие клоны']['50'] >= got['другие клоны']['50'] and n0['чужие']['300'] == 0, n0); prs = json.load(open(os.path.join(out, 'pairs.json'))); check('тексты пар', prs and all(x[y]['текст'].startswith('fn ' + x[y]['имя']) and x[y]['текст'].endswith('}') for x in prs for y in 'AB') and d['тёзки']['текстов взято'][0] == d['тёзки']['текстов взято'][1], len(prs)); check('найденные копии', d['вставленные копии']['0']['нашлась_та_самая'] == 1 and d['вставленные копии']['0.3']['нашлась_та_самая'] > .9, d['вставленные копии'])
    if shutil.which('zstd'): z = d['обычный архиватор']; check('архиватор: вместе меньше, если есть общее', z['вместе']['восемь своих'][1] < .9 * sum(z['отдельно'][n][1] for n in ('a', 'b')) and z['вместе']['восемь чужих'][1] > .95 * sum(z['отдельно'][n][1] for n in ('x', 'y')), z)
    else: print('архиватора zstd нет, его проверка пропущена')


def analysed(tmp):
    """Разбор той же заглушки: правила плана срабатывают так, как известно заранее."""
    import analyze as A
    f = os.path.join(tmp, 'out', 'count.json'); d = json.load(open(f)); lab = os.path.join(tmp, 'labels.json'); json.dump({'ключ': {'1': 'тёзки', '2': 'тёзки', '3': 'случайные', '4': 'тёзки'}, 'читатели': {'a': {'1': 'other_way', '2': 'same', '3': 'different', '4': 'same'}, 'b': {'1': 'other_way', '2': 'same', '3': 'different', '4': 'different'}, 'c': {'1': 'different', '2': 'other_way', '3': 'different', '4': 'other_way'}}}, open(lab, 'w'))
    old = sys.argv; sys.argv = ['x', f, '--labels', lab]; A.main(); sys.argv = old; R = json.load(open(os.path.join(tmp, 'out', 'analysis.json'))); p = R['правило 4']['семь_adobe']; w = d['функции']['слов']
    check('разбор: издатель', R['правило 3']['вывод'] == 'у одного издателя общего намного больше', R['правило 3']); check('разбор: сопоставимо', abs(p['сопоставимо_медиана'] - 2 * 12107 / (w['a'] + w['b'])) < 1e-6 and 0 < p['замен_медиана'] < .02 and R['правило 4']['вывод, свой код'].startswith('внутри сопоставимого'), p); v = R['правило 5']; check('разбор: выигрыш', v['восемь своих']['20']['выигрыш'] > .1 and v['восемь своих']['вывод']['20'] == 'большой' and v['восемь чужих']['20']['выигрыш'] == 0 and v['восемь чужих']['вывод']['20'] == 'малый', v['восемь своих'])
    check('разбор: метки', R['правило 6']['тёзки'] == {'other_way': 1, 'same': 1, 'спор': 1, 'всего': 3} and abs(R['правило 6']['скрытое родство, доля'] - 1 / 3) < 1e-9, R['правило 6']); check('разбор: ранги', abs(A.spearman([1, 2, 3, 4, 5], [2, 1, 4, 3, 5]) - .8) < 1e-9 and abs(A.spearman([1, 2, 2, 3], [1, 2, 2, 9]) - 1) < 1e-9)


def dated(tmp):
    """Две даты: к первой у a и b одно и то же, ко второй общее переехало в библиотеку."""
    import dates as D
    rnd = random.Random(11); com = ''.join(func(rnd) for _ in range(12)); own = {n: ''.join(func(rnd) for _ in range(30)) for n in 'ab'}; src = os.path.join(tmp, 'dated'); lib = ''.join(func(rnd) for _ in range(20))
    for n in 'ab': commit(os.path.join(src, n), {'src/lib.rs': own[n], 'src/com.rs': com}, '2026-10-05T00:00:00Z')
    commit(os.path.join(src, 'lib'), {'src/lib.rs': lib}, '2026-10-05T00:00:00Z'); commit(os.path.join(src, 'lib'), {'src/com.rs': com}, '2026-10-15T00:00:00Z'); commit(os.path.join(src, 'b'), {'src/com.rs': 'pub use craft::*;\n'}, '2026-10-16T00:00:00Z')
    K.LIBS, K.APPS, D.DATES = ['lib'], ['a', 'b', 'c'], ['2026-10-01', '2026-10-10', '2026-10-20']; commit(os.path.join(src, 'c'), {'src/lib.rs': own['a'][:4000]}, '2026-11-20T00:00:00Z'); D.main(os.path.join(tmp, 'dated_out'), os.path.join(tmp, 'dated_work'), lambda n: os.path.join(src, n)); d = json.load(open(os.path.join(tmp, 'dated_out', 'dates.json'))); w = len(W.rust(com)[0])
    a, b = d['2026-10-10']['доли'], d['2026-10-20']['доли']; check('даты: до переезда', a['b']['другие клоны']['50'] == w and a['b']['библиотека']['50'] == 0 and 'c' not in a, a); check('даты: после переезда', b['b']['библиотека']['50'] == 0 and b['a']['библиотека']['50'] == w and b['a']['другие клоны']['50'] == 0 and list(d) == ['2026-10-10', '2026-10-20'], b)


def main(tmp=None):
    own = tmp is None; tmp = tmp or tempfile.mkdtemp(); lib, ne = T.compile_all(os.path.join(tmp, 'bin')); lexer(); pieces(lib); tables(lib); rnd = random.Random(3)
    words = [[rnd.randrange(9) for _ in range(rnd.randint(50, 90))] for _ in range(12)] + [None] * 12; words[12:] = [[rnd.randrange(9) if rnd.random() < .2 else x for x in w if rnd.random() > .1] + [rnd.randrange(9)] * 3 for w in words[:12]]
    f = os.path.join(tmp, 'g.bin'); off = np.r_[0, np.cumsum([len(w) for w in words])].astype(np.int64)
    with open(f, 'wb') as o: np.array([24, 2, off[-1]], np.int64).tofile(o); np.array([0] * 12 + [1] * 12, np.int32).tofile(o); off.tofile(o); np.concatenate(words).astype(np.uint32).tofile(o)
    subprocess.run([ne, 'find', f, f + 'e', '20', '0', '3000', '100'], check=True, capture_output=True); e = np.fromfile(f + 'e', np.dtype([('a', np.int32), ('b', np.int32), ('s', np.float32)])); check('похожесть против прямого счёта', len(e) > 100 and all(abs(s - (1 - lev(words[a], words[b]) / max(len(words[a]), len(words[b])))) < 1e-5 for a, b, s in e.tolist()), len(e))
    np.stack([e['a'], e['b']], 1).tofile(f + 'p'); subprocess.run([ne, 'align', f, f + 'p', f + 'r'], check=True); r = np.fromfile(f + 'r', np.int32).reshape(-1, 4); check('выравнивание', all(m + s + d == len(words[a]) and m + s + i == len(words[b]) and s + i + d == lev(words[a], words[b]) for (a, b, _), (m, s, i, d) in zip(e.tolist(), r.tolist())))
    whole(tmp); analysed(tmp); dated(tmp); print(f'проверок {done}, не сошлось {len(bad)}', *bad)
    if own: shutil.rmtree(tmp)
    return len(bad)


if __name__ == '__main__': sys.exit(1 if main(*sys.argv[1:2]) else 0)
