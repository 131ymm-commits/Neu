"""CORE-03 (разведка, пилот без PREREG): малыш собирает программу для машины ядра из K=6 регистров (lean/Core3.lean).
Слова автора 21.12.2026: «Да» на «клетки матриц 2×2 и задачи с двумя регистрами… сеть уже должна думать».
Регистр i: rᵢ ← (cᵢ·r[srcᵢ] + useᵢ·f1ᵢ·f2ᵢ) mod M, src ∈ {нет, r0..r5}, c ∈ {0,1,10}, use ∈ {0,1}, f ∈ {1, a, b, r0..r5}; M ∈ 2..12, out ∈ r0..r5.
Пространство ≈ (7·3·2·9·9)⁶·11·6 ≈ 2·10²³ — перебор невозможен. Сеть-выбиратель — факторизованные softmax (REINFORCE, пачка 32, длины 4–7).
Решение для клеток существует (линии задержки a и b, произведение на предпоследнем шаге) — check_known() проверяет это до обучения.
Задачи: 4 клетки (A·B)[i][j] mod 10 (как kid2.mmcell), Σ aₜbₜ mod 10, (a+b) mod 9. Контроль: случайная программа.
GRU без ядра — архивные числа kid6 / MATMUL-2 (не тот же прогон). 10 сидов; мера — точность на 7, 10, 20 цифрах."""
import json, subprocess, sys
import numpy as np
K = 6; SRC = list(range(K + 1)); C = [0, 1, 10]; USE = [0, 1]; FAC = list(range(K + 3)); MS = list(range(2, 13)); OUT = list(range(K))
HEADS = [SRC, C, USE, FAC, FAC] * K + [MS, OUT]
def mtx(x): return [[x // 1000 % 10, x // 100 % 10], [x // 10 % 10, x % 10]]
def cell(i, j): return lambda a, b: (mtx(a)[i][0] * mtx(b)[0][j] + mtx(a)[i][1] * mtx(b)[1][j]) % 10
def dotd(a, b):
    s = 0
    while a or b: s += (a % 10) * (b % 10); a //= 10; b //= 10
    return s % 10
TASKS = [(f"2×2 [{i}][{j}]", cell(i, j)) for i in (0, 1) for j in (0, 1)] + [("Σ aₜbₜ mod 10", dotd), ("(a+b) mod 9", lambda a, b: (a + b) % 9)]

def run_batch(prog, A, B):
    """A, B: n×T цифр (выровнены справа нулями слева). Векторно по пачке."""
    M, out = prog[-2], prog[-1]; ins = [prog[5 * i:5 * i + 5] for i in range(K)]; n, T = A.shape; R = np.zeros((n, K), np.int64)
    for t in range(T):
        a, b = A[:, t], B[:, t]; F = np.column_stack([np.ones(n, np.int64), a, b, R]); new = np.empty_like(R)
        for i, (src, c, use, f1, f2) in enumerate(ins):
            x = R[:, src - 1] if src else 0; new[:, i] = (c * x + use * F[:, f1] * F[:, f2]) % M
        R = new
    return R[:, out]

def sample(rng, n, nd):
    A = np.column_stack([rng.integers(1, 10, n)] + [rng.integers(0, 10, n) for _ in range(nd - 1)])
    B = np.column_stack([rng.integers(1, 10, n)] + [rng.integers(0, 10, n) for _ in range(nd - 1)])
    val = lambda D: [int("".join(map(str, r))) for r in D]; return A, B, val(A), val(B)

def acc(prog, f, rng, nd, n):
    A, B, a, b = sample(rng, n, nd); return float(np.mean(run_batch(prog, A, B) == np.array([f(x, y) for x, y in zip(a, b)])))

KNOWN00 = [0, 0, 1, 1, 0,  1, 1, 0, 0, 0,  0, 0, 1, 2, 0,  3, 1, 0, 0, 0,  0, 0, 1, 4, 6,  5, 1, 1, 4, 5,  10, 5]
# r0←a; r1←r0; r2←b; r3←r2; r4←r1·r3; r5←r4 + r1·r2 (f: 0→1, 1→a, 2→b, 3+j→rj); M 10, out r5

def check_known():
    rng = np.random.default_rng(1); return acc(KNOWN00, TASKS[0][1], rng, 7, 2000), acc(KNOWN00, TASKS[0][1], rng, 20, 2000)

def train(seed, f, steps, lr=0.3, rand=False):
    rng = np.random.default_rng(seed); W = [np.zeros(len(h)) for h in HEADS]; base = 0.0; curve = []
    for s in range(0 if rand else steps):
        ps = [np.exp(w - w.max()) / np.exp(w - w.max()).sum() for w in W]; ks = [rng.choice(len(p), p=p) for p in ps]
        R = acc([h[k] for h, k in zip(HEADS, ks)], f, rng, int(rng.integers(4, 8)), 32)
        for w, p, k in zip(W, ps, ks): g = -p; g[k] += 1; w += lr * (R - base) * g
        base += .02 * (R - base)
        if s % 1000 == 0: curve.append(round(base, 3))
    prog = [h[int(rng.integers(len(h)))] for h in HEADS] if rand else [h[int(w.argmax())] for h, w in zip(HEADS, W)]
    return {"prog": [int(x) for x in prog], "curve": curve, **{str(nd): acc(prog, f, rng, nd, 1000) for nd in (7, 10, 20)}}

if __name__ == "__main__":
    if sys.argv[1] == "--check":
        k7, k20 = check_known(); rng = np.random.default_rng(7); L = []
        for _ in range(3000):
            prog = [int(h[int(rng.integers(len(h)))]) for h in HEADS]; A, B, a, b = sample(rng, 1, int(rng.integers(1, 25))); L.append((prog, A, B, a[0], b[0]))
        inp = "".join(f"{p[-2]} {p[-1]} {a} {b} " + " ".join(map(str, p[:-2])) + "\n" for p, _, _, a, b in L)
        out = subprocess.run([sys.argv[2]], input=inp, capture_output=True, text=True).stdout.split()
        bad = sum(int(o) != int(run_batch(p, A, B)[0]) for o, (p, A, B, _, _) in zip(out, L)) + abs(len(out) - len(L))
        print("известная программа [0][0]: 7 цифр", k7, "20 цифр", k20, "; Lean против Python: расхождений", bad, "из", len(L))
        print("ИТОГ: всё прошло" if bad == 0 and k7 == 1.0 and k20 == 1.0 else "ИТОГ: ОШИБКА"); sys.exit()
    steps = int(sys.argv[2]); R = {"core": {}, "random": {}}
    for name, f in TASKS:
        R["core"][name] = [train(s, f, steps) for s in range(10)]; R["random"][name] = [train(s, f, 0, rand=True) for s in range(10)]
        for k in ("core", "random"):
            v = R[k][name]; print(k, name, {nd: round(float(np.mean([x[nd] for x in v])), 3) for nd in ("7", "10", "20")},
                                  "решено сидов (20 цифр ≥ 0,99):", sum(x["20"] >= .99 for x in v), flush=True)
        json.dump(R, open(sys.argv[1], "w"), ensure_ascii=False)
