"""Мутанты mutants_r3.py против моей самопроверки test_fmm_r3.py (с --accept-442: мутанты сделаны из кода пилота f5a74aa8, где надпись
№ 442 ещё старая). Сводит с results_r3_pass1.json и results_r3_a07.json (убит ли автором, меняет ли поведение по зондам).
python3 run_mine.py [--out results_r3_mine.json]"""
import json, os, shutil, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mutants_r3 import M  # noqa: E402
HERE = os.path.dirname(os.path.abspath(__file__)); TMP = os.path.join(HERE, '..', '_tmp'); SRC = os.path.join(TMP, 'fmmcode', 'fmm')
OUT = sys.argv[sys.argv.index('--out') + 1] if '--out' in sys.argv else os.path.join(HERE, 'results_r3_mine.json')
ENV = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
p1 = json.load(open(os.path.join(HERE, 'results_r3_pass1.json')))['results']; p1.update(json.load(open(os.path.join(HERE, 'results_r3_a07.json')))['results'])
t0 = time.time(); res = {}
for mid, old, new, line, what in M:
    d = os.path.join(TMP, 'mutmine', mid, 'fmm'); shutil.rmtree(os.path.dirname(d), ignore_errors=True); shutil.copytree(SRC, d)
    s = open(os.path.join(SRC, 'pilot.py')).read(); assert s.count(old) == 1, mid; open(os.path.join(d, 'pilot.py'), 'w').write(s.replace(old, new))
    r = subprocess.run([sys.executable, os.path.join(HERE, 'test_fmm_r3.py'), d, '--accept-442'], cwd=TMP, capture_output=True, text=True, timeout=60, env=ENV)
    fails = [l.split('  [')[0][8:] for l in r.stdout.split('\n') if l.startswith('ПРОВАЛ')]
    a = p1[mid]; res[mid] = {'line': line, 'what': what, 'killed_author': a['killed_author'], 'changes_behavior': a['changes_behavior'],
                             'killed_mine': r.returncode != 0, 'mine_fails': fails[:6], 'rc': r.returncode, 'stderr': r.stderr[-200:]}
    print(mid, 'автор:', 'убит' if a['killed_author'] else 'ЖИВ', '| зонды:', 'меняет' if a['changes_behavior'] else 'не меняет', '| моя:', 'убит' if r.returncode else 'ЖИВ', '|', '; '.join(f[:40] for f in fails[:3]), flush=True)
    shutil.rmtree(os.path.dirname(d), ignore_errors=True)
alive = [m for m, x in res.items() if not x['killed_author']]; ch = [m for m in alive if res[m]['changes_behavior']]
left = [m for m in ch if not res[m]['killed_mine']]
summ = {'n': len(res), 'alive_on_author': len(alive), 'alive_changing': len(ch), 'alive_changing_not_killed_by_mine': left,
        'killed_by_mine_total': sum(x['killed_mine'] for x in res.values()), 'sec': round(time.time() - t0, 1)}
json.dump({'summary': summ, 'results': res}, open(OUT, 'w'), ensure_ascii=False, indent=1); print(json.dumps(summ, ensure_ascii=False))
