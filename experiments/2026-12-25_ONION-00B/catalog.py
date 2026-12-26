#!/usr/bin/env python3
"""ONION-00B, ступень 1: списки программ-кандидатов без истории правок.
Вызов: catalog.py <папка вывода>. Пишет candidates.json.gz (id, адрес исходников, виды) и catalog.json (счёт по видам).
Каталоги: F-Droid (приложения Android) и Homebrew (программы командной строки). Из них берутся только описания; ничего не исполняется."""
import collections, gzip, hashlib, json, os, re, sys, time, urllib.request
SINCE = 1735689600000          # 01.01.2025: живая программа F-Droid обновлялась с этой даты (как в ONION-00); остальные - «спящие»
HOSTS = ('github.com', 'gitlab.com', 'codeberg.org')

def get(url, tries=4):
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'research-script/1.0'}), timeout=180) as r: return r.read()
        except Exception as e: err = e; time.sleep(4 * (k + 1))
    raise err

def repo_url(*urls):
    """первый адрес, из которого однозначно выводится хранилище вида https://узел/владелец/имя"""
    for u in urls:
        m = re.match(r'(?:git\+)?https?://(?:www\.)?(' + '|'.join(map(re.escape, HOSTS)) + r')/([\w.\-]+)/([\w.\-]+?)(?:\.git)?(?:[/?#].*)?$', (u or '').strip())
        if m and m[2].lower() not in ('orgs', 'users', 'groups', 'explore', 'sponsors'): return f'https://{m[1]}/{m[2]}/{m[3]}'
    return None

def fdroid():
    """снятые с каталога приложения лежат в отдельном архиве; без них список смотрел бы на исход: умершие программы выпали бы"""
    raw = [get(f'https://f-droid.org/{x}/index-v2.json') for x in ('repo', 'archive')]; idx = [json.loads(x) for x in raw]; out, cnt = [], collections.Counter(); P = {n: (v, True) for n, v in idx[1]['packages'].items()} | {n: (v, False) for n, v in idx[0]['packages'].items()}
    for name in sorted(P):
        v, gone = P[name]; md = v['metadata']; cnt['всего'] += 1; cnt['только в архиве'] += gone
        live = md.get('lastUpdated', 0) >= SINCE; cnt['живых'] += live; u = repo_url(md.get('sourceCode'))
        if not u: cnt['адрес исходников не на трёх узлах'] += 1; continue
        out.append(dict(id=name, url=u, виды=md.get('categories') or [], живая=live, снята=gone, лицензия=md.get('license')))
    return out, dict(cnt, sha256=[hashlib.sha256(x).hexdigest() for x in raw], метка=[x['repo'].get('timestamp') for x in idx])

def brew(rules):
    raw = get('https://formulae.brew.sh/api/formula.json'); out, cnt = [], collections.Counter(); rx = {k: re.compile(v, re.I) for k, v in rules.items()}
    for f in sorted(json.loads(raw), key=lambda f: f['name']):
        cnt['всего'] += 1
        gone = bool(f.get('deprecated') or f.get('disabled')); cnt['снято'] += gone          # снятые остаются в списке: их пропуск - отбор по исходу
        us = f.get('urls') or {}; u = repo_url((us.get('head') or {}).get('url'), (us.get('stable') or {}).get('url'), f.get('homepage'))
        if not u: cnt['адрес исходников не на трёх узлах'] += 1; continue
        k = [n for n, r in rx.items() if r.search(f.get('desc') or '')]
        if k: cnt['снято из взятых'] += gone; out.append(dict(id=f['name'], url=u, виды=k, снята=gone, лицензия=f.get('license'), описание=f.get('desc')))
    return out, dict(cnt, sha256=hashlib.sha256(raw).hexdigest())

if __name__ == '__main__':
    O = sys.argv[1]; H = os.path.dirname(os.path.abspath(__file__)); rules = json.load(open(os.path.join(H, 'sets.json')))
    a, ca = fdroid(); b, cb = brew(rules['командная строка'])
    with gzip.GzipFile(os.path.join(O, 'candidates.json.gz'), 'wb', mtime=0) as z: z.write(json.dumps({'android': a, 'cli': b}, ensure_ascii=False).encode())
    C = {'fdroid': ca, 'homebrew': cb, 'виды_android': dict(collections.Counter(v for x in a for v in x['виды']).most_common()), 'виды_android_живые': dict(collections.Counter(v for x in a if x['живая'] for v in x['виды']).most_common()), 'виды_cli': dict(collections.Counter(v for x in b for v in x['виды']).most_common())}
    json.dump(C, open(os.path.join(O, 'catalog.json'), 'w'), ensure_ascii=False, indent=1); print(json.dumps(C, ensure_ascii=False, indent=1))
