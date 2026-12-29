"""ONION-13, сверх плана (†): насколько ответы держатся на выборе способа. На решение не влияет, в отчёте помечено знаком †."""
import random
from statistics import median, quantiles
import rules as R
KINDS = (R.PLAIN, *R.IMAGES)

def other_quartiles(rows_of):
    """Запись запуска, если разброс повторов считать вторым принятым способом квартилей. rows_of(буквы) — строки запусков трёх раннеров."""
    found = {}
    for g, what in (("Р", "cli"), ("Х", "cli"), ("В", "gui")):
        for k in KINDS:
            good = []
            for rows in rows_of(what):
                t = {}
                for r in rows:
                    if r[1] == g and r[2] == k: a = t.setdefault(r[3], ([], [])); r[4] is not None and a[0].append(r[4]); r[10] is not None and a[1].append(r[10])
                m = [(median(a), median(b), (lambda q: q[2] - q[0])(quantiles(a, n=4, method="inclusive"))) for a, b in t.values() if len(a) >= 3 and len(b) >= 3]
                good.append(median(a - b for a, b, _ in m) > median(s for *_, s in m) and median((a - b) / a for a, b, _ in m) >= R.TENTH)
            found[g, k] = R.agree(good, "беру", "бросаю")
    return found

def replay(rows, g, k, times=4000, seed=13):
    """Как часто типичная задержка первого запуска переходит границу, если круги разыграть заново."""
    d, turns, rnd, over = {}, sorted({r[0] for r in rows}), random.Random(seed), 0
    for r in rows:
        if r[1] == g and r[4] is not None: d[r[0], r[2], r[3]] = r[4]
    names = {n for _, _, n in d}
    for _ in range(times):
        pick = [rnd.choice(turns) for _ in turns]; gaps = []
        for n in names:
            a, b = ([d[t, x, n] for t in pick if (t, x, n) in d] for x in (k, R.PLAIN))
            if a and b: gaps.append(median(a) - median(b))
        over += median(gaps) > R.SLOW
    return over / times
