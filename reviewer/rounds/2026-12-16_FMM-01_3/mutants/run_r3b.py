"""Второй заход: мутанты mutants_r3b.py против раздела pilot.py самопроверки автора и моей test_fmm_r3.py (--accept-442);
поведение — разность зонда probe_r3b.py с исходником. python3 run_r3b.py [--out results_r3b.json]"""
import json, os, shutil, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mutants_r3b import M2  # noqa: E402
HERE = os.path.dirname(os.path.abspath(__file__)); TMP = os.path.join(HERE, '..', '_tmp'); SRC = os.path.join(TMP, 'fmmcode', 'fmm')
OUT = sys.argv[sys.argv.index('--out') + 1] if '--out' in sys.argv else os.path.join(HERE, 'results_r3b.json')
ENV = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
def run(cmd): r = subprocess.run(cmd, cwd=TMP, capture_output=True, text=True, timeout=120, env=ENV); return r.returncode, r.stdout, r.stderr
def probe(d):
    rc, so, se = run([sys.executable, os.path.join(HERE, 'probe_r3b.py'), d]); return json.loads(so) if rc == 0 and so.strip() else {'ОШИБКА': se[-200:]}
orig = probe(SRC); t0 = time.time(); res = {}
for mid, old, new, line, what in M2:
    d = os.path.join(TMP, 'mut2', mid, 'fmm'); shutil.rmtree(os.path.dirname(d), ignore_errors=True); shutil.copytree(SRC, d)
    s = open(os.path.join(SRC, 'pilot.py')).read(); assert s.count(old) == 1, mid; open(os.path.join(d, 'pilot.py'), 'w').write(s.replace(old, new))
    ra = run([sys.executable, os.path.join(HERE, 'author_pilot_section.py'), d]); rm = run([sys.executable, os.path.join(HERE, 'test_fmm_r3.py'), d, '--accept-442'])
    pr = probe(d); ch = sorted(k for k in set(orig) | set(pr) if json.dumps(orig.get(k), sort_keys=True) != json.dumps(pr.get(k), sort_keys=True))
    fa = [l.split('  [')[0][8:60] for l in ra[1].split('\n') if l.startswith('ПРОВАЛ')]; fm = [l.split('  [')[0][8:60] for l in rm[1].split('\n') if l.startswith('ПРОВАЛ')]
    res[mid] = {'line': line, 'what': what, 'killed_author': ra[0] != 0, 'author_fails': fa, 'killed_mine': rm[0] != 0, 'mine_fails': fm, 'probe_change': ch,
                'probe_mut': {k: pr.get(k) for k in ch if not k.startswith('p4')}}
    print(mid, 'автор:', 'убит' if ra[0] else 'ЖИВ', '| моя:', 'убит' if rm[0] else 'ЖИВ', '| зонд:', ch or 'без разницы', flush=True)
    shutil.rmtree(os.path.dirname(d), ignore_errors=True)
alive = [m for m, x in res.items() if not x['killed_author']]
summ = {'n': len(res), 'alive_on_author': alive, 'alive_changing': [m for m in alive if res[m]['probe_change']],
        'alive_on_author_and_mine': [m for m in alive if not res[m]['killed_mine']], 'sec': round(time.time() - t0, 1)}
json.dump({'summary': summ, 'orig_probe': orig, 'results': res}, open(OUT, 'w'), ensure_ascii=False, indent=1); print(json.dumps(summ, ensure_ascii=False))
