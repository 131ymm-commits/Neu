"""ONION-05, после данных: куда делось то, что было общим у клонов. moved.py ПАПКА_РЕЗУЛЬТАТА РАБОЧАЯ_ПАПКА [ДАТЫ.json]
Кусок - ряд из 50 слов. Общий на дату - есть хотя бы у двух клонов. Смотрим, где он теперь: в библиотеке, у двух клонов и больше, у одного, нигде.
Для сравнения те же доли у остального кода тех же клонов на ту же дату. Отдельно: где куски библиотеки появились раньше, в клонах или в ней самой."""
import concurrent.futures as cf, json, multiprocessing as mp, os, shutil, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
import count as K, tools as T, words as W


def lay(files, m):
    """Отпечатки рядов по m слов, их места в сплошном счёте слов программы и всего слов; ряд не переходит из файла в файл"""
    H, at, n = [], [], 0
    for f in files: h = T.grams(f[2], m); H.append(h); at.append(n + np.arange(len(h), dtype=np.int64)); n += len(f[2])
    return (np.concatenate(H), np.concatenate(at), n) if H else (np.zeros(0, np.uint64), np.zeros(0, np.int64), 0)


def cov(at, ok, n, m):
    """Какие слова накрыты рядами с пометкой ok"""
    d = np.zeros(n + 1, np.int32); np.add.at(d, at[ok], 1); np.add.at(d, at[ok] + m, -1); return np.cumsum(d[:-1]) > 0


def among(u, back, b):
    """Какие отпечатки есть в наборе b; u - они же без повторов и по возрастанию, back - откуда взялись; b по возрастанию"""
    if not len(b): return np.zeros(len(back), bool)
    z = np.searchsorted(b, u); z[z == len(b)] = 0; return (b[z] == u)[back]


def mark(first, lib, u, k):
    """Кусок библиотеки lib[i] встретился на дате k; u по возрастанию, без повторов"""
    if not len(lib) or not len(u): return
    z = np.searchsorted(lib, u); z[z == len(lib)] = 0; z = z[lib[z] == u]; first[z] = np.minimum(first[z], k)


def several(sets, q=2):
    """Отпечатки, которые есть хотя бы у q программ"""
    if not sets: return np.zeros(0, np.uint64)
    u, c = np.unique(np.concatenate(sets), return_counts=True); return u[c >= q]


def grab(names, at, tmp, tag, url):
    with cf.ThreadPoolExecutor(6) as ex: repos = dict(zip(names, ex.map(lambda n: K.fetch(url(n), at[n], os.path.join(tmp, tag)), names)))
    with mp.get_context('fork').Pool(4) as pool: raw = {n: W.program(repos[n], at[n], pool)[0] for n in names}
    shutil.rmtree(os.path.join(tmp, tag)); return raw


def main(out, tmp, dates=os.path.join(HERE, '..', '..', '..', 'gha_out', 'onion05_time', 'dates.json'), pins=None, url=lambda n: n):
    t0 = time.time(); log = lambda *a: print(f'{time.time() - t0:7.1f} с', *a, flush=True); os.makedirs(out, exist_ok=True); D = {x: v['коммиты'] for x, v in json.load(open(dates)).items()}; pins = pins or K.pinned()
    raw = grab(K.LIBS + K.APPS, {n: pins[n] for n in K.LIBS + K.APPS}, tmp, 'now', url); L = [f for n in K.LIBS for f in raw[n]]; hl, al, nl = lay(L, 50); lib = np.unique(hl); lib20 = np.unique(lay(L, 20)[0]); now = [np.unique(lay(raw[n], 50)[0]) for n in K.APPS]; one, two = several(now, 1), several(now, 2); del raw, now, L; log('снимок последний, слов библиотеки', nl)
    first_app, first_lib = (np.full(len(lib), len(D), np.int8) for _ in range(2)); R = dict(слов_библиотеки=nl, даты={})
    for k, (x, at) in enumerate(D.items()):
        raw = grab(list(at), at, tmp, x, url); apps = {n: lay(raw[n], 50) for n in at if n in K.APPS}; sets = [np.unique(v[0]) for v in apps.values()]; com = several(sets, 2)
        for u in sets: mark(first_app, lib, u, k)
        old = [np.unique(lay(raw[n], 50)[0]) for n in at if n in K.LIBS]
        for u in old: mark(first_lib, lib, u, k)
        S = {t: dict(слов=0, в_библиотеке=0, в_библиотеке_от_20=0, у_двух=0, у_одного=0, нигде=0, в_библиотеке_и_у_двух=0, в_библиотеке_и_у_одного=0, в_библиотеке_и_ни_у_кого=0) for t in ('общее', 'остальное')}
        for n, (h, a, w) in apps.items():
            q = np.unique(h, return_inverse=True); c = cov(a, among(*q, com), w, 50); inlib = cov(a, among(*q, lib), w, 50); h2, a2, _ = lay(raw[n], 20); in20 = cov(a2, among(*np.unique(h2, return_inverse=True), lib20), w, 20) | inlib; both = cov(a, among(*q, two), w, 50); solo = cov(a, among(*q, one), w, 50) & ~both; t, o = both & ~inlib, solo & ~inlib
            for tag, m in (('общее', c), ('остальное', ~c)):
                for key, v in (('слов', m), ('в_библиотеке', m & inlib), ('в_библиотеке_от_20', m & in20), ('у_двух', m & t), ('у_одного', m & o), ('нигде', m & ~inlib & ~t & ~o), ('в_библиотеке_и_у_двух', m & inlib & both), ('в_библиотеке_и_у_одного', m & inlib & solo), ('в_библиотеке_и_ни_у_кого', m & inlib & ~both & ~solo)): S[tag][key] += int(v.sum())
        R['даты'][x] = S; log(x, json.dumps(S, ensure_ascii=False))
    z = np.searchsorted(lib, hl); a, b = first_app[z], first_lib[z]; none = len(D); left = np.ones(nl, bool); O = {}
    for tag, ok in (('раньше в клонах', a < b), ('в клонах и в библиотеке к одной дате', (a == b) & (a < none)), ('раньше в библиотеке', (b < a) & (a < none)), ('в клонах на эти даты не было', a == none)): v = cov(al, ok, nl, 50) & left; O[tag] = int(v.sum()); left &= ~v
    O['вне рядов от 50 слов'] = int(left.sum()); R['откуда библиотека'] = O; log(json.dumps(O, ensure_ascii=False)); json.dump(R, open(os.path.join(out, 'moved.json'), 'w'), ensure_ascii=False, indent=1); return R


def test(tmp):
    """Заглушка с известным ответом: общее a и b переехало в библиотеку, часть осталась у обоих, часть исчезла; ещё часть скопирована в библиотеку, а у обоих или у одного осталась; своё у a тоже частью ушло в библиотеку"""
    import random, subprocess
    rnd = random.Random(4); word = lambda: 'v' + str(rnd.randrange(10 ** 9)); func = lambda k: f'fn f{rnd.randrange(10 ** 9)}() {{ ' + ' '.join(f'{word()} = {word()} + {rnd.randrange(10 ** 6)};' for _ in range(k)) + ' }\n'; W_ = lambda t: len(W.rust(t)[0]); src = os.path.join(tmp, 'src'); at = {}

    def commit(n, text):
        d = os.path.join(src, n); os.makedirs(os.path.join(d, 'src'), exist_ok=True)
        if not os.path.isdir(os.path.join(d, '.git')): subprocess.run(['git', 'init', '-q', d], check=True)
        open(os.path.join(d, 'src', 'lib.rs'), 'w').write(text); subprocess.run(['git', '-C', d, 'add', '-A'], check=True); subprocess.run(['git', '-C', d, '-c', 'user.name=t', '-c', 'user.email=t@t', 'commit', '-q', '--allow-empty', '-m', 'x'], check=True); return subprocess.run(['git', '-C', d, 'rev-parse', 'HEAD'], capture_output=True, text=True, check=True).stdout.strip()
    moved, stay, gone, own_a, own_b, own_moved, born, copied, half = (func(k) for k in (90, 40, 30, 100, 110, 25, 60, 70, 50)); K.LIBS, K.APPS = ['lib'], ['a', 'b']
    d1 = dict(a=commit('a', moved + stay + gone + copied + half + own_a + own_moved), b=commit('b', moved + stay + gone + copied + half + own_b)); d2 = dict(a=commit('a', stay + copied + half + own_a), b=commit('b', stay + copied + own_b), lib=commit('lib', moved + copied + half + own_moved)); end = dict(a=d2['a'], b=d2['b'], lib=commit('lib', moved + copied + half + own_moved + born))
    f = os.path.join(tmp, 'd.json'); json.dump({'1': {'коммиты': d1}, '2': {'коммиты': d2}}, open(f, 'w')); r = main(os.path.join(tmp, 'out'), os.path.join(tmp, 'work'), f, end, lambda n: os.path.join(src, n)); g, o = r['даты']['1']['общее'], r['даты']['1']['остальное']; near = lambda x, y: abs(x - y) <= 100   # край куска в 50 слов может зацепить соседний
    ok = [near(g['слов'], 2 * W_(moved + stay + gone + copied + half)), near(g['в_библиотеке'], 2 * W_(moved + copied + half)), near(g['в_библиотеке_и_ни_у_кого'], 2 * W_(moved)), near(g['в_библиотеке_и_у_двух'], 2 * W_(copied)), near(g['в_библиотеке_и_у_одного'], 2 * W_(half)), g['в_библиотеке'] == g['в_библиотеке_и_у_двух'] + g['в_библиотеке_и_у_одного'] + g['в_библиотеке_и_ни_у_кого'], near(g['у_двух'], 2 * W_(stay)), near(g['нигде'], 2 * W_(gone)), near(o['в_библиотеке'], W_(own_moved)), near(o['у_одного'], W_(own_a + own_b)), near(r['откуда библиотека']['раньше в клонах'], W_(moved + copied + half + own_moved)), near(r['откуда библиотека']['в клонах на эти даты не было'], W_(born)), near(r['даты']['2']['общее']['в_библиотеке'], 2 * W_(copied))]; print('проверок', len(ok), 'не сошлось', ok.count(False), ok); return all(ok)


if __name__ == '__main__': sys.exit(0 if test(sys.argv[2]) else 1) if sys.argv[1] == 'test' else main(*sys.argv[1:4])
