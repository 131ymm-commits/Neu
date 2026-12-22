"""REG32-01 р1, проверяющий: построение весов (не обучение) к «доводу о глубине» README §1.

Довод: за один шаг GRU нельзя и обновить остаток r_T = (3·r_{T−1} + b_T) mod 7, и выбрать цифру a в разряде r_T;
«прямая постройка за один шаг — до 700 единиц против H = 210».

Проверка: строю веса GRU малыша (kid/gru.py: z, r, n, h' = (1 − z)·n + z·h; ответ — softmax(Wo·h_T + bo)) с H = 210,
вход 20 (цифры a и b, как kid/reg32.encode), чтение от старшей, БЕЗ пустого шага. Сброс r в n = tanh(Wx + U(r⊙h) + b)
даёт вторую ступень: на «постоянной» единице h_k ≈ 1 произведение r_k·h_k = σ(линейное от x и h) — пороговая единица.
Единицы (197 из 210):
  c0                — постоянная (сброс ≈ 1);
  cP(i, β), i = 1…6, β = 0…9 — постоянные, их сброс = [r_{t−1} = i ∧ b_t = β] (60);
  r(i), i = 1…6     — остаток r_t, ±1 (r_t = 0 — все −1; при h_0 = 0 — все 0, поправка через c0);
  g(p, d), p = 0…5  — регистр: цифра a в разряде p после шага t, {0, 1} (60);
  ans(p, d), p = 0…6 — [r_t = p ∧ цифра a в разряде p = d], ±1 (70); ответ — сумма по p.
Ответ при «разряд вне числа» (все ans выключены) — 0 через смещение bo[0].
Мера — мерные наборы kid/reg32.tests() (зерно 3240, по 1000 на длину 1–7, 10, 13) и kid/reg32.acc.
"""
import os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)  # копия из reviewer/rounds/2026-12-16_REG32-01_1: модуль лежит в kid/
import reg32
from gru import GRU

H, IN, C = 210, 20, 10
KZ, KR, KP, KC, Kr, Kg, Ka, W = 30., 30., 40., 20., 20., 6., 20., 10.
c0 = 0
def cP(i, b): return 1 + (i - 1) * 10 + b          # 1..60
def rr(i): return 61 + (i - 1)                      # 61..66
def g(p, d): return 67 + p * 10 + d                 # 67..126
def ans(p, d): return 127 + p * 10 + d              # 127..196
USED = 197


def build():
    p = {k: np.zeros(s, np.float32) for k, s in (("Wz", (IN, H)), ("Uz", (H, H)), ("bz", H), ("Wr", (IN, H)), ("Ur", (H, H)), ("br", H),
                                                 ("Wn", (IN, H)), ("Un", (H, H)), ("bn", H), ("Wo", (H, C)), ("bo", C))}
    p["bz"][:] = -KZ                                  # z ≈ 0: h' = n
    p["br"][:] = KR                                   # сброс ≈ 1 у всех, кроме cP
    p["bn"][c0] = KC
    for i in range(1, 7):
        for b in range(10):
            k = cP(i, b); p["bn"][k] = KC             # постоянная ≈ 1 после шага 1
            # сброс = σ(KP·((h_r(i) + h_c0)/2 + x_b[β] − 1,5)) = [r_{t−1} = i ∧ b_t = β]
            p["br"][k] = -1.5 * KP; p["Ur"][rr(i), k] = KP / 2; p["Ur"][c0, k] = KP / 2; p["Wr"][10 + b, k] = KP

    def add_A(j, K, P):
        """В аргумент n единицы j: K·A_p, где A_p = 2·Σ_{i≥1, β: (3i+β)≡p} P(i,β) + [b ≡ p mod 7] − Σ_i (h_r(i) + h_c0)/2.
        A_p = 1, если r_t = p, иначе ≤ 0 (при r_{t−1} = 0 и на шаге 1 — A_p = [b_t ≡ p])."""
        for b in range(10):
            if b % 7 == P: p["Wn"][10 + b, j] += K
        for i in range(1, 7):
            for b in range(10):
                if (3 * i + b) % 7 == P: p["Un"][cP(i, b), j] += 2 * K
            p["Un"][rr(i), j] += -K / 2
        p["Un"][c0, j] += -6 * K / 2

    for P in range(1, 7):                             # остаток r_t: tanh(Kr·(A_p − 0,5))
        j = rr(P); add_A(j, Kr, P); p["bn"][j] += -0.5 * Kr
    for d in range(10):                               # регистр: сдвиг на разряд, новый разряд 0 — из входа
        p["Wn"][d, g(0, d)] = Kg
        for q in range(1, 6): p["Un"][g(q - 1, d), g(q, d)] = Kg
    for P in range(7):                                # ans(p, d) = tanh(Ka·(A_p + [a_p = d] − 1,5))
        for d in range(10):
            j = ans(P, d); add_A(j, Ka, P); p["bn"][j] += -1.5 * Ka
            if P == 0: p["Wn"][d, j] += Ka
            else: p["Un"][g(P - 1, d), j] += Ka
            p["Wo"][j, d] = W / 2
    p["bo"][0] = W / 4                                # «разряд вне числа» → 0
    return p


def main():
    reg32.setup(H)
    net = GRU(np.random.default_rng(0)); net.p = build()
    assert net.p["Wo"].shape == (H, C) and USED <= H
    TS = reg32.tests(); out = {}
    for L in reg32.LENS:
        X, Y, a, b = TS[L]; P = net.fwd(X)[1]
        out[L] = float((P.argmax(1) == Y).mean())
    print("построение весов, одна GRU H 210 (занято", USED, "единиц), без пустого шага; точность на мерных наборах reg32 (зерно 3240):")
    print("  " + "  ".join(f"длина {L}: {v:.4f}" for L, v in out.items()))
    # ещё свежие длины 1–7 с ведущими нулями (как обучение) и длина 15
    r = np.random.default_rng(777); bad = 0; n = 0
    for T in list(range(1, 8)) * 3 + [15]:
        a, b = r.integers(0, 10 ** T, 2000), r.integers(0, 10 ** T, 2000)
        X = reg32.encode(a, b, T); Y = reg32.truth(a, b); P = net.fwd(X)[1]; bad += int((P.argmax(1) != Y).sum()); n += len(Y)
    print(f"  свежие числа с ведущими нулями (длины 1–7 трижды и 15): ошибок {bad} из {n}")
    # пробник h_T у построенной сети: какие разряды a и b mod 7 читаются линейно (то, что сеть обязана держать)
    PS = reg32.probe_set(); pr = reg32.probe(net, PS)
    print("  пробник h_T (как reg32.probe): " + " ".join(f"{k} {v['acc']}" for k, v in pr.items()))
    return out, bad, pr


if __name__ == "__main__":
    main()
