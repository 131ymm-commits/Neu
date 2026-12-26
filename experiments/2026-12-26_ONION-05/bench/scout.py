#!/usr/bin/env python3
"""ONION-05, разведка: какие программы есть у издателя клонов Adobe, их размер, язык, даты, лицензия и что он сам пишет об общем коде;
размеры программ-кандидатов в сравнение. Сходство программ здесь НЕ считается: правила чтения сходства пишутся после разведки, до данных.
Чужой код не запускается: только git clone и чтение текста. Имена и адреса авторов коммитов не сохраняются.
Запуск на раннере: python3 -I scout.py ПАПКА_ВЫВОДА РАБОЧАЯ_ПАПКА"""
import collections, concurrent.futures as cf, json, os, re, shutil, subprocess, sys, time, urllib.parse, urllib.request

ORG = 'storytold'
KNOWN = 'photocraft vectorcraft filmcraft lightcraft effectcraft designcraft pdfcraft wordcraft gridcraft deckcraft soundcraft cadcraft craft-libs artcraft'.split()
QUERIES = ['photoshop clone', 'photoshop alternative', 'illustrator clone', 'premiere clone', 'after effects clone', 'lightroom clone', 'indesign clone', 'adobe clone', 'adobe alternative']
OTHERS = '''GraphiteEditor/Graphite rerun-io/rerun zed-industries/zed typst/typst ruffle-rs/ruffle ironcalc/IronCalc FyroxEngine/Fyrox bevyengine/bevy
lapce/lapce flxzt/rnote gyroflow/gyroflow ricosjp/truck servo/servo emilk/egui linebender/vello nushell/nushell helix-editor/helix
KDE/krita KDE/kdenlive KDE/digikam KDE/calligra KDE/okular darktable-org/darktable inkscape/inkscape GNOME/gimp scribusproject/scribus mltframework/shotcut'''.split()
EXT = {'.rs': 'Rust', '.cpp': 'C++', '.cc': 'C++', '.cxx': 'C++', '.c': 'C', '.h': 'C/C++ .h', '.hpp': 'C++', '.ts': 'TypeScript', '.tsx': 'TypeScript', '.js': 'JavaScript', '.py': 'Python', '.wgsl': 'WGSL'}


def get(url, tries=6):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'repo-size-count/1.0', 'Accept': 'application/vnd.github+json'}), timeout=60) as r: return json.load(r)
        except Exception as e:
            print('запрос', url[:110], type(e).__name__, getattr(e, 'code', ''), flush=True); time.sleep(20 + 20 * i)
    return None


KEEP = 'full_name description size language created_at pushed_at stargazers_count fork archived default_branch'.split()


def card(r): return {k: r.get(k) for k in KEEP} | {'license': (r.get('license') or {}).get('spdx_id')}


def run(*a, t=1500, cwd=None): return subprocess.run(a, capture_output=True, text=True, errors='replace', timeout=t, cwd=cwd)


def is_test(p): return bool(re.search(r'(^|/)(tests?|benches|examples|fuzz|testdata|fixtures)/|(^|/)(tests?|.*_tests?)\.rs$', p))


def size(d):
    """Строки по языкам (непустые и не целиком из // -комментария) и по крейтам Rust; испытания отдельно."""
    lang, crates, tests = collections.Counter(), collections.Counter(), 0; files = collections.Counter()
    for root, ds, fs in os.walk(d):
        ds[:] = [x for x in ds if x not in ('.git', 'target', 'node_modules')]
        for f in fs:
            e = os.path.splitext(f)[1].lower()
            if e not in EXT: continue
            p = os.path.join(root, f)
            if os.path.islink(p): continue
            try: s = open(p, encoding='utf-8', errors='replace').read()
            except OSError: continue
            n = sum(1 for l in s.split('\n') if l.strip() and not l.lstrip().startswith('//')); rel = os.path.relpath(p, d)
            files[EXT[e]] += 1
            if e == '.rs' and is_test(rel): tests += n; continue
            lang[EXT[e]] += n
            if e == '.rs':
                q = os.path.dirname(p)
                while len(q) > len(d) and not os.path.exists(os.path.join(q, 'Cargo.toml')): q = os.path.dirname(q)
                crates[os.path.relpath(q, d)] += n
    return dict(lines=dict(lang), files=dict(files), rust_test_files=tests, crates=dict(crates.most_common()))


SHARED = re.compile(r'craft-libs|shared (?:crate|lib|code|layer|ui)|duplicat|copied from|ported from|extracted (?:from|into)|same code|common (?:crate|lib|code)|reuse', re.I)


def words(d):
    """Что издатель сам пишет об общем коде: строки .md со словами из SHARED, без остального текста."""
    out = []
    for root, ds, fs in os.walk(d):
        ds[:] = [x for x in ds if x not in ('.git', 'target', 'node_modules')]
        for f in fs:
            if not f.lower().endswith('.md'): continue
            p = os.path.join(root, f)
            for i, l in enumerate(open(p, encoding='utf-8', errors='replace').read().split('\n'), 1):
                if SHARED.search(l): out.append([os.path.relpath(p, d), i, l.strip()[:300]])
    return out


def deps(d):
    """Какие крейты берутся из craft-libs: строки Cargo.toml и записи Cargo.lock с этим источником."""
    r = collections.defaultdict(set); src = collections.Counter()
    lock = os.path.join(d, 'Cargo.lock')
    if os.path.exists(lock):
        for b in open(lock, encoding='utf-8', errors='replace').read().split('[[package]]')[1:]:
            n = re.search(r'name = "([^"]+)"', b); s = re.search(r'source = "([^"]+)"', b)
            if not n: continue
            u = s[1] if s else 'свой'
            src['свой' if u == 'свой' else 'crates.io' if 'crates.io' in u or 'registry' in u else re.sub(r'[?#].*', '', u)] += 1
            if s and ORG in s[1]: r['lock'].add(n[1] + ' ' + re.sub(r'.*#', '#', s[1])[:13])
    for root, ds, fs in os.walk(d):
        ds[:] = [x for x in ds if x not in ('.git', 'target', 'node_modules')]
        if 'Cargo.toml' in fs:
            for l in open(os.path.join(root, 'Cargo.toml'), encoding='utf-8', errors='replace').read().split('\n'):
                if 'craft-libs' in l or 'storytold' in l: r['toml'].add(l.strip()[:200])
    return {k: sorted(v) for k, v in r.items()} | {'пакетов по источнику': dict(src.most_common(12))}


def one(full, W, deep):
    d = os.path.join(W, full.replace('/', '__')); shutil.rmtree(d, ignore_errors=True); o = {'имя': full}
    try:
        r = run('git', 'clone', '-q', '--depth', '1', f'https://github.com/{full}.git', d)
        if r.returncode: return o | {'ошибка': r.stderr[-300:]}
        o['коммит'], o['дата'] = run('git', 'log', '-1', '--format=%H %cI', cwd=d).stdout.split()
        o |= size(d); o['лицензии'] = sorted(f for f in os.listdir(d) if re.match(r'(?i)licen[cs]e|copying|notice', f))
        if deep:
            o['об общем коде'] = words(d); o['зависимости'] = deps(d); o['папки'] = sorted(os.listdir(d))
            for f in ('README.md', 'docs/architecture.md', 'AGENTS.md', 'CLAUDE.md'):
                p = os.path.join(d, f)
                if os.path.exists(p): o.setdefault('тексты', {})[f] = open(p, encoding='utf-8', errors='replace').read()[:9000]
            h = d + '.hist'; shutil.rmtree(h, ignore_errors=True)
            if run('git', 'clone', '-q', '--bare', '--filter=tree:0', f'https://github.com/{full}.git', h).returncode == 0:
                t = [int(x) for x in run('git', 'log', '--format=%ct', cwd=h).stdout.split()]; day = collections.Counter(time.strftime('%Y-%m-%d', time.gmtime(x)) for x in t)
                o['история'] = dict(коммитов=len(t), первый=min(day), последний=max(day), по_дням=dict(sorted(day.items()))); o['метки'] = run('git', 'for-each-ref', '--sort=creatordate', '--format=%(refname:short) %(creatordate:short)', 'refs/tags', cwd=h).stdout.split('\n')[:80]
            shutil.rmtree(h, ignore_errors=True)
    except Exception as e: o['ошибка'] = f'{type(e).__name__}: {str(e)[:200]}'
    shutil.rmtree(d, ignore_errors=True); print(full, sum(o.get('lines', {}).values()), o.get('ошибка', ''), flush=True); return o


def main():
    O, W = sys.argv[1:3]; os.makedirs(O, exist_ok=True); os.makedirs(W, exist_ok=True)
    org = []
    for page in (1, 2, 3):
        r = get(f'https://api.github.com/orgs/{ORG}/repos?per_page=100&page={page}')
        if not r: break
        org += [card(x) for x in r]
        if len(r) < 100: break
    names = sorted({x['full_name'] for x in org if not x['fork']} | {f'{ORG}/{n}' for n in KNOWN}); print('хранилищ издателя', len(org), 'к чтению', len(names))
    found = {}
    for q in QUERIES:
        r = get('https://api.github.com/search/repositories?' + urllib.parse.urlencode(dict(q=f'{q} created:>2026-08-01', sort='stars', per_page=20))); time.sleep(7)
        found[q] = [card(x) for x in (r or {}).get('items', [])]
    with cf.ThreadPoolExecutor(6) as ex:
        a = [ex.submit(one, n, W, True) for n in names]; b = [ex.submit(one, n, W, False) for n in OTHERS]
        res = dict(издатель=[f.result() for f in a], другие=[f.result() for f in b])
    json.dump(dict(время=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), карточки=org, поиск=found, **res), open(os.path.join(O, 'scout.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('готово')


if __name__ == '__main__': main()
