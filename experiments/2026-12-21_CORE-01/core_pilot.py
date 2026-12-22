"""CORE-01 (разведка, пилот без PREREG): малыш = сеть + точное ядро. Слова автора 21.12.2026:
«Давай дадим ему ядро из Лина … Попробуй другую архитеетуру» и «Да запускай оба. Но тогда попробуй ядро из Лин.»
Сеть-выбиратель (линейная политика на номере задачи, REINFORCE) выбирает модуль ядра m' из 2..12; ядро — a mod m' по цифрам
от старшей (lean/Core.lean, доказано core_correct). Награда — верный ответ на длинах 1–7. Мера — точность на 7, 10, 20 цифрах.
Контроль: случайный выбор модуля. Ядро на Python сверяется с исполняемым Lean (--check) бит в бит."""
import json, subprocess, sys
import numpy as np
TASKS = [3, 4, 6, 7, 8, 9]; OPS = list(range(2, 13))

def core(m, s):
    r = 0
    for c in s: r = (10 * r + int(c)) % m
    return r

def num(rng, nd): return str(rng.integers(1, 10)) + "".join(str(x) for x in rng.integers(0, 10, nd - 1))

def run(seed, steps=3000, lr=0.5, rand=False):
    rng = np.random.default_rng(seed); W = np.zeros((len(TASKS), len(OPS))); base = np.zeros(len(TASKS))
    for _ in range(steps):
        t = rng.integers(len(TASKS)); p = np.exp(W[t] - W[t].max()); p /= p.sum(); k = rng.choice(len(OPS), p=p)
        s = num(rng, int(rng.integers(1, 8))); R = float(core(OPS[k], s) == int(s) % TASKS[t])
        if not rand: g = -p; g[k] += 1; W[t] += lr * (R - base[t]) * g; base[t] += .05 * (R - base[t])
    acc = {}
    for nd in (7, 10, 20):
        ok = 0
        for t, m in enumerate(TASKS):
            k = rng.integers(len(OPS)) if rand else int(W[t].argmax())
            for _ in range(200): s = num(rng, nd); ok += core(OPS[k], s) == int(s) % m
        acc[nd] = ok / (200 * len(TASKS))
    return acc

if __name__ == "__main__":
    if sys.argv[1] == "--check":
        rng = np.random.default_rng(7); L = [(int(rng.integers(2, 40)), num(rng, int(rng.integers(1, 40)))) for _ in range(5000)]
        out = subprocess.run([sys.argv[2]], input="".join(f"{m} {s}\n" for m, s in L), capture_output=True, text=True).stdout.split()
        bad = sum(int(o) != core(m, s) or core(m, s) != int(s) % m for o, (m, s) in zip(out, L)) + abs(len(out) - len(L))
        print("Lean против Python и правды: расхождений", bad, "из", len(L)); print("ИТОГ: всё прошло" if bad == 0 else "ИТОГ: ОШИБКА"); sys.exit()
    R = {"core": [run(s) for s in range(10)], "random": [run(s, rand=True) for s in range(10)]}
    for k, v in R.items(): print(k, {nd: round(float(np.mean([x[nd] for x in v])), 4) for nd in (7, 10, 20)})
    json.dump(R, open(sys.argv[1], "w"))
