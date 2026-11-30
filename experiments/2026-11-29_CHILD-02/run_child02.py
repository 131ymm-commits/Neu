"""CHILD-02 (О6): очередь прогонов с продолжением с места остановки и разбиением на части для параллельных заданий GitHub Actions.
  python3 run_child02.py <pilot|test> <часть> <частей> <каталог вывода>
Задания упорядочены (сид, задача, ветвь); часть i берёт задания i, i + n, i + 2n, … Готовые файлы пропускаются."""
import os, sys, time, subprocess
from concurrent.futures import ProcessPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__))
TASKS = ('T1', 'T2', 'T3', 'T4', 'T5', 'T6')
ARMS = ('FIX', 'ALT_12', 'ALT_25', 'ALT_50', 'ALT_75', 'PAUSE_12', 'PAUSE_25', 'PAUSE_50', 'PAUSE_75', 'NOISE_50', 'RND')
SEEDS = {'pilot': tuple(range(960, 970)), 'test': tuple(range(140, 160))}     # пилот — 10 сидов вне теста и вне прежних опытов

def job(a):
    task, arm, seed, outdir = a
    if os.path.exists(os.path.join(outdir, f'{task}_{arm}_s{seed}.json')): return None
    p = subprocess.run([sys.executable, os.path.join(HERE, 'child02.py'), task, arm, str(seed), outdir], capture_output=True, text=True)
    return p.stdout.strip() or p.stderr.strip()[-300:]

def jobs(mode, part, parts, outdir):
    allj = [(t, a, s, outdir) for s in SEEDS[mode] for t in TASKS for a in ARMS]
    return allj[part::parts], len(allj)

if __name__ == '__main__':
    mode, part, parts, outdir = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]; os.makedirs(outdir, exist_ok=True)
    js, total = jobs(mode, part, parts, outdir); t0 = time.time()
    with ProcessPoolExecutor(max_workers=os.cpu_count() or 1) as ex:
        for r in ex.map(job, js):
            if r: print(r, flush=True)
    have = sum(os.path.exists(os.path.join(outdir, f'{t}_{a}_s{s}.json')) for t, a, s, _ in js)
    print(f'готово: часть {part} из {parts}: {have} из {len(js)} файлов (всего заданий в режиме {total}) за {round(time.time() - t0)} с', flush=True)
    sys.exit(0 if have == len(js) else 1)
