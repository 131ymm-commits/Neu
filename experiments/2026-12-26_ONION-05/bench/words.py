"""ONION-05: программа -> слова и функции. Слово - одна единица языка (имя, число, строка в кавычках, знак); пробелы и примечания не считаются.
Код испытаний отбрасывается: папки и файлы испытаний, части под #[test] и #[cfg(test)], стенды, чужие вложенные библиотеки (vendor), порождённые файлы.
Чужой код только читается как текст."""
import ast, bisect, io, os, re, subprocess, tokenize
import numpy as np

RUST = re.compile(r'(?:[^\S\n]+|//[^\n]*|/\*.*?\*/)*(\n'                    # пробелы и примечания пропускаются; перевод строки - отдельная метка
                  r'|(?:b|c)?r(\#*)".*?"\2|(?:b|c)?"(?:[^"\\]|\\.)*"'           # строки в кавычках
                  r"|b?'(?:[^'\\\n]|\\(?:x[0-9a-fA-F]{2}|u\{[0-9a-fA-F_]{1,8}\}|.))'|'[A-Za-z_]\w*"   # знак в кавычках; время жизни
                  r'|\d(?:\w|\.(?=\d)|(?<=[eE])[+-](?=\d))*|(?:r\#)?[^\W\d]\w*'  # числа, имена
                  r'|::|->|=>|\.\.=|\.\.\.|\.\.|==|!=|<=|>=|&&|\|\||\+=|-=|\*=|/=|%=|\^=|&=|\|=|[^\s])', re.S)
SKIP = re.compile(r'(^|/)(tests?|benches|examples|fuzz|testdata|fixtures|vendor|third[_-]party|xtask|target|[^/]*-tests?(-[^/]*)?|[^/]*test-?kit|[^/]*test-support)/|(^|/)(tests?|benches|[^/]*_tests?|test_[^/]*|build|conftest)\.(rs|py)$', re.I)
NOVENDOR = re.compile(SKIP.pattern.replace('vendor|third[_-]party|', ''), re.I)   # для пакетов: вложенная чужая библиотека - тоже пакет программы
MADE = re.compile(r'@generated|automatically generated|auto-generated|do not edit', re.I)
ITEM = set('pub fn mod use const static struct enum impl trait type unsafe async extern macro_rules union let'.split())
OPEN, SHUT = '([{', ')]}'
KEYS = set('as async await break const continue crate dyn else enum extern false fn for if impl in let loop match mod move mut pub ref return self Self static struct super trait true type union unsafe use where while'.split())
PYKEYS = set('False None True and as assert async await break class continue def del elif else except finally for from global if import in is lambda nonlocal not or pass raise return try while with yield'.split())


def code(w, keys):
    """Номер слова; два младших разряда - вид: 0 знак или слово языка, 1 имя, 2 число, 3 строка."""
    c, z = w[0], w[-1]; kind = 3 if len(w) > 1 and (z in '"\'' or (z == '#' and '"' in w)) else 2 if c.isdigit() else 1 if (c in "_'" or c.isalpha()) and w not in keys else 0
    return hash(w) & ~3 | kind


def is_test(attr):
    """attr - слова внутри #[...]: относится ли то, что дальше, к испытаниям."""
    if not attr: return False
    if attr[0] == 'cfg':
        for i, w in enumerate(attr):
            if (w == 'test' or (w[0] == '"' and 'test' in w)) and attr[max(0, i - 2):i] != ['not', '('] and not (w[0] == '"' and attr[max(0, i - 4):i - 2] == ['not', '(']): return True
        return False
    return attr[-1] in ('test', 'bench', 'wasm_bindgen_test', 'rstest') or (attr[0] in ('test', 'tokio', 'gpui', 'async_std', 'bench', 'rstest', 'wasm_bindgen_test', 'proptest') and any(w in ('test', 'bench', 'rstest', 'wasm_bindgen_test') for w in attr[:3]))


def rust(src):
    """(слова, начала строк, функции [(имя, начало, конец)], слов испытаний, имена модулей испытаний). Конец не включён."""
    raw = [m[0] for m in RUST.findall(src + '\n')]   # без перевода строки в конце пробелы на краю файла разбирались бы за время 2 в степени их числа
    nl = np.fromiter((t == '\n' for t in raw), bool, len(raw)); start = ~nl & np.r_[True, nl[:-1]] if len(raw) else nl; first = start[~nl]; t = [w for w in raw if w != '\n']; n = len(t)
    pair, st = {}, []
    for i, w in enumerate(t):
        if len(w) == 1:
            if w in OPEN: st.append(i)
            elif w in SHUT:
                k = SHUT.index(w)
                while st and t[st[-1]] != OPEN[k]: st.pop()
                if st: pair[st.pop()] = i
    def item_end(p):
        while p < n and t[p] == '#' and p + 1 < n and t[p + 1] == '[' and p + 1 in pair: p = pair[p + 1] + 1
        a = p; item = p < n and t[p] in ITEM; use = p < n and t[p] in ('use',) or t[p:p + 2] == ['pub', 'use']
        while p < n:
            w = t[p]
            if w == ';': return p + 1, a
            if w in ('{', '(', '['):
                e = pair.get(p); 
                if e is None: return n, a
                if w == '{' and not use: return e + 1, a
                p = e + 1; continue
            if w in ('}', ')', ']'): return p, a
            if w == ',' and not item: return p + 1, a
            p += 1
        return n, a
    drop, funcs, mods, i = [], [], [], 0; marks = [i for i, w in enumerate(t) if w == 'fn' or w == '#']
    for q in marks:
        if q < i: continue
        if t[q] == '#':
            inner = q + 1 < n and t[q + 1] == '!'; b = q + 1 + inner
            if b < n and t[b] == '[' and b in pair:
                if is_test(t[b + 1:pair[b]]):
                    if inner: return [], first[:0], [], n, []
                    e, a = item_end(pair[b] + 1); k = a + (t[a:a + 1] == ['pub']); k = pair[k] + 1 if k > a and k in pair else k   # pub(crate) mod имя;
                    if t[k:k + 1] == ['mod'] and e - k <= 3: mods.append(t[k + 1])
                    drop.append((q, e)); i = e
                else: i = pair[b] + 1
            continue
        if q + 1 >= n or not re.match(r'(r#)?[^\W\d]', t[q + 1]): continue
        p = q + 2
        while p < n and t[p] not in (';', '{', '}'): p = pair.get(p, p) + 1 if t[p] in ('(', '[') else p + 1
        if p < n and t[p] == '{' and p in pair: funcs.append((t[q + 1], q, pair[p] + 1)); i = pair[p] + 1
        else: i = p
    if not drop: return t, first, funcs, 0, mods
    keep = np.ones(n, bool)
    for a, b in drop: keep[a:b] = False
    new = np.r_[0, np.cumsum(keep)]; return [w for w, k in zip(t, keep) if k], first[keep], [(f, int(new[a]), int(new[b])) for f, a, b in funcs], int(n - new[-1]), mods


def python(src):
    """То же для Python: функции и методы верхнего уровня по дереву разбора."""
    t, first, rows, last = [], [], [], 0
    for k in tokenize.generate_tokens(io.StringIO(src).readline):
        if k.type in (tokenize.COMMENT, tokenize.NL, tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT, tokenize.ENDMARKER): continue
        t.append(k.string); first.append(k.start[0] != last); last = k.start[0]; rows.append(k.start[0])
    out = []
    def walk(body):
        for x in body:
            if isinstance(x, (ast.FunctionDef, ast.AsyncFunctionDef)): out.append((x.name, bisect.bisect_left(rows, x.lineno), bisect.bisect_right(rows, x.end_lineno)))
            elif isinstance(x, (ast.ClassDef, ast.If, ast.Try)): walk(x.body + getattr(x, 'orelse', []))
    walk(ast.parse(src).body); return t, np.array(first, bool), out, 0, []


def children(path, mod):
    """Где лежит модуль mod, объявленный в файле path как `mod имя;`."""
    d, f = os.path.split(path); base = d if f in ('lib.rs', 'mod.rs', 'main.rs') else os.path.join(d, f[:-3]); return os.path.join(base, mod + '.rs'), os.path.join(base, mod) + '/'


def read_files(repo, blobs):
    """Тексты по номерам git: один git cat-file на пачку."""
    p = subprocess.Popen(['git', '-C', repo, 'cat-file', '--batch'], stdin=subprocess.PIPE, stdout=subprocess.PIPE); out = []
    for b in blobs:
        p.stdin.write((b + '\n').encode()); p.stdin.flush(); h = p.stdout.readline().split()
        if len(h) < 3: out.append(''); continue
        s = p.stdout.read(int(h[2])); p.stdout.read(1); out.append(s.decode('utf-8', 'replace'))
    p.stdin.close(); p.wait(); return out


def listing(repo, commit, want):
    """[(путь, номер)] файлов снимка, подходящих под want(путь)."""
    r = subprocess.run(['git', '-C', repo, 'ls-tree', '-r', '-z', commit], capture_output=True, check=True).stdout.decode('utf-8', 'replace'); out = []
    for l in r.split('\0'):
        if not l: continue
        meta, path = l.split('\t', 1); mode, kind, sha = meta.split()[:3]
        if kind == 'blob' and mode != '120000' and want(path): out.append((path, sha))
    return out


def chunk(a):
    """Пачка файлов одной программы: [(путь, слов испытаний, слова как числа, начала строк, функции, модули испытаний)]"""
    repo, files, lang = a; out = []
    for (path, _), s in zip(files, read_files(repo, [b for _, b in files])):
        if MADE.search(s[:600]): out.append((path, 0, np.zeros(0, np.int64), np.zeros(0, bool), [], [], True)); continue
        try: t, first, fs, tst, mods = (rust if lang == 'rs' else python)(s)
        except (SyntaxError, tokenize.TokenError, RecursionError): out.append((path, 0, np.zeros(0, np.int64), np.zeros(0, bool), [], [], False)); continue
        seen = {}; keys = KEYS if lang == 'rs' else PYKEYS; out.append((path, tst, np.fromiter((seen[w] if w in seen else seen.setdefault(w, code(w, keys)) for w in t), np.int64, len(t)), first, fs, mods, False))
    return out


def program(repo, commit, pool, inside='', lang='rs', skip=SKIP, part=60):
    """Снимок программы: список файлов как в chunk без испытаний. inside - только эта папка."""
    files = listing(repo, commit, lambda p: p.endswith('.' + lang) and p.startswith(inside) and not skip.search(p[len(inside):])); got = []
    for r in pool.imap_unordered(chunk, [(repo, files[i:i + part], lang) for i in range(0, len(files), part)]): got += r
    dead = set(); dirs = []
    for path, _, _, _, _, mods, _ in got:
        for m in mods: f, d = children(path, m); dead.add(f); dirs.append(d)
    got.sort(key=lambda x: x[0]); dirs = tuple(dirs)
    return [x for x in got if x[0] not in dead and not (dirs and x[0].startswith(dirs))], [x[0] for x in got if x[0] in dead or (dirs and x[0].startswith(dirs))]
