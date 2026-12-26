"""ONION-05: тот же счёт на прошлые даты - как росли клоны и как общее переезжало в общую библиотеку. dates.py ПАПКА_РЕЗУЛЬТАТА РАБОЧАЯ_ПАПКА"""
import concurrent.futures as cf, json, multiprocessing as mp, os, shutil, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
import count as K, tools as T, words as W

EVEN = (100_000, 400_000)   # размер второй программы, одинаковый на все даты: сами клоны растут, и доля в них растёт по построению
DATES = ['2026-10-10', '2026-10-20', '2026-11-01', '2026-11-15', '2026-12-01', '2026-12-15']


def commits(name, url, d):
    """{дата: последний коммит главной ветки до начала суток UTC}; берутся одни коммиты, без файлов"""
    p = os.path.join(d, name)
    if not os.path.isdir(p): subprocess.run(['git', 'clone', '-q', '--bare', '--single-branch', '--filter=tree:0', url, p], check=True)
    out = {}
    for x in DATES:
        r = subprocess.run(['git', '-C', p, 'rev-list', '-1', '--first-parent', f'--before={x}T00:00:00Z', 'HEAD'], capture_output=True, text=True, check=True).stdout.strip()
        if r: out[x] = r
    return out


def main(out, tmp, url=lambda n: f'https://github.com/storytold/{n}.git'):
    t0 = time.time(); log = lambda *a: print(f'{time.time() - t0:7.1f} с', *a, flush=True); os.makedirs(out, exist_ok=True); os.makedirs(os.path.join(tmp, 'commits'), exist_ok=True); names = K.LIBS + K.APPS; R = {}; rng = np.random.default_rng(6)
    with cf.ThreadPoolExecutor(6) as ex: at = dict(zip(names, ex.map(lambda n: commits(n, url(n), os.path.join(tmp, 'commits')), names)))
    log('коммиты по датам'); lib, _ = T.compile_all(os.path.join(tmp, 'bin'))
    for x in DATES:
        have = [n for n in names if x in at[n]]
        if not have: continue
        with cf.ThreadPoolExecutor(6) as ex: repos = dict(zip(have, ex.map(lambda n: K.fetch(url(n) if url(n)[0] == '/' else n, at[n][x], os.path.join(tmp, 'git', x)), have)))
        with mp.get_context('fork').Pool(4) as pool: raw = {n: W.program(repos[n], at[n][x], pool) for n in have}
        shutil.rmtree(os.path.join(tmp, 'git', x))   # место на диске: шесть дат по 24 снимка
        have = [n for n in have if sum(len(f[2]) for f in raw[n][0]) > 1000]; c = T.Corpus([(n, '', raw[n][0]) for n in have]).index(lib); G = {'библиотека': [n for n in K.LIBS if n in have], 'другие клоны': [n for n in K.APPS if n in have]}
        R[x] = dict(коммиты={n: at[n][x] for n in have}, размеры=K.sizes(c, raw), доли=K.covers(c, G)[0], архив=K.archives(c, have, ms=(10, 50)), равный_размер=K.by_size(c, have, rng, sizes=EVEN)[0]); json.dump(R, open(os.path.join(out, 'dates.json'), 'w'), ensure_ascii=False, indent=0, default=lambda o: o.item() if hasattr(o, 'item') else str(o)); log(x, 'программ', len(have), 'слов', c.n)


if __name__ == '__main__': main(*sys.argv[1:3])
