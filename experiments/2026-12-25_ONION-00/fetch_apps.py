#!/usr/bin/env python3
"""ONION-00: случайная выборка открытых приложений Android из каталога F-Droid и отпечатки их кода.
Вызов: fetch_apps.py <рабочая папка> <dexhash> --n 400 --seed 20261225 [--workers 4] [--max-mb 80] [--list apps.json]
С --list берутся те же файлы, что в готовом apps.json (имя и сумма sha256), каталог не читается: повтор на той же выборке.
Пишет в рабочую папку: catalog.json (сколько в каталоге программ по видам и лицензиям), apps.json (по строке на приложение),
h/<номер>.bin и .cls (отпечатки), dex/<номер>/ (файлы DEX — для поиска имён). Сами APK удаляются.
Ничего из скачанного не исполняется: APK читается как архив zip, DEX — своим разборщиком. Сбои не прячутся: каждый — строка в apps.json."""
import argparse, collections, hashlib, json, os, random, re, subprocess, sys, time, urllib.request, zipfile
from concurrent.futures import ThreadPoolExecutor

REPO = 'https://f-droid.org/repo'
UA = {'User-Agent': 'research-script/1.0'}
SINCE = 1735689600000  # 01.01.2025 00:00 UTC, мс: «живое» приложение — обновлялось с этой даты

def get(url, tries=4):
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r: return r.read()
        except Exception as e:
            err = e; time.sleep(3 * (k + 1))
    raise err

def pick(vers):
    """последняя версия, которая идёт на arm64 (или без машинного кода); если таких нет — просто последняя"""
    vs = sorted(vers.values(), key=lambda v: -v['manifest'].get('versionCode', 0))
    for v in vs:
        nc = v['manifest'].get('nativecode') or []
        if not nc or 'arm64-v8a' in nc: return v
    return vs[0]

ABI = ('arm64-v8a', 'armeabi-v7a', 'armeabi', 'x86_64', 'x86')
def one(job):
    i, app, wd, dx = job; p = os.path.join(wd, 'apk', f'{i}.apk')
    try:
        b = get(REPO + app['file']); assert hashlib.sha256(b).hexdigest() == app['sha256'], 'сумма не сошлась'
        open(p, 'wb').write(b); z = zipfile.ZipFile(p); inf = [x for x in z.infolist() if not x.is_dir()]
        dex = sorted((x for x in inf if re.fullmatch(r'classes\d*\.dex', x.filename)), key=lambda x: (len(x.filename), x.filename))
        so = collections.defaultdict(list)
        for x in inf:
            m = re.fullmatch(r'lib/([^/]+)/(.+\.so)', x.filename)
            if m: so[m[1]].append([m[2], x.file_size, x.CRC])
        abi = next((a for a in ABI if a in so), None) or (sorted(so)[0] if so else None)
        rest = [x for x in inf if x not in dex and not x.filename.startswith('lib/')]
        app.update(apk_bytes=len(b), dex_files=len(dex), dex_bytes=sum(x.file_size for x in dex), abi=abi, native=so.get(abi, []),
                   res_bytes=sum(x.file_size for x in rest if x.filename.startswith('res/') or x.filename == 'resources.arsc'),
                   assets_bytes=sum(x.file_size for x in rest if x.filename.startswith('assets/')),
                   other_bytes=sum(x.file_size for x in rest if not x.filename.startswith(('res/', 'assets/')) and x.filename != 'resources.arsc'))
        d = os.path.join(wd, 'dex', str(i)); os.makedirs(d, exist_ok=True); fs = []; app['r8'] = app['d8'] = False
        for x in dex:
            q = os.path.join(d, x.filename); raw = z.read(x); open(q, 'wb').write(raw); fs.append(q)
            app['r8'] |= b'~~R8{' in raw; app['d8'] |= b'~~D8{' in raw   # метка сборщика: R8 сжимает и оптимизирует, D8 только переводит
        if not fs: raise ValueError('в APK нет DEX')
        r = subprocess.run([dx, os.path.join(wd, 'h', str(i))] + fs, capture_output=True, text=True)
        if r.returncode: raise ValueError('разбор DEX: ' + r.stderr.strip()[:200])
        app['dex_parsed'] = [dict(zip(('classes', 'methods', 'units'), map(int, l.split('\t')[1:]))) for l in r.stdout.splitlines()]
        app['ok'] = True
    except Exception as e:
        app['ok'] = False; app['error'] = f'{type(e).__name__}: {e}'[:300]
    finally:
        if os.path.exists(p): os.remove(p)
    return app

def main():
    a = argparse.ArgumentParser(); a.add_argument('wd'); a.add_argument('dx'); a.add_argument('--n', type=int, required=True); a.add_argument('--seed', type=int, required=True)
    a.add_argument('--workers', type=int, default=4); a.add_argument('--max-mb', type=float, default=80); a.add_argument('--list'); a = a.parse_args()
    for d in ('apk', 'h', 'dex'): os.makedirs(os.path.join(a.wd, d), exist_ok=True)
    t0 = time.time()
    if a.list:
        take = [{k: r[k] for k in ('id', 'version', 'code', 'file', 'sha256', 'size', 'license', 'categories', 'updated')} for r in json.load(open(a.list))][:a.n]
        print(f'по готовому списку: {len(take)}', flush=True); return load(a, take, t0)
    raw = get(REPO + '/index-v2.json'); idx = json.loads(raw); pk = idx['packages']
    live, big = [], 0; cat_all, cat_live, lic_live = collections.Counter(), collections.Counter(), collections.Counter()
    for name in sorted(pk):
        md, vs = pk[name]['metadata'], pk[name]['versions']; cats = md.get('categories') or ['(нет)']; cat_all.update(cats)
        if not vs or md.get('lastUpdated', 0) < SINCE: continue
        v = pick(vs); cat_live.update(cats); lic_live[md.get('license') or '(нет)'] += 1
        rec = dict(id=name, version=v['manifest'].get('versionName'), code=v['manifest'].get('versionCode'), file=v['file']['name'], sha256=v['file']['sha256'],
                   size=v['file']['size'], license=md.get('license'), categories=cats, updated=md.get('lastUpdated'))
        if rec['size'] > a.max_mb * 1e6: big += 1; continue
        live.append(rec)
    cat = dict(индекс_sha256=hashlib.sha256(raw).hexdigest(), индекс_метка=idx['repo'].get('timestamp'), всего_программ=len(pk), живых=len(live) + big, крупнее_предела=big, предел_МБ=a.max_mb,
               виды_все=dict(cat_all.most_common()), виды_живые=dict(cat_live.most_common()), лицензии_живые=dict(lic_live.most_common()), n=a.n, seed=a.seed)
    json.dump(cat, open(os.path.join(a.wd, 'catalog.json'), 'w'), ensure_ascii=False, indent=1)
    print(f"каталог: программ {len(pk)}, живых {len(live) + big}, крупнее {a.max_mb:g} МБ {big}; {time.time() - t0:.0f} с", flush=True)
    random.Random(a.seed).shuffle(live); load(a, live[:a.n], t0)

def load(a, take, t0):
    with ThreadPoolExecutor(a.workers) as ex:
        out = []
        for k, r in enumerate(ex.map(one, [(i, x, a.wd, a.dx) for i, x in enumerate(take)])):
            r['n'] = k; out.append(r)
            if not r['ok']: print(f"сбой {r['id']}: {r['error']}", flush=True)
            if (k + 1) % 25 == 0: print(f"{k + 1} из {len(take)}, {time.time() - t0:.0f} с", flush=True)
    json.dump(out, open(os.path.join(a.wd, 'apps.json'), 'w'), ensure_ascii=False)
    print(f"готово: {sum(r['ok'] for r in out)} из {len(out)}; {time.time() - t0:.0f} с", flush=True)

if __name__ == '__main__': main()
