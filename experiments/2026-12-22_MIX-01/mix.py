"""MIX-01 (разведка, пилот без PREREG): «весь мир сразу» против школы по предметам, равный бюджет шагов.
Слова автора 21.12.2026: «нейро сеть нужно учить сразу на огроммном массив данных… Мы пока учим что то одно он забывает» и
«да делай но запуск тоько на сторонних ресурсах не тоать токены».
GRU малыша (kid/gru.py, H 90, msb, длины 1–7), 51 задача (NOAH_SUBJ=4). Ветви:
  mix — каждая пачка из случайных задач всех 51; seq — 5 блоков задач по порядку FAM, по 1/5 бюджета, без повторения;
  seqrep — то же, половина пачки — повтор прошлых блоков; shuf — mix с перемешанными ответами (контроль).
Мера (kid2.make_tests/evaluate): точность на длинах 1–7 и на 10 цифрах по задачам; угадывание — доля частого ответа."""
import json, sys
import numpy as np
sys.path.insert(0, "kid")
import noah  # noqa: F401
import kid2 as K
from gru import GRU

def run(arm, seed, steps, bs=64, lr=3e-3):
    rng = np.random.default_rng(seed); net = K.orient(GRU(rng)); F = K.F; blocks = np.array_split(np.arange(F), 5)
    tests = K.make_tests(); curve = []
    for s in range(steps):
        if arm in ("mix", "shuf"): fams = rng.integers(0, F, bs)
        else:
            b = min(4, s * 5 // steps); cur = rng.choice(blocks[b], bs)
            if arm == "seqrep" and b > 0: old = np.concatenate(blocks[:b]); cur[: bs // 2] = rng.choice(old, bs // 2)
            fams = cur
        X, Y = K.batch(rng, list(fams))
        if arm == "shuf": Y = rng.permutation(Y)
        net.step(X, Y, np.ones(bs), lr)
        if s % (steps // 10) == steps // 10 - 1:
            ev = K.evaluate(net, tests); curve.append([round(float(np.mean([ev[i]["acc"] for i in bl])), 4) for bl in blocks])
            print(arm, seed, "шаг", s + 1, "блоки:", curve[-1], flush=True)
    ev = K.evaluate(net, tests)
    guess = [float(np.mean([np.bincount(Y).max() / len(Y) for _, Y in ins])) for ins, _ in tests]
    guess10 = [float(np.bincount(Yo).max() / len(Yo)) for _, (_, Yo) in tests]
    return {"names": [f[0] for f in K.FAM], "acc": [e["acc"] for e in ev], "ood": [e["ood"] for e in ev], "self": [e["self"] for e in ev],
            "guess": guess, "guess10": guess10, "curve": curve}

if __name__ == "__main__":
    arm, steps, out = sys.argv[1], int(sys.argv[2]), sys.argv[3]; seeds = [int(x) for x in sys.argv[4].split(",")]; R = {}
    for sd in seeds:
        r = run(arm, sd, steps); R[sd] = r; a, g = np.array(r["acc"]), np.array(r["guess"])
        print(arm, sd, "итог: точность 1–7", round(a.mean(), 4), "над угадыванием", round((a - g).mean(), 4),
              "10 цифр", round(float(np.mean(r["ood"])), 4), "задач выше угадывания на 0,2:", int(((a - g) > .2).sum()), flush=True)
        json.dump(R, open(out, "w"), ensure_ascii=False)
