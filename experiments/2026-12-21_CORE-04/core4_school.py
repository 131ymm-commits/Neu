"""CORE-04 (разведка, пилот без PREREG): малыш с библиотекой выученных кусков и уроками по ступеням.
Слова автора 21.12.2026: «да делай мне нравится» (на предложение CORE-04 после провала CORE-03 на клетках 2×2).
Машина — та же, что в CORE-03 (Core3.lean): регистры, rᵢ ← (cᵢ·r[srcᵢ] + useᵢ·f1ᵢ·f2ᵢ) mod 10, все по старым значениям.
Урок = поиск ОДНОГО нового регистра (как в CORE-02, где поиск работает) над входами {1, a, b, все прежние регистры, сам}.
Выдержал урок (≥ 0,99 на длинах 4–7) — регистр навсегда в библиотеке; следующий урок может его читать.
Ступени учителя: aₙ, aₙ₋₁, aₙ₋₂, bₙ, bₙ₋₁, bₙ₋₂, произведения aₙ₋ᵢbₙ₋ⱼ (i, j ∈ 0..2), затем 4 клетки и Σ aₜbₜ.
Контроль «ложная школа»: те же ступени, но вместо произведений — суммы aₙ₋ᵢ + bₙ₋ⱼ (библиотека того же размера, другое содержание).
Контроль без школы — CORE-03 (100 тыс. шагов на задачу, тот же выбиратель, 0 из 10 на клетках).
Каждая итоговая программа клетки — обычная программа Core3; её ответы сверяются с Lean (--check)."""
import json, subprocess, sys
import numpy as np
M = 10
def mtx_cell(i, j):
    # A = [[a₋₄, a₋₃], [a₋₂, a₋₁]] по последним 4 цифрам (как kid2.mtx); индекс −1 — последняя цифра
    pos = lambda r, c: -4 + 2 * r + c
    return lambda A, B: (A[:, pos(i, 0)] * B[:, pos(0, j)] + A[:, pos(i, 1)] * B[:, pos(1, j)]) % 10

def lessons(fake=False):
    L = [(f"a[-{k+1}]", lambda A, B, k=k: A[:, -1 - k]) for k in range(3)] + [(f"b[-{k+1}]", lambda A, B, k=k: B[:, -1 - k]) for k in range(3)]
    for i in range(3):
        for j in range(3):
            if fake: L.append((f"a[-{i+1}]+b[-{j+1}]", lambda A, B, i=i, j=j: (A[:, -1 - i] + B[:, -1 - j]) % 10))
            else: L.append((f"a[-{i+1}]·b[-{j+1}]", lambda A, B, i=i, j=j: (A[:, -1 - i] * B[:, -1 - j]) % 10))
    return L
FINAL = [(f"2×2 [{i}][{j}]", mtx_cell(i, j)) for i in (0, 1) for j in (0, 1)] + [("Σ aₜbₜ mod 10", lambda A, B: (A * B).sum(1) % 10)]

def run_regs(regs, A, B):
    n, T = A.shape; K = len(regs); R = np.zeros((n, K), np.int64)
    for t in range(T):
        F = np.column_stack([np.ones(n, np.int64), A[:, t], B[:, t], R]); new = np.empty_like(R)
        for i, (src, c, use, f1, f2) in enumerate(regs):
            x = R[:, src - 1] if src else 0; new[:, i] = (c * x + use * F[:, f1] * F[:, f2]) % M
        R = new
    return R

def sample(rng, n, nd):
    return tuple(np.column_stack([rng.integers(1, 10, n)] + [rng.integers(0, 10, n) for _ in range(nd - 1)]) for _ in range(2))

def acc(regs, f, rng, nd, n):
    A, B = sample(rng, n, nd); return float(np.mean(run_regs(regs, A, B)[:, -1] == f(A, B)))

def lesson(lib, f, rng, steps, lr=0.5):
    """Поиск одного нового регистра над библиотекой lib. Возвращает (регистр, точность, шагов)."""
    K = len(lib) + 1; heads = [list(range(K + 1)), [0, 1, 10], [0, 1], list(range(K + 3)), list(range(K + 3))]
    W = [np.zeros(len(h)) for h in heads]; base = 0.0
    for s in range(steps):
        ps = [np.exp(w - w.max()) / np.exp(w - w.max()).sum() for w in W]; ks = [rng.choice(len(p), p=p) for p in ps]
        R = acc(lib + [[h[k] for h, k in zip(heads, ks)]], f, rng, int(rng.integers(4, 8)), 32)
        for w, p, k in zip(W, ps, ks): g = -p; g[k] += 1; w += lr * (R - base) * g
        base += .05 * (R - base)
        if s % 500 == 499:
            best = [h[int(w.argmax())] for h, w in zip(heads, W)]
            if acc(lib + [best], f, rng, int(rng.integers(4, 8)), 500) >= .99: return best, s + 1
    return [h[int(w.argmax())] for h, w in zip(heads, W)], steps

def school(seed, fake, steps):
    rng = np.random.default_rng(seed); lib, log, used = [], [], 0
    for name, f in lessons(fake):
        reg, n = lesson(lib, f, rng, steps); used += n; a = acc(lib + [reg], f, rng, 7, 1000)
        if a >= .99: lib.append([int(x) for x in reg])
        log.append({"урок": name, "точность": a, "шагов": n, "в библиотеку": a >= .99})
    res = {}
    for name, f in FINAL:
        reg, n = lesson(lib, f, rng, steps); used += n
        res[name] = {"prog": lib + [[int(x) for x in reg]], "шагов": n, **{str(nd): acc(lib + [reg], f, rng, nd, 1000) for nd in (7, 10, 20)}}
    return {"lessons": log, "final": res, "lib": len(lib), "steps_total": used}

KNOWN = [[0, 0, 1, 1, 0], [1, 1, 0, 0, 0], [2, 1, 0, 0, 0], [0, 0, 1, 2, 0], [4, 1, 0, 0, 0], [5, 1, 0, 0, 0],
         [0, 0, 1, 4, 7], [7, 1, 1, 4, 6]]  # r0 a, r1 a₋, r2 a₋₋, r3 b, r4 b₋, r5 b₋₋, r6 ← r1·r4, r7 ← r6 + r1·r3 → клетка [0][0]

if __name__ == "__main__":
    if sys.argv[1] == "--check":
        rng = np.random.default_rng(3); k = acc(KNOWN, FINAL[0][1], rng, 20, 2000)
        L = []
        for _ in range(2000):
            K = int(rng.integers(1, 9)); regs = [[int(rng.integers(K + 1)), int(rng.choice([0, 1, 10])), int(rng.integers(2)), int(rng.integers(K + 3)), int(rng.integers(K + 3))] for _ in range(K)]
            A, B = sample(rng, 1, int(rng.integers(1, 25))); L.append((regs, A, B))
        inp = "".join(f"10 {len(r)-1} {''.join(map(str, A[0]))} {''.join(map(str, B[0]))} " + " ".join(str(x) for g in r for x in g) + "\n" for r, A, B in L)
        out = subprocess.run([sys.argv[2]], input=inp, capture_output=True, text=True).stdout.split()
        bad = sum(int(o) != int(run_regs(r, A, B)[0, -1]) for o, (r, A, B) in zip(out, L)) + abs(len(out) - len(L))
        print("известная школьная программа [0][0], 20 цифр:", k, "; Lean против Python: расхождений", bad, "из", len(L))
        print("ИТОГ: всё прошло" if bad == 0 and k == 1.0 else "ИТОГ: ОШИБКА"); sys.exit()
    steps = int(sys.argv[2]); R = {}
    for arm, fake in (("school", False), ("fake", True)):
        R[arm] = [school(s, fake, steps) for s in range(10)]
        for name, _ in FINAL:
            v = [x["final"][name] for x in R[arm]]
            print(arm, name, {nd: round(float(np.mean([x[nd] for x in v])), 3) for nd in ("7", "10", "20")}, "решено (20 цифр ≥ 0,99):", sum(x["20"] >= .99 for x in v), flush=True)
        print(arm, "библиотека:", [x["lib"] for x in R[arm]], "шагов всего:", [x["steps_total"] for x in R[arm]], flush=True)
        json.dump(R, open(sys.argv[1], "w"), ensure_ascii=False)
