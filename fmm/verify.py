"""FMM-01: разбор вывода fmm/flip.c и точная проверка схем (правда — fmm/scheme.py, два способа).
Каждая схема из вывода (лучшая и текущая) проверяется: (1) тензор по модулю 2 равен тензору умножения;
(2) схема как алгоритм перемножает случайные матрицы над Z2 так же, как A @ B. Ранг — число слагаемых.
python3 fmm/verify.py n m p out.txt [out.txt ...] → json в stdout."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import scheme as S


def parse(text):
    """Вывод flip.c → траектория лучших (ранг, flip, секунды), сводка, лучшая и текущая схемы."""
    lines = text.strip().split("\n"); traj = []; k = 0
    while k < len(lines) and lines[k][:2] in ("B ", "P "):  # P — уровень пула (fmm/pool.c): ранг, размер, попыток
        if lines[k].startswith("B "): _, r, f, sec = lines[k].split(); traj.append((int(r), int(f), float(sec)))
        k += 1
    head = lines[k].split(); assert head[0] == "S", head
    best_r = int(head[1]); summ = dict(zip(["best", "flips", "sec", "tries", "plus", "reverts", "reductions", "stuck"],
                                           [int(head[1]), int(head[2]), float(head[3])] + [int(x) for x in head[4:9]]))
    best = [tuple(int(x, 16) for x in lines[k + 1 + r].split()) for r in range(best_r)]; k += 1 + best_r
    c = lines[k].split(); assert c[0] == "C", c; cur_r = int(c[1])
    cur = [tuple(int(x, 16) for x in lines[k + 1 + r].split()) for r in range(cur_r)]
    return traj, summ, best, cur


def check(terms, n, m, p, seed=0):
    return {"rank": len(terms), "tensor": S.check_z2(terms, n, m, p), "algorithm": S.check_z2_random(terms, n, m, p, seed=seed)}


def report(path, n, m, p):
    traj, summ, best, cur = parse(open(path).read())
    b, c = check(best, n, m, p), check(cur, n, m, p, seed=1)
    return {"file": os.path.basename(path), "summary": summ, "trajectory": traj, "best": b, "current": c,
            "ok": b["tensor"] and b["algorithm"] and c["tensor"] and c["algorithm"] and summ["best"] == b["rank"],
            "best_scheme": [[f"{x:x}" for x in t] for t in best]}


if __name__ == "__main__":
    n, m, p = map(int, sys.argv[1:4])
    print(json.dumps([report(f, n, m, p) for f in sys.argv[4:]], ensure_ascii=False))
