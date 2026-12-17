"""FMM-01, попытка: мощность одностороннего точного теста Фишера для долей прогонов «лучший ≤ 47» (ветвь против базы).

Слова автора: «хм умножение больших матриц. давай пробовать». План попытки — README, §6 «Попытка: план».
Полный перебор: все исходы двух биномиальных (x0 из n у базы, x1 из n у ветви); p Фишера — сумма
гипергеометрического хвоста P(X1 ≥ x1) при фиксированных краях, тоже полным перебором. Ничего не моделируется.
Размер теста (мощность при p1 = p0) печатается рядом: он не больше α по построению условного теста.
Запуск: python3 power_attempt.py OUT_DIR → OUT_DIR/power.json и таблица в stdout. Числа PREREG — из лога раннера.
"""
import json, math, os, sys

NS = [10, 20, 30, 40, 50, 60, 80, 100, 120, 150]
ALPHAS = [0.001, 0.0025, 0.005, 0.01]
P0 = [0.0, 0.02, 0.05, 0.10]
P1 = [0.15, 0.20, 0.25, 0.30]
SIZE_P = [0.02, 0.05, 0.10, 0.20, 0.30]


def lch(n, k):
    return math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1)


def p_greater(x1, n1, x0, n0):
    """Односторонний p Фишера: P(X1 ≥ x1) при краях (n1, n0; успехов x1 + x0); X1 гипергеометрическое."""
    K, N = x1 + x0, n1 + n0
    d = lch(N, K)
    return min(1.0, sum(math.exp(lch(n1, k) + lch(n0, K - k) - d) for k in range(x1, min(K, n1) + 1)))


def pmat(n):
    """P[x0][x1] для равных ветвей n и n."""
    return [[p_greater(x1, n, x0, n) for x1 in range(n + 1)] for x0 in range(n + 1)]


def binpmf(n, p):
    if p == 0.0:
        return [1.0] + [0.0] * n
    return [math.exp(lch(n, k) + k * math.log(p) + (n - k) * math.log1p(-p)) for k in range(n + 1)]


def power(P, n, p0, p1, alpha):
    b0, b1 = binpmf(n, p0), binpmf(n, p1)
    return sum(b0[x0] * b1[x1] for x0 in range(n + 1) for x1 in range(n + 1) if P[x0][x1] <= alpha)


def main():
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    # самопроверка по известному числу: пилот П5, D 3 из 10 против E 0 из 10 — p = C(10,3)/C(20,3) = 120/1140
    chk = p_greater(3, 10, 0, 10)
    assert abs(chk - 120 / 1140) < 1e-12, chk
    rows, sizes = [], []
    for n in NS:
        P = pmat(n)
        for a in ALPHAS:
            for p0 in P0:
                for p1 in P1:
                    rows.append({"n": n, "alpha": a, "p0": p0, "p1": p1, "power": power(P, n, p0, p1, a)})
            for p in SIZE_P:
                s = power(P, n, p, p, a)
                assert s <= a + 1e-12, (n, a, p, s)
                sizes.append({"n": n, "alpha": a, "p": p, "size": s})
    json.dump({"check_p_D_vs_E_pilot": chk, "power": rows, "size": sizes}, open(os.path.join(out, "power.json"), "w"), indent=1)
    print(f"самопроверка: p(3 из 10 против 0 из 10) = {chk:.6f} (120/1140 = {120 / 1140:.6f})")
    for a in ALPHAS:
        print(f"\nα на тест = {a}: мощность (строки — p0 → p1, столбцы — n на ветвь)")
        print("p0 → p1     " + " ".join(f"{n:>6}" for n in NS))
        for p0 in P0:
            for p1 in P1:
                v = [r["power"] for r in rows if r["alpha"] == a and r["p0"] == p0 and r["p1"] == p1]
                print(f"{p0:.2f} → {p1:.2f} " + " ".join(f"{x:6.3f}" for x in v))
        print("размер (p1 = p0): " + "; ".join(f"p {p}: " + ",".join(f"{s['size']:.4f}" for s in sizes if s["alpha"] == a and s["p"] == p) for p in SIZE_P))


if __name__ == "__main__":
    main()
