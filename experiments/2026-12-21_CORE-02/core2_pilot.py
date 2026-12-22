"""CORE-02 (разведка, пилот без PREREG): малыш собирает программу из шагов ядра Lean (lean/Core2.lean, machine).
Слова автора 21.12.2026: «Да» на предложение «пилот малыша, собирающего программу из шагов ядра Lean».
Программа: r ← (c1·r + c2·aₜ + c3·bₜ + c4·aₜbₜ) mod M; c1∈{0,1,10}, c2,c3,c4∈{0,1}, M∈2..12 — 264 программы.
Сеть-выбиратель: по задаче — пять независимых softmax (REINFORCE, награда — доля верных на пачке 16, длины 1–7).
Задачи (часть малыш сам не берёт): (a+b) mod 9, a mod 7, сумма цифр a mod 10, (a+b) mod 10, Σ aₜbₜ mod 10, (a·b) mod 10, a mod 11, (a−b) mod 10*.
* — у этой задачи нет точной программы в пространстве (контроль «ядро не всесильно»).
Мера — точность на 7, 10, 20 цифрах; контроль — случайная программа; 10 сидов. Python-машина сверяется с Lean (--check)."""
import json, subprocess, sys
import numpy as np
C1 = [0, 1, 10]; B = [0, 1]; MS = list(range(2, 13)); HEADS = [C1, B, B, B, MS]
def ds(x): return [int(c) for c in str(x)]
def dsum(x): return sum(ds(x))
TASKS = [("(a+b) mod 9", lambda a, b: (a + b) % 9), ("a mod 7", lambda a, b: a % 7), ("сумма цифр a mod 10", lambda a, b: dsum(a) % 10),
         ("(a+b) mod 10", lambda a, b: (a + b) % 10), ("Σ aₜbₜ mod 10", lambda a, b: sum(x * y for x, y in zip(ds(a), ds(b))) % 10),
         ("(a·b) mod 10", lambda a, b: (a * b) % 10), ("a mod 11", lambda a, b: a % 11), ("(a−b) mod 10*", lambda a, b: (a - b) % 10)]

def machine(prog, a, b):
    c1, c2, c3, c4, M = prog; r = 0
    for x, y in zip(ds(a), ds(b)): r = (c1 * r + c2 * x + c3 * y + c4 * x * y) % M
    return r

def num(rng, nd): return int(str(rng.integers(1, 10)) + "".join(str(x) for x in rng.integers(0, 10, nd - 1)))
def pair(rng, nd): return num(rng, nd), num(rng, nd)  # одной длины: цифры выровнены

def score(prog, f, rng, nd, n):
    ok = 0
    for _ in range(n): a, b = pair(rng, nd); ok += machine(prog, a, b) == f(a, b)
    return ok / n

def run(seed, steps=4000, lr=1.0, rand=False):
    rng = np.random.default_rng(seed); res = {}
    for name, f in TASKS:
        W = [np.zeros(len(h)) for h in HEADS]; base = 0.0
        for _ in range(0 if rand else steps):
            ps = [np.exp(w - w.max()) / np.exp(w - w.max()).sum() for w in W]; ks = [rng.choice(len(p), p=p) for p in ps]
            R = score([h[k] for h, k in zip(HEADS, ks)], f, rng, int(rng.integers(1, 8)), 16)
            for w, p, k in zip(W, ps, ks): g = -p; g[k] += 1; w += lr * (R - base) * g
            base += .05 * (R - base)
        prog = [h[int(rng.integers(len(h)))] for h in HEADS] if rand else [h[int(w.argmax())] for h, w in zip(HEADS, W)]
        res[name] = {"prog": prog, **{str(nd): score(prog, f, rng, nd, 300) for nd in (7, 10, 20)}}
    return res

if __name__ == "__main__":
    if sys.argv[1] == "--check":
        rng = np.random.default_rng(7); L = []
        for _ in range(5000):
            prog = [HEADS[i][int(rng.integers(len(HEADS[i])))] for i in range(5)]; a, b = pair(rng, int(rng.integers(1, 30))); L.append((prog, a, b))
        inp = "".join(" ".join(map(str, p)) + f" {a} {b}\n" for p, a, b in L)
        out = subprocess.run([sys.argv[2]], input=inp, capture_output=True, text=True).stdout.split()
        bad = sum(int(o) != machine(p, a, b) for o, (p, a, b) in zip(out, L)) + abs(len(out) - len(L))
        mod_ok = all(machine([10, 1, 0, 0, m], a, a) == a % m for m in MS for a in (int(x) for x in rng.integers(1, 10 ** 15, 200)))
        print("Lean против Python: расхождений", bad, "из", len(L), "; программа (10,1,0,0,m) = a mod m:", mod_ok)
        print("ИТОГ: всё прошло" if bad == 0 and mod_ok else "ИТОГ: ОШИБКА"); sys.exit()
    R = {"core": [run(s) for s in range(10)], "random": [run(s, rand=True) for s in range(10)]}
    for k, v in R.items():
        for name, _ in TASKS:
            progs = sorted({tuple(x[name]["prog"]) for x in v})
            print(k, name, {nd: round(float(np.mean([x[name][nd] for x in v])), 3) for nd in ("7", "10", "20")}, "программы:", progs[:3] if k == "core" else "")
    json.dump(R, open(sys.argv[1], "w"), ensure_ascii=False)
