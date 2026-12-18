"""FMM-01 р3 проверяющего: правда всех схем пилота вторым способом — свой разбор вывода (строки после S и после C) и своих
файлов .exp KM, свой тензор по модулю 2 (множество троек индексов, XOR), без fmm/scheme.py и fmm/verify.py.
Наш вывод: бит i·m+j у a, j·p+k у b, i·p+k у c; цель — Σ_{i,j,k} e_ij⊗e_jk⊗e_ik. KM: (a_ij)*(b_jk)*(c_ki), c транспонирован.
Запуск: PYTHONDONTWRITEBYTECODE=1 python3 truth2.py"""
import glob, json, os, re
HERE = os.path.dirname(os.path.abspath(__file__)); O = os.path.join(HERE, '_tmp', 'out')
def target(n, m, p): return {(i * m + j, j * p + k, i * p + k) for i in range(n) for j in range(m) for k in range(p)}
def tens(terms):
    acc = set()
    for a, b, c in terms:
        A = [t for t in range(64) if a >> t & 1]; B = [t for t in range(64) if b >> t & 1]; C = [t for t in range(64) if c >> t & 1]
        for x in A:
            for y in B:
                for z in C: acc ^= {(x, y, z)}
    return acc
def ours(path):
    L = open(path).read().split('\n'); S = [l for l in L if l.startswith('S ')]; assert len(S) == 1
    i = L.index(S[0]); b = int(S[0].split()[1]); best = [tuple(int(x, 16) for x in L[i + 1 + k].split()) for k in range(b)]
    j = i + 1 + b; assert L[j].startswith('C '); c = int(L[j].split()[1]); cur = [tuple(int(x, 16) for x in L[j + 1 + k].split()) for k in range(c)]
    assert all(len(t) == 3 for t in best + cur); rest = [l for l in L[j + 1 + c:] if l.strip()]; assert not rest, rest[:2]
    return best, cur
def km(path, n, m, p):
    terms = []
    for line in open(path):
        line = line.strip()
        if not line: continue
        fac = re.findall(r'\(([^()]*)\)', line); assert len(fac) == 3, line
        vec = []
        roles = (('a', lambda r, s: (r - 1) * m + (s - 1)), ('b', lambda r, s: (r - 1) * p + (s - 1)),
                 ('c', lambda r, s: (s - 1) * p + (r - 1)))
        for f, (let, idx) in zip(fac, roles):
            v = 0
            for coef, l2, r, s in re.findall(r'([+-]?\d*)\*?([abc])(\d)(\d)', f):
                assert l2 == let, (l2, let, line)
                cf = int(coef) if coef not in ('', '+', '-') else (-1 if coef == '-' else 1)
                if cf % 2: v ^= 1 << idx(int(r), int(s))
            vec.append(v)
        terms.append(tuple(vec))
    return terms
res = []; bad = []
for d in sorted(os.listdir(O)):
    for path in sorted(glob.glob(os.path.join(O, d, '*', '*.txt'))):
        name = os.path.basename(path)
        fmt = {'fmm_p1': '333', 'fmm_p3a': '444'}.get(d) or (d[-3:] if d.startswith('fmm_p3b') else name[1:4])
        n, m, p = map(int, fmt); best, cur = ours(path); T = target(n, m, p)
        for tag, sc in (('best', best), ('cur', cur)):
            nz = all(all(x) for x in sc); inf = all(a < 1 << (n * m) and b < 1 << (m * p) and c < 1 << (n * p) for a, b, c in sc)
            ok = tens(sc) == T and nz and inf; res.append((d, name, tag, len(sc), ok))
            if not ok: bad.append((d, name, tag))
    for path in sorted(glob.glob(os.path.join(O, d, '*', '*.exp'))):
        fmt = d[-3:]; n, m, p = map(int, fmt); sc = km(path, n, m, p); nz = [t for t in sc if all(t)]
        ok = tens(nz) == target(n, m, p); res.append((d, os.path.basename(path), 'km', len(nz), ok, len(sc) - len(nz)))
        if not ok: bad.append((d, os.path.basename(path)))
print('схем проверено:', len(res), '; неверных:', len(bad), bad[:5])
print('KM:', [(r[1], r[3], r[4], r[5]) for r in res if r[2] == 'km'])
json.dump({'n': len(res), 'bad': bad, 'rows': res}, open(os.path.join(HERE, 'truth2.json'), 'w'), ensure_ascii=False)
