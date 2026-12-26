"""ONION-06, после проверки отчёта: растёт ли сбережение удвоения само собой, если делить готовый набор случайно. closed.py ПАПКА_РЕЗУЛЬТАТА | closed.py test
Мир растёт по одному пакету. Пакет - 20 кусков; кусок с вероятностью p - копия одного из прежних, иначе новый. Поэтому в порядке появления каждое удвоение
сберегает поровну: это и есть «как фрактал». Потом тот же мир делим случайно, как в halves.py. Сбережение = 1 - разных кусков вместе / (разных в первой куче + разных во второй).
Попытка 2: что в порядке появления показывает остаток (доля разных кусков в базе, пока она растёт) - в этом мире и в мире «каждый сам по себе», где пакет повторяет только себя."""
import json, os, sys
import numpy as np
PACKS, PIECES, STEPS, ORDERS = 4096, 20, 6, 16


def world(p, rng):
    """Растущий мир: у куска номер его первого появления"""
    kind = np.empty(PACKS * PIECES, np.int64)
    for i in range(len(kind)): kind[i] = kind[rng.integers(i)] if i and rng.random() < p else i
    return kind.reshape(PACKS, PIECES)


def alone(p, rng):
    """Мир, где кусок с той же вероятностью p - копия прежнего, но только из своего же пакета: между пакетами общего нет"""
    kind = np.arange(PACKS * PIECES)
    for i in range(len(kind)):
        j = i % PIECES
        if j and rng.random() < p: kind[i] = kind[i - j + rng.integers(j)]
    return kind.reshape(PACKS, PIECES)


def rest(P): return [len(np.unique(P[:PACKS >> s])) / P[:PACKS >> s].size for s in range(4, -1, -1)]   # остаток базы при 1/16, 1/8, 1/4, половине и всём наборе, в порядке появления


def doublings(P):
    d = lambda x: len(np.unique(x)); return [1 - d(P[:PACKS >> s - 1]) / (d(P[:PACKS >> s]) + d(P[PACKS >> s:PACKS >> s - 1])) for s in range(STEPS, 0, -1)]


def formula(k): f = lambda p: 1 - (1 - p) ** k; return [1 - f(2.0 ** (1 - s)) / (2 * f(2.0 ** -s)) for s in range(STEPS, 0, -1)]   # кусок есть ровно у k пакетов, пакеты в кучах случайны


def main(out):
    os.makedirs(out, exist_ok=True); rng = np.random.default_rng(2026); R = dict(пакетов=PACKS, миры={}, формула={str(k): [round(x, 5) for x in formula(k)] for k in (2, 3, 10)}); rate = lambda x: (x[-1] / x[-4]) ** (1 / 3)
    for p in (.2, .35, .5):
        by, mix = [], []
        for _ in range(4): P = world(p, rng); by.append(doublings(P)); mix += [doublings(P[rng.permutation(PACKS)]) for _ in range(ORDERS // 4)]
        by, mix = np.mean(by, 0), np.mean(mix, 0); R['миры'][str(p)] = dict(по_порядку=[round(float(x), 5) for x in by], случайно=[round(float(x), 5) for x in mix], рост_по_порядку=round(float(rate(by)), 3), рост_случайно=round(float(rate(mix)), 3)); print('копий', p, 'по порядку', [round(100 * float(x), 1) for x in by], 'случайно', [round(100 * float(x), 1) for x in mix], 'рост за удвоение', R['миры'][str(p)]['рост_по_порядку'], R['миры'][str(p)]['рост_случайно'], flush=True)
    A, B = world(.2, rng), alone(.2, rng); R['остаток по порядку'] = {'удвоения сберегают поровну': [round(x, 4) for x in rest(A)], 'каждый сам по себе': [round(x, 4) for x in rest(B)]}; R['сам по себе, по порядку'] = [round(float(x), 5) for x in doublings(B)]
    print('остаток базы по порядку, %', {k: [round(100 * x, 1) for x in v] for k, v in R['остаток по порядку'].items()}, 'сбережение удвоений у «сам по себе», %', [round(100 * x, 1) for x in R['сам по себе, по порядку']], flush=True)
    json.dump(R, open(os.path.join(out, 'closed.json'), 'w'), ensure_ascii=False, indent=1)


def test():
    """Известные ответы: мир без копий сберегает ноль; одинаковые пакеты - ровно половину; формула совпадает с пересчётом на парах"""
    rng = np.random.default_rng(1); one = np.tile(np.arange(PIECES), (PACKS, 1)); own = np.arange(PACKS * PIECES).reshape(PACKS, PIECES).copy(); pair = own.copy(); pair[PACKS // 2:] = pair[:PACKS // 2]
    got = np.mean([doublings(pair[rng.permutation(PACKS)]) for _ in range(8)], 0); ok = [all(x == 0 for x in doublings(own)), all(abs(x - .5) < 1e-12 for x in doublings(one)), max(abs(got - formula(2))) < .01, all(abs(x - 1) < 1e-12 for x in rest(own)), abs(rest(one)[-1] - 1 / PACKS) < 1e-12, all(x == 0 for x in doublings(alone(.5, rng)))]; print('проверок', len(ok), 'не прошло', ok.count(False)); return all(ok)


if __name__ == '__main__': sys.exit(0 if test() else 1) if sys.argv[1] == 'test' else main(sys.argv[1])
