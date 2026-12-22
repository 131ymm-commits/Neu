"""FMM-01 р3 проверяющего: опубликованные схемы KM (solutions, клон e31a0a0f — только чтение файлов, их код не собирается и не запускается)
для форматов попытки. Своя правда (тензор по модулю 2, функции — копия truth2.py) и число пар слагаемых с общим множителем (пара с общим
множителем — единственное, что даёт flip; ноль пар — схема изолирована: flip нет, у walk 0 и walk 1 остаются только плюс-переходы).
Запуск: PYTHONDONTWRITEBYTECODE=1 python3 trap/published_isolation.py ПАПКА_solutions"""
import itertools, json, os, re, sys
def target(n, m, p): return {(i * m + j, j * p + k, i * p + k) for i in range(n) for j in range(m) for k in range(p)}
def tens(terms):
    acc = set()
    for a, b, c in terms:
        A = [t for t in range(64) if a >> t & 1]; B = [t for t in range(64) if b >> t & 1]; C = [t for t in range(64) if c >> t & 1]
        for x in A:
            for y in B:
                for z in C: acc ^= {(x, y, z)}
    return acc
def km(path, n, m, p):
    terms = []
    for line in open(path):
        line = line.strip()
        if not line: continue
        while True:
            q = line.lstrip('+-')
            if not q.startswith('('): break
            d, close = 0, None
            for i, ch in enumerate(q):
                d += (ch == '(') - (ch == ')')
                if d == 0: close = i; break
            if close != len(q) - 1: break
            line = q[1:-1]
        fac, depth, cur = [], 0, ''
        for ch in line:
            depth += (ch == '(') - (ch == ')')
            if ch == '*' and depth == 0: fac.append(cur); cur = ''
            else: cur += ch
        fac.append(cur); assert len(fac) == 3, line
        vec = []
        roles = (('a', lambda r, s: (r - 1) * m + (s - 1)), ('b', lambda r, s: (r - 1) * p + (s - 1)), ('c', lambda r, s: (s - 1) * p + (r - 1)))
        for f, (let, idx) in zip(fac, roles):
            v = 0
            for coef, l2, r, s in re.findall(r'([+-]?\d*)\*?([abc])(\d)(\d)', f):
                assert l2 == let, (l2, let, line)
                cf = int(coef) if coef not in ('', '+', '-') else (-1 if coef == '-' else 1)
                if cf % 2: v ^= 1 << idx(int(r), int(s))
            vec.append(v)
        terms.append(tuple(vec))
    return terms
D = sys.argv[1]; out = []
for name in ('444-47-mod2.exp', '444-49-mod0.exp', '445-60-mod2.exp', '445-62-mod0.exp', '455-76-mod0.exp', '555-95-mod2.exp', '555-97-mod0.exp', '555-97-mod0a.exp',
             '345-47-mod0.exp', '355-58-mod0.exp', '255-40-mod0.exp', '245-33-mod0.exp', '344-38-mod0.exp', '335-36-mod0.exp'):
    n, m, p = map(int, name[:3]); allt = km(os.path.join(D, name), n, m, p); terms = [t for t in allt if all(t)]
    ok = tens(terms) == target(n, m, p)
    one = sum(1 for s, t in itertools.combinations(terms, 2) if any(s[x] == t[x] for x in range(3)))
    two = sum(1 for s, t in itertools.combinations(terms, 2) if sum(s[x] == t[x] for x in range(3)) >= 2)
    out.append({'file': name, 'rows': len(allt), 'rank_mod2': len(terms), 'truth_mod2': ok, 'pairs_common_factor': one, 'pairs_two_common': two, 'isolated': one == 0})
    print(json.dumps(out[-1], ensure_ascii=False), flush=True)
json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'published_isolation.json'), 'w'), ensure_ascii=False, indent=1)
