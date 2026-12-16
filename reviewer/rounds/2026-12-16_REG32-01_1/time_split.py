"""REG32-01 р1, проверяющий: доля мер (20 точек кривой, итог, пробник) во времени сухого прогона 3000 шагов, H 210.
Меряю на этой машине: шаг обучения (100 шагов, без мер — проверка кода, не обучение) и меры отдельно; затем доля мер в 3000 шагах."""
import os, sys, time
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "kid"))
import reg32
reg32.setup(210); TS = reg32.tests(); PS = reg32.probe_set()
for arm in ("base", "reg", "think"):
    net = reg32.make_net(arm, 89, .3); rng = np.random.default_rng([89, 32, 1]); t0 = time.process_time()
    for it in range(100):
        T, a, b = reg32.numbers(rng, reg32.B); X = reg32.pad(arm, reg32.encode(a, b, T)); Y = reg32.truth(a, b)
        if reg32.ARMS[arm]: net.tgt = reg32.head_targets(a, b, T, reg32.ARMS[arm])
        net.step(X, Y, np.ones(reg32.B, np.float32), 1e-3)
    ts = (time.process_time() - t0) / 100
    t0 = time.process_time(); [reg32.acc(net, reg32.pad(arm, TS[L][0]), TS[L][1]) for L in reg32.CURVE]; tc = time.process_time() - t0
    t0 = time.process_time(); [reg32.acc(net, reg32.pad(arm, TS[L][0]), TS[L][1]) for L in reg32.LENS]; reg32.probe(net, (reg32.pad(arm, PS[0]), PS[1], PS[2])); tf = time.process_time() - t0
    m3000 = 20 * tc + tf; tot = 3000 * ts + m3000
    print(f"{arm}: шаг {1000 * ts:.2f} мс; точка кривой {tc:.2f} с; итог и пробник {tf:.2f} с; меры в прогоне 3000 шагов — {m3000:.1f} с из {tot:.1f} с ({m3000 / tot:.0%}); "
          f"1 млн шагов: {(1e6 * ts + m3000) / 60:.0f} мин против {1e6 * tot / 3000 / 60:.0f} мин по счёту «время 3000 шагов × 333»")
