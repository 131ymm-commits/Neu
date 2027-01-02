"""REG32-01 р2, проверяющий: ложный уровень критерия «помогает» по М1 (README §5: «у X решённых сидов больше хотя бы на 3
по парному счёту») при нулевом эффекте. Полный перебор (точно), 10 сидов; сид решается у X и у Y с одной вероятностью q.
Корреляция ветвей сида — ρ (общая инициализация и числа): P(оба) = q² + ρ·q(1 − q). Разность D = Σ(X_i − Y_i).
Печатает P(D ≥ 3) — долю ложного «помогает» по одной разности (одна сторона), и P(|D| ≥ 3)."""
from math import comb
def pmf_seed(q, rho):
    both = q * q + rho * q * (1 - q); x_only = q - both; y_only = q - both; none = 1 - both - x_only - y_only
    return {1: x_only, -1: y_only, 0: both + none}
def dist(q, rho, n=10):
    p = pmf_seed(q, rho); out = {0: 1.0}
    for _ in range(n):
        nxt = {}
        for d, w in out.items():
            for s, ps in p.items(): nxt[d + s] = nxt.get(d + s, 0) + w * ps
        out = nxt
    return out
print("q (доля решённых) | ρ | P(D ≥ 3) | P(|D| ≥ 3)")
for rho in (0.0, 0.5, 0.8):
    for q in (0.1, 0.2, 0.3, 0.5, 0.7):
        d = dist(q, rho); up = sum(w for k, w in d.items() if k >= 3); two = sum(w for k, w in d.items() if abs(k) >= 3)
        print(f"{q} | {rho} | {up:.4f} | {two:.4f}")
