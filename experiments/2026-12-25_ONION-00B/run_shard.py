#!/usr/bin/env python3
"""ONION-00B, ступень 2: часть списка программ. Вызов: run_shard.py <папка вывода> <список.json> <номер части> <частей> [минут на всё]
Каждая программа - отдельный процесс, до четырёх сразу; хранилище после счёта удаляется. Из скачанного ничего не исполняется.
Отказ записывается с причиной, а не теряется. В журнал идут счёт отказов и время; числа замера сюда не печатаются."""
import collections, functools, json, lzma, multiprocessing as mp, os, re, shutil, sys, tempfile, time
import hist as H
LIM = {'android': (500, 10 ** 9), 'cli': (500, 20_000)}      # границы размера, как в analyze.py

def span(d, k):
    """история за три года; у программы моложе - за два или за один: такие в замер не входят и считаются отдельно"""
    lo, hi = LIM[k]
    for j in range(3):
        try: return dict(H.history(d, t0=H.YEARS[j], years=H.YEARS[j:], lo=lo, hi=hi, titles=k == 'cli'), окно_лет=3 - j)
        except H.Unfit:
            if j == 2: raise

def one(x, end, W):
    t = time.time(); d = os.path.join(W, f"{x['род']}_{x['n']}"); r = dict(id=x['id'], n=x['n'], url=x['url'], kind=x['род'], наборы=x['наборы'], назначения=x['назначения'], живая=x['живая'], снята=x.get('снята', False))
    try:
        if t > end: raise RuntimeError('не успели: вышло время задания')
        for k in range(3):
            try: H.clone(x['url'], d); break
            except Exception as e:
                if k == 2 or re.search(r'not found|not exist|Authentication|could not read Username|terminal prompts', str(e)) or 'TimeoutExpired' in type(e).__name__: raise
                time.sleep(20 * (k + 1))
        r['с_скачивание'] = round(time.time() - t, 1); r.update(span(d, x['род']))
    except H.Unfit as e: r['err'] = str(e)
    except Exception as e: r['err'] = 'сбой: ' + type(e).__name__ + ': ' + re.sub(r'\s+', ' ', str(e))[:160]
    shutil.rmtree(d, ignore_errors=True); r['с'] = round(time.time() - t, 1); return r

if __name__ == '__main__':
    O, lst, k, K = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]); end = time.time() + 60 * float(sys.argv[5] if len(sys.argv) > 5 else 290); X = json.load(open(lst))[k::K]; W = tempfile.mkdtemp(prefix='o00b_'); R = []
    with mp.Pool(4, maxtasksperchild=1) as pool:
        for r in pool.imap_unordered(functools.partial(one, end=end, W=W), X, chunksize=1):
            R.append(r); print(f"{len(R)}/{len(X)} {r['kind']} {r['id']}: {r.get('err') or ('размер вне границ' if r.get('размер_не_тот') else 'сочтено')}, {r['с']} с", flush=True)
    R.sort(key=lambda r: (r['kind'], r['n'])); f = os.path.join(O, f'programs_{k:02d}.json.xz'); open(f, 'wb').write(lzma.compress(json.dumps(R, ensure_ascii=False, separators=(',', ':')).encode(), preset=9 | lzma.PRESET_EXTREME))
    c = collections.Counter('сбой' if r.get('err', '').startswith('сбой') else r.get('err') or ('размер вне границ' if r.get('размер_не_тот') else f"сочтено за {r['окно_лет']} г.") for r in R); print('итог части', k, 'из', K, dict(c), '| время программ, с:', round(sum(r['с'] for r in R)), '| файл, байт:', os.path.getsize(f))
