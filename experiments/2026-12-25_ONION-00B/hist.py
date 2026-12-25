#!/usr/bin/env python3
"""ONION-00B, ступень 2: история правок одной программы, переведённая в числа.

Окно: перемены, попавшие в главную ветку с T0 по T1. «До» - последний коммит главной цепочки раньше T0,
«после» - последний раньше T1; считаются обычные коммиты (без слияний), достижимые из «после» и не достижимые из «до».
Мера - непустые строки, добавленные в собственный код (как в 2608.29310: и размер, и правка там в непустых строках).

Ничего из скачанного не исполняется: хранилище берётся «голым» (без рабочей копии), читается командами git.
Имена и адреса авторов правок не читаются и не сохраняются."""
import collections, datetime, json, os, re, shutil, subprocess, sys, threading, time, tomllib

T0, T1 = '2023-12-01T00:00:00Z', '2026-12-01T00:00:00Z'
YEARS = [T0, '2024-12-01T00:00:00Z', '2025-12-01T00:00:00Z', T1]
CLONE_S, LOG_S, MAX_BLOB = 900, 1500, 2_000_000
ts = lambda iso: int(datetime.datetime.fromisoformat(iso.replace('Z', '+00:00')).timestamp())

# ---------------------------------------------------------------- git
def env():
    e = {k: v for k, v in os.environ.items() if not re.search(r'KEY|TOKEN|SECRET|PASSWORD|^GIT_CONFIG', k, re.I)}
    e.update(GIT_TERMINAL_PROMPT='0', GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL='/dev/null', GIT_LFS_SKIP_SMUDGE='1', TZ='UTC', LC_ALL='C.UTF-8')
    return e

OPT = ['-c', 'core.quotePath=false', '-c', 'diff.renameLimit=3000', '-c', 'attr.tree=4b825dc642cb6eb9a060e54bf8d69288fbee4904',      # пометки .gitattributes не читаем: пустое дерево
       '-c', 'diff.context=0']                                       # при нулевом контексте git ищет общие куски чуть иначе; оба счёта обязаны делать это одинаково
def git(repo, *a, timeout=LOG_S, data=None):
    r = subprocess.run(['git', '-C', repo, *OPT, *a], input=data, capture_output=True, timeout=timeout, env=env())
    if r.returncode: raise RuntimeError('git ' + a[0] + ': ' + r.stderr.decode('utf-8', 'replace').strip()[:200])
    return r.stdout

def clone(url, dst):
    shutil.rmtree(dst, ignore_errors=True)
    r = subprocess.run(['git', 'clone', '--quiet', '--bare', '--single-branch', '--no-tags', url, dst], capture_output=True, timeout=CLONE_S, env=env())
    if r.returncode: raise RuntimeError('clone: ' + r.stderr.decode('utf-8', 'replace').strip()[:200])

def last_before(repo, when):
    return git(repo, 'rev-list', '-1', '--first-parent', f'--before={ts(when) - 1}', 'HEAD').decode().strip() or None

# ---------------------------------------------------------------- какой это файл
LANG = {'.kt': 'jvm', '.java': 'jvm', '.dart': 'dart', '.js': 'js', '.jsx': 'js', '.mjs': 'js', '.cjs': 'js', '.ts': 'js', '.tsx': 'js', '.vue': 'js', '.svelte': 'js',
        '.c': 'c', '.h': 'c', '.cc': 'c', '.cpp': 'c', '.cxx': 'c', '.hpp': 'c', '.hh': 'c', '.rs': 'rust', '.go': 'go', '.py': 'py', '.rb': 'rb',
        '.sh': 'other', '.bash': 'other', '.zsh': 'other', '.fish': 'other', '.lua': 'other', '.swift': 'other', '.m': 'other', '.mm': 'other', '.cs': 'other', '.scala': 'other',
        '.php': 'other', '.ex': 'other', '.exs': 'other', '.hs': 'other', '.ml': 'other', '.nim': 'other', '.zig': 'other', '.cr': 'other', '.d': 'other', '.v': 'other',
        '.pl': 'other', '.pm': 'other', '.awk': 'other', '.clj': 'other', '.gleam': 'other', '.odin': 'other', '.jl': 'other', '.groovy': 'other'}
VENDOR = set('vendor vendors third_party third-party thirdparty 3rdparty 3rd-party external externals extern node_modules bundled deps pods carthage godeps .yarn'.split())
GEN = set('generated gen autogen _generated build dist out target .dart_tool .gradle'.split())
DOCS = set('docs doc example examples sample samples demo demos website site .github .ci ci hack scripts fastlane'.split())
TESTDIR = re.compile(r'^((android|common|jvm|js|ios|native|shared|unit|integration|instrumentation|functional)?[-_]?tests?|androidtest\w+|test(debug|release|foss|full|ing|[-_]?(data|fixtures?|utils?|helpers?|driver))|__tests__|specs?|e2e|fixtures?|benches|benchmarks?)$')
TESTFILE = re.compile(r'(_test\.(go|py|dart|rs|c|cc|cpp)|^test_.*\.py|(Test|Tests|IT)\.(kt|java)|\.(test|spec)\.(js|jsx|ts|tsx|mjs)|_spec\.rb)$')
GENFILE = re.compile(r'(^gradlew|^mvnw|^configure|^ltmain\.sh|^config\.(guess|sub)|^install-sh|^depcomp|^missing|\.g\.dart|\.freezed\.dart|\.gr\.dart|\.mocks\.dart|\.pb\.(go|cc|h|dart)|\.pbjson\.dart|\.pbenum\.dart|_pb2(_grpc)?\.py|\.min\.js|\.bundle\.js|[_.]generated\.\w+|^zz_generated.*|^bindata\.go|^BuildConfig\.java|^R\.java|_string\.go|\.(gen|config|tailor|chopper|swagger|mapper)\.dart|^(app_)?localizations(_[a-z]{2,3}(_[A-Z]\w+)?)?\.dart|^messages_(all|[a-z]{2,3}(_\w+)?)\.dart)$')
# чужое, вложенное поштучно: ходовые библиотеки одним файлом и пакеты библиотек внутри своего корня исходников
LIBFILE = re.compile(r'^(sqlite3(ext)?\.[ch]|stb_\w+\.h|miniz\.[ch]|cJSON\.[ch]|lodepng\.(c|cpp|h)|uthash\.h|khash\.h|xxhash\.[ch]|json\.hpp|catch(_amalgamated)?\.(hpp|cpp)|doctest\.h|httplib\.h|linenoise\.[ch]|(jquery|bootstrap|highlight|d3|three|hls|mermaid|katex|marked|moment|lodash|vue|react)([-.][\w.\-]*)?\.js)$')
LIBPKG = re.compile(r'^(android/support|androidx|javax|kotlin|okhttp3|okio|retrofit2|junit|org/(apache|bouncycastle|spongycastle|json|jsoup|slf4j|hamcrest|junit|xmlpull|kxml2)|com/(squareup|bumptech|fasterxml)|com/google/(zxing|common|gson|protobuf|crypto|android/(exoplayer2|flexbox|material))|io/reactivex|net/sqlcipher)/')
GENHEAD = re.compile(r'webpackBootstrap|auto-?generated|automatically generated|generated (by|from|code|file|with|using)|code generated|do not (edit|modify)', re.I)
LAYOUT = re.compile(r'(^|/)res/(layout|menu|navigation)[^/]*/[^/]+\.xml$')
BUILD = re.compile(r'(^|/)([\w.\-]*\.gradle(\.kts)?|[\w.\-]+\.gradle|gradle\.properties|[\w.\-]+\.versions\.toml|package\.json|pubspec\.yaml|Cargo\.toml|go\.mod|pyproject\.toml|requirements[\w.\-]*\.txt)$')
SPEC = ['*' + e for e in LANG] + [f':(glob)**/res/{x}*/**' for x in ('layout', 'menu', 'navigation')] + ['*.gradle', '*.gradle.kts', '*gradle.properties', '*.versions.toml', '*package.json', '*pubspec.yaml', '*Cargo.toml', '*go.mod', '*pyproject.toml', '*requirements*.txt']

def kind(path, gen=(), extra=()):
    """own - собственный код; test, gen, vendor, docs - не он; layout - разметка экранов; build - файл сборки; None - не код"""
    p = path.split('/'); name = p[-1]
    if BUILD.search(path): return 'build' if not (VENDOR | {'node_modules'}) & {x.lower() for x in p[:-1]} else None
    if LAYOUT.search(path): return 'layout'
    ext = os.path.splitext(name)[1]
    if ext not in LANG and path not in extra: return None
    d = [x.lower() for x in p[:-1]]; lib = bool(LIBFILE.match(name))
    if LANG.get(ext) == 'jvm':        # имена пакетов не судим: смотрим только папки до корня исходников
        for r in ('java', 'kotlin'):
            if r in d: lib = bool(LIBPKG.match('/'.join(d[d.index(r) + 1:]) + '/')); d = d[:d.index(r)]; break
    if any(x in ('buildsrc', 'build-logic', 'buildlogic') for x in d): return 'build' if BUILD.search(path) else None
    if lib or any(x in VENDOR for x in d): return 'vendor'
    if any(x in GEN for x in d) or GENFILE.search(name) or path in gen: return 'gen'
    if any(TESTDIR.search(x) for x in d) or TESTFILE.search(name): return 'test'
    if any(x in DOCS for x in d): return 'docs'
    return 'own'

# ---------------------------------------------------------------- внешние имена (импорты)
JVM = re.compile(r'^\s*import\s+(static\s+)?([\w.]+?)(\.\*)?\s*(?:as\s+(\w+))?\s*;?\s*(?://.*)?$'); PKG = re.compile(r'^\s*package\s+([\w.]+)')
WIDE1 = {'androidx', 'android', 'java', 'javax', 'kotlin', 'kotlinx', 'dagger', 'okhttp3', 'okio', 'retrofit2', 'coil', 'coil3', 'dalvik', 'org.json', 'org.w3c', 'org.xml', 'com.google', 'com.android'}
HOSTPKG = {'com.github', 'io.github', 'com.gitlab', 'io.gitlab', 'org.codeberg', 'com.codeberg', 'eu.codeberg', 'page.codeberg'}
def root2(name):
    s = name.split('.'); k = '.'.join(s[:2])
    return '.'.join(s[:3]) if k in HOSTPKG and len(s) > 2 else k
def is_platform(name):
    s = name.split('.'); return s[0] in WIDE1 or '.'.join(s[:2]) in WIDE1

def imports(lang, line, inner):
    """внешние имена в строке импорта: для Kotlin и Java - полное имя, для остальных - имя модуля; свои отбрасываются.
    inner: pk - корни пакетов Kotlin и Java, decl - объявленные пакеты целиком (нужны, когда свой код лежит под корнем платформы, например com.android.launcher3), man - имена из файлов сборки, fs - имена своих папок и файлов"""
    if lang == 'jvm':
        m = JVM.match(line)
        if not m or '.' not in m[2]: return []
        n = m[2]
        if m[1] and not m[3]: n = n.rsplit('.', 1)[0]          # import static a.B.c -> a.B
        s = n.split('.'); return [] if root2(n) in inner['pk'] or any('.'.join(s[:k]) in inner['decl'] for k in range(2, len(s) + bool(m[3]))) else [n + ('.*' if m[3] else '')]
    if lang == 'go':
        m = re.match(r'^\s*(?:import\s+)?(?:[\w.]+\s+)?"([\w.\-/~]+)"\s*(?://.*)?$', line)
        if not m or any(m[1] == i or m[1].startswith(i + '/') for i in inner['man']): return []
        s = m[1].split('/'); return ['/'.join(s[:3]) if '.' in s[0] else m[1]]
    if lang == 'rust':
        m = re.match(r'^\s*(?:pub(?:\([\w ]+\))?\s+)?use\s+(?:::)?([\w]+)(?:::(\w+))?', line)
        if not m or m[1] in ('crate', 'self', 'super') or m[1] in inner['man'] or m[1] in inner['fs']: return []
        return [f'{m[1]}::{m[2]}' if m[1] in ('std', 'core', 'alloc') and m[2] else m[1]]
    if lang == 'py':
        m = re.match(r'^\s*from\s+([\w.]+)\s+import\b', line) or re.match(r'^\s*import\s+([\w.]+)', line)
        if not m or m[1].startswith('.'): return []
        n = m[1].split('.')[0]; return [] if n in inner['fs'] or n in inner['man'] else [n]
    if lang == 'js':
        m = re.search(r'''(?:\bfrom\s+|\brequire\(\s*|^\s*import\s+|\bimport\(\s*)["']([^"']+)["']''', line)
        if not m or m[1][0] in './~#' or m[1].startswith('@/'): return []
        n = m[1].removeprefix('node:'); s = n.split('/'); n = '/'.join(s[:2]) if n[0] == '@' else s[0]; return [] if n in inner['man'] else [n]
    if lang == 'dart':
        m = re.match(r'''^\s*(?:import|export)\s+["'](package:([\w]+)|dart:[\w.]+)''', line)
        return [] if not m or m[2] in inner['man'] else [m[2] or m[1]]
    if lang == 'c':
        m = re.match(r'^\s*#\s*include\s*<([^>]+)>', line); return [m[1]] if m else []
    if lang == 'rb':
        m = re.match(r'''^\s*require\s+["']([\w\-/]+)["']''', line)
        return [] if not m or m[1].split('/')[0] in inner['fs'] else [m[1].split('/')[0]]
    return []

def lang_of(path): return LANG.get(os.path.splitext(path)[1], 'other')

# ---------------------------------------------------------------- состав дерева
def blobs(repo, shas):
    """содержимое файлов по их отпечаткам, по одному"""
    out = git(repo, 'cat-file', '--batch', data=('\n'.join(shas) + '\n').encode()) if shas else b''; i = 0
    for s in shas:
        j = out.index(b'\n', i); h = out[i:j].split()
        if len(h) < 3: yield s, None; i = j + 1; continue
        n = int(h[2]); yield s, out[j + 1:j + 1 + n]; i = j + 1 + n + 1

def tree(repo, rev):
    """файлы дерева: [(путь, отпечаток, байт)] без ссылок и подмодулей"""
    o = []
    for e in git(repo, 'ls-tree', '-r', '-l', '-z', rev).split(b'\0'):
        if not e: continue
        m, p = e.split(b'\t', 1); a, t, s, n = m.split()
        if t == b'blob' and a in (b'100644', b'100755'): o.append((p.decode('utf-8', 'replace'), s.decode(), int(n)))
    return o

full = lambda l: bool(l.strip())
made = lambda t: any(GENHEAD.search(x) for x in [x for x in t[:12] if full(x)][:5])          # порождённый файл выдаёт себя в первых строках
def scan(repo, rev, inner=None):
    """состав дерева: непустые строки каждого файла кода, порождённые файлы по заголовку, скрипты без расширения, пакеты, внешние имена"""
    fs = tree(repo, rev); want = {}; o = dict(n={}, gen=set(), extra=set(), pk=set(), decl=set(), sym=set(), names=set())
    for p, s, n in fs:
        q = p.split('/'); o['names'].update(q[:-1]); o['names'].add(os.path.splitext(q[-1])[0]); k = kind(p)
        if n > MAX_BLOB: continue
        if k in ('own', 'test', 'layout') or k is None and '.' not in q[-1] and n < 300_000 and kind(p, extra={p}) == 'own': want[p] = s
    body = dict(blobs(repo, sorted(set(want.values()))))
    for p, s in want.items():
        if body.get(s) is None or b'\0' in body[s][:8000]: continue          # двоичный файл с расширением кода (как решает сам git)
        t = body[s].decode('utf-8', 'replace').split('\n')
        if kind(p) is None:
            if not re.match(r'^#!.*\b(sh|bash|zsh|fish|python[\d.]*|perl|ruby|node|awk|lua)\b', t[0]): continue
            o['extra'].add(p)
        if kind(p, extra={p}) == 'own' and made(t): o['gen'].add(p)
        o['n'][p] = sum(map(full, t)); g = lang_of(p)
        if kind(p, extra={p}) != 'own' or p in o['gen']: continue
        if g == 'jvm':
            m = next(filter(None, map(PKG.match, t[:60])), None)
            if m: o['pk'].add(root2(m[1])); o['decl'].add(m[1])
        if inner:
            for x in t: o['sym'].update(imports(g, x, inner))
    return o

def born(repo, base, head):
    """порождённые по заголовку и неподъёмные файлы, которые появились внутри окна: снимки начала и конца могут их не застать"""
    o = git(repo, 'log', '--no-merges', '--format=', '--raw', '--no-abbrev', '-z', '-M', f'{base}..{head}', '--', *SPEC).split(b'\0'); i = 0; new, allb = {}, {}
    while i < len(o):
        t = o[i].strip()
        if not t.startswith(b':'): i += 1; continue
        f = t.split(); two = f[4][:1] in b'RC'; p = o[i + 1 + two].decode('utf-8', 'replace'); i += 2 + two
        if f[1] not in (b'100644', b'100755') or kind(p) != 'own': continue
        allb.setdefault(f[3].decode(), set()).add(p)
        if f[4][:1] != b'M': new.setdefault(f[3].decode(), set()).add(p)
    size = {}
    for l in (git(repo, 'cat-file', '--batch-check', data=('\n'.join(sorted(allb)) + '\n').encode()) if allb else b'').decode().split('\n'):
        x = l.split()
        if len(x) == 3: size[x[0]] = int(x[2])
    out = {p for s, n in size.items() if n > MAX_BLOB for p in allb[s]}; todo = sorted(s for s in new if size.get(s, MAX_BLOB + 1) <= MAX_BLOB)
    for k in range(0, len(todo), 1000):
        for s, b in blobs(repo, todo[k:k + 1000]):
            if b is not None and made(b[:20_000].decode('utf-8', 'replace').split('\n')): out |= new[s]
    return out

def sizes(sc, gen, extra):
    """строки по видам файлов и по языкам собственного кода"""
    L, G = collections.Counter(), collections.Counter()
    for p, n in sc['n'].items():
        k = kind(p, gen, extra)
        if k: L[k] += n
        if k == 'own': G[lang_of(p)] += n
    return dict(L), dict(G)

def inner_names(repo, revs, scans):
    """свои имена: корни пакетов из объявлений package; имена из go.mod, pubspec.yaml, Cargo.toml, package.json; папки и файлы"""
    I = dict(pk=set(), decl=set(), man=set(), fs=set())
    for sc in scans:
        I['pk'] |= {k for k in sc['pk'] if not is_platform(k)}; I['decl'] |= sc['decl']; I['fs'] |= {n.replace('-', '_') for n in sc['names']} - {'std', 'core', 'alloc'}
    for rev in revs:
        for p, s, n in tree(repo, rev):
            b = os.path.basename(p)
            if b not in ('go.mod', 'pubspec.yaml', 'Cargo.toml', 'package.json') or n > MAX_BLOB: continue
            t = git(repo, 'cat-file', 'blob', s).decode('utf-8', 'replace')
            m = re.search({'go.mod': r'^module\s+(\S+)', 'pubspec.yaml': r'^name:\s*([\w]+)', 'Cargo.toml': r'^\s*name\s*=\s*"([^"]+)"', 'package.json': r'"name"\s*:\s*"([^"]+)"'}[b], t, re.M)
            if m: I['man'] |= {m[1], m[1].replace('-', '_')}
    return I

# ---------------------------------------------------------------- версии библиотек и системы
def vt(v):
    m = re.search(r'\d+(?:\.\d+)*', str(v)); return tuple((list(map(int, m[0].split('.')[:3])) + [0, 0])[:3]) if m else None
OWNVER = re.compile(r'^(my|the)?(app|application|lib|library|project|plugin|module|package|release|base|current|publish|artifact)?version(code|name|major|minor|patch|build|number|string)?$')
def canon(k):
    """одна вещь под разными именами: сборщик Android и язык Kotlin"""
    if re.match(r'plugin:com\.android\.(application|library|test|dynamic-feature)$|com\.android\.tools\.build:gradle$|var:(agp|androidgradleplugin|androidgradle|androidplugin)version$', k): return 'agp'
    if re.match(r'plugin:org\.jetbrains\.kotlin\.|org\.jetbrains\.kotlin:|var:kotlinversion$', k): return 'kotlin'
    return k
SDKKEY = {'compilesdk': 'sdk:compile', 'compilesdkversion': 'sdk:compile', 'sdkcompile': 'sdk:compile', 'targetsdk': 'sdk:target', 'targetsdkversion': 'sdk:target', 'sdktarget': 'sdk:target'}
def deps(path, text):
    """что от чего зависит и какой версии: {имя: версия}; незнакомое молча пропускается"""
    b = os.path.basename(path); D = {}
    if b.endswith('.toml'):
        try: t = tomllib.loads(text)
        except Exception: return {}
        if b.endswith('.versions.toml'):
            V = {k: (v if isinstance(v, str) else (v.get('strictly') or v.get('require') or v.get('prefer') or '')) for k, v in t.get('versions', {}).items() if isinstance(v, (str, dict))}
            for k, v in V.items():
                n = SDKKEY.get(re.sub(r'[^a-z]', '', k.lower()))
                if n: D[n] = v
            for sec, pre in (('libraries', ''), ('plugins', 'plugin:')):
                for v in t.get(sec, {}).values():
                    if isinstance(v, str): q = v.rsplit(':', 1); D[pre + q[0]] = q[1] if len(q) > 1 else ''; continue
                    n = v.get('module') or (f"{v.get('group')}:{v.get('name')}" if v.get('group') else v.get('id')); r = v.get('version')
                    if isinstance(r, dict): r = V.get(r.get('ref'), r.get('strictly') or r.get('require') or '')
                    if n and r: D[pre + n] = r
        else:
            def tab(x):
                for k, v in (x or {}).items(): D[k] = v if isinstance(v, str) else (v.get('version') or '') if isinstance(v, dict) else ''
            for x in (t, t.get('workspace') or {}, *((t.get('target') or {}).values())):
                for s in ('dependencies', 'dev-dependencies', 'build-dependencies'):
                    if isinstance(x.get(s), dict): tab(x[s])
            e = (t.get('package') or {}).get('edition') if b == 'Cargo.toml' else None
            if isinstance(e, str): D['rust:edition'] = e
            for s in (t.get('project') or {}).get('dependencies') or []:
                m = re.match(r'\s*([\w.\-]+)[^\d]*([\d.]+)?', s if isinstance(s, str) else '')
                if m: D[m[1].lower()] = m[2] or ''
            po = ((t.get('tool') or {}).get('poetry') or {}).get('dependencies')
            if isinstance(po, dict): tab(po)
    elif 'gradle' in b:
        var = {m[1]: m[2] for m in re.finditer(r'''(?:^|[\s.("'])(\w+)["']?\s*(?:=|,|by extra\()\s*["']?([\d][\w.\-]*)["']?''', text)}
        for m in re.finditer(r'''["']([\w.\-]+):([\w.\-]+):([^"'\s:@]+)''', text):
            v = m[3]; q = re.search(r'\$\{?(?:[\w.]+\.)?(\w+)\}?', v); D[f'{m[1]}:{m[2]}'] = var.get(q[1], '') if q else v
        for m in re.finditer(r'''\bid\s*\(?\s*["']([\w.\-]+)["']\s*\)?\s*version\s*\(?\s*["']([\w.\-]+)["']''', text): D['plugin:' + m[1]] = m[2]
        for m in re.finditer(r'''\bkotlin\s*\(\s*["']([\w.\-]+)["']\s*\)\s*version\s*\(?\s*["']([\w.\-]+)["']''', text): D['plugin:org.jetbrains.kotlin.' + m[1]] = m[2]
        for m in re.finditer(r'''\b(compileSdk|targetSdk)(?:Version)?\s*(?:=|\(|\s)\s*["']?(?:android-)?(\d+)''', text): D[SDKKEY[m[1].lower()]] = m[2]
        for k, v in var.items():
            n = re.sub(r'[^a-z0-9]', '', k.lower())
            if n in SDKKEY: D[SDKKEY[n]] = v
            elif 'version' in n and not OWNVER.match(n): D['var:' + n] = v
    elif b == 'package.json':
        try: t = json.loads(text)
        except Exception: return {}
        for s in ('dependencies', 'devDependencies', 'peerDependencies'):
            if isinstance(t.get(s), dict): D.update({k: v for k, v in t[s].items() if isinstance(v, str)})
    elif b == 'pubspec.yaml':
        sec = None
        for l in text.split('\n'):
            m = re.match(r'^(\w+):', l)
            if m: sec = m[1]; continue
            m = re.match(r'^  ([\w]+):\s*["\']?[\^>=~<]*\s*(\d[\w.\-+]*)', l)
            if m and sec in ('dependencies', 'dev_dependencies'): D[m[1]] = m[2]
    elif b == 'go.mod':
        for m in re.finditer(r'^\s*(?:require\s+)?([\w.\-]+\.[\w.\-]+/[\w.\-/~]+)\s+v([\d.]+)', text, re.M): D[m[1]] = m[2]
        m = re.search(r'^go\s+([\d.]+)', text, re.M)
        if m: D['go'] = m[1]
    elif b.startswith('requirements'):
        for m in re.finditer(r'^\s*([\w.\-]+)\s*[=<>~!]=\s*([\d.]+)', text, re.M): D[m[1].lower()] = m[2]
    o = {}
    for k, v in D.items():
        k, v = canon(k), vt(v)
        if v: o[k] = max(v, o.get(k, v))
    return o

def bumps(before, after):
    """подъём версии: старшая или вторая цифра выросла; [(имя, было, стало)]"""
    o = []
    for k in sorted(before.keys() & after.keys()):
        a, b = before[k], after[k]
        if b[:2] > a[:2]: o.append((k, a, b))
    return o

# ---------------------------------------------------------------- правки
AI = re.compile(r'^\W*(co-authored-by|generated (with|by)|assisted[- ]by|ai[- ]assisted).{0,80}\b(claude|copilot|cursor|devin|codex|gemini|aider|chatgpt|gpt|openai|anthropic|windsurf|jules|cline|opencode|amp)\b', re.I | re.M)
solid = lambda l: len(re.sub(r'\W', '', l)) >= 8        # содержательная строка: не одна скобка
HUNK = re.compile(rb'^@@ -\d+(?:,(\d+))? \+\d+(?:,(\d+))? @@')

def patches(repo, base, head, extra=()):
    """поток правок: ('commit', время, текст, отпечаток) ... ('file', путь, было, стало, [добавленные], [убранные])"""
    a = ['git', '-C', repo, *OPT, 'log', '--reverse', '--topo-order', '--no-merges', '--format=%x01%ct %H%x02%B%x03', '-p', '-U0', '-M',
         '--full-index', '--no-color', '--no-ext-diff', '--no-textconv', '--src-prefix=a/', '--dst-prefix=b/', f'{base}..{head}', '--', *SPEC, *(':(literal)' + x for x in sorted(extra))]
    p = subprocess.Popen(a, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env(), bufsize=1 << 20); f = p.stdout; cur = None
    guard = threading.Timer(LOG_S, p.kill); guard.start(); line = f.readline()
    dec = lambda b: b.decode('utf-8', 'replace').rstrip('\n').rstrip('\r')
    while line:
        if line.startswith(b'\x01'):
            if cur: yield cur; cur = None
            buf = line
            while b'\x03' not in buf:
                line = f.readline()
                if not line: break
                buf += line
            h = buf[1:].split(b'\x02', 1); t = h[0].split(); yield ('commit', int(t[0]), h[1].split(b'\x03')[0].decode('utf-8', 'replace'), t[1].decode())
        elif line.startswith(b'diff --git '):
            if cur: yield cur
            cur = ('file', None, None, None, [], [])
        elif cur and line.startswith(b'index '):
            m = re.match(rb'index ([0-9a-f]+)\.\.([0-9a-f]+)', line); cur = cur[:2] + (m[1].decode(), m[2].decode()) + cur[4:]
        elif cur and line.startswith(b'--- '):
            q = dec(line[4:]).rstrip('\t')
            if q != '/dev/null': cur = ('file', unquote(q)[2:]) + cur[2:]
        elif cur and line.startswith(b'+++ '):
            q = dec(line[4:]).rstrip('\t')
            if q != '/dev/null': cur = ('file', unquote(q)[2:]) + cur[2:]
        elif cur and line.startswith(b'@@ '):
            m = HUNK.match(line); r, d = int(m[1] or 1), int(m[2] or 1)
            for _ in range(r):
                l = f.readline(); cur[5].append(dec(l[1:]))
                if not l.startswith(b'-'): raise RuntimeError('разбор правки: ждал убранную строку')
            line = f.readline()
            if line.startswith(b'\\'): line = f.readline()
            for k in range(d):
                if not line.startswith(b'+'): raise RuntimeError('разбор правки: ждал добавленную строку')
                cur[4].append(dec(line[1:])); line = f.readline()
            if line.startswith(b'\\'): line = f.readline()
            continue
        line = f.readline()
    if cur: yield cur
    rc = p.wait(); guard.cancel()
    if rc: raise RuntimeError(f'git log: код {rc} (отрицательный - остановлен по времени)')

def steps(repo, base, head):
    """{коммит: шаг главной цепочки, который его принёс}: слияние приносит всё, чего на цепочке ещё не было"""
    P = {}; o = {}
    for l in git(repo, 'log', '--format=%H %P', f'{base}..{head}').decode().split('\n'):
        if l: h, *q = l.split(); P[h] = q
    chain = []; h = head
    while h in P: chain.append(h); h = P[h][0] if P[h] else None
    for n, h in enumerate(reversed(chain)):
        todo = [h]
        while todo:
            x = todo.pop()
            if x in P and x not in o: o[x] = n; todo += P[x][1:] if x == h else P[x]
    return o

def unquote(q):
    if q.startswith('"') and q.endswith('"'): return q[1:-1].encode('latin-1', 'backslashreplace').decode('unicode_escape').encode('latin-1', 'replace').decode('utf-8', 'replace')
    return q

def numstat(repo, how, own, extra=()):
    """счёт самого git: сколько строк (вместе с пустыми) добавлено в собственный код. how - какие правки считать"""
    o = git(repo, *how[:1], '--numstat', '-z', '-M', '--no-ext-diff', '--no-textconv', *how[1:], '--', *SPEC, *(':(literal)' + x for x in sorted(extra))).split(b'\0'); s = i = 0
    while i < len(o):
        m = re.match(rb'^\s*(\d+|-)\t(\d+|-)\t(.*)$', o[i], re.S)
        if not m: i += 1; continue
        if m[3]: p = m[3]; i += 1
        else: p = o[i + 2]; i += 3
        if m[1] != b'-' and own(p.decode('utf-8', 'replace')): s += int(m[1])
    return s

TOL = 0.005                                                  # на какую долю два счёта вправе разойтись; расхождение сохраняется
title = lambda t: re.sub(r'\S*@\S+', '', next(filter(full, t.split('\n')), '')).strip()[:90]      # первая строка сообщения без адресов и имён с @

def history(repo, t0=T0, t1=T1, years=YEARS, lo=0, hi=10 ** 9, titles=False):
    """всё, что нужно разбору, по одной программе. ValueError - программа не подходит, причина в тексте; lo, hi - границы размера в начале окна;
    titles - сохранить отпечаток и заголовок каждой правки своего кода (из них потом берутся перемены для ONION-01)"""
    base, head = last_before(repo, t0), last_before(repo, t1)
    if not base: raise ValueError('нет истории до начала окна')
    sc = {r: scan(repo, r) for r in {base, head}}; gen = sc[base]['gen'] | sc[head]['gen']; extra = sc[base]['extra'] | sc[head]['extra']; K = lambda p: kind(p, gen, extra)
    when = lambda c: int(git(repo, 'show', '-s', '--format=%ct', c)); out = dict(base=base, head=head, t_base=when(base), t_head=when(head), gen=len(gen), roots=sorted(git(repo, 'rev-list', '--max-parents=0', 'HEAD').decode().split())); big0 = lambda: [[n, p] for n, p in sorted(((n, p) for p, n in sc[base]['n'].items() if K(p) == 'own'), reverse=True)[:5]]
    for again in (0, 1):                                      # второй раз - вместе с порождённым, жившим только внутри окна
        (L0, G0), (L1, _) = sizes(sc[base], gen, extra), sizes(sc[head], gen, extra); out.update(L0=L0, L1=L1, langs=G0, большие=big0())
        if not lo <= L0.get('own', 0) <= hi: return dict(out, размер_не_тот=True)
        if not again: inside = born(repo, base, head) if base != head else set(); out['порождено_в_окне'] = len(inside - gen); gen |= inside
    out['Ly'] = [L0.get('own', 0)] + [sizes(scan(repo, last_before(repo, y)), gen, extra)[0].get('own', 0) for y in years[1:-1]] + [L1.get('own', 0)]
    ST = steps(repo, base, head); inner = inner_names(repo, {base, head}, sc.values()); sym0 = scan(repo, base, inner)['sym']
    commits, first, hits, bl, seen, allown, big, heads = [], {}, collections.Counter(), [], {}, 0, [], []; lines = collections.defaultdict(list); newin = collections.defaultdict(set); c = None; pend = []
    def close():
        nonlocal c, pend
        if c is None: return
        B, A = {}, {}
        for p, x, y in pend:
            for h, D in ((x, B), (y, A)):
                if h and set(h) != {'0'}:
                    if (p, h) not in seen: seen[p, h] = deps(p, git(repo, 'cat-file', 'blob', h).decode('utf-8', 'replace'))
                    D.update(seen[p, h])
        bl.extend([len(commits), k, list(x), list(y)] for k, x, y in bumps(B, A))
        sa, sr = collections.Counter(c['sa']), collections.Counter(c['sr']); n = sum(sa.values()); mv = sum(min(v, sr[l]) for l, v in sa.items())
        big.append((c['own'], len(commits), c['bp'], c['bn']))
        if titles and c['own']: heads.append([len(commits), c['h'], c['title']])
        commits.append([(c['t'] - ts(t0)) // 86400, c['own'], round(c['own'] * (1 - mv / n)) if n else c['own'], c['rem'], c['test'], c['layout'], c['ai'], c['step']]); c = None; pend = []
    for e in patches(repo, base, head, extra) if base != head else ():
        if e[0] == 'commit': close(); c = dict(t=e[1], h=e[3][:12], title=title(e[2]), step=ST[e[3]], own=0, rem=0, test=0, layout=0, ai=int(bool(AI.search(e[2]))), sa=[], sr=[], bp=None, bn=0); continue
        _, p, x, y, add, rem = e
        if p is None: continue                                # переименование без правки или пустой файл
        k = K(p)
        if k == 'build': pend.append((p, x, y)); continue
        if k not in ('own', 'test', 'layout'): continue
        n = sum(map(full, add)); c[k] += n
        if k != 'own': continue
        if n > c['bn']: c['bp'], c['bn'] = p, n
        allown += len(add); c['rem'] += sum(map(full, rem)); c['sa'] += [l.strip() for l in add if solid(l)]; c['sr'] += [l.strip() for l in rem if solid(l)]
        g = lang_of(p); i = len(commits)
        for l in add:
            for s in imports(g, l, inner):
                if s not in sym0: first.setdefault(s, i); newin[p].add(s)
            if g == 'jvm' and full(l): lines[p].append((i, l))
    close()
    ids = {s: i for i, s in enumerate(sorted(first))}; bc = {b[0] for b in bl}
    for p, ss in newin.items():                               # строки, где новое внешнее имя названо (только Kotlin и Java)
        nm = collections.defaultdict(list)
        for s in ss:
            if not s.endswith('.*'): nm[s.rsplit('.', 1)[-1]].append(ids[s])
        for i, l in lines.get(p, ()):
            w = tuple(sorted({j for q in set(re.findall(r'\w+', l)) for j in nm.get(q, ())}))
            if w: hits[i if i in bc else -1, w] += 1
    own = lambda p: K(p) == 'own'; rng = f'{base}..{head}'; ns = numstat(repo, ('log', '--no-merges', '--format=', rng), own, extra)
    if abs(ns - allown) > TOL * ns: raise RuntimeError(f'два счёта разошлись: git {ns}, разбор {allown}')
    if titles: out['заголовки'] = heads
    return dict(out, расхождение=allown - ns, commits=commits, syms=sorted(first), first=[first[s] for s in sorted(first)], hits=[[i, list(w), n] for (i, w), n in sorted(hits.items())], bumps=bl, sym0=sorted(sym0), строк_git=ns,
                строк_ветви=numstat(repo, ('log', '--first-parent', '--diff-merges=first-parent', '--format=', rng), own, extra), строк_итога=numstat(repo, ('diff', base, head), own, extra),
                крупные=[[i, n, p, m] for n, i, p, m in sorted(big, reverse=True)[:5] if n])

if __name__ == '__main__':
    r = history(sys.argv[1]); C = r['commits']; o = r['L0'].get('own', 0)
    print(json.dumps({k: r[k] for k in ('L0', 'L1', 'Ly', 'langs', 'gen', 'строк_git', 'строк_ветви', 'строк_итога', 'крупные')}, ensure_ascii=False)); print('правок', len(C), 'добавлено', sum(x[1] for x in C), 'новых', sum(x[2] for x in C), 'в размерах', round(sum(x[1] for x in C) / max(o, 1), 2), 'новых имён', len(r['syms']), 'подъёмов', len(r['bumps']))
