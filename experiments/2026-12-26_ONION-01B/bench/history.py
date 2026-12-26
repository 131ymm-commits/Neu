"""ONION-01B: вся история восьми программ до закреплённой правки, без имён и адресов людей.
Перемена - обычный коммит (без слияний), который меняет непустые строки собственного кода. Рождение - первый коммит, добавивший собственный код; он помечен и переменой не считается.
Из скачанного ничего не исполняется: голое хранилище читают команды git. Имена авторов читаются только затем, чтобы вырезать их из сообщений и строк кода; в файлы они не попадают.
Запуск на раннере: python3 history.py ВЫХОД programs.json      В журнал печатаются только счёты, без сообщений."""
import collections, json, lzma, os, re, sys, tempfile

HOME = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(os.path.dirname(HOME), '2026-12-25_ONION-00B'))
import hist as H                                               # noqa: E402

PACK = re.compile(r'(^|/)(setup|noxfile|tasks|conftest|versioneer|ez_setup|fabfile|autogen)\.(py|sh)$|(^|/)(docs?|scripts?|tools)/|\.(sh|bash|fish|zsh)$')      # упаковка и служебное: не собственный код программы
MAIL = re.compile(r'[\w.+-]+@[\w-]+(\.[\w-]+)+'); AT = re.compile(r'(?<![\w/])@[A-Za-z0-9][\w-]{1,38}'); TRAILER = re.compile(r'^\s*[\w-]+-by:.*$|^\s*(co-authored|signed|git-svn-id|change-id|reviewed|cc)\b.*$', re.I | re.M)
THANKS = re.compile(r'\b(thanks?( you)?( to)?|patch(es)? (by|from)|reported by|contributed by|suggested by|courtesy of|credits?( to)?|props to)\b[^.\n]*', re.I); KEEP = 400      # строк правки хранится


def people(repo):
    """Имена и подписи людей - только в памяти. Одиночное слово короче пяти букв не вырезается: это бывает обычное слово."""
    raw = H.git(repo, 'log', '--all', '--format=%an%x00%cn%x00%ae%x00%ce').decode('utf-8', 'replace').replace('\n', '\0').split('\0'); body = H.git(repo, 'log', '--all', '--format=%b').decode('utf-8', 'replace')
    raw += re.findall(r'^\s*[\w-]+-by:\s*([^<\n]+?)\s*(?:<|$)', body, re.I | re.M); names = {x.strip() for x in raw} | {x.split('@')[0] for x in raw if '@' in x}
    return sorted((n for n in names if len(n) >= (4 if ' ' in n else 5) and n.lower() not in ('github', 'noreply', 'dependabot', 'actions', 'admin', 'support', 'master', 'python', 'hello', 'contact', 'email')), key=len, reverse=True)


def scrub(text, names):
    text = THANKS.sub('[...]', TRAILER.sub('', MAIL.sub('[...]', text)))
    for n in names: text = re.sub(r'(?<!\w)' + re.escape(n) + r'(?!\w)', '[...]', text, flags=re.I)
    return AT.sub('[...]', text)


def scripts(repo):
    """Файлы без расширения, у которых в какой-нибудь версии первая строка - запуск Python: так программы лежали до того, как стали модулем (shyaml до 2018 года)."""
    names = {x for x in H.git(repo, 'log', '--all', '--format=', '--name-only', '--no-renames').decode('utf-8', 'replace').split('\n') if x and '.' not in os.path.basename(x)}; out = set()
    for f in names:
        for h in H.git(repo, 'log', '--all', '--diff-filter=AM', '--format=%H', '--', f).decode().split():
            if re.match(rb'#!.*python', H.git(repo, 'show', f'{h}:{f}')): out.add(f); break
    return out


def own(path, extra=()): return not PACK.search(path) and (path in extra or H.kind(path) == 'own')


def parse(diff):
    """Правка коммита по файлам: [{файл, строки '+...' и '-...', функции из заголовков кусков}]. Контекст нулевой, считаются непустые строки."""
    out, cur = [], None
    for l in diff.split('\n'):
        if l.startswith('diff --git '): cur = {'файл': None, 'прежде': None, 'строки': [], 'функции': []}; out.append(cur); head = True; continue
        if cur is None: continue
        if l.startswith('@@'):
            head = False; m = re.match(r'@@ [^@]*@@ ?(.*)', l)
            if m and m[1].strip(): cur['функции'].append(m[1].strip()[:80])
        elif head:
            if l.startswith('--- '): cur['прежде'] = None if l[4:] == '/dev/null' else l[6:].rstrip('\t')
            if l.startswith('+++ '): cur['файл'] = None if l[4:] == '/dev/null' else l[6:].rstrip('\t')
        elif l[:1] in '+-' and l[1:].strip(): cur['строки'].append(l)
    return [c for c in out if c['файл'] or c['прежде']]


def program(repo, head):
    names = people(repo); extra = scripts(repo); rows = []; born = False; total = int(H.git(repo, 'rev-list', '--count', head)); mark = H.git(repo, 'log', '--no-merges', '--reverse', '--topo-order', '--date=format:%Y-%m', '--format=%H %ad', head).decode().split('\n')
    for i, l in enumerate(x for x in mark if x):
        h, when = l.split(); files = [f for f in parse(H.git(repo, 'diff-tree', '-r', '-p', '-U0', '-M', '--root', '--no-commit-id', h).decode('utf-8', 'replace')) if own(f['файл'] or f['прежде'], extra)]
        plus = sum(x[0] == '+' for f in files for x in f['строки']); minus = sum(x[0] == '-' for f in files for x in f['строки'])
        if not plus + minus: continue
        row = {'n': i + 1, 'коммит': h[:12], 'когда': when, 'плюс': plus, 'минус': minus, 'рождение': not born and plus > 0, 'сообщение': scrub(H.git(repo, 'show', '-s', '--format=%B', h).decode('utf-8', 'replace'), names).strip()[:900], 'файлы': [], 'функции': []}
        born |= plus > 0; room = KEEP
        for f in files:
            v = [scrub(x, names) for x in f['строки'][:room]]; room -= len(v); row['файлы'].append({'файл': f['файл'] or f['прежде'] + ' (deleted)', 'плюс': sum(x[0] == '+' for x in f['строки']), 'минус': sum(x[0] == '-' for x in f['строки']), 'строки': v})
            row['функции'] += [scrub(x, names) for x in f['функции']] + [m[0].strip()[:80] for x in f['строки'] if x[0] == '+' and (m := re.search(r'\bdef \w+', x))]
        row['функции'] = list(dict.fromkeys(row['функции']))[:14]; rows.append(row)
    size = 0
    for p in H.git(repo, 'ls-tree', '-r', '--name-only', head).decode('utf-8', 'replace').split('\n'):
        if p and own(p, extra): size += sum(bool(x.strip()) for x in H.git(repo, 'show', f'{head}:{p}').decode('utf-8', 'replace').split('\n'))
    return {'файлы без расширения': sorted(extra), 'коммитов всего': total, 'обычных': sum(1 for x in mark if x), 'размер сейчас': size, 'перемены': rows}


def counts(d):
    v = [r for r in d['перемены'] if not r['рождение']]; size = sorted((r['плюс'] for r in v), reverse=True); year = collections.Counter()
    for r in v: year[r['когда'][:4]] += r['плюс']
    return {'файлы без расширения': d['файлы без расширения'], 'коммитов всего': d['коммитов всего'], 'обычных': d['обычных'], 'размер сейчас': d['размер сейчас'], 'перемен': len(v), 'рождение, строк': sum(r['плюс'] for r in d['перемены'] if r['рождение']), 'строк добавлено': sum(size), 'в размерах': round(sum(size) / d['размер сейчас'], 2),
            'длиннее 20': sum(x > 20 for x in size), 'пять крупнейших': size[:5], 'по годам': dict(sorted(year.items()))}


def main(out, programs):
    os.makedirs(out + '/hist', exist_ok=True); P = [(p, v['url'], v['commit']) for p, v in json.load(open(programs))['программы'].items()]; rep = {}
    with tempfile.TemporaryDirectory(prefix='onion-') as t:
        for p, url, head in P:
            H.clone(url, f'{t}/{p}'); d = program(f'{t}/{p}', head); rep[p] = counts(d); print(p, json.dumps(rep[p], ensure_ascii=False), flush=True)
            open(f'{out}/hist/{p}.json.xz', 'wb').write(lzma.compress(json.dumps(d, ensure_ascii=False, sort_keys=True).encode(), preset=9))
    json.dump(rep, open(out + '/counts.json', 'w'), ensure_ascii=False, indent=1)


if __name__ == '__main__': main(*sys.argv[1:])
