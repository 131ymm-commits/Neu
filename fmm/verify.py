"""FMM-01: разбор вывода fmm/flip.c и точная проверка схем (правда — fmm/scheme.py, два способа).
Каждая схема из вывода (лучшая и текущая) проверяется: (1) тензор по модулю 2 равен тензору умножения;
(2) схема как алгоритм перемножает случайные матрицы над Z2 так же, как A @ B; (3) биты множителей в пределах формата,
множители ненулевые. Ранг — число слагаемых. Трасса B сверяется со схемой; хвост и расхождения со сводкой — ошибка.
Несводимость (KM Def. 2) — справочное поле irreducible, в ok не входит.
Строгий разбор, поля in_format, nonzero и сверка трассы — патч проверяющего (раунд 1 FMM-01, находка 2), наложен как есть.
python3 fmm/verify.py n m p out.txt [out.txt ...] → json в stdout."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import scheme as S


def parse(text):
    """Вывод flip.c / pool.c → трасса лучших (ранг, flip, секунды), сводка, лучшая и текущая схемы.
    Строго (раунд 1 проверяющего, № 2): строки схем считаются до строки «C» и до конца файла; расхождение со сводкой S или
    со строкой C, лишние поля, хвост после текущей схемы (второй прогон в том же файле) — ValueError."""
    lines = text.rstrip("\n").split("\n"); traj = []; k = 0
    while k < len(lines) and lines[k][:2] in ("B ", "P "):  # P — уровень пула (fmm/pool.c): ранг, размер, попыток
        f = lines[k].split()
        if len(f) != 4: raise ValueError(f"строка {k + 1}: {lines[k]!r}")
        if f[0] == "B": traj.append((int(f[1]), int(f[2]), float(f[3])))
        k += 1
    head = lines[k].split() if k < len(lines) else []
    if len(head) != 9 or head[0] != "S": raise ValueError(f"нет сводки S: {head}")
    summ = dict(zip(["best", "flips", "sec", "tries", "plus", "reverts", "reductions", "stuck"],
                    [int(head[1]), int(head[2]), float(head[3])] + [int(x) for x in head[4:9]]))
    k += 1; best = []
    while k < len(lines) and not lines[k].startswith("C "):
        g = lines[k].split()
        if len(g) != 3: raise ValueError(f"строка {k + 1} лучшей схемы: {lines[k]!r}")
        best.append(tuple(int(x, 16) for x in g)); k += 1
    if k == len(lines): raise ValueError("нет строки C")
    c = lines[k].split()
    if len(c) != 2: raise ValueError(f"строка C: {lines[k]!r}")
    cur = []
    for line in lines[k + 1:]:
        g = line.split()
        if len(g) != 3: raise ValueError(f"хвост после текущей схемы: {line!r}")
        cur.append(tuple(int(x, 16) for x in g))
    if summ["best"] != len(best) or int(c[1]) != len(cur):
        raise ValueError(f"сводка: лучшая {summ['best']} при {len(best)} строках, текущая {c[1]} при {len(cur)}")
    return traj, summ, best, cur


def gf2_rank(vs):
    piv = {}
    for v in vs:
        while v:
            h = v.bit_length() - 1
            if h not in piv:
                piv[h] = v
                break
            v ^= piv[h]
    return len(piv)


def irreducible(terms):
    """KM Def. 2 над Z2: нет нулевых множителей; в каждой группе слагаемых с общим множителем множители каждой другой позиции
    линейно независимы. Справочно, в ok не входит: у пула KM схема уровня может быть ещё сводима (одно сведение за алгоритм 1),
    и тогда её настоящий ранг ниже записанного — это надо видеть в отчёте."""
    if any(not (a and b and c) for a, b, c in terms): return False
    for x in range(3):
        groups = {}
        for t in terms: groups.setdefault(t[x], []).append(t)
        for g in groups.values():
            if len(g) > 1 and any(gf2_rank([t[y] for t in g]) < len(g) for y in range(3) if y != x): return False
    return True


def check(terms, n, m, p, seed=0):
    L = (n * m, m * p, n * p)
    return {"rank": len(terms), "tensor": S.check_z2(terms, n, m, p), "algorithm": S.check_z2_random(terms, n, m, p, seed=seed),
            "in_format": all(t[q] < (1 << L[q]) for t in terms for q in range(3)),  # биты вне формата правда не видит
            "nonzero": all(t[0] and t[1] and t[2] for t in terms),
            "irreducible": irreducible(terms)}


def report(path, n, m, p):
    traj, summ, best, cur = parse(open(path).read())
    b, c = check(best, n, m, p), check(cur, n, m, p, seed=1)
    ranks = [r for r, _, _ in traj]  # трасса сверяется с проверенной схемой: ни одна строка B не ниже её ранга
    consistent = bool(ranks) and ranks[-1] == b["rank"] and min(ranks) == b["rank"] and all(x > y for x, y in zip(ranks, ranks[1:]))
    return {"file": os.path.basename(path), "summary": summ, "trajectory": traj, "best": b, "current": c, "consistent": consistent,
            "ok": all(b[k] and c[k] for k in ("tensor", "algorithm", "in_format", "nonzero")) and consistent,
            "best_scheme": [[f"{x:x}" for x in t] for t in best]}


if __name__ == "__main__":
    n, m, p = map(int, sys.argv[1:4])
    print(json.dumps([report(f, n, m, p) for f in sys.argv[4:]], ensure_ascii=False))
