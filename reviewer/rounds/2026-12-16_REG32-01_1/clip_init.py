"""REG32-01 р1, проверяющий: норма градиента до обрезки (порог 5) у base, reg, regshuf при инициализации, H 210 (без шагов обучения).
Вопрос: работает ли обрезка нормы, общая для голов и ответа, и различается ли она у reg и regshuf (несодержательная разница контроля)."""
import os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "kid"))
import reg32, kid2
reg32.setup(210)
for arm in ("base", "reg", "regshuf", "regb"):
    net = reg32.make_net(arm, 89, .3); rng = np.random.default_rng([89, 32, 1]); rp = np.random.default_rng([89, 32, 2]); nr = []; nh = []
    for it in range(60):
        T, a, b = reg32.numbers(rng, reg32.B); X = reg32.encode(a, b, T); Y = reg32.truth(a, b)
        if reg32.ARMS[arm]:
            tg = reg32.head_targets(a, b, T, reg32.ARMS[arm])
            if arm == "regshuf": pm = rp.permutation(reg32.B); tg = {k: v[:, pm] for k, v in tg.items()}
            net.tgt = tg
        # норма до обрезки: grads с отключённой обрезкой через большой порог — считаю сам по формуле grads
        g, _ = net.grads(X, Y, np.full(reg32.B, 1e-6, np.float32))  # вес примеров ×1e-6: обрезка не включится, норма ×1e-6
        n = float(np.sqrt(sum((v.astype(np.float64) ** 2).sum() for v in g.values()))) * 1e6
        nr.append(n); nh.append(float(np.sqrt(sum((g[k].astype(np.float64) ** 2).sum() for k in g if k in ("Ra", "ra", "Rb", "rb")))) * 1e6)
    print(f"{arm}: норма градиента до обрезки при инициализации — медиана {np.median(nr):.3f}, наибольшая {max(nr):.3f}; доля > 5: {np.mean(np.array(nr) > 5):.2f}; доля голов (норма голов) — медиана {np.median(nh):.3f}")
