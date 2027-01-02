"""Прогон мутантов mutants_r3.py: (1) раздел pilot.py самопроверки автора (author_pilot_section.py) — убит ли; (2) повтор на настоящем
выводе пилота (replay.py; кэш check_out — для мутантов вне check_out); (3) зонд main (mainprobe.py); (4) граничные миры (worlds.py).
(2)–(4) — разность с исходником на тех же входах. --mine ФАЙЛ — ещё прогон моей самопроверки (патч). --full ID,ID — полный test_fmm_r2.py.
python3 run_mutants.py [--only ID,ID] [--mine test_fmm_r3.py] [--full ID,ID] [--out results.json]"""
import json, os, shutil, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mutants_r3 import M  # noqa: E402
HERE = os.path.dirname(os.path.abspath(__file__)); TMP = os.path.join(HERE, '..', '_tmp'); SRC = os.path.join(TMP, 'fmmcode', 'fmm')
A = sys.argv[1:]; opt = lambda k: A[A.index(k) + 1] if k in A else None
ONLY = set(opt('--only').split(',')) if opt('--only') else None; MINE = opt('--mine'); FULL = set(opt('--full').split(',')) if opt('--full') else set()
OUT = opt('--out') or os.path.join(HERE, 'results_r3.json'); ENV = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
def run(cmd, cwd=TMP, timeout=120):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout, env=ENV); return r.returncode, r.stdout, r.stderr
def probes(d, cache=True):
    rp = run([sys.executable, os.path.join(HERE, 'replay.py'), d] + (['--cache', os.path.join(HERE, 'co_cache.json')] if cache else []))
    mp = run([sys.executable, os.path.join(HERE, 'mainprobe.py'), d]); wd = run([sys.executable, os.path.join(HERE, 'worlds.py'), d])
    load = lambda x: json.loads(x[1]) if x[0] == 0 and x[1].strip() else {'ОШИБКА': (x[0], x[2][-200:])}
    return load(rp), load(mp), load(wd)
def diff(a, b, pre=''):
    if isinstance(a, dict) and isinstance(b, dict):
        out = []
        for k in sorted(set(a) | set(b)): out += diff(a.get(k, '∅'), b.get(k, '∅'), pre + '/' + str(k))
        return out
    return [] if json.dumps(a, sort_keys=True, default=str) == json.dumps(b, sort_keys=True, default=str) else [pre]
orig = probes(SRC, cache=True); t0 = time.time(); res = {}
for mid, old, new, line, what in M:
    if ONLY and mid not in ONLY: continue
    d = os.path.join(TMP, 'mut', mid, 'fmm'); shutil.rmtree(os.path.dirname(d), ignore_errors=True); shutil.copytree(SRC, d)
    s = open(os.path.join(SRC, 'pilot.py')).read(); assert s.count(old) == 1, mid; open(os.path.join(d, 'pilot.py'), 'w').write(s.replace(old, new))
    rc, so, se = run([sys.executable, os.path.join(HERE, 'author_pilot_section.py'), d])
    fails = [l.split('  [')[0][8:] for l in so.split('\n') if l.startswith('ПРОВАЛ')]
    rec = {'line': line, 'what': what, 'killed_author': rc != 0, 'author_fails': fails}
    if mid in FULL:
        rcf, sof, _ = run([sys.executable, os.path.join(d, 'test_fmm_r2.py')]); rec['full_check_killed'] = rcf != 0
    if MINE:
        rcm, som, sem = run([sys.executable, os.path.abspath(MINE), d]); rec['killed_mine'] = rcm != 0
        rec['mine_fails'] = [l.split('  [')[0][8:] for l in som.split('\n') if l.startswith('ПРОВАЛ')][:6]
    p = probes(d, cache=not mid.startswith('C'))
    rec['real_change'] = diff(orig[0], p[0])[:12]; rec['main_change'] = diff(orig[1], p[1])[:8]; rec['world_change'] = diff(orig[2], p[2])[:8]
    rec['changes_behavior'] = bool(rec['real_change'] or rec['main_change'] or rec['world_change'])
    res[mid] = rec
    print(mid, 'убит автором' if rec['killed_author'] else 'ЖИВ у автора', '| меняет' if rec['changes_behavior'] else '| не меняет на зондах',
          ('| моя: ' + ('убит' if rec['killed_mine'] else 'ЖИВ')) if MINE else '', ('| полный: ' + str(rec['full_check_killed'])) if mid in FULL else '', flush=True)
json.dump({'n': len(res), 'sec': round(time.time() - t0, 1), 'results': res}, open(OUT, 'w'), ensure_ascii=False, indent=1)
alive = [m for m, r in res.items() if not r['killed_author']]; ch = [m for m in alive if res[m]['changes_behavior']]
print(f'мутантов {len(res)}; живы у автора {len(alive)}; из них меняют поведение {len(ch)}: {ch}; время {time.time() - t0:.0f} с')
