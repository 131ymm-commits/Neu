"""KAGGLE-01: сборка одного файла-скрипта для ноутбука Kaggle (код опыта вкладывается целиком, с суммами sha256).
  python3 kaggle_kernel.py probe <выход.py>  — проба площадки: версии, машина, суммы файлов Meta Kaggle, сверка отбора соревнований
                                              с competitions_split.json и пересчёт пилота со сверкой с pilot_results.json (данные пилота уже видены)
  python3 kaggle_kernel.py chain pilot <выход.py>          — сухой прогон всей цепочки на пилоте (выгрузка → меры → вердикты → пересчёт → таблицы)
                                                            со сверкой с файлами пилота сессии
  python3 kaggle_kernel.py chain test <выход.py> <коммит>   — тест; только если <коммит> регистрации есть на origin и PREREG в нём совпадает с рабочим
  Перед выгрузкой ноутбук сверяет суммы трёх файлов Meta Kaggle с competitions_split.json («files») и при расхождении останавливается.
Набор данных подключается к ноутбуку: tools/kaggle_run.py push <выход.py> --slug ... --dataset kaggle/meta-kaggle"""
import base64, hashlib, json, os, sys
H = os.path.dirname(os.path.abspath(__file__))
CODE = ['kg_extract.py', 'kg_analyze.py', 'kg_verdicts.py', 'kg_recheck.py', 'kg_tables.py', 'competitions_split.json', 'pilot_verdicts.json']
REFS = ['pilot_results.json', 'pilot_verdicts.json', 'pilot_recheck.json', 'pilot_tables.md']
RUNNER = r'''
import base64, hashlib, json, os, platform, subprocess, sys, time
W = '/kaggle/working'; C = os.path.join(W, 'code'); os.makedirs(C, exist_ok=True); OUT = os.path.join(W, 'out'); os.makedirs(OUT, exist_ok=True)
log = {'mode': MODE, 'start': time.strftime('%Y-%m-%d %H:%M:%S', time.gmtime())}
bad = []
for name, (sha, b64) in FILES.items():
    data = base64.b64decode(b64); open(os.path.join(C, name), 'wb').write(data)
    if hashlib.sha256(data).hexdigest() != sha: bad.append(name)
log['hash_mismatch'] = bad
if bad: json.dump(log, open(os.path.join(OUT, 'log.json'), 'w'), ensure_ascii=False, indent=1); sys.exit(1)
src = None
for root, dirs, files in os.walk('/kaggle/input'):
    if 'Submissions.csv' in files and 'Competitions.csv' in files and 'Teams.csv' in files: src = root; break
log['data_dir'] = src
D = os.path.join(W, 'data'); os.makedirs(D, exist_ok=True)
for f in ('Competitions.csv', 'Teams.csv', 'Submissions.csv'):
    dst = os.path.join(D, f)
    if not os.path.exists(dst): os.symlink(os.path.join(src, f), dst)
def sha16(p):
    h = hashlib.sha256()
    with open(p, 'rb') as fh:
        for blk in iter(lambda: fh.read(1 << 24), b''): h.update(blk)
    return h.hexdigest()[:16]
import numpy, pandas
log['versions'] = dict(python=platform.python_version(), numpy=numpy.__version__, pandas=pandas.__version__)
log['cpu'] = os.cpu_count(); log['mem_gb'] = round(os.sysconf('SC_PAGE_SIZE') * os.sysconf('SC_PHYS_PAGES') / 2**30, 1)
log['files'] = {f: dict(bytes=os.path.getsize(os.path.join(D, f)), sha16=sha16(os.path.join(D, f))) for f in ('Competitions.csv', 'Teams.csv', 'Submissions.csv')}
def run(args, name):
    t0 = time.time(); p = subprocess.run([sys.executable] + args, cwd=C, capture_output=True, text=True, errors='replace')
    open(os.path.join(OUT, name + '.log'), 'w').write(p.stdout + '\n--- stderr\n' + p.stderr[-20000:])
    log.setdefault('steps', []).append(dict(step=name, code=p.returncode, sec=round(time.time() - t0, 1))); return p.returncode
'''
PROBE = r'''
# 1) отбор соревнований на текущей версии данных против competitions_split.json (28.11.2026)
old = json.load(open(os.path.join(C, 'competitions_split.json')))
os.rename(os.path.join(C, 'competitions_split.json'), os.path.join(C, 'competitions_split_reg.json'))
run(['kg_extract.py', D, 'meta'], 'meta')
new = json.load(open(os.path.join(C, 'competitions_split.json')))
key = lambda x: {(c['id'], c['split'], c['block']) for c in x['competitions']}
log['split_same'] = key(old) == key(new); log['split_counts_new'] = new['counts']; log['split_counts_reg'] = old['counts']
log['split_only_reg'] = sorted(key(old) - key(new))[:20]; log['split_only_new'] = sorted(key(new) - key(old))[:20]
os.replace(os.path.join(C, 'competitions_split_reg.json'), os.path.join(C, 'competitions_split.json'))
# 2) пилот на площадке и сверка с пилотом сессии (те же соревнования; данные пилота уже видены)
run(['kg_extract.py', D, 'pilot'], 'extract_pilot')
run(['kg_analyze.py', os.path.join(D, 'extract_pilot.pkl'), os.path.join(OUT, 'pilot_results_kaggle.json')], 'analyze_pilot')
ref = json.loads(base64.b64decode(REF).decode()); got = json.load(open(os.path.join(OUT, 'pilot_results_kaggle.json')))
def flat(x, p=''):
    if isinstance(x, dict):
        for k, v in x.items(): yield from flat(v, f'{p}/{k}')
    elif isinstance(x, list):
        for i, v in enumerate(x): yield from flat(v, f'{p}[{i}]')
    else: yield p, x
a, b = dict(flat(ref)), dict(flat(got)); diff = []
for k in sorted(set(a) | set(b)):
    x, y = a.get(k, 'нет'), b.get(k, 'нет')
    if isinstance(x, float) and isinstance(y, float):
        if not (abs(x - y) <= 1e-9 * max(1.0, abs(x)) or (x != x and y != y)): diff.append((k, x, y))
    elif x != y: diff.append((k, x, y))
log['pilot_values'] = len(a); log['pilot_diffs'] = len(diff); log['pilot_diff_examples'] = [list(map(str, d)) for d in diff[:15]]
os.remove(os.path.join(D, 'extract_pilot.pkl'))
'''
CHAIN = r'''
reg = json.load(open(os.path.join(C, 'competitions_split.json')))['files']
log['data_same_as_registered'] = all(log['files'][f]['sha16'] == reg[f] for f in reg)
if not log['data_same_as_registered']:
    log['stop'] = 'суммы файлов Meta Kaggle не совпали с регистрацией — выгрузки нет'
else:
    sp = SPLIT; pk = os.path.join(D, f'extract_{sp}.pkl'); r = os.path.join(OUT, f'{sp}_results.json'); v = os.path.join(OUT, f'{sp}_verdicts.json')
    if run(['kg_extract.py', D, sp], 'extract') == 0 and run(['kg_analyze.py', pk, r], 'analyze') == 0:
        run(['kg_verdicts.py', r, v], 'verdicts')
        run(['kg_recheck.py', pk, r, os.path.join(OUT, f'{sp}_recheck.json')], 'recheck')
        run(['kg_tables.py', v, os.path.join(C, 'pilot_verdicts.json'), os.path.join(OUT, f'{sp}_tables.md')], 'tables')
    if os.path.exists(pk): os.remove(pk)
    if sp == 'pilot':
        same = {}
        for name, ref in REFS.items():
            got = os.path.join(OUT, name)
            same[name] = os.path.exists(got) and hashlib.sha256(open(got, 'rb').read()).hexdigest() == hashlib.sha256(base64.b64decode(ref)).hexdigest()
        log['dry_run_same_bytes'] = same
'''
END = r'''
log['end'] = time.strftime('%Y-%m-%d %H:%M:%S', time.gmtime())
json.dump(log, open(os.path.join(OUT, 'log.json'), 'w'), ensure_ascii=False, indent=1); print(json.dumps(log, ensure_ascii=False)[:3000])
'''
def registered(commit):
    import subprocess
    g = lambda *a: subprocess.run(['git', *a], cwd=H, capture_output=True, text=True)
    on_origin = g('branch', '-r', '--contains', commit).stdout.strip() != ''
    same = g('show', f'{commit}:experiments/2026-11-29_KAGGLE-01/PREREG-KAGGLE-01.md').stdout == open(os.path.join(H, 'PREREG-KAGGLE-01.md'), encoding='utf-8').read()
    return on_origin and same

if __name__ == '__main__':
    mode = sys.argv[1]; files = {}
    for f in CODE:
        data = open(os.path.join(H, f), 'rb').read(); files[f] = (hashlib.sha256(data).hexdigest(), base64.b64encode(data).decode())
    if mode == 'probe':
        out = sys.argv[2]; ref = base64.b64encode(open(os.path.join(H, 'pilot_results.json'), 'rb').read()).decode()
        src = f'MODE = {mode!r}\nFILES = {json.dumps(files)}\nREF = {ref!r}\n' + RUNNER + PROBE + END
    else:
        assert mode == 'chain'; split, out = sys.argv[2], sys.argv[3]; assert split in ('pilot', 'test')
        if split == 'test': assert len(sys.argv) > 4 and registered(sys.argv[4]), 'тест — только после регистрации: коммит PREREG на origin и тот же текст PREREG'
        refs = {f: base64.b64encode(open(os.path.join(H, f), 'rb').read()).decode() for f in REFS} if split == 'pilot' else {}
        src = f'MODE = {mode!r}\nSPLIT = {split!r}\nFILES = {json.dumps(files)}\nREFS = {json.dumps(refs)}\n' + RUNNER + CHAIN + END
    open(out, 'w', encoding='utf-8').write(src)
    print(out, len(src), 'знаков;', {f: v[0][:12] for f, v in files.items()})
