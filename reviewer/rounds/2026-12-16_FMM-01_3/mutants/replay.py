"""Повтор сводок пилота на настоящем выводе (копия gha_out из 4511b612 в ../_tmp/out) кодом pilot.py из папки ARGV[1]:
run1/par/km_loop подменены записанными в json полями прогонов (rc, wall, stderr; записи KM целиком), check_out — настоящий
(с кэшем по пути файла для мутантов вне check_out: --cache). Печатает json: критерии, сводки, поля прогонов, запрошенные таймауты.
python3 replay.py FMM_DIR [--cache cache.json] [--write-cache cache.json]"""
import copy, json, os, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); O = os.path.join(HERE, '..', '_tmp', 'out')
FMM = os.path.abspath(sys.argv[1]); sys.path.insert(0, FMM)
tempfile.tempdir = os.path.join(HERE, '..', '_tmp', 'tmpdir'); os.makedirs(tempfile.tempdir, exist_ok=True)
import pilot as P  # noqa: E402
args = sys.argv[2:]; CACHE = args[args.index('--cache') + 1] if '--cache' in args else None
WCACHE = args[args.index('--write-cache') + 1] if '--write-cache' in args else None
cache = json.load(open(CACHE)) if CACHE else {}; newcache = {}
real_co = P.check_out
def co(o, fmt):
    key = os.path.relpath(o, O) + '|' + fmt
    if key in cache: return copy.deepcopy(cache[key])
    r = real_co(o, fmt); newcache[key] = copy.deepcopy(r); return r
P.check_out = co; P.DRY = False; TO = []; EXE = {"flip": "FLIP", "pool": "POOL"}
def mkpar(rec):
    def par(tasks, workers):
        out = {}
        for k, c, o, t in tasks:
            TO.append((k, t)); out[k] = {x: rec[k][x] for x in ('rc', 'wall', 'stderr')}
        return out
    return par
def runs_by(j, key='key'): return {r[key]: r for r in j['runs']}
def sel(r): return {k: r.get(k) for k in ('best', 'ok', 'iters_to_23', 'min_rank_at', 'flips_per_s', 'current') if k in r} | ({'traj_len': len(r['traj'])} if 'traj' in r else {})
res = {}
j = json.load(open(os.path.join(O, 'fmm_p1', 'p1.json'))); P.par = mkpar(runs_by(j))
r = P.p1(EXE, os.path.join(O, 'fmm_p1', 'p1'), 4); res['p1'] = {'criterion': r['criterion'], 'summary': r['summary'], 'runs': {x['key']: sel(x) for x in r['runs']}}
for d, fm, sec in (('fmm_p2a', '222,223,224,233,225,234,333', 900), ('fmm_p2b', '235,244,334,245,335,255,344', 3600), ('fmm_p2c', '345,355,444,445,455,555', 3600)):
    j = json.load(open(os.path.join(O, d, 'p2.json'))); P.par = mkpar(runs_by(j))
    r = P.p2(EXE, os.path.join(O, d, 'p2'), 4, fm.split(','), sec); res[d] = {'criterion': r['criterion'], 'runs': {x['key']: sel(x) for x in r['runs']}}
j = json.load(open(os.path.join(O, 'fmm_p3a', 'p3a.json'))); P.par = mkpar(runs_by(j))
r = P.p3a(EXE, os.path.join(O, 'fmm_p3a', 'p3a'), 4); res['p3a'] = {'criterion': r['criterion'], 'runs': {x['key']: sel(x) for x in r['runs']}}
stub = os.path.join(HERE, '..', '_tmp', 'kmstub'); os.makedirs(stub, exist_ok=True); open(os.path.join(stub, 'stub_km.py'), 'w').write('')
for f in ('444', '445', '555'):
    j = json.load(open(os.path.join(O, f'fmm_p3b_{f}', 'p3b.json'))); ours = {r['seed']: r for r in j['runs'] if r['code'] == 'ours'}
    kmr = {r['seed']: r for r in j['runs'] if r['code'] == 'KM2023'}; real_run1, real_km = P.run1, P.km_loop
    def run1(cmd, outpath, timeout, ours=ours):
        s = int(cmd[4]); TO.append((f'p3b_{f}_ours_{s}', timeout)); return {x: ours[s][x] for x in ('rc', 'wall', 'stderr')}
    P.run1 = run1; P.km_loop = lambda kmbin, fmt, seconds, L, seed0, work, keep, kmr=kmr: copy.deepcopy(kmr[seed0])
    r = P.p3b(EXE, os.path.join(O, f'fmm_p3b_{f}', 'p3b'), 4, f, 1800, stub); P.run1, P.km_loop = real_run1, real_km
    res[f'p3b_{f}'] = {'criterion': r['criterion'], 'summary': r['summary'], 'runs': [sel(x) for x in r['runs']]}
j = json.load(open(os.path.join(O, 'fmm_p4', 'p4.json'))); P.par = mkpar(runs_by(j)); TO4 = len(TO)
r = P.p4(EXE, os.path.join(O, 'fmm_p4', 'p4'), 4, 60); res['p4'] = {'criterion': r['criterion'], 'runs': {x['key']: sel(x) for x in r['runs']}}
# таймауты против настоящего времени прогонов: убил бы прогон, если таймаут ≤ wall
walls = {}
for d in os.listdir(O):
    for fn in os.listdir(os.path.join(O, d)):
        if fn.endswith('.json'):
            for x in json.load(open(os.path.join(O, d, fn)))['runs']:
                k = x.get('key') or (f"p3b_{d[-3:]}_ours_{x['seed']}" if x.get('code') == 'ours' else None)
                if k: walls[k] = max(walls.get(k, 0), x['wall'])
res['timeouts_killing_real_runs'] = sorted({k for k, t in TO if k in walls and t <= walls[k]})
res['timeouts'] = sorted(set(t for _, t in TO))
if WCACHE: json.dump(newcache, open(WCACHE, 'w'))
print(json.dumps(res, ensure_ascii=False, sort_keys=True, default=str))
