"""Независимый пересчёт калибровки линии малыша (раунд KID-SYNTH р1 проверяющего).
Читает ROWS из tools/self_calibration.py (импорт безопасен: main() под __main__). Ничего не пишет в репозиторий."""
import os, sys, random, collections
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
from self_calibration import ROWS

# 0. исходы вне {0, 1, None}?
odd = [r for r in ROWS if r[5] not in (0, 1, None)]
print('исходы вне {0,1,None}:', len(odd))

# 1. правило заголовка, переписанное с main() независимо (S2 ×5, без заметки «(после пилота)», исход не None)
def header_rows():
    out = []
    for r in ROWS:
        k = 5 if r[0] == 'S2' else 1
        if r[5] is None or r[6].startswith('(после пилота)'): continue
        out += [r] * k
    return out
D = header_rows()
def st(rows):
    n = len(rows); p = [r[4] for r in rows]; o = [r[5] for r in rows]
    b = sum((a - c) ** 2 for a, c in zip(p, o)) / n; c = sum(p) / n; h = sum(o) / n
    return dict(n=n, hit=sum(o), brier=round(b, 4), conf=round(c, 4), rate=round(h, 4), selfdec=round(c - h, 4))
line = [r for r in D if r[0].startswith('KIDLAB-01')]; rest = [r for r in D if not r[0].startswith('KIDLAB-01')]
print('вся', st(D)); print('линия', st(line)); print('остальная', st(rest))

# 2. разложение Мёрфи по точным значениям p (REL − RES + UNC)
def murphy(rows):
    n = len(rows); base = sum(r[5] for r in rows) / n
    g = collections.defaultdict(list)
    for r in rows: g[r[4]].append(r[5])
    rel = sum(len(v) * (p - sum(v) / len(v)) ** 2 for p, v in g.items()) / n
    res = sum(len(v) * (sum(v) / len(v) - base) ** 2 for p, v in g.items()) / n
    unc = base * (1 - base)
    return dict(REL=round(rel, 4), RES=round(res, 4), UNC=round(unc, 4), brier=round(rel - res + unc, 4))
print('Мёрфи линия', murphy(line)); print('Мёрфи остальная', murphy(rest))
# и по корзинам ширины 0,1 (устойчивость к числу групп)
def murphy_bins(rows, w=0.1):
    n = len(rows); base = sum(r[5] for r in rows) / n
    g = collections.defaultdict(list)
    for r in rows: g[min(int(r[4] / w), int(1 / w) - 1)].append((r[4], r[5]))
    rel = sum(len(v) * (sum(p for p, _ in v) / len(v) - sum(o for _, o in v) / len(v)) ** 2 for v in g.values()) / n
    res = sum(len(v) * (sum(o for _, o in v) / len(v) - base) ** 2 for v in g.values()) / n
    return dict(REL=round(rel, 4), RES=round(res, 4))
print('корзины 0,1: линия', murphy_bins(line), 'остальная', murphy_bins(rest))

# 3. кластерный бутстреп по меткам опытов (строки одного опыта связаны)
def clusters(rows):
    g = collections.OrderedDict()
    for r in rows: g.setdefault(r[0], []).append(r)
    return list(g.values())
CL, CR = clusters(line), clusters(rest)
print('кластеров: линия', len(CL), 'остальная', len(CR))
rng = random.Random(20261215)
def boot(B=4000):
    db, ds, dc = [], [], []
    for _ in range(B):
        a = [r for c in (rng.choice(CL) for _ in CL) for r in c]
        b = [r for c in (rng.choice(CR) for _ in CR) for r in c]
        sa, sb = st(a), st(b)
        db.append(sa['brier'] - sb['brier']); ds.append(sa['selfdec'] - sb['selfdec'])
    q = lambda x, t: sorted(x)[int(t * len(x))]
    return dict(dBrier=(round(st(line)['brier'] - st(rest)['brier'], 4), q(db, .025), q(db, .975)),
                dSelfdec=(round(st(line)['selfdec'] - st(rest)['selfdec'], 4), q(ds, .025), q(ds, .975)))
print('кластерный бутстреп (процентили 2,5–97,5 %):', boot())

# 4. дух правила заголовка: строки линии, записанные после пилота (слово в тексте ожидания, не в заметке)
pp = [r for r in line if 'после пилота' in r[1]]
print('строк линии с «после пилота» в тексте ожидания:', len(pp), sorted(collections.Counter(r[0] for r in pp).items()))
print('линия без них', st([r for r in line if 'после пилота' not in r[1]]))
post_rest = [r for r in ROWS if r[5] is not None and r[6].startswith('(после пилота)')]
print('остальная + её строки «(после пилота)»', st(rest + post_rest), 'их число', len(post_rest))

# 5. крупные промахи |p − исход| ≥ 0,7 на линии
big = [r for r in line if abs(r[4] - r[5]) >= 0.7 - 1e-12]
print('крупных промахов:', len(big))
for r in big: print('  ', r[0], '|', r[1][:70], '| p', r[4], 'исход', r[5])
