"""ONION-05: сборка общего ряда слов и меры. Архив - точные повторы (pieces.cpp); родство функций - похожесть (near.cpp)."""
import collections, ctypes as C, os, subprocess, threading
import concurrent.futures as cf
import numpy as np
import words as W

HERE = os.path.dirname(os.path.abspath(__file__)); LINK = 3; MINW, MAXW = 50, 20000; BINS = np.array([10, 20, 50, 100, 300, 1000], np.int32)
P = lambda a: None if a is None else a.ctypes.data_as(C.c_void_p); N = C.c_int64


def compile_all(d):
    os.makedirs(d, exist_ok=True); so, ne = os.path.join(d, 'pieces.so'), os.path.join(d, 'near')
    subprocess.run(['g++', '-O3', '-march=native', '-std=c++17', '-shared', '-fPIC', '-o', so, os.path.join(HERE, 'pieces.cpp')], check=True); subprocess.run(['g++', '-O3', '-march=native', '-fopenmp', '-std=c++17', '-o', ne, os.path.join(HERE, 'near.cpp')], check=True, stderr=subprocess.DEVNULL)
    lib = C.CDLL(so); lib.cover.restype = C.c_int64; return lib, ne


class Corpus:
    """Все программы подряд. progs: [(имя, группа, файлы из words.program)]"""
    def __init__(self, progs):
        self.names = [p[0] for p in progs]; self.group = np.array([p[1] for p in progs]); self.P = len(progs); fp, fl, words, first, fun, self.paths = [], [], [], [], [], []; at = 0
        for k, (_, _, files) in enumerate(progs):
            for path, _, w, ln, fs, *_ in files:
                f = len(fp); fp.append(k); fl.append(len(w)); words.append(w); first.append(ln); self.paths.append(path); fun += [(k, f, at + a, at + b, nm) for nm, a, b in fs]; at += len(w) + 1
        self.prog = np.array(fp, np.int32); self.flen = np.array(fl, np.int64); self.nf = len(fp); self.start = np.r_[0, np.cumsum(self.flen + 1)]; self.n = int(self.start[-1])
        uniq = np.unique(np.concatenate([np.unique(w) for w in words])) if words else np.zeros(0, np.int64); self.kind = (uniq & 3).astype(np.int32); self.V = len(uniq); self.uniq = uniq
        said = np.isin(uniq, np.array(sorted(W.code(w, ks) for ks in (W.KEYS, W.PYKEYS) for w in ks), np.int64)) | (self.kind == 1)   # слово языка или имя
        self.t = np.empty(self.n, np.int32); self.line = np.zeros(self.n, bool); talk = np.ones(self.n, bool)   # по одному файлу: общая сортировка 120 миллионов слов брала 7 ГБ и вдвое больше времени
        for f, (w, ln) in enumerate(zip(words, first)): u, inv = np.unique(w, return_inverse=True); ids = np.searchsorted(uniq, u).astype(np.int32); a = int(self.start[f]); b = a + len(w); self.t[a:b] = ids[inv]; self.t[b] = self.V + f; self.line[a:b] = ln; talk[a:b] = said[ids][inv]
        edge = np.flatnonzero(np.diff(np.r_[True, talk, True].astype(np.int8))); self.tab = np.zeros(self.n, bool); [self.tab.__setitem__(slice(a, b), True) for a, b in zip(edge[::2], edge[1::2]) if b - a >= MINW]   # таблицы: от 50 слов подряд без единого имени; разделитель файла тоже рвёт ряд
        self.file = np.repeat(np.arange(self.nf, dtype=np.int32), self.flen + 1); self.fn = fun; self.span = [(int(self.start[a[0]]), int(self.start[a[-1] + 1])) if len(a) else (0, 0) for a in (np.flatnonzero(self.prog == k) for k in range(self.P))]
        self.words = np.array([int(self.flen[self.prog == k].sum()) for k in range(self.P)]); self.lines = np.array([int(self.line[a:b].sum()) for a, b in self.span])

    def nameless(self):
        """Тот же ряд без имён: каждое имя, число и строка заменены одним знаком своего вида. Остаётся строение кода."""
        d = Corpus.__new__(Corpus); d.__dict__.update(self.__dict__); m = np.arange(self.V + self.nf, dtype=np.int32) + 3; k = np.flatnonzero(self.kind); m[k] = self.kind[k] - 1; d.t = m[self.t]; d.V = self.V + 3; return d

    def index(self, lib):
        self.lib = lib; self.sa = np.zeros(self.n, np.int32); self.lcp = np.zeros(self.n, np.int32); assert lib.build(P(self.t), N(self.n), self.V + self.nf, P(self.sa), P(self.lcp)) == 0; self.fr = self.file[self.sa]
        self.Ls = np.zeros(self.n, np.int32); self.Ss = np.zeros(self.n, np.int32); lib.self(P(self.sa), P(self.lcp), N(self.n), P(self.fr), P(self.prog), self.P, int(BINS[0]), P(self.Ls), P(self.Ss)); return self

    def other(self, ok, src=False, minl=int(BINS[0])):
        """Самый длинный повтор от каждого места в разрешённых файлах других программ."""
        L = np.zeros(self.n, np.int32); S = np.zeros(self.n, np.int32) if src else None; ok = ok.astype(np.uint8); self.lib.other(P(self.sa), P(self.lcp), N(self.n), P(self.fr), P(self.prog), P(ok), minl, P(L), P(S)); return L, S

    def cover(self, L, k, minl): a, b = self.span[k]; return int(self.lib.cover(P(L), N(a), N(b), minl))

    def cover_code(self, L, k, minl):
        """То же, что cover, но таблицы чисел и строк не считаются."""
        a, b = self.span[k]; i = np.arange(b - a, dtype=np.int64); l = L[a:b]; end = np.maximum.accumulate(np.where(l >= minl, i + l, 0)) if b > a else i; return int(((end > i) & ~self.tab[a:b]).sum())

    def archive(self, k, minl, L=None, S=None, own=True):
        a, b = self.span[k]; out = np.zeros(6 + len(BINS), np.int64); self.lib.archive(P(self.t), P(self.Ls) if own else None, P(self.Ss) if own else None, P(L), P(S), N(a), N(b), minl, P(BINS), len(BINS), P(out)); assert out[5] == 0, ('ссылка ведёт не туда', self.names[k])
        seps = int((self.prog == k).sum()); return dict(осталось=int(out[0]) - seps, ссылок_своих=int(out[1]), ссылок_чужих=int(out[2]), снято_своих=int(out[3]), снято_чужих=int(out[4]), по_длине=[int(x) for x in out[6:]])


def size(a, link=LINK): return a['осталось'] + link * (a['ссылок_своих'] + a['ссылок_чужих'])


def pmap(f, xs, n=4):
    with cf.ThreadPoolExecutor(n) as ex: return list(ex.map(f, xs))


class Genes:
    """Функции от MINW до MAXW слов и их похожие (длиннее - таблицы внутри функций, их нет и в знаменателях). extra: [(имя программы, [слова...], [номер исходной функции])] - вставленные копии для проверки."""
    def __init__(self, c, ne, d, extra=(), K=8, minsim=0.5, dfmax=3000, Q=100, threads=4):
        self.c = c; F = [f for f in c.fn if MINW <= f[3] - f[2] <= MAXW]; self.f = F; self.long = [f[3] - f[2] for f in c.fn if f[3] - f[2] > MAXW]; self.prog = np.array([f[0] for f in F] + [c.P + k for k, e in enumerate(extra) for _ in e[1]], np.int32); self.file = np.array([f[1] for f in F] + [-1] * (len(self.prog) - len(F)), np.int32)
        seq = [c.t[f[2]:f[3]] for f in F] + [w for e in extra for w in e[1]]; self.size = np.array([len(s) for s in seq], np.int64); self.off = np.r_[0, np.cumsum(self.size)]; words = np.concatenate(seq).astype(np.uint32); self.n = len(F); self.P = c.P + len(extra)
        self.bin = os.path.join(d, 'genes.bin')
        with open(self.bin, 'wb') as o: np.array([len(self.prog), self.P, len(words)], np.int64).tofile(o); self.prog.tofile(o); self.off.astype(np.int64).tofile(o); words.tofile(o)
        del seq, words
        self.ne = ne; self.d = d; env = dict(os.environ, OMP_NUM_THREADS=str(threads)); r = subprocess.run([ne, 'find', self.bin, os.path.join(d, 'edges.bin'), str(K), str(minsim), str(dfmax), str(Q)], env=env, check=True, capture_output=True, text=True); self.log = r.stderr.strip()
        e = np.fromfile(os.path.join(d, 'edges.bin'), np.dtype([('a', np.int32), ('b', np.int32), ('s', np.float32)])); self.e = e[np.lexsort((e['b'], -e['s'], self.prog[e['b']], e['a']))]

    def best(self):
        """Лучшая пара каждой функции в каждой программе: ключ a*P+программа -> (b, похожесть)"""
        k = self.e['a'].astype(np.int64) * self.P + self.prog[self.e['b']]; _, i = np.unique(k, return_index=True); return k[i], self.e['b'][i], self.e['s'][i]

    def mutual(self):
        """Взаимно лучшие пары разных программ (как ортологи): (a, b, похожесть), a < b"""
        k, b, s = self.best(); a = k // self.P; back = b.astype(np.int64) * self.P + self.prog[a]; j = np.searchsorted(k, back); j[j == len(k)] = 0; ok = (k[j] == back) & (b[j] == a) & (a < b) & (self.prog[a] != self.prog[b]); return a[ok].astype(np.int32), b[ok], s[ok]

    def align(self, a, b):
        """Для пар: совпало, заменено, вставлено, потеряно слов"""
        x = os.path.join(self.d, 'pairs.bin'); y = os.path.join(self.d, 'al.bin'); np.stack([a, b], 1).astype(np.int32).tofile(x); subprocess.run([self.ne, 'align', self.bin, x, y], check=True, env=dict(os.environ, OMP_NUM_THREADS='4')); return np.fromfile(y, np.int32).reshape(-1, 4)

    def top(self, ok):
        """Наибольшая похожесть каждой функции среди функций, для которых ok(номера b, номера a) истинно; 0 - нет"""
        m = ok(self.e['b'], self.e['a']); r = np.zeros(len(self.prog), np.float32); np.maximum.at(r, self.e['a'][m], self.e['s'][m]); return r


def mutate(rng, w, rate, pool):
    """Копия функции, где доля rate слов изменена: половина замен, по четверти вставок и потерь (место случайное)."""
    out = []
    for x in w:
        u = rng.random()
        if u < rate / 2: out.append(pool[rng.integers(len(pool))])
        elif u < rate * .75: out += [x, pool[rng.integers(len(pool))]]
        elif u < rate: pass
        else: out.append(x)
    return np.array(out, np.int64)


BASE = 0x9E3779B97F4A7C15; BACK = pow(BASE, -1, 2 ** 64)


def grams(w, m=50):
    """Отпечатки всех рядов по m слов (арифметика по модулю 2^64); w - номера слов из words.code."""
    n = len(w) - m + 1
    if n <= 0: return np.zeros(0, np.uint64)
    up, down = (np.cumprod(np.r_[np.ones(1, np.uint64), np.full(len(w) - 1, b, np.uint64)]) for b in (BASE, BACK)); s = np.r_[np.zeros(1, np.uint64), np.cumsum(w.astype(np.int64).astype(np.uint64) * up)]; return (s[m:] - s[:-m]) * down[:n]
