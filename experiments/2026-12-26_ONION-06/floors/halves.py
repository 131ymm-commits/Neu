"""ONION-06, этажи, после данных: удвоения без случайного состава. halves.py ПАПКА_РЕЗУЛЬТАТА РАБОЧАЯ_ПАПКА | halves.py test РАБОЧАЯ_ПАПКА
Две равные кучи пакетов сворачиваются порознь и вместе; сбережение = 1 - вместе / (первая + вторая). Меньше цены ссылок оно быть не может,
а в первом счёте вторая куча могла оказаться просто другой по составу. Правило слов - то же, что в PLAN.md."""
import collections, concurrent.futures as cf, json, multiprocessing as mp, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import floors as F
import numpy as np
K, T, W = F.K, F.T, F.W; ORDERS = 16; STEPS = 8


def halves(lib, c, ks, rng, steps=STEPS):
    """Сбережение на каждом из последних steps удвоений: [шаг][длина куска]; удвоение - по словам, границы - по целым пакетам"""
    o = [k for k in rng.permutation(ks) if c.span[k][1] > c.span[k][0]]; t = np.concatenate([c.t[slice(*c.span[k])] for k in o]); size = np.array([c.span[k][1] - c.span[k][0] for k in o]); at = np.r_[0, np.cumsum(size)]; files = np.r_[0, np.cumsum(np.bincount(c.prog, minlength=c.P)[o])]; words = np.r_[0, np.cumsum(c.words[o])]; up = c.V + c.nf
    left = np.r_[np.zeros((1, len(F.MINS)), np.int64), np.cumsum(F.fold(lib, t, at, up), 0)] - files[:, None]; out = []
    for s in range(steps, 0, -1):
        i, j = (int(np.searchsorted(words, words[-1] / 2.0 ** e)) for e in (s, s - 1)); second = F.fold(lib, t[at[i]:at[j]], [0, at[j] - at[i]], up)[0] - (files[j] - files[i]); out.append((1 - left[j] / (left[i] + second)).tolist())
    return out


def word(s):
    s = s[-4:]; return 'почти нет' if sum(s) / 4 < .01 else 'одинаково на каждом удвоении, как фрактал' if min(s) > 0 and max(s) <= 2 * min(s) else 'с ростом базы сильнее' if s[-1] > s[0] else 'с ростом базы слабее'


def summary(runs):
    a = np.array(runs); m, e = a.mean(0), a.std(0, ddof=1) / len(a) ** .5; return {str(q): dict(сбережение=[round(float(x), 5) for x in m[:, j]], ошибка_среднего=[round(float(x), 5) for x in e[:, j]], слово=word(m[:, j].tolist())) for j, q in enumerate(F.MINS)}


def load(tmp):
    pins = K.pinned(); names = K.LIBS + K.APPS; every = collections.defaultdict(set); progs, kind = [], []
    with cf.ThreadPoolExecutor(6) as ex: repos = dict(zip(names, ex.map(lambda n: K.fetch(n, pins[n], os.path.join(tmp, 'git')), names)))
    for n in K.APPS: [every[a].add(b) for a, b, w, _ in K.lock_of(K.show(repos[n], pins[n], 'Cargo.lock') or '') if w == 'crates.io' and not K.FOREIGN_OS.match(a)]
    with mp.get_context('fork').Pool(4) as pool:
        for name, _, f in pool.imap(F.crate_files, [(n, max(v, key=F.newest)) for n, v in sorted(every.items())], 4):
            if f and any(len(x[2]) for x in f): progs.append((name, 0, f)); kind.append('пакеты')
        for n in names:
            by = collections.defaultdict(list); [by[K.crate_of(x[0])].append(x) for x in W.program(repos[n], pins[n], pool)[0] if len(x[2])]; progs += [(f'{n}/{d}', 1, by[d]) for d in sorted(by)]; kind += ['библиотека' if n in K.LIBS else 'клоны'] * len(by)
    return T.Corpus(progs), kind


def main(out, tmp):
    t0 = time.time(); log = lambda *a: print(f'{time.time() - t0:7.1f} с', *a, flush=True); os.makedirs(out, exist_ok=True); os.makedirs(tmp, exist_ok=True); lib = F.library(tmp); c, kind = load(tmp); log('пакетов', c.P, 'слов', int(c.words.sum())); R = {}
    for s in F.SETS:
        ks = [k for k in range(c.P) if kind[k] == s]; R[s] = dict(пакетов=len(ks), слов=int(c.words[ks].sum()), **summary(T.pmap(lambda i: halves(lib, c, ks, np.random.default_rng(126 + i)), range(ORDERS), 3))); log(s, json.dumps(R[s], ensure_ascii=False)); json.dump(R, open(os.path.join(out, 'halves.json'), 'w'), ensure_ascii=False, indent=1)


def test(tmp):
    """Известный ответ: у 64 пакетов по 300 своих слов и 100 общих; и 64 пакета без общего"""
    os.makedirs(tmp, exist_ok=True); lib = F.library(tmp); rng = np.random.default_rng(1); n = [10 ** 6]
    def own(k): n[0] += k; return np.arange(n[0] - k, n[0], dtype=np.int64)
    common = own(100); f = lambda t: ('a.rs', [], t, np.ones(len(t), np.uint8), [], [], False); ok = []
    shared = T.Corpus([(f'a{i}', 0, [f(np.r_[own(150), common, own(150)])]) for i in range(64)]); h = halves(lib, shared, list(range(64)), rng, 3); want = [1 - (300 * 2 * m + 100 + 3 * (2 * m - 1)) / (2 * (300 * m + 100 + 3 * (m - 1))) for m in (8, 16, 32)]; ok += [abs(h[i][2] - want[i]) < 1e-9 for i in range(3)]
    alone = T.Corpus([(f'b{i}', 0, [f(own(400))]) for i in range(64)]); ok += [abs(x) < 1e-12 for r in halves(lib, alone, list(range(64)), rng, 3) for x in r]
    ok += [word([.02, .03, .03, .04]).startswith('одинаково'), word([.005] * 4) == 'почти нет', word([.01, .02, .03, .05]) == 'с ростом базы сильнее', word([.05, .03, .02, .01]) == 'с ростом базы слабее']; print('проверок', len(ok), 'не прошло', ok.count(False)); return all(ok)


if __name__ == '__main__': sys.exit(0 if test(sys.argv[2]) else 1) if sys.argv[1] == 'test' else main(*sys.argv[1:3])
