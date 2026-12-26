"""ONION-06, этажи: сколько строк дают лишние выпуски одних и тех же пакетов crates.io у 22 клонов. versions.py ПАПКА_РЕЗУЛЬТАТА РАБОЧАЯ_ПАПКА
Описание, без правила: недостающее звено в цепочке «каждая программа носит своё - каждый пакет один раз - один выпуск на пакет»."""
import collections, concurrent.futures as cf, json, multiprocessing as mp, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import floors as F
K = F.K


def total(size, newest=F.newest):
    """size: {(имя, выпуск): (слов, строк, строк порождённых)}"""
    by = collections.defaultdict(dict); [by[n].__setitem__(v, s) for (n, v), s in size.items()]; top = {n: max(v, key=newest) for n, v in by.items()}
    return dict(имён=len(by), выпусков=len(size), имён_с_двумя_выпусками=sum(len(v) > 1 for v in by.values()), строк_всех_выпусков=sum(s[1] for s in size.values()), строк_новейших=sum(by[n][v][1] for n, v in top.items()), больше_всего_лишнего=sorted(([n, len(v), sum(s[1] for s in v.values()) - v[top[n]][1]] for n, v in by.items()), key=lambda x: -x[2])[:15])


def main(out, tmp):
    os.makedirs(out, exist_ok=True); pins = K.pinned()
    with cf.ThreadPoolExecutor(6) as ex: repos = dict(zip(K.APPS, ex.map(lambda n: K.fetch(n, pins[n], os.path.join(tmp, 'git')), K.APPS)))
    want = sorted({(a, b) for n in K.APPS for a, b, w, _ in K.lock_of(K.show(repos[n], pins[n], 'Cargo.lock') or '') if w == 'crates.io' and not K.FOREIGN_OS.match(a)})
    with mp.get_context('fork').Pool(4) as pool: got = {(a, b): v for a, b, v, _ in pool.imap_unordered(K.crate, want, 8)}
    R = total({k: v for k, v in got.items() if v}); R['не_нашлось'] = sorted(' '.join(k) for k, v in got.items() if not v); json.dump(R, open(os.path.join(out, 'versions.json'), 'w'), ensure_ascii=False, indent=1); print(json.dumps(R, ensure_ascii=False))


def test():
    r = total({('a', '1.0.0'): (10, 5, 0), ('a', '2.0.0'): (20, 7, 0), ('a', '1.10.0'): (1, 1, 0), ('b', '0.1.0'): (3, 2, 0)}); ok = r['имён'] == 2 and r['выпусков'] == 4 and r['имён_с_двумя_выпусками'] == 1 and r['строк_всех_выпусков'] == 15 and r['строк_новейших'] == 9 and r['больше_всего_лишнего'][0] == ['a', 3, 6]; print('проверка', ok); return ok


if __name__ == '__main__': sys.exit(0 if test() else 1) if sys.argv[1] == 'test' else main(*sys.argv[1:3])
