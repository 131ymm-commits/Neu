#!/usr/bin/env python3
"""ONION-00B: накрывает ли интервал разбора правду. Выдуманные миры с назначенной правдой; вердикта нет. Вызов: coverage.py <папка вывода> [миров]
Мир: программа - размер и отношение (логнормальные, большие меняются медленнее), 1-2 набора, у набора свой сдвиг темпа; часть программ в окне замолчала (ноль).
Число программ в наборах - ожидаемое по пробе; после замера сверяется с настоящим.
Правда: у сводок «по наборам» и «по программам» - медиана самой сводки по независимым мирам (что дал бы тот же отбор заново);
у «все вместе» - отношение сумм на очень большой выборке. Опасная ошибка для правила - верхний край ниже правды."""
import json, os, sys
import numpy as np, analyze as Z
NAMES = ('по наборам', 'по программам', 'все вместе')

def world(g, P, per, sr, ss, rho, sp, off=0.):
    home = np.repeat(np.arange(P), per); n = len(home); two = g.random(n) < .3; other = g.integers(0, P, n); z = g.normal(size=n)
    s = np.exp(9 + ss * z); r = np.exp(np.log(1.5) + SH[home] * sp + sr * (rho * z + np.sqrt(1 - rho ** 2) * g.normal(size=n)))
    return r * s * (g.random(n) >= off), s, [np.flatnonzero((home == k) | (two & (other == k))).tolist() for k in range(P)]

if __name__ == '__main__':
    O, N = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 400; Z.BOOT = 400; out = {}; SH = np.random.default_rng(0).normal(size=64)
    for name, a in {'приложения': (37, 15, 1.3, 1.2, -.3, .3, .1), 'командная строка': (23, 12, 1.5, 1.0, -.2, .3, .3), 'тяжёлый хвост': (23, 12, 2.0, 1.5, -.3, .5, .3), 'мало наборов': (12, 10, 1.5, 1.0, -.2, .3, .3)}.items():
        g = np.random.default_rng(5); big = world(g, a[0], 5000, *a[2:]); V = []
        for _ in range(N):
            num, den, S = world(g, *a); n = len(num); W = g.multinomial(n, np.full(n, 1 / n), Z.BOOT).astype(float); V.append([Z.interval(*x) for x in Z.summaries(num, den, S, W)[:3]])
        V = np.array(V); true = np.array([np.median(V[:, 0, 0]), np.median(V[:, 1, 0]), big[0].sum() / big[1].sum()])
        out[name] = {q: dict(правда=float(true[k]), накрытие=float(((V[:, k, 1] <= true[k]) & (true[k] <= V[:, k, 2])).mean()), верхний_край_ниже_правды=float((V[:, k, 2] < true[k]).mean()), верхний_край_к_точке=float(np.median(V[:, k, 2] / V[:, k, 0]))) for k, q in enumerate(NAMES)}
        print(name, json.dumps(out[name], ensure_ascii=False), flush=True)
    json.dump(dict(миров=N, миры=out), open(os.path.join(O, 'coverage.json'), 'w'), ensure_ascii=False, indent=1)
